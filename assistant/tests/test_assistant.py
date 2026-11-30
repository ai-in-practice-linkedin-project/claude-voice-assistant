"""Tests of the assistant's logic (no microphone, nothing is sent to Claude).

The Polish utterances are intentional: they are what the Polish speech model produces.

Run: .venv\\Scripts\\python.exe tests\\test_assistant.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from assistant import Assistant, recognize_file  # noqa: E402

SAMPLES = Path(__file__).resolve().parent / "samples"


def make_assistant():
    sent = []
    return Assistant(send=sent.append, sounds=False), sent


def test_standby_ignores_conversation():
    a, s = make_assistant()
    a.on_phrase("mamo zaraz przyjdę na obiad", 0)
    a.tick(10, False)
    assert s == [] and not a.active


def test_start_and_command_in_one_utterance():
    a, s = make_assistant()
    a.on_phrase("start otwórz notatnik", 0)
    a.tick(0.5, False)
    assert s == [], "do not send before the silence ends"
    a.tick(1.5, False)
    assert s == ["Claude start. otwórz notatnik"]


def test_does_not_send_while_someone_is_speaking():
    a, s = make_assistant()
    a.on_phrase("start otwórz notatnik", 0)
    a.tick(5, True)
    assert s == []


def test_unfinished_sentence_waits_longer():
    a, s = make_assistant()
    a.on_phrase("start otwórz notatnik i", 0)
    a.tick(1.5, False)
    assert s == [], "the sentence ends with 'i' (and) - wait for the rest"
    a.on_phrase("napisz w nim list", 2.0)
    a.tick(3.5, False)
    assert s == ["Claude start. otwórz notatnik i napisz w nim list"]


def test_consecutive_commands_without_restart():
    a, s = make_assistant()
    a.on_phrase("start jaka jest pogoda", 0)
    a.tick(2, False)
    a.on_phrase("a jutro", 5)
    a.tick(7, False)
    assert s == ["Claude start. jaka jest pogoda", "A jutro"]


def test_stop_sends_remainder_and_ends():
    a, s = make_assistant()
    a.on_phrase("start", 0)
    a.on_phrase("dziękuję stop", 1)
    assert s == ["Claude start. dziękuję Claude stop."]
    assert not a.active
    a.on_phrase("jeszcze jedno pytanie", 5)
    a.tick(10, False)
    assert len(s) == 1, "nothing goes through after stop"


def test_stop_alone_mid_conversation():
    a, s = make_assistant()
    a.on_phrase("start otwórz notatnik", 0)
    a.tick(2, False)
    a.on_phrase("stop", 5)
    assert s[-1] == "Claude stop."
    assert not a.active


def test_word_correction():
    a, s = make_assistant()
    a.on_phrase("start otwórz morda", 0)
    a.tick(2, False)
    assert s == ["Claude start. otwórz Worda"]


def test_shutdown_phrase():
    a, _ = make_assistant()
    a.on_phrase("wyłącz asystenta", 0)
    assert a.finished


def test_full_scenario_from_recordings():
    """Full scenario from recordings made with the Paulina voice: start, commands, background talk, stop."""  # noqa: E501
    if not SAMPLES.exists():
        print("  (skipped - no recordings, run record_samples.ps1)")
        return
    a, s = make_assistant()
    t = 0.0
    for wav in sorted(SAMPLES.glob("*.wav")):
        for phrase in recognize_file(str(wav)):
            a.on_phrase(phrase, t)
        t += 2.0  # 2 s of silence after each sentence
        a.tick(t, False)
    assert s[0].startswith("Claude start. otwórz notatnik"), s
    assert any("Worda" in x for x in s), s
    assert s[-1].endswith("Claude stop."), s
    assert not a.active


if __name__ == "__main__":
    failures = 0
    for name, f in list(globals().items()):
        if name.startswith("test_") and callable(f):
            try:
                f()
                print(f"OK    {name}")
            except AssertionError as e:
                failures += 1
                print(f"FAIL  {name}: {e}")
    print(f"\n{'All tests passed' if not failures else f'Failures: {failures}'}")
    sys.exit(1 if failures else 0)
