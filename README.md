# claude-voice-assistant

Background Windows voice assistant that recognizes speech locally and forwards voice commands to the Claude desktop app (untested).

> **Status: UNTESTED.** The English version of the assistant has not been run or tested, and its own tests have not been run. The CI gates of this repository check the blueprint scaffold; for the assistant they only check Ruff lint and formatting.

## Product

The product is the voice assistant in [assistant/](assistant/README.md): a background Windows program that listens to the microphone, recognizes Polish speech locally with a Vosk model, and pastes the recognized commands into the Claude desktop app. "Start" switches forwarding on and "stop" switches it off.

The program, its messages and its documentation are in English. The spoken language is still Polish: the recognition data is in the "Polish language profile" block of `assistant/assistant.py`, the model name is in `MODEL_DIR`, and the test utterances are Polish. Changing them would change behavior; an English-speaking version needs another speech model and its own profile.

## Origin

The baseline is the newer English version (2026-11-27) of two local copies of the assistant. The older Polish version (2026-10-23) has the same code structure. The program was not changed: only Ruff formatting and `noqa` comments were applied, and the syntax tree is identical to the baseline. See [ADR-0002](docs/adr/0002-voice-assistant-baseline.md).

## Run

See [assistant/README.md](assistant/README.md). The assistant has its own Python environment and requirements, separate from the `uv` environment of the scaffold. Not included in this repository:

- the Vosk speech model, which must be downloaded;
- the two Claude Code hooks named in that README, which are optional for forwarding text but required for conversation mode and for reading answers aloud.

Before running it, note that while forwarding is on, the program sends everything it recognizes to the active Claude window, briefly replaces the clipboard, and writes everything it recognizes, also in standby, to `assistant/assistant.log` (ignored by Git).

The code in `src/`, its tests, `evals/` and `.env.example` are the blueprint's offline scaffold; the assistant does not use them or any API key.

## Supported assistants

The rules are in `AGENTS.md`. Codex reads it directly; `CLAUDE.md` imports it for Claude Code and
`.gemini/settings.json` points Gemini CLI to it. With any other assistant, ask it to read `AGENTS.md` first.

## Install a delivered ZIP

Ask an AI assistant with local filesystem and terminal access to follow the ZIP installation
section of `AGENTS.md` directly from the archive, before extraction. The project is installed
beside the ZIP; after successful verification the original ZIP is moved to the local `release/`
directory. Each project has its own Git repository. The mandatory Environment and GitHub
preflight in `AGENTS.md` covers missing tools, authentication and the mandatory
Gitleaks CLI history scan before any push. The scanner requires no license key.

## Development

```powershell
uv sync --locked --dev
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
uv run python scripts/run_mock_demo.py
```

See `AGENTS.md` for the rules AI assistants follow in this repository.
