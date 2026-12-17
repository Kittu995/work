import base64
import json
import urllib.error
import urllib.request
import webbrowser
from dataclasses import dataclass
from urllib.parse import urlsplit


OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
MAX_ACTIONS = 8
ALLOWED_KEYS = {"space", "tab", "esc", "up", "down", "left", "right"}


class AssistantError(Exception):
    pass


@dataclass(frozen=True)
class Action:
    kind: str
    details: dict

    def summary(self):
        if self.kind == "open_url":
            return "Open " + self.details["url"]
        if self.kind == "click":
            return "Click screen position ({}, {})".format(
                self.details["x"], self.details["y"]
            )
        if self.kind == "type_text":
            return "Type: " + repr(self.details["text"])
        if self.kind == "scroll":
            return "Scroll {} by {} units".format(
                self.details["direction"], self.details["amount"]
            )
        return "Press " + self.details["key"]


def parse_plan(response, screen_size):
    try:
        plan = json.loads(response)
    except json.JSONDecodeError as error:
        raise AssistantError("Ollama returned invalid JSON: {}".format(error)) from error

    if not isinstance(plan, dict) or set(plan) != {"actions"}:
        raise AssistantError("The plan must contain only an 'actions' list.")
    raw_actions = plan["actions"]
    if not isinstance(raw_actions, list) or len(raw_actions) > MAX_ACTIONS:
        raise AssistantError("The plan must contain at most {} actions.".format(MAX_ACTIONS))

    width, height = screen_size
    actions = []
    for index, raw in enumerate(raw_actions, 1):
        if not isinstance(raw, dict) or not isinstance(raw.get("type"), str):
            raise AssistantError("Action {} is malformed.".format(index))

        kind = raw["type"]
        expected = {
            "open_url": {"type", "url"},
            "click": {"type", "x", "y"},
            "type_text": {"type", "text"},
            "scroll": {"type", "direction", "amount"},
            "press_key": {"type", "key"},
        }
        if kind not in expected or set(raw) != expected[kind]:
            raise AssistantError("Action {} uses an unsupported type or fields.".format(index))

        details = {key: value for key, value in raw.items() if key != "type"}
        if kind == "open_url":
            url = details["url"]
            if not isinstance(url, str):
                raise AssistantError("Action {} has an invalid URL.".format(index))
            try:
                parsed = urlsplit(url)
            except ValueError as error:
                raise AssistantError("Action {} has an invalid URL.".format(index)) from error
            if parsed.scheme not in {"http", "https"} or not parsed.hostname:
                raise AssistantError("Action {} must use a complete HTTP(S) URL.".format(index))
            if parsed.username or parsed.password:
                raise AssistantError("URLs containing credentials are not allowed.")
        elif kind == "click":
            x, y = details["x"], details["y"]
            if type(x) is not int or type(y) is not int:
                raise AssistantError("Click coordinates must be whole numbers.")
            if not (0 <= x < width and 0 <= y < height):
                raise AssistantError("Click coordinates are outside the current screen.")
        elif kind == "type_text":
            text = details["text"]
            if not isinstance(text, str) or not text or len(text) > 2000:
                raise AssistantError("Typed text must be 1-2000 characters.")
        elif kind == "scroll":
            direction, amount = details["direction"], details["amount"]
            if (
                not isinstance(direction, str)
                or direction not in {"up", "down"}
                or type(amount) is not int
                or not 1 <= amount <= 10
            ):
                raise AssistantError("Scroll must be up/down by 1-10 units.")
        elif kind == "press_key":
            key = details["key"]
            if not isinstance(key, str) or key not in ALLOWED_KEYS:
                raise AssistantError("That key is not allowed.")
        actions.append(Action(kind=kind, details=details))
    return actions


def request_plan(prompt, model, screenshot_png=None):
    system_prompt = (
        "You plan simple desktop tasks. Return JSON only in this exact shape: "
        '{"actions":[...]}. Allowed actions: '
        '{"type":"open_url","url":"https://..."}, '
        '{"type":"click","x":integer,"y":integer}, '
        '{"type":"type_text","text":"..."}, '
        '{"type":"scroll","direction":"up|down","amount":1-10}, and '
        '{"type":"press_key","key":"space|tab|esc|up|down|left|right"}. '
        "Use coordinates from the screenshot if one is provided. Never plan "
        "password entry, payments, deleting, submitting forms, or sending messages. "
        "Do not use Enter or any shell/terminal command. Return an empty actions "
        "list if the request cannot be done safely."
    )
    message = {"role": "user", "content": prompt}
    if screenshot_png:
        message["images"] = [base64.b64encode(screenshot_png).decode("ascii")]
    payload = {
        "model": model,
        "stream": False,
        "format": "json",
        "messages": [
            {"role": "system", "content": system_prompt},
            message,
        ],
    }
    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.URLError as error:
        raise AssistantError(
            "Could not reach local Ollama. Start Ollama and install the selected model."
        ) from error
    except (TimeoutError, json.JSONDecodeError) as error:
        raise AssistantError("Ollama timed out or returned an invalid response.") from error

    if not isinstance(data, dict) or not isinstance(data.get("message"), dict):
        raise AssistantError("Ollama response did not contain a plan.")
    content = data["message"].get("content")
    if not isinstance(content, str):
        raise AssistantError("Ollama response did not contain a plan.")
    return content


def execute_action(action):
    if action.kind == "open_url":
        if not webbrowser.open(action.details["url"]):
            raise AssistantError("Windows could not open the URL.")
        return

    try:
        import pyautogui
    except ImportError as error:
        raise AssistantError("Install the dependencies from requirements.txt first.") from error

    pyautogui.FAILSAFE = True
    if action.kind == "click":
        pyautogui.click(action.details["x"], action.details["y"])
    elif action.kind == "type_text":
        pyautogui.write(action.details["text"], interval=0.01)
    elif action.kind == "scroll":
        amount = action.details["amount"]
        pyautogui.scroll(amount if action.details["direction"] == "up" else -amount)
    elif action.kind == "press_key":
        pyautogui.press(action.details["key"])
