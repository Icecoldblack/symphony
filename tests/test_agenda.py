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


# Every one of these is asking what is on the calendar
WAYS_TO_ASK = """
Can you read my calendar?
Can you see my calendar?
Read my Google Calendar
Read what's on my Google Calendar and tell me
Tell me what's on my calendar today
Tell me what I have today
What I got today?
What do I got going on tomorrow?
Can you tell me what's on my schedule for tomorrow
What's my day looking like?
How does my day look?
How's my week looking?
What are my plans for tomorrow?
Do I have any plans on Friday?
What events do I have this week?
What meetings do I have tomorrow?
Is there anything on my calendar for Friday?
Look at my calendar and tell me what I'm doing on Saturday
Why can't you read my calendar?
Can you check what I have on Thursday?
What am I supposed to do today?
Give me a rundown of my schedule
What's the plan for tomorrow?
Show me what's on my calendar this weekend
Do you know what I have tomorrow?
Am I doing anything tonight?
What's happening on my calendar?
Do I have a busy day tomorrow?
What's on Google Calendar?
Anything I need to do tomorrow?
What classes do I have on Monday?
Let me know what's on my agenda
So what do I have for today
Read me my schedule for Friday
What's up with my schedule this week?
Can you go through my calendar for tomorrow?
What do I got today
Yo what's on my schedule
Tell me my schedule for Monday
What have I got going on this weekend?
Do I got anything tomorrow
You see anything on my calendar for tonight?
Could you please read out my agenda for the week
Am I busy on Friday?
What's going on with my calendar tomorrow?
What's on the calendar for Saturday?
Summarize my calendar for this week
Is my calendar free tomorrow?
What do I need to do today?
Any events tomorrow?
What's my schedule look like next week?
I wanna know what I have tomorrow
Do I have class on Monday?
Is there a meeting on Friday?
""".strip().splitlines()

NOT_ASKING = """
What should I do today?
What's the weather today?
What's going on in Atlanta today?
What's the news today?
Open my calendar
How was my day?
What day is it today?
What time is it tomorrow?
What is a calendar?
Tell me a joke about calendars
How do I add an event to my calendar?
What can you do?
Do I have to pay taxes this week?
I have a headache today
I'm tired today
What did I say?
What's the score of the Hawks game tonight?
Who plays tonight?
Is it going to rain tomorrow?
Can you see me?
How are you today?
What's happening in the world this week?
Do I have time to nap today?
What movies are out this weekend?
What's the difference between Google Calendar and Outlook?
I had a good day today
Read me a story
Can you see my screen?
Look at this
""".strip().splitlines()


@pytest.mark.parametrize("said", WAYS_TO_ASK)
def test_many_ways_to_ask(said):
    asked = Agenda(watch=False).understand(said.lower(), dt.date(2026, 12, 23))
    assert asked and asked[0] == "days"


@pytest.mark.parametrize("said", NOT_ASKING)
def test_not_about_the_calendar(said):
    assert Agenda(watch=False).understand(said.lower(), dt.date(2026, 12, 23)) is None


def test_yes_or_no(ask):
    assert ask("Do I have a dentist appointment today?") == "Yes, Dentist at 3 PM today."
    assert ask("Do I have work tomorrow?") == "I don't see work on your calendar tomorrow."


@pytest.fixture
def brief(now):
    a = Agenda(watch=False)
    a.events, a.links = sorted(load_events(EVENTS, now), key=lambda e: e["start"]), ["x"]
    a.loaded.set()
    return lambda said, hour: a.brief(said.lower(), lambda day: f"<{day}>", "Uyi", now.replace(hour=hour))


def test_morning_brief(brief):
    assert brief("Good morning.", 8) == ("Good morning, Uyi. It's Wednesday, December 23. <weather today> "
                                         "You have 3 things today: Breakfast at 9 AM, Dentist at 3 PM and gym at 6 PM.")


def test_brief_late_at_night_is_about_tomorrow(brief):
    assert brief("Give me my morning brief", 23) == ("Hey, Uyi. Here's tomorrow, Thursday, December 24. <weather tomorrow> "
                                                     "You have 1 thing tomorrow: Mom's birthday all day.")


@pytest.mark.parametrize("said", ["Morning, Symphony", "Brief me", "What's my morning brief?", "Can you give me a rundown of my day?",
                                  "Daily briefing please", "Good evening", "Catch me up", "Give me my daily brief for tomorrow"])
def test_ways_to_ask_for_a_brief(brief, said):
    assert brief(said, 9)


@pytest.mark.parametrize("said", ["Good morning to you too my friend", "What is a brief?", "Good night", "Write a brief about dogs"])
def test_not_a_brief(brief, said):
    assert brief(said, 9) is None


def test_brief_without_a_calendar_and_your_own_routine(skills):
    assert "WEATHER" in skills.handle("Good morning.") and agenda.NOT_CONNECTED in skills.handle("Good morning.")
    skills.handle("When I say good morning, open Discord.")
    assert "WEATHER" not in skills.handle("Good morning.")
