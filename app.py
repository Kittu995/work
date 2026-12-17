import io
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import pyautogui
from PIL import Image, ImageTk

from assistant import AssistantError, execute_action, parse_plan, request_plan
from speech import listen_once


class JarvisApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Freefall for Windows")
        self.root.geometry("740x760")
        self.actions = []
        self.busy = False
        self.preview_image = None

        frame = ttk.Frame(root, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="What should I do?").pack(anchor="w")
        self.prompt = tk.Text(frame, height=4, wrap="word")
        self.prompt.pack(fill="x", pady=(6, 8))

        controls = ttk.Frame(frame)
        controls.pack(fill="x")
        ttk.Label(controls, text="Ollama model:").pack(side="left")
        self.model = tk.StringVar(value="qwen2.5vl:3b")
        ttk.Entry(controls, textvariable=self.model, width=24).pack(
            side="left", padx=8
        )
        self.include_screen = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            controls,
            text="Include screen snapshot (sent to local Ollama only)",
            variable=self.include_screen,
        ).pack(side="left")

        buttons = ttk.Frame(frame)
        buttons.pack(fill="x", pady=10)
        self.plan_button = ttk.Button(buttons, text="Plan actions", command=self.plan)
        self.plan_button.pack(side="left")
        self.listen_button = ttk.Button(
            buttons, text="Listen (5 sec)", command=self.listen
        )
        self.listen_button.pack(side="left", padx=8)
        self.allow_actions = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            buttons,
            text="Enable approved actions",
            variable=self.allow_actions,
            command=self.update_run_button,
        ).pack(side="left", padx=8)

        ttk.Label(frame, text="Dry-run plan (nothing happens until you approve):").pack(
            anchor="w", pady=(8, 4)
        )
        self.plan_view = tk.Listbox(frame, height=8)
        self.plan_view.pack(fill="both", expand=True)
        self.screen_preview = ttk.Label(frame, text="No screen snapshot")
        self.screen_preview.pack(anchor="w", pady=(8, 0))
        self.run_button = ttk.Button(
            frame, text="Review and run plan", command=self.run_plan, state="disabled"
        )
        self.run_button.pack(anchor="e", pady=(10, 0))
        self.status = tk.StringVar(
            value="Local-only: start Ollama and install a vision model to begin."
        )
        ttk.Label(frame, textvariable=self.status, wraplength=640).pack(
            anchor="w", pady=(10, 0)
        )

        pyautogui.FAILSAFE = True
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def set_busy(self, busy, status):
        self.busy = busy
        self.status.set(status)
        state = "disabled" if busy else "normal"
        self.plan_button.configure(state=state)
        self.listen_button.configure(state=state)
        self.update_run_button()

    def update_run_button(self):
        state = "normal" if not self.busy and self.actions and self.allow_actions.get() else "disabled"
        self.run_button.configure(state=state)

    def plan(self):
        prompt = self.prompt.get("1.0", "end").strip()
        model = self.model.get().strip()
        if not prompt or not model:
            messagebox.showinfo("Freefall", "Enter a request and an Ollama model.")
            return
        self.actions = []
        self.plan_view.delete(0, "end")
        self.run_button.configure(state="disabled")
        include_screen = self.include_screen.get()
        self.set_busy(True, "Planning locally…")
        threading.Thread(
            target=self.plan_worker, args=(prompt, model, include_screen), daemon=True
        ).start()

    def plan_worker(self, prompt, model, include_screen):
        try:
            screenshot = None
            screen_size = pyautogui.size()
            if include_screen:
                image = pyautogui.screenshot()
                screen_size = image.size
                buffer = io.BytesIO()
                image.save(buffer, format="PNG")
                screenshot = buffer.getvalue()
            response = request_plan(prompt, model, screenshot)
            actions = parse_plan(response, screen_size)
            self.root.after(0, self.show_plan, actions, screenshot)
        except (AssistantError, OSError, RuntimeError) as error:
            self.root.after(0, self.show_error, str(error))

    def show_plan(self, actions, screenshot):
        self.actions = actions
        self.preview_image = None
        if screenshot:
            image = Image.open(io.BytesIO(screenshot))
            image.thumbnail((480, 240))
            self.preview_image = ImageTk.PhotoImage(image)
            self.screen_preview.configure(image=self.preview_image, text="")
        else:
            self.screen_preview.configure(image="", text="No screen snapshot")
        if actions:
            for index, action in enumerate(actions, 1):
                self.plan_view.insert("end", "{}. {}".format(index, action.summary()))
            status = "Dry run ready. Review each step; nothing has been executed."
        else:
            self.plan_view.insert("end", "No safe actions were proposed.")
            status = "No actions to run."
        self.set_busy(False, status)

    def show_error(self, message):
        self.set_busy(False, message)
        messagebox.showerror("Freefall", message)

    def listen(self):
        self.set_busy(True, "Listening on this PC for 5 seconds...")
        threading.Thread(target=self.listen_worker, daemon=True).start()

    def listen_worker(self):
        try:
            transcript = listen_once()
            self.root.after(0, self.insert_transcript, transcript)
        except (RuntimeError, OSError) as error:
            self.root.after(0, self.show_error, str(error))

    def insert_transcript(self, transcript):
        self.prompt.delete("1.0", "end")
        self.prompt.insert("1.0", transcript)
        self.set_busy(False, "Transcribed on this PC. Select Plan actions to preview.")

    def run_plan(self):
        if not self.allow_actions.get():
            messagebox.showwarning(
                "Actions disabled", "Enable approved actions before running a plan."
            )
            return
        for action in self.actions:
            approved = messagebox.askyesno(
                "Approve one action",
                "Proceed with this action?\n\n{}\n\n"
                "Only approve text you can see. Never enter passwords, pay, "
                "delete, or send messages.".format(action.summary()),
            )
            if not approved:
                self.status.set("Stopped; remaining actions were not run.")
                return
            try:
                execute_action(action)
            except pyautogui.FailSafeException:
                messagebox.showinfo("Emergency stop", "PyAutoGUI stopped at the screen corner.")
                self.status.set("Stopped by the emergency corner.")
                return
            except (AssistantError, OSError, RuntimeError) as error:
                messagebox.showerror("Action stopped", str(error))
                self.status.set("Stopped after an action error.")
                return
        self.status.set("Approved actions completed.")

    def close(self):
        self.actions = []
        self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    JarvisApp(window)
    window.mainloop()
