"""Google Calendar questions, using a made up calendar. "Now" is Wednesday, December 23, 2026 at 1 PM."""
import datetime as dt
import io
import json
import os
import time

import pytest

import agenda
from agenda import Agenda, load_events

ICS = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:-//Test//EN
X-WR-TIMEZONE:America/New_York
{events}
END:VCALENDAR
"""


def event(uid, title, start, end, extra="", zone=";TZID=America/New_York"):
    return "\n".join(filter(None, ["BEGIN:VEVENT", f"UID:{uid}", f"SUMMARY:{title}", f"DTSTART{zone}:{start}", f"DTEND{zone}:{end}", extra, "END:VEVENT"]))


EVENTS = ICS.format(events="\n".join([
    event("1", "Breakfast", "20261223T090000", "20261223T100000"),
    event("2", "Dentist", "20261223T150000", "20261223T160000"),
    event("3", "gym", "20261223T230000Z", "20261224T000000Z", zone=""),  # 6 PM in New York
    event("4", "Mom's birthday", "20261224", "20261225", zone=";VALUE=DATE"),
    event("5", "Systems lecture", "20261214T093000", "20261214T104500", "RRULE:FREQ=WEEKLY;BYDAY=MO,FR\nEXDATE;TZID=America/New_York:20261225T093000"),
    event("6", "Cancelled call", "20261224T120000", "20261224T130000", "STATUS:CANCELLED"),
    event("7", "Final exam", "20270114T140000", "20270114T160000"),
]))


@pytest.fixture
def now(monkeypatch):
    monkeypatch.setenv("TZ", "America/New_York")
    time.tzset()
    yield dt.datetime(2026, 12, 23, 13, 0).astimezone()
    monkeypatch.undo()
    time.tzset()


@pytest.fixture
def ask(now):
    a = Agenda(watch=False)
    a.events = sorted(load_events(EVENTS, now), key=lambda e: e["start"])

    def ask(said):
        asked = a.understand(said.lower(), now.date())
        return a.answer(asked, now) if asked else None
    return ask


@pytest.mark.parametrize("said, reply", [
    ("What do I have today?", "You have 2 things left today: Dentist at 3 PM and gym at 6 PM."),
    ("What's on my calendar?", "You have 2 things left today: Dentist at 3 PM and gym at 6 PM."),
    ("What do I have tomorrow?", "You have 1 thing tomorrow: Mom's birthday all day."),
    ("Do I have anything going on on Friday?", "You're free on Friday. Nothing on your calendar."),  # the lecture is skipped that day
    ("What do I have next week?", "You have 2 things next week: Monday, Systems lecture at 9:30 AM. "
                                       "Friday, January 1, Systems lecture at 9:30 AM."),
    ("What does my week look like?", "You have 4 things in the next 7 days: Today, Dentist at 3 PM and gym at 6 PM. "
                                     "Tomorrow, Mom's birthday all day. Monday, Systems lecture at 9:30 AM."),
    ("Am I free tomorrow?", "You have 1 thing tomorrow: Mom's birthday all day."),
    ("Am I free today at 3?", "You're busy today at 3 PM. You have Dentist at 3 PM."),
    ("Am I free at 4:30 p.m. today?", "You're free today at 4:30 PM."),
    ("What's my next meeting?", "Next up is Dentist, today at 3 PM."),
    ("When is my exam?", "Final exam, on Thursday, January 14 at 2 PM."),
    ("When is my next lecture?", "Systems lecture, on Monday at 9:30 AM."),
    ("When's the gym?", "Gym, today at 6 PM."),
])
def test_answers(ask, said, reply):
    assert ask(said) == reply


@pytest.mark.parametrize("said", [
    "What do I have to do to learn Python?", "What do I have?", "What is a calendar?", "Do I have anything to worry about?",
    "What time is it?", "When is it?", "Read me a story.", "What's my name?", "Am I free to use this code?", "What's the weather this week?",
])
def test_other_questions_are_left_alone(ask, said):
    assert ask(said) is None


def test_unknown_event_goes_to_the_model(ask):
    assert ask("When is the Super Bowl?") is None


def test_not_connected(skills):
    assert skills.handle("What do I have today?") == agenda.NOT_CONNECTED
    assert skills.handle("When is the French Revolution?") is None


def test_works_in_a_routine(skills):
    assert skills.handle("When I say good morning, what's the weather and what do I have today.").startswith("Saved")
    assert "WEATHER" in skills.handle("Good morning.") and "calendar" in skills.handle("Good morning.")


def test_never_prints_the_secret_link(monkeypatch, capsys):
    a = Agenda(watch=False)
    a.links = ["https://127.0.0.1:1/private-SECRET/basic.ics"]
    assert not a.refresh()
    assert "SECRET" not in capsys.readouterr().out


def test_connecting(monkeypatch, tmp_path, capsys, now):
    monkeypatch.setattr(agenda, "SAVED", tmp_path / "calendar.json")
    monkeypatch.setattr("skills.open_url", lambda url: None)
    monkeypatch.setattr(agenda.httpx, "get", lambda url, **k: agenda.httpx.Response(200, text=EVENTS, request=agenda.httpx.Request("GET", url)))
    link = "https://calendar.google.com/calendar/ical/me%40gmail.com/private-abc/basic.ics"
    monkeypatch.setattr("sys.stdin", io.StringIO(f"https://calendar.google.com/calendar/u/0/r\n{link}\n\n\n"))
    assert agenda.connect() == 0
    assert json.loads((tmp_path / "calendar.json").read_text()) == {"links": [link]}
    assert oct(os.stat(tmp_path / "calendar.json").st_mode)[-3:] == "600"
    out = capsys.readouterr().out
    assert "isn't the iCal link" in out and "private-abc" not in out
