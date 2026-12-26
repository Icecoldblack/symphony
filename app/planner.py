"""Puts reminders and events in Google Calendar: "remind me to pick up the dog on Thursday".

Google's private iCal link can only read, so adding goes through a small script in your own Google
account (calendar_script.gs). Without it, she opens Google Calendar with everything filled
in and you press Save.
"""
import datetime as dt
import json
import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).parent))  # find our own files even in Python's safe mode

import httpx

import agenda
from agenda import first_up, spoken_day, spoken_time
from memory import DAYS
from settings import WINDOWS

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]
MONTH = r"(" + "|".join(rf"{m}|{m[:3]}\.?" for m in MONTHS) + r")"
CAL = r"(?:my |the |our )?(?:google )?cal[ea]nd[ae]r"
MAKE = r"(?:add|put|place|create|make|set up|set|schedule|book|mark|save|stick|throw|get|give|write)"
POLITE = re.compile(r"^(?:(?:hey|ok|okay|so|and|also|then|please|just|can you|could you|will you|would you|can i|can we|let's|go ahead and|"
                    r"i need you to|i want you to|i'd like you to|i would like you to|i want to|i'd like to|i would like to|i need to|you should)[ ,]+)+", re.I)
QUESTION = re.compile(r"(?:what|who|how|why|where|which|when|is|are|do i|do you|did|does|am i|have i)\b", re.I)
# "Remind me to X", "set a calendar reminder for X"
REMINDER = re.compile(rf"(?:(?:{MAKE}|i need|i want) )?(?:me )?(?:up )?(?:a |an |the )?(?:new |quick )?(?:calendar )?reminders?\b(?! (?:by|already|is|was))(.*)|"
                      r"(?:remind me|don'?t let me forget|do not let me forget)\b(.*)", re.I)
# "I have to X on Friday, can you remind me?"
REMINDER_LAST = re.compile(r"(.+?)[ ,.;]+(?:so |and )?(?:please |can you |could you |will you )*remind me(?: (?:about|of) (?:it|that))?", re.I)
# "Add X to my calendar", "put on my calendar X"
EVENT = re.compile(rf"{MAKE}\b(.*?)\b(?:to|on|in|into|for)? ?{CAL}\b(.*)", re.I)
# "I have to X on Friday, put that in my calendar"
EVENT_LAST = re.compile(rf"(.+?)[ ,.;]+(?:so |and )?(?:please |can you |could you |will you )*{MAKE} (?:that|it|this)(?: down)? (?:to|on|in|into) {CAL}", re.I)
# "Create an event called X", "schedule a meeting with Y"
NEW_EVENT = re.compile(rf"{MAKE} (?:a |an |another )?(?:new )?((?:event|appointment|meeting)\b.+)", re.I)
SCHEDULE = re.compile(r"(?:schedule|block(?: off| out)?) (?!looks?\b|is\b|was\b)(.+)", re.I)
# Changing or deleting, which she can't do
ALTER = re.compile(r"(?:delete|remove|cancel|move|change|reschedule|clear|edit|push|take)\b(?=.*\b(?:calend[ae]r|events?|meetings?|appointments?|class|exam)\b).*|"
                   r"(?:move|reschedule|push) .+ (?:to|back to|until|from) .*(?:\d|noon|" + "|".join(DAYS) + r"|tomorrow|today|tonight).*", re.I)
SOUNDS_LIKE_IT = re.compile(rf"\b(?:remind me (?:to|about|on|at)|{MAKE} (?:me )?(?:a |an )?(?:calendar )?(?:reminder|event)|(?:to|on|in) {CAL})\b", re.I)
UNDO = re.compile(r"(?:undo|undo that|undo it|take that off(?: my calendar)?|(?:cancel|delete|remove) (?:that|it|that (?:reminder|event)|the (?:reminder|event)))", re.I)
CLOCK = re.compile(r"\b(?:(?:at|around|by) )?(\d{1,2})(?::(\d\d))? ?([ap])\.?m\b\.?|\b(?:at|around|by) (\d{1,2})(?::(\d\d))?(?! ?(?:st|nd|rd|th|minutes?|hours?|days?|people|percent)\b)(?:\b| o'?clock)|"
                   r"\b(?:at )?(noon|midnight)\b", re.I)
PART_OF_DAY = {"morning": 9, "afternoon": 15, "evening": 18, "night": 20}


def find_clock(text):
    """Returns (time or None, the text without it)."""
    m = CLOCK.search(text)
    if not m:
        return None, text
    if m.group(6):
        at = dt.time(12 if m.group(6).lower() == "noon" else 0)
    else:
        hour, minute, half = int(m.group(1) or m.group(4)), int(m.group(2) or m.group(5) or 0), (m.group(3) or "").lower()
        if hour > 23 or minute > 59 or (half and hour > 12):
            return None, text
        if half:
            hour = hour % 12 + (12 if half == "p" else 0)
        elif 1 <= hour <= 7:
            hour += 12  # "at 5" means the afternoon
        at = dt.time(hour, minute)
    return at, text[:m.start()] + " " + text[m.end():]


def find_day(text, today):
    """Returns (day or None, part of the day or None, the text without them)."""
    part, day = None, None

    def cut(m):
        return text[:m.start()] + " " + text[m.end():]

    m = re.search(rf"\b(?:on )?(?:(?:{'|'.join(DAYS)}),? )?(?:the )?(?:{MONTH} (?:the )?(\d{{1,2}})(?:st|nd|rd|th)?|(\d{{1,2}})(?:st|nd|rd|th)(?: of {MONTH})?|(\d{{1,2}})/(\d{{1,2}}))\b", text, re.I)
    if m:
        name = m.group(1) or m.group(4)
        month = int(m.group(5)) if m.group(5) else next(i for i, x in enumerate(MONTHS, 1) if x.startswith(name.lower().strip(".")[:3])) if name else None
        number = int(m.group(2) or m.group(3) or m.group(6))
        try:
            day = dt.date(today.year, month or today.month, number)
            if day < today:  # it already went by, so they mean the next one
                day = day.replace(year=today.year + 1) if month else (day.replace(day=1) + dt.timedelta(32)).replace(day=number)
            text = cut(m)
        except ValueError:
            day = None  # there is no February 30
    if not day:
        m = re.search(r"\b(?:on )?(this |next )?(" + "|".join(DAYS) + r")\b(?!'s)(?: (morning|afternoon|evening|night))?", text, re.I)
        if m:
            ahead = (DAYS.index(m.group(2).lower()) - today.weekday()) % 7 or 7
            if (m.group(1) or "").lower() == "next " and ahead + today.weekday() < 7:
                ahead += 7
            day, part, text = today + dt.timedelta(ahead), m.group(3), cut(m)
    if not day:
        m = re.search(r"\b(?:(today|tomorrow)(?: (morning|afternoon|evening|night))?|(tonight)|this (morning|afternoon|evening))\b", text, re.I)
        if m:
            day = today + dt.timedelta((m.group(1) or "").lower() == "tomorrow")
            part, text = m.group(2) or m.group(4) or ("night" if m.group(3) else None), cut(m)
    if day and not part:
        m = re.search(r"\bin the (morning|afternoon|evening)\b", text, re.I)
        if m:
            part, text = m.group(1), cut(m)
    return day, part and part.lower(), text


def tidy_title(text):
    """Cut away the words around the thing itself: "that I have to pick up the dog" becomes "Pick up the dog"."""
    text = " ".join(re.sub(r"[?!;:]", " ", text).split())
    text = re.sub(r"^((?:a|an|the|new) )*(event|appointment)\b(?: (?:called|named|for|to|that says))?", lambda m: "appointment" if m.group(2).lower() == "appointment" else "", text.strip(" ,."), flags=re.I)
    before = None
    while before != text:
        before = text
        text = re.sub(r"^(?:for me to|to|that|this|about|of|for|called|named|saying|that says|on|at|in|me|something|an? (?:event|reminder)|i (?:have|need|want|got) to|i'?ve got to|i gotta|i(?:'ve got| have)(?: an?)?|an?)\s+", "", text.strip(" ,."), flags=re.I)
        text = re.sub(r"(?:\s+|^)(?:on|at|by|for|to|and|the|in|something|for me|from)$", "", text.strip(" ,."), flags=re.I)
    return first_up(text)


class Planner:
    def __init__(self, reader, open_url):
        self.reader, self.open_url = reader, open_url
        self.soon = []                       # (when, text) for "remind me in 20 minutes"
        self.waiting = None                  # (time, title, is it a reminder, clock) while she asks "what day?"
        self.last = None                     # (time, id, title) of the last thing added, for "undo that"
        self.key = agenda.read_saved().get("add")

    def due(self):
        ready, now = [text for t, text in self.soon if t <= time.time()], time.time()
        self.soon = [r for r in self.soon if r[0] > now]
        return [f"Reminder: {text}." for text in ready]

    # ---- understanding ----
    @staticmethod
    def _request(s, now):
        """Work out if this asks to add something. Returns (what is left to read, is it a reminder) or None."""
        s = POLITE.sub("", s)
        if m := REMINDER_LAST.fullmatch(s) or EVENT_LAST.fullmatch(s):
            before = m.group(1)
            # "On Thursday, remind me" has only a day in front, so there is nothing to add yet
            if tidy_title(find_day(find_clock(before)[1], now.date())[2]) and not QUESTION.match(before):
                return before, m.re is REMINDER_LAST
        if QUESTION.match(s):
            return None
        if m := re.fullmatch(r"(.+?)[ ,]+(remind me\b.+)", s, re.I):  # "tomorrow at 5 remind me to..."
            if not tidy_title(find_day(find_clock(m.group(1))[1], now.date())[2]):
                s = f"{m.group(2)} {m.group(1)}"
        m = REMINDER.fullmatch(s)
        if m:
            text = re.sub(rf"\b(?:to|on|in|into) {CAL}\b", " ", m.group(1) or m.group(2) or "", count=1, flags=re.I).strip(" ,:")
            text = re.sub(r"^(?:for me to|to|that|about|of|for)\s+", "", text, flags=re.I)
            return None if re.match(r"(?:what|who|how|why|where|which|when)\b", text, re.I) else (text, True)
        if m := EVENT.fullmatch(s):
            return f"{m.group(1)} {m.group(2)}", False
        if m := NEW_EVENT.fullmatch(s):
            return m.group(1), False
        if (m := SCHEDULE.fullmatch(s)) and re.search(r"\b(?:for|on|at)\b", s, re.I) and find_day(m.group(1), now.date())[0]:
            return m.group(1), False
        return None

    def change(self, s):
        """"Take gym off my calendar". She can't, so she opens it for you instead of only saying no."""
        if not ALTER.fullmatch(s):
            return None
        self.open_url("https://calendar.google.com")
        return "I can add to your Google Calendar, but I can't change or delete what's on it. I opened it so you can."

    @staticmethod
    def missed(s):
        """A helpful answer for something that sounds like a reminder but wasn't understood."""
        if SOUNDS_LIKE_IT.search(s) and not QUESTION.match(POLITE.sub("", s)):
            return "I can add that, but I didn't catch all of it. Say it like: remind me to call mom on Friday at 5."
        return None

    def handle(self, said, now=None):
        now = now or dt.datetime.now().astimezone()
        s = " ".join(said.replace("\u2019", "'").split()).strip(" .!?")
        s = re.sub(r"\bon the (first|second|third|fifteenth)$", lambda m: "on the " + {"f": "1st", "s": "2nd", "t": "3rd"}[m.group(1)[0].lower()]
                   if m.group(1).lower() != "fifteenth" else "on the 15th", s, flags=re.I)
        if self.waiting and time.time() - self.waiting[0] < 60:
            _, title, reminder, clock = self.waiting
            self.waiting = None
            at, rest = find_clock(s)
            day, part, rest = find_day(rest, now.date())
            if day and not re.sub(r"\b(on|at|in|the|for|make it|maybe|uh|um)\b|[ ,.]", "", rest, flags=re.I):
                return self._plan(title, reminder, day, at or clock, part, now)
        if self.last and time.time() - self.last[0] < 120 and UNDO.fullmatch(s):
            return self._undo()
        found = self._request(s, now)
        if not found:
            return None
        text, reminder = found
        if re.search(r"\b(every|each|daily|weekly)\b", text, re.I):
            return "I can't do repeating ones yet. Tell me one day, or make it in Google Calendar."

        m = re.search(r"\b(?:in|for) (\d+|an?|half an|a couple(?: of)?|[a-z]+(?:[ -][a-z]+)?) (minute|hour)s?(?: from now)?\b", text, re.I)
        if m:
            from skills import Skills
            seconds = 7200 if "couple" in m.group(1).lower() and "hour" in m.group(2).lower() else Skills._seconds(m.group(0).lower())
            if seconds:
                title = tidy_title(text[:m.start()] + " " + text[m.end():]) or "Time's up"
                self.soon.append((time.time() + seconds, title))
                return f"Okay. I'll tell you in {Skills._length(seconds)}, as long as I'm on."
        at, rest = find_clock(text)
        day, part, rest = find_day(rest, now.date())
        title = tidy_title(rest)
        if not title:
            return "What should I call it? Say it all in one go, like: remind me to call mom on Friday at 5."
        if not day and not at:
            if not reminder and not re.search(r"calendar", s, re.I):
                return None
            self.waiting = (time.time(), title, reminder, None)
            return "Sure. What day?"
        if not day:
            day = now.date() + dt.timedelta(dt.datetime.combine(now.date(), at).astimezone() <= now)
        return self._plan(title, reminder, day, at, part, now)

    # ---- adding ----
    def _plan(self, title, reminder, day, at, part, now):
        note = ""
        if not at and part:
            at = dt.time(PART_OF_DAY[part])
        elif at and part in ("evening", "night") and at.hour < 12 and at.hour >= 5:
            at = at.replace(hour=at.hour + 12)
        elif at and part == "morning" and at.hour >= 12:
            at = at.replace(hour=at.hour - 12)
        elif not at and reminder:  # a reminder has to go off at some point
            at = dt.time(9) if day > now.date() or now.hour < 9 else (now + dt.timedelta(hours=1)).time().replace(second=0, microsecond=0)
            note = " Say a time next time if you want a different one."
        event = {"title": title, "all_day": not at}
        if at:
            start = dt.datetime.combine(day, at).astimezone()
            if start <= now:
                return "That time already passed. Try again with a later one."
            event.update(start=start, end=start + dt.timedelta(minutes=15 if reminder else 60), alert=5 if reminder else 30)
        else:
            start = dt.datetime.combine(day, dt.time()).astimezone()
            event.update(start=start, end=start + dt.timedelta(1), alert=None)
        when = spoken_day(day, now.date()) + (f" at {spoken_time(at)}" if at else "")
        if not self.key:
            self.open_url(self._page(event))
            return f"I opened Google Calendar with {title}, {when}. Just press Save."
        reply = self._ask({"do": "add", "title": title, "alert": event["alert"],
                           **({"start": start.isoformat(), "end": event["end"].isoformat()} if at else {"day": [day.year, day.month, day.day]})})
        if not reply.get("ok"):
            self.open_url(self._page(event))
            return "I couldn't add it by myself, so I opened Google Calendar with it filled in. Press Save."
        self.last = (time.time(), reply.get("id"), title)
        self.reader.remember({k: event[k] for k in ("title", "all_day", "start", "end")})
        return f"Added: {title}, {when}.{note}"

    def _undo(self):
        _, event_id, title = self.last
        if not self._ask({"do": "undo", "id": event_id}).get("ok"):
            return "I couldn't take it off. You'll have to delete it in Google Calendar."
        self.last = None
        self.reader.forget(title)
        return f"Okay, {title} is off your calendar."

    @staticmethod
    def _page(event):
        form = "%Y%m%d" if event["all_day"] else "%Y%m%dT%H%M%S"
        return "https://calendar.google.com/calendar/render?" + urlencode({
            "action": "TEMPLATE", "text": event["title"], "dates": f"{event['start'].strftime(form)}/{event['end'].strftime(form)}"})

    def _ask(self, question):
        """Send one request to the script in your Google account."""
        try:
            r = httpx.post(self.key["url"], json={**question, "secret": self.key["secret"]}, timeout=30, follow_redirects=True)
            if "json" not in r.headers.get("content-type", ""):  # Google shows a web page when the script has an error
                print(f"  (calendar script: {r.status_code}, {' '.join(re.sub(r'<[^>]+>', ' ', r.text[-1500:]).split())[:200]})", flush=True)
                return {}
            if not r.json().get("ok"):
                print(f"  (calendar script said no: {r.json().get('why')})", flush=True)
            return r.json()
        except Exception as e:
            print(f"  (calendar script: {type(e).__name__})", flush=True)  # the full error would show the private address
            return {}


def connect_adding(saved):
    """Setup: help the person put the script in their own Google account. Returns the new settings or None."""
    from skills import open_url
    secret = secrets.token_urlsafe(24)
    script = (Path(__file__).parent / "calendar_script.gs").read_text().replace("{{SECRET}}", secret)
    try:
        subprocess.run([str(WINDOWS / "System32/clip.exe")], input=script.replace("\n", "\r\n").encode("ascii"), check=True)
    except (OSError, subprocess.CalledProcessError):
        print("I couldn't copy the script for you. Copy everything between the lines:\n" + "-" * 40 + f"\n{script}" + "-" * 40)
    print("\nLet her add things. This puts a small script in your own Google account. It can add events and")
    print("take back ones it added. It can't read your calendar or touch anything else on it.")
    print("\nThe script is already copied, and your browser is opening. There:")
    print("  1. Click in the code box, press Ctrl + A, then Ctrl + V, then Ctrl + S.")
    print("  2. Click Deploy, New deployment. Click the gear and pick Web app.")
    print("  3. Execute as: Me. Who has access: Anyone. Click Deploy.")
    print("     (Anyone is fine. Without the secret inside the script, the link does nothing.)")
    print("  4. Click Authorize access and pick your account. Google warns that it isn't verified, because")
    print("     you just made it yourself. Click Advanced, then Go to Untitled project, then Allow.")
    print("  5. Copy the Web app URL.", flush=True)
    open_url("https://script.google.com/home/projects/create")
    while True:
        print("\nPaste the Web app URL here and press Enter (or just Enter to skip):", flush=True)
        url = sys.stdin.readline().strip().strip("<>\"'")
        if not url:
            return None
        if not re.fullmatch(r"https://script\.google\.com/(?:a/macros/[^/\s]+|macros)/s/[\w-]+/exec", url):
            print("That isn't it. The Web app URL starts with https://script.google.com/ and ends with /exec")
            continue
        test = Planner.__new__(Planner)
        test.key = {"url": url, "secret": secret}
        hello = test._ask({"do": "hello"})
        if hello.get("ok"):
            print(f"Connected. New things will go in: {hello.get('calendar')}")
            return test.key
        print("The script didn't answer right. Check that you pasted it, saved it, and picked Anyone. Then make a New deployment and try again.")
