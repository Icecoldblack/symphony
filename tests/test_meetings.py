"""Meeting notes, from the first word to the finished file.

The sound is pretend: each sentence is a hum with its own loudness, and a pretend Whisper turns the
loudness back into the sentence. Everything in between is the real code.
"""
import datetime as dt
import json
import re
import sys
import time
import types

import numpy as np
import pytest

import meetings
from meetings import Meetings

REAL_FOLDER = Meetings.folder  # the other tests use a pretend one

SAID = {1000: "I think we should move the event to January.", 2000: "That works for me and the venue is free.",
        3000: "I will call the venue tomorrow.", 4000: "Can you hear me okay?", 5000: "Hey Symphony."}
LOUD = {text: loud for loud, text in SAID.items()}


class FakeWhisper:
    def __init__(self, *args, **options):
        pass

    def transcribe(self, sound, **options):
        blocks = np.abs(sound[:len(sound) // 1280 * 1280].reshape(-1, 1280)).max(1) * 32768
        loud, found, i = [round(b / 1000) * 1000 for b in blocks], [], 0
        while i < len(loud):
            n = i
            while n < len(loud) and loud[n] == loud[i]:
                n += 1
            if loud[i] in SAID:
                found.append(types.SimpleNamespace(start=i * 0.08, end=n * 0.08, text=" " + SAID[loud[i]], no_speech_prob=0.0, avg_logprob=0.0))
            i = n
        return found, None


@pytest.fixture
def world(skills, monkeypatch, tmp_path):
    """Meetings with a clock we control, so an hour takes no time."""
    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=FakeWhisper))
    monkeypatch.setattr("voiceid.VoiceID.load", classmethod(lambda cls: None))
    monkeypatch.setattr(Meetings, "_laptop", lambda self, m: None)
    monkeypatch.setattr(Meetings, "_sum_up", lambda self, m: ("We talked about the event.", ["Uyi will call the venue"]))
    monkeypatch.setattr(meetings, "ME", "Uyi")
    m = skills.meetings
    m.now, m.opened = time.time(), []
    monkeypatch.setattr(meetings, "time", types.SimpleNamespace(time=lambda: m.now))
    m.open_file = m.opened.append

    def hear(track, text, seconds=3.0):
        """Play one sentence, or silence, on one track while time passes. The other track hears silence."""
        for _ in range(int(seconds / 0.08)):
            m.now += 0.08
            for name in ("room", "laptop"):
                loud = LOUD.get(text, 0) if name == track or track == "both" else 0
                chunk = np.resize(np.array([loud, -loud], np.int16), 1280).tobytes()
                if name == "room":
                    m.room(chunk)
                elif m.on and m._began(m.on):
                    m.on["tracks"]["laptop"].add(chunk, m.now)
    m.hear = hear
    return m


def notes(m):
    m.writing.join(10)
    return next(iter(m.folder().glob("*.md"))).read_text()


def test_a_whole_call(world):
    assert world.handle("Record the ColorStack meeting").startswith("Recording ColorStack meeting. Make sure everyone knows.")
    assert world.popup.recording
    world.ready()
    world.hear("room", SAID[1000])
    world.hear("room", "", 9)
    world.hear("laptop", SAID[2000])
    world.hear("room", "", 9)
    world.hear("room", SAID[3000])
    assert world.handle("stop recording").startswith("Stopped. That was 1 minute.")
    text = notes(world)
    assert text.startswith("# ColorStack meeting\n") and "## Summary\n\nWe talked about the event." in text and "- [ ] Uyi will call the venue" in text
    lines = [re.match(r"\*\*(.+)\*\* \(0:(\d\d)\): (.+)", line).groups() for line in text.splitlines() if line.startswith("**")]
    assert [(who, said) for who, _, said in lines] == [("Uyi", SAID[1000]), ("On the call", SAID[2000]), ("Uyi", SAID[3000])]
    assert [abs(int(at) - want) <= 1 for (_, at, _), want in zip(lines, (0, 12, 24))] == [True] * 3
    assert "Still recording" not in text and not world.popup.recording and "ready" in world.notices[0]


def test_no_sound_is_ever_saved(world, tmp_path):
    world.handle("start recording")
    world.ready()
    world.hear("room", SAID[1000], 50)
    world.handle("stop recording")
    notes(world)
    assert sorted(p.suffix for p in tmp_path.rglob("*") if p.is_file()) == [".md"]


def test_echo_from_the_speakers_is_not_written_twice(world):
    world.handle("start recording")
    world.ready()
    world.hear("both", SAID[2000])
    world.handle("stop recording")
    assert notes(world).count(SAID[2000]) == 1


def test_her_own_words_and_the_stop_command_stay_out(world):
    world.handle("start recording")
    world.hear("laptop", SAID[4000])  # she is still saying that it started
    world.ready()
    world.hear("room", SAID[1000])
    world.hear("room", "", 2)
    world.hear("room", SAID[5000], 1)
    world.handle("stop recording")
    text = notes(world).split("## Transcript")[1]
    assert SAID[1000] in text and SAID[4000] not in text and "Symphony" not in text


@pytest.mark.parametrize("text, left", [
    ("Okay, bye everyone. Hey Symphony, stop recording.", "Okay, bye everyone."), ("Hey Symphony.", ""), ("Stop recording.", ""),
    ("We should stop recording costs in that sheet.", "We should stop recording costs in that sheet."),
    ("I love a good symphony on Sundays.", "I love a good symphony on Sundays."), ("Hey Symphony, stop.", ""),
])
def test_commands_for_her_are_cut_from_the_notes(text, left):
    assert Meetings._without_me(text) == left


def test_notes_are_written_during_the_meeting(world):
    world.handle("start recording")
    world.ready()
    world.hear("room", SAID[1000], 90)
    end = time.time() + 5
    path = next(world.folder().glob("*.md"))
    while time.time() < end and SAID[1000] not in path.read_text():
        time.sleep(0.05)
    assert SAID[1000] in path.read_text() and "*Still recording.*" in path.read_text()
    world.close()
    world.writing.join(5)
    assert "turned off before this was finished" in path.read_text() and SAID[1000] in path.read_text()


def test_throwing_it_away_asks_first(world):
    world.handle("start recording")
    assert "Say yes" in world.handle("delete the recording") and world.on
    assert world.handle("yes") == "Gone. I deleted it."
    world.writing.join(5)
    assert not list(world.folder().glob("*"))


def test_after_a_crash_the_notes_say_so(skills, tmp_path):
    path = tmp_path / "a.md"
    path.write_text("# X\n\n*Still recording.*\n")
    meetings.STILL_ON.write_text(json.dumps({"path": str(path)}))
    Meetings(skills.popup, skills.agenda, None)
    assert "*This was cut off before it was finished.*" in path.read_text() and not meetings.STILL_ON.exists()


@pytest.mark.parametrize("seconds, talking, notice", [(21 * 60, False, "Nobody talked"), (4 * 3600 + 60, True, "4 hours")])
def test_stops_by_itself(world, seconds, talking, notice):
    world.handle("start recording")
    world.now += seconds
    world.on["last_words"] = world.now if talking else world.on["began"]
    world.check()
    assert not world.on and notice in world.notices[0]
    world.writing.join(5)


def test_no_red_dot_means_no_recording(world):
    world.popup.alive = False
    assert "won't record" in world.handle("start recording") and not world.on
    world.popup.alive = True
    world.handle("start recording")
    world.check()
    world.popup.alive = False
    world.now += 20
    world.check()
    assert not world.on
    world.writing.join(5)


def test_takes_the_name_from_the_calendar(world):
    now = dt.datetime.now().astimezone()
    world.agenda.events = [{"title": "ColorStack: e/board", "all_day": False, "start": now - dt.timedelta(minutes=3), "end": now + dt.timedelta(hours=1)}]
    world.handle("start recording")
    assert world.on["path"].name.endswith("M ColorStack e board.md")
    world.handle("stop recording")
    world.writing.join(5)


def test_open_and_recap(world):
    assert "don't have any" in world.handle("open my meeting notes")
    world.handle("start recording, call it study group")
    world.ready()
    world.hear("room", SAID[1000])
    world.handle("stop recording")
    notes(world)
    assert world.handle("open my last meeting notes") == "Opening your notes from Study group."
    assert world.handle("open my notes folder") == "Opening your notes folder."
    assert [p.name.endswith("Study group.md") for p in world.opened] == [True, False]
    assert world.handle("what was my last meeting about?") == "Study group: We talked about the event. To do: Uyi will call the venue."


STARTS = {
    "start recording": "", "record this meeting": "", "start recording this meeting": "", "take meeting notes": "", "start taking notes": "", "take notes": "",
    "start the recording": "", "record my call": "", "start meeting notes": "", "take notes for this meeting": "", "record this": "", "record": "",
    "begin recording": "", "let's record this meeting": "", "record this lecture please": "", "transcribe this call": "", "take notes during my class": "",
    "start recording, call it colorstack": "colorstack", "record this meeting and call it budget talk": "budget talk",
    "start a recording called sprint planning": "sprint planning", "record the colorstack meeting": "colorstack meeting", "record my interview with tim": "interview with tim",
}


# Said out loud, the words come out in any order
LOOSE = {
    "Record this meeting it's called test one": "test one", "Record this meeting, its called test one": "test one", "Record this meeting. It's called Test One.": "Test One",
    "Record this and name it budget": "budget", "Record this, the name is budget talk": "budget talk", "Can we record this meeting": "", "I want you to record this": "",
    "I need you to take notes for me": "", "Start recording this and call this one standup": "standup", "Record the meeting and save it as team sync": "team sync",
    "Record what everyone says": "", "Write down what everyone is saying": "", "This is a meeting, record it": "", "I'm in a meeting, take notes": "",
    "We're starting a meeting, can you record": "", "My class is starting, record it please": "", "Take some notes for this meeting": "", "Write notes for this call": "",
    "Go ahead and record": "", "Start recording now": "", "Record this conversation titled plans": "plans", "Record it": "", "Make notes of this meeting": "",
    "Start recording with the name project kickoff": None,
}
LOOSE.update({"Record this meeting its called Test two": "test two", "Start a new recording": "", "Begin taking notes": "", "Record the e-board meeting": "e-board meeting",
              "Can you take notes while we talk in this meeting": "", "Record my meeting and it's called weekly sync": "weekly sync", "Record this test one": "test one"})
LOOSE["Start recording with the name project kickoff"] = "project kickoff"


@pytest.mark.parametrize("said, title", LOOSE.items())
def test_natural_ways_to_start(world, said, title):
    from skills import Skills
    reply = world.handle(Skills.tidy(said, lower=False))
    assert reply and reply.startswith("Recording ")
    assert world.on["title"].lower() == (title or "Meeting").lower()
    world.stop()
    world.writing.join(5)


@pytest.mark.parametrize("said, title", STARTS.items())
def test_ways_to_start(said, title):
    s = said.removeprefix("let's ")
    assert Meetings._title(s) == title


@pytest.mark.parametrize("said", ["what do you remember", "take a note that i like tea", "play the recording by drake", "record my screen", "start a timer", "start spotify",
                                  "note that my locker is 212", "who holds the record for most goals", "remind me to record the meeting", "record a video", "start work mode",
                                  "schedule a meeting with tim on friday", "what is a transcript", "open notepad", "can you record meetings", "how do i record a meeting", "don't record this", "should i record this meeting", "did you record that",
                                  "play this record", "remind me to take notes in class", "put record this on my calendar", "what is the world record for this", "read me my notes from class", "write a story about a meeting",
                                  "i recorded this yesterday", "who said this", "write me a poem about this", "turn on do not disturb"])
def test_other_things_do_not_start_a_recording(world, said):
    world.handle(said)
    assert not world.on


@pytest.mark.parametrize("said", ["stop recording", "end the meeting", "stop taking notes", "i'm done recording", "stop the recording now", "stop", "we're done", "the meeting is over",
                                  "finish recording", "end the recording please"])
def test_ways_to_stop(world, said):
    world.handle("start recording")
    assert world.handle(said.removesuffix(" please")).startswith("Stopped.")
    world.writing.join(5)


def test_stop_means_nothing_special_without_a_recording(world):
    assert world.handle("stop") is None and world.handle("end the call") is None and not world.ends("stop")
    assert world.handle("stop recording") == "I'm not recording anything."
    assert world.handle("are you recording?") == "No, I'm not recording anything."


def test_summary_of_a_long_meeting(skills, monkeypatch):
    asked = []

    class FakeBrain:
        def write(self, instructions, text, most):
            asked.append((instructions, text))
            return "- a point" if "in this part" in instructions else "**Summary:** They planned it.\n\nTASKS:\n- Uyi: call the venue\n2. Tim will pay\n- None"
    monkeypatch.setitem(sys.modules, "brain", types.SimpleNamespace(Brain=FakeBrain))
    said = [{"source": "room", "start": i * 10.0, "end": i * 10.0 + 5, "text": "word " * 100, "match": 0.1} for i in range(30)]
    summary, todo = skills.meetings._sum_up({"said": said})
    assert summary == "They planned it." and todo == ["Uyi: call the venue", "Tim will pay"]
    assert len(asked) == 5 and all(len(text.split()) < 1200 for _, text in asked)


def test_tells_voices_apart():
    piece = lambda start, match, text: {"source": "room", "start": start, "end": start + 2, "text": text, "match": match}
    lines = Meetings.transcript([piece(0, 0.1, "Hello."), piece(2, None, "Yeah."), piece(5, -0.3, "Hi there.")])
    assert lines == [(meetings.ME, 0, "Hello. Yeah."), ("In the room", 5, "Hi there.")]


def test_hears_the_laptop_and_hangs_up(skills, monkeypatch, tmp_path):
    """The real reader against a stand in for listen.ps1 that plays sound until the pipe closes."""
    (tmp_path / "popup.path").write_text("C:\\Symphony\\popup.ps1\n")
    fake = tmp_path / "powershell"
    fake.write_text(f"#!{sys.executable}\nimport os, sys, threading, time\nassert sys.argv[-1].endswith('listen.ps1')\n"
                    "threading.Thread(target=lambda: (sys.stdin.read(), os._exit(0)), daemon=True).start()\n"
                    "while True:\n    sys.stdout.buffer.write(b'\\x00\\x20' * 1280)\n    sys.stdout.flush()\n    time.sleep(0.01)\n")
    fake.chmod(0o755)
    real = meetings.subprocess.Popen
    monkeypatch.setattr(meetings, "POWERSHELL", str(fake))
    monkeypatch.setattr(meetings, "HOME", tmp_path)
    monkeypatch.setattr(meetings.subprocess, "Popen", lambda *a, **k: real(*a, **{**k, "cwd": tmp_path}))
    monkeypatch.setattr(Meetings, "_write", lambda self, m: None)
    m = skills.meetings
    m.start()
    on = m.on
    m.ready()
    end = time.time() + 5
    while time.time() < end and on["tracks"]["laptop"].loudest < 1000:
        time.sleep(0.02)
    assert on["tracks"]["laptop"].loudest > 1000
    m.stop()
    assert on["listener"].wait(5) == 0 and not on["note"]


def test_says_so_when_it_cannot_hear_the_laptop(skills, monkeypatch, tmp_path):
    (tmp_path / "popup.path").write_text("popup.ps1")
    real = meetings.subprocess.Popen
    monkeypatch.setattr(meetings, "HOME", tmp_path)
    monkeypatch.setattr(meetings.subprocess, "Popen", lambda *a, **k: real(["false"], stdin=k["stdin"], stdout=k["stdout"]))
    monkeypatch.setattr(Meetings, "_write", lambda self, m: None)
    m = skills.meetings
    m.start()
    end = time.time() + 5
    while time.time() < end and not m.notices:
        time.sleep(0.02)
    assert "only hear the room" in m.notices[0] and "only the microphone" in m.on["note"]
    m.stop()


def test_clicking_the_red_dot(world):
    world.handle("start recording")
    world.ready()
    world.hear("room", SAID[1000])
    world.popup.on_stop()
    world.popup.on_stop()  # a double click must not break anything
    assert not world.on and len([n for n in world.notices if n.startswith("Stopped.")]) == 1
    assert SAID[1000] in notes(world)


class Ears:
    def __init__(self, said):
        self.said = said

    def text(self, sound):
        return self.said


@pytest.mark.parametrize("said, stops", [("What's the weather?", False), ("Tell me a joke.", False), ("Bye.", False), ("Shut down.", False), ("", False),
                                         ("Stop recording.", True), ("Stop.", True), ("We're done.", True), ("The meeting is over.", True), ("Stop recording, Symphony.", True)])
def test_she_stays_in_the_background_during_a_meeting(world, monkeypatch, said, stops):
    import symphony
    monkeypatch.setattr(symphony, "record_request", lambda *a: b"sound")
    world.handle("start recording")
    world.popup.sent.clear()
    skills = types.SimpleNamespace(meetings=world)
    symphony.quiet_stop(None, 0, Ears(said), skills, None, b"")
    assert not world.popup.sent and bool(world.on) is not stops
    if stops:
        assert world.notices[0].startswith("Stopped.")
        world.writing.join(5)


def test_the_chat_ends_when_a_recording_starts(world, skills, monkeypatch):
    import symphony
    heard = iter([b"a", b"b"])
    monkeypatch.setattr(symphony, "record_request", lambda *a: next(heard))
    spoken = types.SimpleNamespace(said=[], say=lambda text: spoken.said.append(text))
    assert symphony.chat(None, 0, Ears("Record this meeting."), None, spoken, skills.popup, skills)
    assert next(heard) == b"b"  # she never listened for a second request
    assert spoken.said == ["Recording this. Make sure everyone knows. Click the red dot to stop."]


def test_notes_go_in_downloads(monkeypatch):
    asked = []

    def run(command, **options):
        asked.append(command[-1])
        out = "C:\\Users\\Zoë\\Downloads\r\n".encode() if "powershell" in command[0] else "/mnt/c/Users/Zoë/Downloads\n"
        return types.SimpleNamespace(stdout=out)
    monkeypatch.setattr(meetings.subprocess, "run", run)
    assert str(REAL_FOLDER()) == "/mnt/c/Users/Zoë/Downloads/Symphony Notes" and "Downloads" in asked[0] and asked[1] == "C:\\Users\\Zoë\\Downloads"
