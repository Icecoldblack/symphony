"""What she does with direct commands, using a pretend Windows."""
import time

import pytest

import phrases
from skills import Skills, clean

APPS = ["Visual Studio Code", "Spotify", "Google Chrome", "Discord", "Notepad", "Zoom Workplace",
        "IntelliJ IDEA Community Edition 2024.3", "Visual Studio Installer"]


class FakePopup:
    def __init__(self):
        self.sent = []

    def send(self, *what):
        self.sent.append(what)


@pytest.fixture
def skills(monkeypatch):
    monkeypatch.setattr(Skills, "_load_apps", lambda self: None)
    s = Skills(FakePopup())
    s.apps = {clean(name): name + "!ID" for name in APPS}
    s.ran = []
    monkeypatch.setattr(s, "_run", lambda *args: s.ran.append(" ".join(args)))
    monkeypatch.setattr(s, "_find_video", lambda query: None)
    monkeypatch.setattr(s, "weather", lambda said: "WEATHER")
    s.spotify = None
    return s


@pytest.mark.parametrize("said, reply, target", [
    ("Open Spotify.", "Opening Spotify.", "Spotify!ID"),
    ("Can you open VS Code?", "Opening VS Code.", "Visual Studio Code!ID"),
    ("Launch IntelliJ.", None, "IntelliJ IDEA Community Edition 2024.3!ID"),
    ("Hey, open YouTube.", "Opening YouTube.", "youtube.com"),
    ("Open leetcode.com", None, "leetcode.com"),
])
def test_opens_things(skills, said, reply, target):
    answer = skills.handle(said)
    assert answer.startswith("Opening") and (reply is None or answer == reply)
    assert target in skills.ran[-1]


def test_opens_two_things(skills):
    assert skills.handle("Open Spotify and VS Code.") == "Opening Spotify and VS Code."
    assert len(skills.ran) == 2


def test_unknown_app(skills):
    assert "couldn't find" in skills.handle("Open flurbnax.")
    assert not skills.ran


@pytest.mark.parametrize("said, keys", [
    ("Turn the volume up.", [("KEYS", "175 5")]),
    ("Pause the music.", [("KEYS", "179 1")]),
    ("Hit play.", [("KEYS", "179 1")]),
    ("Next song.", [("KEYS", "176 1")]),
    ("Mute.", [("KEYS", "173 1")]),
    ("Set the volume to 40.", [("KEYS", "174 50"), ("KEYS", "175 20")]),
])
def test_media_keys(skills, said, keys):
    assert skills.handle(said)
    assert skills.popup.sent == keys


@pytest.mark.parametrize("said, seconds", [
    ("Set a 10 minute timer.", 600),
    ("Set a timer for an hour and a half.", 5400),
    ("Set a timer for twenty five minutes.", 1500),
    ("Set a timer for 1 minute and 30 seconds.", 90),
])
def test_timers(skills, said, seconds):
    assert skills.handle(said).startswith("Timer set for")
    assert skills.timers[0][0] - time.time() == pytest.approx(seconds, abs=2)
    assert "left on your timer" in skills.handle("How much time is left on my timer?")
    assert skills.handle("Cancel the timer.") == "Timer cancelled."


def test_timer_goes_off(skills):
    skills.timers = [(time.time() - 1, "5 minute")]
    assert len(skills.due()) == 1 and not skills.timers


@pytest.mark.parametrize("said", ["What's the weather?", "Will it rain tomorrow?", "Do I need a jacket?"])
def test_weather(skills, said):
    assert skills.handle(said) == "WEATHER"


@pytest.mark.parametrize("said", [
    "What is an API?", "How do I open a file in Python?", "Play a game with me.",
    "What's the temperature of the sun?", "Explain what a timer interrupt is.", "Go to the next question.",
])
def test_questions_go_to_the_model(skills, said):
    assert skills.handle(said) is None
    assert not skills.ran and not skills.popup.sent


@pytest.mark.parametrize("said, search", [
    ("What's the latest news about OpenAI?", True), ("Look up the best laptops for college.", True),
    ("Explain hash tables.", False), ("What is an API?", False),
])
def test_when_to_search_the_web(said, search):
    assert bool(Skills.needs_web(said)) is search


def test_knows_who_made_her(skills):
    assert skills.handle("Who made you?") in phrases.WHO_MADE_YOU


@pytest.mark.parametrize("said, bye", [
    ("Bye.", True), ("Goodbye, Symphony.", True), ("Got it. See ya.", True), ("Never mind.", True),
    ("How do you say goodbye in French?", False), ("Is it good to stop later?", False), ("Shut down.", False),
])
def test_goodbye(said, bye):
    assert phrases.is_goodbye(said) is bye


@pytest.mark.parametrize("said, off", [("Shut down.", True), ("Turn off, Symphony.", True), ("Turn off the music.", False)])
def test_shutdown(said, off):
    assert phrases.is_shutdown(said) is off
