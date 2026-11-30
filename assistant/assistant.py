"""Claude voice assistant: listens to the microphone and, on "Claude start", forwards
Polish voice commands to the Claude app; on "Claude stop" it stops forwarding.

Run:  .venv\\Scripts\\pythonw.exe assistant.py   (no console window)
      .venv\\Scripts\\python.exe assistant.py    (console window with the log on screen)
Test on a file: .venv\\Scripts\\python.exe assistant.py --file recording.wav
"""

import argparse
import json
import logging
import os
import queue
import re
import subprocess
import sys
import time
import wave
import winsound
from pathlib import Path

import vosk

vosk.SetLogLevel(-1)

BASE_DIR = Path(__file__).resolve().parent
MODEL_DIR = BASE_DIR / "models" / "vosk-model-small-pl-0.22"
LOG_FILE = BASE_DIR / "assistant.log"
# Flag file set by the hook that reads answers aloud. While it exists we do not listen,
# so the assistant never forwards Claude's own voice back to Claude.
SPEAKING_FLAG = Path(os.environ.get("TEMP", ".")) / "claude-voice-mode" / "speaking"
CLAUDE_APP_ID = r"shell:AppsFolder\Claude_pzs8sxrjxfjjc!Claude"
SAMPLE_RATE_HZ = 16000

# --- Polish language profile -------------------------------------------------------------
# The spoken language stays Polish, so the recognition data below is intentionally Polish.
#
# The Polish speech model does not know the word "Claude" and usually drops it, hearing only
# "start"/"stop". So the command is "start" at the beginning of an utterance or "stop" at
# its end (with or without the name). Real speech often turns "Claude start" into things like
# "klub stad", hence the lists of known misrecognitions of the name and of the two words.
NAME_PATTERN = r"(?:claude|klaud\w*|klod\w*|kloud|klołd|kłod\w*|kłot|clod|cloud|blod|chłód|kod|klub\w*|głód|klop)"  # noqa: E501
START_WORD_PATTERN = r"(?:start\w*|stąd|stad|stat|sztart\w*|star)"
STOP_WORD_PATTERN = r"(?:stop\w*|stób|sztop\w*)"
START = re.compile(
    rf"^\s*(?:(?:{NAME_PATTERN}\s+)?start\w*\b|{NAME_PATTERN}\s+{START_WORD_PATTERN}\b)",
    re.IGNORECASE,
)
STOP = re.compile(
    rf"(?:\b{NAME_PATTERN}\s+{STOP_WORD_PATTERN}|(?:\b{NAME_PATTERN}\s+)?\bstop\w*)\s*$",
    re.IGNORECASE,
)
# Spoken phrase "wyłącz asystenta" = "turn off the assistant".
SHUTDOWN = re.compile(r"\bwyłącz\s+asystenta\b", re.IGNORECASE)

# Typical misrecognitions of program names ("morda" -> Word, etc.); Polish inflected forms.
ASR_CORRECTIONS = {
    r"\bmord(a|y|zie|ę)\b": r"Word\1",
    r"\bwyrd\w*\b": "Worda",
    r"\bexel\w*\b": "Excela",
}

# End of a command: after END_SILENCE_S seconds of silence. If the sentence breaks off on a
# connective (e.g. "otwórz notatnik i" = "open notepad and"), we wait longer, the way people
# also recognise an unfinished thought. Polish conjunctions and prepositions:
END_SILENCE_S = 1.3
UNFINISHED_SILENCE_S = 3.0
TRAILING_CONNECTIVES = {
    "i",
    "a",
    "oraz",
    "albo",
    "lub",
    "ale",
    "że",
    "żeby",
    "bo",
    "ponieważ",
    "czy",
    "to",
    "który",
    "która",
    "które",
    "gdzie",
    "kiedy",
    "jeśli",
    "w",
    "na",
    "do",
    "z",
    "od",
    "dla",
    "o",
    "po",
    "przez",
    "potem",
    "następnie",
}
# --- end of Polish language profile ------------------------------------------------------

log = logging.getLogger("assistant")


def send_to_claude(text: str) -> None:
    """Brings the Claude window to the front, pastes the text and presses Enter."""
    import pyperclip
    import win32con
    import win32gui
    import win32process
    from pynput.keyboard import Controller, Key

    window = _find_claude_window(win32gui, win32process)
    if not window:
        log.info("Claude is not running - starting it")
        subprocess.Popen(["explorer.exe", CLAUDE_APP_ID])
        for _ in range(30):
            time.sleep(1)
            window = _find_claude_window(win32gui, win32process)
            if window:
                break
        if not window:
            log.error("Could not start Claude")
            return
        time.sleep(3)

    if win32gui.IsIconic(window):
        win32gui.ShowWindow(window, win32con.SW_RESTORE)
    keyboard = Controller()
    # Windows only lets us change the active window after a key press.
    keyboard.press(Key.alt)
    keyboard.release(Key.alt)
    try:
        win32gui.SetForegroundWindow(window)
    except Exception as e:  # noqa: BLE001
        log.warning("SetForegroundWindow: %s", e)
    time.sleep(0.4)

    previous = None
    try:  # noqa: SIM105
        previous = pyperclip.paste()
    except Exception:  # noqa: BLE001
        pass
    pyperclip.copy(text)
    with keyboard.pressed(Key.ctrl):
        keyboard.tap("v")
    time.sleep(0.2)
    keyboard.tap(Key.enter)
    time.sleep(0.3)
    if previous is not None:
        pyperclip.copy(previous)
    log.info("SENT: %s", text)


def _find_claude_window(win32gui, win32process):
    import win32api
    import win32con

    found = []

    def check(hwnd, _):
        if win32gui.IsWindowVisible(hwnd) and win32gui.GetWindowText(hwnd) == "Claude":
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            try:
                handle = win32api.OpenProcess(
                    win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, pid
                )
                path = win32process.GetModuleFileNameEx(handle, 0)
            except Exception:  # noqa: BLE001
                return True
            if path.lower().endswith("\\claude.exe"):
                found.append(hwnd)
        return True

    win32gui.EnumWindows(check, None)
    return found[0] if found else None


def beep(kind: str) -> None:
    tones = {
        "start": [(660, 120), (880, 160)],
        "stop": [(880, 120), (520, 200)],
        "sent": [(990, 80)],
    }
    for hz, ms in tones.get(kind, []):
        winsound.Beep(hz, ms)


class Assistant:
    """State machine: standby -> (Claude start) -> listening -> (Claude stop) -> standby."""

    def __init__(self, send=send_to_claude, sounds=True):
        self.active = False
        self.buffer: list[str] = []
        self.last_speech_time = 0.0
        self.first_after_start = False
        self.send = send
        self.sounds = sounds
        self.finished = False

    def on_phrase(self, text: str, now: float) -> None:
        """Called for every recognised phrase (after a short pause in speech)."""
        text = text.strip()
        if not text:
            return
        for pattern, replacement in ASR_CORRECTIONS.items():
            text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
        log.info("heard: %s", text)
        self.last_speech_time = now

        if SHUTDOWN.search(text):
            log.info("Shutting down the assistant")
            self.finished = True
            return

        if not self.active:
            m = START.search(text)
            if not m:
                return
            self.active = True
            self.first_after_start = True
            self.buffer = []
            log.info("CONVERSATION MODE: on")
            if self.sounds:
                beep("start")
            text = text[m.end() :].strip()
            if not text:
                return

        m = STOP.search(text)
        if m:
            before = text[: m.start()].strip()
            if before:
                self.buffer.append(before)
            self._flush(finish=True)
            self.active = False
            log.info("CONVERSATION MODE: off")
            if self.sounds:
                beep("stop")
            return

        self.buffer.append(text)

    def tick(self, now: float, someone_speaking: bool) -> None:
        """Called regularly; sends the command once we decide it is finished."""
        if not self.active or not self.buffer or someone_speaking:
            return
        last_word = self.buffer[-1].split()[-1].lower() if self.buffer[-1].split() else ""
        limit = UNFINISHED_SILENCE_S if last_word in TRAILING_CONNECTIVES else END_SILENCE_S
        if now - self.last_speech_time >= limit:
            self._flush()

    def _flush(self, finish: bool = False) -> None:
        text = " ".join(self.buffer).strip()
        self.buffer = []
        # The Claude Code hook switches conversation mode on the words "Claude start" / "Claude stop".  # noqa: E501
        if self.first_after_start:
            text = ("Claude start. " + text).strip()
            self.first_after_start = False
        if finish:
            text = (text + " Claude stop.").strip()
        if not text:
            return
        text = text[0].upper() + text[1:]
        self.send(text)
        if self.sounds and not finish:
            beep("sent")


def listen_to_microphone(assistant: Assistant) -> None:
    import sounddevice as sd

    model = vosk.Model(str(MODEL_DIR))
    recognizer = vosk.KaldiRecognizer(model, SAMPLE_RATE_HZ)
    chunks: "queue.Queue[bytes]" = queue.Queue()  # noqa: UP037

    def callback(data, _frames, _time, status):
        if status:
            log.debug("audio: %s", status)
        chunks.put(bytes(data))

    log.info("Listening. Say 'Claude start' to begin.")
    with sd.RawInputStream(
        samplerate=SAMPLE_RATE_HZ, blocksize=4000, dtype="int16", channels=1, callback=callback
    ):
        partial = ""
        while not assistant.finished:
            try:
                data = chunks.get(timeout=0.2)
            except queue.Empty:
                assistant.tick(time.monotonic(), someone_speaking=bool(partial))
                continue
            if SPEAKING_FLAG.exists():
                recognizer.Reset()
                partial = ""
                continue
            if recognizer.AcceptWaveform(data):
                assistant.on_phrase(
                    json.loads(recognizer.Result()).get("text", ""), time.monotonic()
                )
                partial = ""
            else:
                partial = json.loads(recognizer.PartialResult()).get("partial", "")
                if partial:
                    assistant.last_speech_time = time.monotonic()
            assistant.tick(time.monotonic(), someone_speaking=bool(partial))


def recognize_file(path: str) -> list[str]:
    """Recognises a WAV recording (16 kHz, mono) and returns the phrases - for tests."""
    model = vosk.Model(str(MODEL_DIR))
    with wave.open(path, "rb") as wav:
        recognizer = vosk.KaldiRecognizer(model, wav.getframerate())
        phrases = []
        while True:
            data = wav.readframes(4000)
            if not data:
                break
            if recognizer.AcceptWaveform(data):
                phrases.append(json.loads(recognizer.Result()).get("text", ""))
        phrases.append(json.loads(recognizer.FinalResult()).get("text", ""))
    return [p for p in phrases if p]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", help="recognise a WAV file instead of the microphone (test)")
    args = parser.parse_args()

    handlers = [logging.FileHandler(LOG_FILE, encoding="utf-8")]
    if sys.stdout is not None:
        handlers.append(logging.StreamHandler(sys.stdout))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", handlers=handlers)
    vosk.SetLogLevel(-1)

    if args.file:
        for phrase in recognize_file(args.file):
            print(phrase)
        return
    listen_to_microphone(Assistant())


if __name__ == "__main__":
    main()
