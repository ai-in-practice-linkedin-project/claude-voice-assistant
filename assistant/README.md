# Claude voice assistant

A background program that listens to the microphone and recognises **Polish** speech locally on the laptop (Vosk model, no internet). Recognised commands are pasted into the Claude desktop app.

The program, its documentation, code comments, identifiers and log messages are in English. The *spoken* language stays Polish, because the speech model and the voice commands are Polish (see [Language](#language)).

## How to use

1. Say **"start"** (or "Claude start"). You hear two rising beeps and the assistant starts listening.
2. Speak your commands. After about 1.3 s of silence the command is sent to Claude (one short beep). If the sentence ends on a connective such as "i" (and), "że" (that) or "potem" (then), the assistant waits longer for the rest.
3. Claude answers on screen and aloud (voice: Paulina). The assistant does not listen while Claude is speaking.
4. Say **"stop"** (or "Claude stop"). You hear two falling beeps and the assistant stops forwarding.
5. Say **"wyłącz asystenta"** ("turn off the assistant") to quit the program.

The speech model does not know the word "Claude", so the command is "start" at the beginning of an utterance and "stop" at its end.

## Files

- `assistant.py`: the program
- `assistant.log`: log (what it heard and what it sent); created at run time, not committed
- `tests/`: tests (`.venv\Scripts\python.exe tests\test_assistant.py`)
  - `record_samples.ps1`: generates the test recordings with the Windows voice "Paulina"
  - `sentences_pl.txt`: the Polish sentences that script speaks
  - `samples/`: the generated `.wav` recordings
- `models/`: speech models, not committed (see Setup)
- `requirements.txt`: Python dependencies

## Setup

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Download the Polish Vosk model `vosk-model-small-pl-0.22` from <https://alphacephei.com/vosk/models> and unpack it so that the path is `models\vosk-model-small-pl-0.22`.

## Running

```powershell
.venv\Scripts\pythonw.exe assistant.py                    # no console window
.venv\Scripts\python.exe assistant.py                     # console window, log on screen
.venv\Scripts\python.exe assistant.py --file sample.wav   # recognise a WAV file instead of the microphone
```

## Starting with Windows

Press Win+R, type `shell:startup` and press Enter. Then drag a shortcut to `pythonw.exe assistant.py` into that folder while holding Alt.

## Language

The recognition data in `assistant.py` is intentionally Polish and lives in one clearly marked block ("Polish language profile"):

- the patterns for "start", "stop" and the phrase "wyłącz asystenta";
- the list of known misrecognitions of the name "Claude" and of program names (for example "morda" instead of "Word");
- the Polish connectives after which the assistant waits longer.

The text sent to Claude is the recognised Polish command prefixed with `Claude start.` or suffixed with `Claude stop.`. Those two English markers are a protocol with the Claude Code hook (below) and must not be changed on their own.

## Related Claude Code settings

These live outside this folder, in the user profile:

- `%USERPROFILE%\.claude\hooks\claude-start-stop.ps1`: conversation mode (start/stop); asks questions only when a command is unclear
- `%USERPROFILE%\.claude\hooks\claude-mow.ps1`: reads the answers aloud

The assistant and the read-aloud hook share the flag file `%TEMP%\claude-voice-mode\speaking`. While it exists, the assistant does not listen.
