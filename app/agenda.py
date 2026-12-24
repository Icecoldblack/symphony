"""Reads Google Calendar through its private iCal link, so she can say what is coming up.

The link only allows reading. Adding things is separate, in planner.py. The link is a secret, like a
password, and is kept in ~/.symphony/calendar.json. Event names are only spoken and shown. They are
never given to the language model, because anyone can put any text in an invite.
"""
import datetime as dt
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))  # find our own files even in Python's safe mode

import httpx

from memory import DAYS, words
from settings import HOME

SAVED = HOME / "calendar.json"
REFRESH = 5 * 60   # seconds between looking for changes
AHEAD = 90         # how many days ahead she knows about
SETTINGS_PAGE = "https://calendar.google.com/calendar/u/0/r/settings"
NOT_CONNECTED = "I'm not connected to your calendar yet. Run setup again and pick 6."

ASK = re.compile(
    r"(?:so )?(?:(?:what|anything|something) (?:do i have|have i got|i have|am i doing)|do i have (?:anything|something|any (?:events|meetings|classes|plans|appointments))|"
    r"what(?:'s| is)(?: happening)? on my (?:calendar|schedule|agenda)|(?:is there )?anything on my (?:calendar|schedule)|"
    r"what(?:'s| is) my (?:schedule|agenda|day|week)|what does my (?:day|week|calendar|schedule)|"
    r"(?P<free>am i (?:free|busy|available))|(?:check|read|tell me|show me|look at|give me) my (?:calendar|schedule|agenda))\b(?P<rest>.*)$")
FILLER = re.compile(r"\b(?:to do|going on|planned|scheduled|coming up|happening|look(?:ing)? like|like|look|on my (?:calendar|schedule|agenda)|for|on|at all|there|the|rest of|please|now)\b")
NEXT = re.compile(r"(?:(?:what|when)(?:'s| is)|what time is) (?:my )?next(?: (?:event|meeting|class|appointment|thing|one))?(?: on my (?:calendar|schedule|agenda))?|what(?:'s| is) coming up(?: next)?|what do i have next")
FIND = re.compile(r"(?:when|what time|what day)(?:'s| is| are| do i have) (?:my |the |our )?(?:next )?(.+)")


def spoken_time(t):
    if (t.hour, t.minute) == (12, 0):
        return "noon"
    return t.strftime("%-I %p" if t.minute == 0 else "%-I:%M %p")


def spoken_day(day, today):
    away = (day - today).days
    if away in (0, 1):
        return ("today", "tomorrow")[away]
    return day.strftime("%A") if 1 < away < 7 else day.strftime("%A, %B %-d")


def join(parts):
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1]


def first_up(text):
    return text[:1].upper() + text[1:]


def read_saved():
    """What setup saved: {"links": [private iCal links], "add": {"url", "secret"} for adding things}."""
    try:
        return json.loads(SAVED.read_text())
    except (OSError, ValueError):
        return {}


def load_events(text, now):
    """Turn a calendar file into a sorted list, with every repeat of a repeating event spelled out."""
    import icalendar
    import recurring_ical_events
    found = []
    calendar = icalendar.Calendar.from_ical(text)
    for e in recurring_ical_events.of(calendar, skip_bad_series=True).between(now - dt.timedelta(1), now + dt.timedelta(AHEAD)):
        if str(e.get("STATUS", "")).upper() == "CANCELLED":
            continue
        start, end = e.start, e.end
        all_day = not isinstance(start, dt.datetime)
        if all_day:
            start, end = (dt.datetime.combine(d, dt.time()).astimezone() for d in (start, end))
        title = " ".join(str(e.get("SUMMARY", "")).split())[:70] or "something with no name"
        found.append({"start": start.astimezone(), "end": end.astimezone(), "all_day": all_day, "title": title})
    return found


class Agenda:
    def __init__(self, watch=True):
        self.events, self.loaded, self.links = [], threading.Event(), read_saved().get("links", [])
        self.just_added = []  # Google can take a while to put new events in the private link
        if self.links and watch:
            threading.Thread(target=self._watch, daemon=True).start()

    def _watch(self):
        while True:
            self.refresh()
            time.sleep(REFRESH)

    def refresh(self):
        """Read every calendar again. If one can't be reached, the last good copy is kept."""
        found = []
        try:
            for link in self.links:
                r = httpx.get(link, timeout=20, follow_redirects=True)
                r.raise_for_status()
                found += load_events(r.text, dt.datetime.now().astimezone())
        except Exception as e:
            print(f"  (could not read the calendar: {type(e).__name__})", flush=True)  # the full error would show the secret link
            return False
        self.just_added = [e for e in self.just_added if time.time() - e["added"] < 3600]
        self._keep(found + [e for e in self.just_added if not any((f["title"], f["start"]) == (e["title"], e["start"]) for f in found)])
        return True

    def _keep(self, events):
        self.events = sorted(events, key=lambda e: (e["start"], not e["all_day"]))
        self.loaded.set()

    def remember(self, event):
        """She just added this, so know about it right away."""
        if self.links:
            self.just_added.append({**event, "added": time.time()})
            self._keep(self.events + self.just_added[-1:])

    def forget(self, title):
        self.just_added = [e for e in self.just_added if e["title"] != title]
        self.events = [e for e in self.events if not (e["title"] == title and "added" in e)]

    # ---- understanding the question ----
    @staticmethod
    def _when(text, today):
        """Find the days in "this friday at 3". Returns (first day, last day, words, the rest) or None."""
        for pattern, first, last, name in (
                (r"\b(this|the) weekend\b", (5 - today.weekday()) if today.weekday() < 5 else 0, 6 - today.weekday(), "this weekend"),
                (r"\bnext week\b", 7 - today.weekday(), 13 - today.weekday(), "next week"),
                (r"\b(this|the|my)? ?week\b", 0, 6, "in the next 7 days"),
                (r"\btomorrow( morning| afternoon| evening| night)?\b", 1, 1, "tomorrow"),
                (r"\b(today|tonight|this (morning|afternoon|evening))\b", 0, 0, "today")):
            if re.search(pattern, text):
                return today + dt.timedelta(first), today + dt.timedelta(last), name, re.sub(pattern, "", text)
        m = re.search(r"\b(this |next )?(" + "|".join(DAYS) + r")\b", text)
        if m:
            ahead = (DAYS.index(m.group(2)) - today.weekday()) % 7
            if m.group(1) == "next " and ahead + today.weekday() < 7:
                ahead += 7  # said on a Wednesday, "next Friday" means the one in the following week
            day = today + dt.timedelta(ahead)
            return day, day, "on " + spoken_day(day, today) if ahead > 1 else spoken_day(day, today), text.replace(m.group(0), "")
        return None

    @staticmethod
    def _clock(text):
        """Find "at 3", "at 3:30 pm" or "at noon". Returns (time or None, the rest)."""
        m = re.search(r"\b(?:at|around) (?:(noon)|(\d{1,2})(?::?(\d\d))?\s*(a|p)?\.?\s?m?\b\.?)", text)
        if not m:
            return None, text
        hour, minute = (12, 0) if m.group(1) else (int(m.group(2)), int(m.group(3) or 0))
        if hour > 23 or minute > 59:
            return None, text
        if m.group(4) and hour <= 12:
            hour = hour % 12 + (12 if m.group(4) == "p" else 0)
        elif 1 <= hour <= 7:
            hour += 12  # "free at 3" means the afternoon
        return dt.time(hour, minute), text.replace(m.group(0), "")

    def understand(self, s, today=None):
        """Return what is being asked as a tuple, or None if it isn't about the calendar."""
        today = today or dt.date.today()
        s = s.replace("\u2019", "'").strip(" .?!")
        if NEXT.fullmatch(s):
            return ("next",)
        m = ASK.fullmatch(s)
        if m:
            at, rest = self._clock(m.group("rest"))
            when = self._when(rest, today)
            if when:
                rest = when[3]
            elif re.search(r"\bmy week\b", s):
                when = self._when("week", today)
            elif s.startswith(("what do i have", "what am i", "do i have")) and not re.search(r"calendar|schedule|agenda|coming up|going on|planned", s) and not at:
                return None  # "what do I have" on its own is not clear enough
            if re.sub(r"[ ,]+", "", FILLER.sub("", rest)):
                return None  # there is more to it, like "what do I have to do to learn Python"
            first, last, name = when[:3] if when else (today, today, "today")
            return ("days", first, last, name, at, bool(m.group("free")))
        m = FIND.fullmatch(s)
        if m and words(m.group(1)):
            return ("find", m.group(1))
        return None

    # ---- answering ----
    def handle(self, s):
        asked = self.understand(s)
        if not asked:
            return None
        if not self.links:
            return None if asked[0] == "find" else NOT_CONNECTED
        if not self.loaded.wait(8):
            return None if asked[0] == "find" else "I couldn't reach your calendar. Check your internet and try again."
        return self.answer(asked, dt.datetime.now().astimezone())

    def answer(self, asked, now):
        coming = [e for e in self.events if e["end"] > now]
        if asked[0] == "next":
            timed = [e for e in coming if not e["all_day"] and e["start"] > now]
            return f"Next up is {self._full(timed[0], now)}." if timed else f"There's nothing on your calendar for the next {AHEAD} days."
        if asked[0] == "find":
            want = words(asked[1])
            hits = [e for e in coming if want <= words(e["title"])]
            return first_up(self._full(hits[0], now)) + "." if hits else None
        return self._days(asked, coming, now)

    def _days(self, asked, coming, now):
        _, first, last, name, at, free = asked
        if at:
            start = dt.datetime.combine(first, at).astimezone()
            busy = [e for e in coming if not e["all_day"] and e["start"] < start + dt.timedelta(hours=1) and e["end"] > start]
            label = f"{name} at {spoken_time(at)}"
            return f"You're busy {label}. You have {join([self._short(e) for e in busy])}." if busy else f"You're free {label}."
        begin, stop = (dt.datetime.combine(d, dt.time()).astimezone() for d in (first, last + dt.timedelta(1)))
        found = [e for e in coming if e["start"] < stop and e["end"] > begin]
        if not found:
            left = " for the rest of today" if name == "today" and now.hour >= 12 else f" {name}"
            return f"You're free{left}. Nothing on your calendar."
        shown, more = found[:6], len(found) - 6
        extra = f" Plus {more} more." if more > 0 else ""
        count = f"{len(found)} thing{'s' if len(found) > 1 else ''}"
        opening = f"You have {count} {'left today' if name == 'today' else name}: "
        if first == last:
            return opening + join([self._short(e) for e in shown]) + "." + extra
        days = {}
        for e in shown:
            days.setdefault(max(e["start"].date(), first), []).append(self._short(e))
        return opening + ". ".join(f"{first_up(spoken_day(d, now.date()))}, {join(items)}" for d, items in days.items()) + "." + extra

    @staticmethod
    def _short(e):
        return f"{e['title']} all day" if e["all_day"] else f"{e['title']} at {spoken_time(e['start'])}"

    def _full(self, e, now):
        day = spoken_day(e["start"].date(), now.date())
        day = day if day in ("today", "tomorrow") else "on " + day
        if e["all_day"]:
            return f"{e['title']} is {day}" if e["start"] > now else f"{e['title']} is today"
        return f"{e['title']}, {day} at {spoken_time(e['start'])}"


def connect():
    """Setup asks for the private link here. It is typed by the person and stays on this computer."""
    from skills import open_url
    from planner import connect_adding
    saved = read_saved()
    old = saved.get("links", [])
    print("\nConnect Google Calendar. First, let her read it.")
    print("\nYour browser is opening Google Calendar's settings. There:")
    print("  1. On the left, under 'Settings for my calendars', click your calendar.")
    print("  2. Scroll down to 'Secret address in iCal format' and click the copy button.")
    print("     (If you don't see it, your school or job turned it off. Use a personal calendar.)")
    print("Anyone with that link can read your calendar, so don't share it or post it anywhere.", flush=True)
    open_url(SETTINGS_PAGE)
    links = []
    while True:
        extra = " another calendar, or just press Enter to finish" if links else " it here and press Enter" + (
            " (or just Enter to keep the one you have, or type off to disconnect everything)" if old else "")
        print(f"\nPaste{extra}:", flush=True)
        link = sys.stdin.readline().strip().strip("<>\"'")
        if not link:
            break
        if link.lower() == "off" and saved:
            SAVED.unlink(missing_ok=True)
            print("Disconnected, and the links are deleted from this computer. If you let her add things, also remove the")
            print("script at https://script.google.com")
            return 0
        link = re.sub(r"^webcal:", "https:", link)
        if not re.fullmatch(r"https://\S+\.ics(\?\S*)?", link):
            print("That isn't the iCal link. It starts with https:// and ends with .ics")
            continue
        trial = Agenda(watch=False)
        trial.links = [link]
        if not trial.refresh():
            print("I couldn't read that calendar. Copy the secret address again and make sure you got all of it.")
            continue
        links.append(link)
        print(f"Connected. I found {len(trial.events)} events in the next {AHEAD} days.")
    new = {"links": links or old}
    print("\nShould she also be able to add things, like: remind me to pick up the dog on Thursday?")
    print("Type y for yes, or just press Enter to " + ("keep it how it is:" if saved.get("add") else "skip (she'll open Google Calendar and you press Save):"), flush=True)
    add = connect_adding(saved) if sys.stdin.readline().strip().lower().startswith("y") else None
    if add or saved.get("add"):
        new["add"] = add or saved["add"]
    if not links and not add:
        print("Nothing was changed.")
        return 0 if saved else 1
    with open(os.open(SAVED, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), "w") as f:
        json.dump(new, f)
    os.chmod(SAVED, 0o600)
    print("\nDone. Try: " + ("remind me to call mom tomorrow at 5" if new.get("add") else "what do I have today?"))
    return 0


if __name__ == "__main__":
    sys.exit(connect())
