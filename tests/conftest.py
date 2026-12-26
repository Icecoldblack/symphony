import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))

from skills import Skills, clean

APPS = ["Visual Studio Code", "Spotify", "Google Chrome", "Discord", "Notepad", "Zoom Workplace",
        "IntelliJ IDEA Community Edition 2024.3", "Visual Studio Installer"]


class FakePopup:
    def __init__(self):
        self.sent, self.alive, self.recording = [], True, None

    def send(self, *what):
        self.sent.append(what)

    def record(self, began):
        self.recording = began


@pytest.fixture
def skills(monkeypatch, tmp_path):
    """Her commands on a pretend Windows, with an empty memory."""
    monkeypatch.setattr(Skills, "_load_apps", lambda self: None)
    monkeypatch.setattr("memory.HOME", tmp_path)
    monkeypatch.setattr("routines.HOME", tmp_path)
    monkeypatch.setattr("projects.HOME", tmp_path)
    monkeypatch.setattr("agenda.SAVED", tmp_path / "calendar.json")
    monkeypatch.setattr("meetings.STILL_ON", tmp_path / "meeting.json")
    monkeypatch.setattr("meetings.Meetings.folder", staticmethod(lambda: tmp_path / "Symphony Notes"))
    s = Skills(FakePopup())
    s.apps = {clean(name): name + "!ID" for name in APPS}
    s.ran = []
    monkeypatch.setattr(s, "_run", lambda *args: s.ran.append(" ".join(args)))
    monkeypatch.setattr(s, "_find_video", lambda query: None)
    monkeypatch.setattr(s, "weather", lambda said: "WEATHER")
    s.spotify = None
    return s
