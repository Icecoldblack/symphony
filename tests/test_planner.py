"""Adding reminders and events. "Now" is Wednesday, December 23, 2026 at 1 PM in New York."""
import datetime as dt
import json
import shutil
import subprocess
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

import planner
from agenda import Agenda
from planner import Planner
from skills import Skills


@pytest.fixture
def now(monkeypatch):
    monkeypatch.setenv("TZ", "America/New_York")
    time.tzset()
    yield dt.datetime(2026, 12, 23, 13, 0).astimezone()
    monkeypatch.undo()
    time.tzset()


@pytest.fixture
def plan(now, monkeypatch):
    """A planner whose script is pretend and just writes down what it was asked."""
    p = Planner(Agenda(watch=False), lambda url: p.opened.append(url))
    p.key, p.sent, p.opened, p.works = {"url": "x", "secret": "y"}, [], [], True
    monkeypatch.setattr(p, "_ask", lambda q: p.sent.append(q) or {"ok": p.works, "id": "id1"})
    p.say = lambda said: p.handle(said, now)
    return p


@pytest.mark.parametrize("said, title, start", [
    ("Reminder to pick up dog on Thursday.", "Pick up dog", "2026-12-24T09:00"),
    ("Remind me to pick up the dog on Thursday at 5.", "Pick up the dog", "2026-12-24T17:00"),
    ("Remind me on Friday to call Mom.", "Call Mom", "2026-12-25T09:00"),
    ("Remind me tomorrow at 5:30 p.m. to call my mom", "Call my mom", "2026-12-24T17:30"),
    ("Set a reminder for my dentist appointment January 14th at 10 a.m.", "My dentist appointment", "2027-01-14T10:00"),
    ("Can we skip it", None, None),
    ("Set a reminder to pay rent on the 1st", "Pay rent", "2027-01-01T09:00"),
    ("Remind me to take out the trash tonight", "Take out the trash", "2026-12-23T20:00"),
    ("Remind me to study tomorrow morning", "Study", "2026-12-24T09:00"),
    ("Remind me to buy milk at 6", "Buy milk", "2026-12-23T18:00"),
    ("Remind me to buy milk at 9 a.m.", "Buy milk", "2026-12-24T09:00"),
    ("Remind me today to email Tim", "Email Tim", "2026-12-23T14:00"),
    ("Remind me to feed the dog at noon on Saturday", "Feed the dog", "2026-12-26T12:00"),
    ("Add gym to my calendar on Friday at 6 p.m.", "Gym", "2026-12-25T18:00"),
    ("Schedule a meeting with Tim next Monday at 2", "Meeting with Tim", "2026-12-28T14:00"),
    ("Put study group on my calendar for Thursday the 7th at 4", "Study group", "2027-01-07T16:00"),
    ("Create an event called movie night on Saturday night", "Movie night", "2026-12-26T20:00"),
    ("Remind me to finish chapter 5 by Friday", "Finish chapter 5", "2026-12-25T09:00"),
])
def test_understands(plan, said, title, start):
    reply = plan.say(said)
    if title is None:
        assert reply is None and not plan.sent
        return
    assert reply.startswith("Added: " + title)
    assert plan.sent[0]["title"] == title and plan.sent[0]["start"].startswith(start)


def test_says_what_it_did(plan):
    assert plan.say("Reminder to pick up dog on Thursday.") == \
        "Added: Pick up dog, tomorrow at 9 AM. Say a time next time if you want a different one."


def test_all_day_event(plan):
    assert plan.say("Add Mom's birthday to my calendar on January 3rd.") == "Added: Mom's birthday, Sunday, January 3."
    assert plan.sent[0]["day"] == [2027, 1, 3] and "start" not in plan.sent[0]


def test_asks_for_the_day(plan):
    assert plan.say("Remind me to pick up the dog.") == "Sure. What day?"
    assert plan.say("Thursday at 5.").startswith("Added: Pick up the dog, tomorrow at 5 PM")


def test_changing_the_subject_after_that_question(plan):
    plan.say("Remind me to pick up the dog.")
    assert plan.say("What's the capital of France?") is None
    assert plan.say("Thursday.") is None and not plan.sent


@pytest.mark.parametrize("said", ["Remind me what recursion is.", "Remind me who made you.", "Play Reminder by The Weeknd.",
                                  "What's on my calendar?", "Schedule looks bad today", "Cancel that.", "I made a reminder already"])
def test_leaves_other_things_alone(plan, said):
    assert plan.say(said) is None and not plan.sent and not plan.opened


def test_does_not_guess(plan):
    assert "repeating" in plan.say("Remind me to take my vitamins every day at 9.")
    assert "already passed" in plan.say("Remind me today at 9 a.m. to call Tim.")
    assert not plan.sent


def test_in_a_few_minutes_she_says_it_herself(plan):
    assert plan.say("Remind me in 20 minutes to check the oven.") == "Okay. I'll tell you in 20 minutes, as long as I'm on."
    assert not plan.sent and not plan.due()
    plan.soon = [(time.time() - 1, plan.soon[0][1])]
    assert plan.due() == ["Reminder: Check the oven."] and not plan.soon


def test_undo(plan):
    plan.say("Remind me to pick up the dog on Thursday at 5.")
    assert plan.say("Undo that.") == "Okay, Pick up the dog is off your calendar."
    assert plan.sent[-1] == {"do": "undo", "id": "id1"}


def test_without_the_script_it_opens_google_calendar(plan):
    plan.key = None
    assert plan.say("Remind me to pick up the dog on Thursday at 5.").endswith("Just press Save.")
    q = parse_qs(urlparse(plan.opened[0]).query)
    assert q["text"] == ["Pick up the dog"] and q["dates"] == ["20261224T170000/20261224T171500"] and not plan.sent


def test_never_claims_it_worked_when_it_did_not(plan):
    plan.works = False
    assert plan.say("Remind me to pick up the dog on Thursday.").startswith("I couldn't add it") and plan.opened


def test_shows_up_right_away(plan, now):
    plan.reader.links = ["x"]
    plan.say("Remind me to pick up the dog on Thursday at 5.")
    asked = plan.reader.understand("what do i have tomorrow", now.date())
    assert "Pick up the dog at 5 PM" in plan.reader.answer(asked, now)


def test_works_in_a_chat(skills):
    skills.handle("Hey Symphony, remind me to call Mom and play the song she likes on Friday.")
    assert "Call+Mom+and+play+the+song+she+likes" in skills.ran[0]


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node.js")
def test_the_google_script():
    """Run the real script against a pretend Google Calendar."""
    script = (Path(planner.__file__).parent / "calendar_script.gs").read_text().replace("{{SECRET}}", "s3cret")
    fake = """
    const made = {}; let n = 0;
    const ev = (title, start, end) => { const e = {title, start, end, tags: {}, alerts: ['default'],
      setTag(k, v) { e.tags[k] = v }, getTag: k => e.tags[k] ?? null, removeAllReminders() { e.alerts = [] },
      addPopupReminder(m) { if (m < 5) throw Error('too soon'); e.alerts.push(m) }, getId: () => e.id, deleteEvent() { delete made[e.id] }};
      e.id = 'e' + ++n; return made[e.id] = e };
    const CalendarApp = {getDefaultCalendar: () => ({getName: () => 'Uyi', createEvent: ev, createAllDayEvent: ev, getEventById: id => made[id] ?? null})};
    const ContentService = {MimeType: {JSON: 1}, createTextOutput: t => ({setMimeType: () => JSON.parse(t)})};
    """
    test = """
    const ask = q => doPost({postData: {contents: JSON.stringify({secret: 's3cret', ...q})}});
    ev('Not hers');
    console.log(JSON.stringify([ask({do: 'hello', secret: 'guess'}), doPost({postData: {contents: 'junk'}}), ask({do: 'hello'}),
      ask({do: 'add', title: 'Dog', start: '2026-12-24T17:00:00-05:00', end: '2026-12-24T17:15:00-05:00', alert: 5}), made.e2.start.toISOString(), made.e2.alerts,
      ask({do: 'add', title: 'Bday', day: [2027, 1, 3], alert: null}), made.e3.start.getDate(),
      ask({do: 'undo', id: 'e1'}), ask({do: 'undo', id: 'e2'}), Object.keys(made)]));
    """
    out = json.loads(subprocess.run(["node", "-e", fake + script + test], capture_output=True, text=True, check=True).stdout)
    no = {"ok": False, "why": "wrong secret"}
    assert out == [no, no, {"ok": True, "calendar": "Uyi"}, {"ok": True, "id": "e2"}, "2026-12-24T22:00:00.000Z", [5],
                   {"ok": True, "id": "e3"}, 3, {"ok": False, "why": "not mine"}, {"ok": True}, ["e1", "e3"]]


# Every one of these means the same thing
WAYS_TO_ASK = """
Reminder to pick up dog on Thursday
Set a reminder to pick up dog on Thursday
Can you add a reminder to pick up the dog on Thursday?
Add to my calendar pick up dog on Thursday
Add to my calendar to pick up the dog on Thursday at 5
Put on my calendar pick up dog Thursday
Can you put in my calendar that I have to pick up the dog on Thursday?
I need you to remind me to pick up the dog on Thursday
I need a reminder to pick up the dog on Thursday
Set a calendar reminder for Thursday to pick up the dog
Create a calendar event to pick up the dog on Thursday
Set an event on Thursday to pick up the dog
Add pick up the dog to my calendar for Thursday
Add pick up the dog on Thursday to my Google Calendar
Can you add something to my calendar? Pick up the dog on Thursday
Make me a reminder for Thursday, pick up the dog
Remind me Thursday pick up the dog
On Thursday remind me to pick up the dog
Tomorrow remind me to pick up the dog
I want to add a reminder to my calendar to pick up the dog on Thursday
Set me a reminder on Thursday to pick up the dog
Add a reminder in my calendar on Thursday to pick up the dog
Hey, can you please remind me to pick up the dog on Thursday?
Could you set up a reminder for me to pick up the dog on Thursday
Mark my calendar for Thursday, pick up the dog
Schedule pick up the dog for Thursday at 3
Add an event for Thursday called pick up the dog
Put a reminder on my calendar for Thursday to pick up the dog
Add event pick up the dog Thursday
Reminder: pick up the dog, Thursday
Set reminder, pick up dog on Thursday
I have to pick up the dog on Thursday, can you remind me?
I have to pick up the dog on Thursday, put that in my calendar
Don't let me forget to pick up the dog on Thursday
""".strip().splitlines()

NOT_ASKING = """
I made a reminder already
Play Reminder by The Weeknd
Put on some music
Make a meeting agenda template
Set the volume to 40
Schedule looks bad today
What's on my calendar on Friday?
Open my calendar
Set a timer for 10 minutes
Create a routine called gym
Book recommendations for the weekend
Remind me what recursion is
Do I have a meeting on Friday?
I love Fridays
Tell me a joke about calendars
Can you see my calendar?
Save this song
Get me on YouTube
Write a poem about Monday
How do I add an event to Google Calendar?
I hate meetings on Monday
Make me laugh today
""".strip().splitlines()


@pytest.mark.parametrize("said", WAYS_TO_ASK)
def test_many_ways_to_ask(plan, said):
    plan.say(Skills._tidy(said, lower=False))
    assert plan.sent[0]["title"].lower() in ("pick up dog", "pick up the dog")
    assert "2026-12-24" in plan.sent[0].get("start", "") or plan.sent[0].get("day") == [2026, 12, 24]


@pytest.mark.parametrize("said", NOT_ASKING)
def test_talking_about_other_things_adds_nothing(plan, said):
    assert plan.say(Skills._tidy(said, lower=False)) is None and not plan.sent


def test_helps_when_it_did_not_catch_it():
    assert "Say it like" in Planner.missed("could you maybe stick a thing in my calendar")
    assert Planner.missed("what's on my calendar") is None and Planner.missed("explain recursion") is None
