# Freefall for Windows

A small, local-first Windows voice assistant prototype inspired by the supplied
setup guide. It captures a short voice clip and transcribes it on this PC with
Whisper, asks a local Ollama model to draft desktop actions, and shows a dry-run
plan before doing anything.

## Requirements

- Windows 10 or later and Python 3.10+
- [Ollama for Windows](https://ollama.com/download)
- A vision model in Ollama, for example `qwen2.5vl:3b`
- Microphone and speaker (voice input is optional)

Install the model in PowerShell:

```powershell
ollama pull qwen2.5vl:3b
```

Install Python dependencies and start the app:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py app.py
```

Whisper downloads its `base` speech model the first time you use voice input.
Speech transcription and screen planning use local models; if enabled, the screen
snapshot is sent only to Ollama at `127.0.0.1` and displayed with the plan.

## Safety

- Plans are dry-run by default; execution requires enabling actions.
- Each action requires a separate approval.
- Allowed actions are limited to opening HTTP(S) URLs, clicking, typing visible
  text, scrolling, and a small set of navigation keys.
- Enter and shell commands are not supported. The planner is instructed not to
  submit forms, pay, delete, or enter passwords, but screen clicks can still
  affect sensitive controls. Review the screenshot and each action; never approve
  a sensitive action or text containing private information.
- Move the mouse to a screen corner to trigger PyAutoGUI's emergency stop.
- Use only on your own computer and review every action before approving it.

This is an early prototype, not a replacement for the macOS Freefall app.

## Tests

```powershell
py -m unittest discover -s tests -v
```
