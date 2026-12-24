"""Things Symphony does directly, without asking the language model.

Commands are matched with plain rules instead of the model. That makes them fast, predictable, and
impossible for a web page or a confused model to trigger: only words you actually said can run one.
On purpose there is nothing here that can close apps, delete files or shut the computer down.
"""
import copy
import datetime
import difflib
import json
import random
import re
import subprocess
import threading
import time
from urllib.parse import quote, quote_plus

import httpx

import phrases
from agenda import Agenda
from meetings import Meetings
from memory import Memory
from planner import Planner
from routines import Routines, split_steps
from settings import CITY, WINDOWS

SITES = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com",
    "gmail": "https://mail.google.com", "google calendar": "https://calendar.google.com",
    "google drive": "https://drive.google.com", "google docs": "https://docs.google.com",
    "github": "https://github.com", "chatgpt": "https://chatgpt.com", "claude": "https://claude.ai",
    "linkedin": "https://www.linkedin.com", "instagram": "https://www.instagram.com",
    "tiktok": "https://www.tiktok.com", "twitter": "https://x.com", "x": "https://x.com",
    "reddit": "https://www.reddit.com", "netflix": "https://www.netflix.com",
    "amazon": "https://www.amazon.com", "spotify": "https://open.spotify.com",
    "leetcode": "https://leetcode.com", "stack overflow": "https://stackoverflow.com",
    "twitch": "https://www.twitch.tv", "discord": "https://discord.com/app",
}
ALIASES = {
    "vs code": "visual studio code", "vscode": "visual studio code", "v s code": "visual studio code",
    "visual studio": "visual studio code", "bs code": "visual studio code", "code": "visual studio code",
    "chrome": "google chrome", "edge": "microsoft edge", "browser": "google chrome",
    "intellij": "intellij idea", "you tube": "youtube", "git hub": "github", "chat gpt": "chatgpt",
    "calendar": "google calendar", "email": "gmail", "my email": "gmail", "android studio": "android studio",
}
SYSTEM_APPS = {
    "settings": ["explorer.exe", "ms-settings:"], "file explorer": ["explorer.exe"],
    "files": ["explorer.exe"], "explorer": ["explorer.exe"], "calculator": ["System32/calc.exe"],
    "notepad": ["System32/notepad.exe"], "task manager": ["System32/Taskmgr.exe"],
    "downloads": ["explorer.exe", "shell:Downloads"], "documents": ["explorer.exe", "shell:Personal"],
}
NUMBERS = dict(zip("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
                   "fifteen sixteen seventeen eighteen nineteen twenty".split(), range(21)))
NUMBERS.update({"a": 1, "an": 1, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "ninety": 90})
WMO = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "foggy", 48: "foggy",
       51: "drizzly", 53: "drizzly", 55: "drizzly", 56: "icy drizzle", 57: "icy drizzle", 61: "light rain",
       63: "rain", 65: "heavy rain", 66: "freezing rain", 67: "freezing rain", 71: "light snow", 73: "snow",
       75: "heavy snow", 77: "snow", 80: "light showers", 81: "showers", 82: "heavy showers",
       85: "snow showers", 86: "snow showers", 95: "thunderstorms", 96: "thunderstorms", 99: "thunderstorms"}


# Replies that a routine does not need to say out loud, because you can see or hear them happen
QUIET = ("Opening", "Playing", "Volume set", "Turned it", "Okay", "Timer set", "Skipping", "Going back")


def clean(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+# ]+", " ", s.lower())).strip()


def run_windows(exe, *args):
    subprocess.Popen([str(WINDOWS / exe), *args], cwd="/mnt/c", stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def open_url(url):
    run_windows("System32/rundll32.exe", "url.dll,FileProtocolHandler", url)


class Skills:
    def __init__(self, popup):
        try:
            from spotify import Spotify
            self.spotify = Spotify.load()
        except ImportError:
            self.spotify = None
        self.popup, self.apps, self.timers = popup, {}, []
        self.memory, self.routines, self.agenda = Memory(), Routines(), Agenda()
        self.planner = Planner(self.agenda, lambda url: self._url(url))
        self.meetings = Meetings(popup, self.agenda, self._open_file)
        self.tell = None  # set by the main loop, so a routine can say something before it is finished
        threading.Thread(target=self._load_apps, daemon=True).start()

    # ---- opening things ----
    def _load_apps(self):
        """Read the names of everything in the Start menu."""
        try:
            out = subprocess.run(
                [str(WINDOWS / "System32/WindowsPowerShell/v1.0/powershell.exe"), "-NoProfile", "-Command",
                 "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"],
                capture_output=True, cwd="/mnt/c", stdin=subprocess.DEVNULL, timeout=60).stdout
            self.apps = {clean(a["Name"]): a["AppID"] for a in json.loads(out.decode("utf-8-sig"))
                         if a.get("AppID") and "uninstall" not in a["Name"].lower()}
            print(f"  ({len(self.apps)} apps found)", flush=True)
        except Exception as e:
            print(f"  (could not list apps: {type(e).__name__}: {e})", flush=True)

    def _run(self, exe, *args):
        run_windows(exe, *args)

    def _url(self, url):
        self._run("System32/rundll32.exe", "url.dll,FileProtocolHandler", url)

    def _open_file(self, path):
        """Open a file or folder on the Windows side with whatever normally opens it."""
        windows = subprocess.run(["wslpath", "-w", str(path)], capture_output=True, text=True, timeout=10).stdout.strip()
        self._run("explorer.exe", windows)

    def _find_app(self, name):
        if name in self.apps:
            return name
        starts = [a for a in self.apps if a.startswith(name + " ")]
        has = [a for a in self.apps if len(name) > 3 and re.search(rf"\b{re.escape(name)}\b", a)]
        near = difflib.get_close_matches(name, self.apps, 1, 0.84)
        for found in (starts, has, near):
            if found:
                return min(found, key=len)
        return None

    def _open(self, target):
        """Open one thing by name. Returns what was opened, or None."""
        name = re.sub(r"^(the|my|up)\s+", "", clean(target))
        name = re.sub(r"\s+(app|application|website|for me|please|now)$", "", name)
        name = ALIASES.get(name, name)
        if name in SYSTEM_APPS:
            self._run(*SYSTEM_APPS[name])
            return name
        app = self._find_app(name)
        if app:
            self._run("explorer.exe", "shell:AppsFolder\\" + self.apps[app])
            return name if app.startswith(name) else app
        if name in SITES:
            self._url(SITES[name])
            return name
        dotted = re.sub(r"\s+dot\s+", ".", target.lower()).strip(" .!?")
        if re.fullmatch(r"(www\.)?[a-z0-9-]+(\.[a-z0-9-]+)*\.(com|org|net|edu|gov|io|ai|dev|app|co)", dotted):
            self._url("https://" + dotted)
            return dotted
        return None

    # ---- timers ----
    def due(self):
        now = time.time()
        done = [t for t in self.timers if t[0] <= now]
        self.timers = [t for t in self.timers if t[0] > now]
        return [f"Time's up. Your timer for {name} is done." for _, name in done] + self.planner.due()

    @staticmethod
    def _seconds(text):
        total, half = 0.0, 1.5 if re.search(r"hour and a half", text) else None
        if half:
            return 5400
        if re.search(r"half (an |a )?hour", text):
            return 1800
        for n, unit in re.findall(r"(\d+(?:\.\d+)?|[a-z]+(?:[ -][a-z]+)?)[ -]*(hour|minute|min|second|sec)s?\b", text):
            try:
                v = float(n)
            except ValueError:
                words = [NUMBERS.get(w) for w in re.split(r"[ -]", n)]
                words = [w for w in words if w is not None]
                if not words:
                    continue
                v = sum(words) if len(words) == 2 and words[0] >= 20 else words[-1]
            total += v * {"h": 3600, "m": 60, "s": 1}[unit[0]]
        return int(total)

    @staticmethod
    def _length(s):
        parts = [(s // 3600, "hour"), (s % 3600 // 60, "minute"), (s % 60, "second")]
        return " ".join(f"{int(n)} {u}{'' if int(n) == 1 else 's'}" for n, u in parts if n)

    @staticmethod
    def _find_video(query):
        """Return the first YouTube video for a song, or None."""
        try:
            from ddgs import DDGS
            for v in DDGS(timeout=8).videos(query + " official audio youtube", max_results=10):
                m = re.search(r"(?:youtube\.com/watch\?v=|youtu\.be/)([\w-]{11})", str(v.get("content", "")))
                if m:
                    return "https://www.youtube.com/watch?v=" + m.group(1)
        except Exception as e:
            print(f"  (video search: {type(e).__name__}: {e})", flush=True)
        return None

    # ---- weather (Open-Meteo, free, no key) ----
    def weather(self, said):
        m = re.search(r"\b(?:in|for|at) ((?!the |my )[A-Za-z][A-Za-z .,'-]+?)(?= (?:today|tonight|tomorrow|right now|this|like)\b|[?.!]*$)", said)
        place = m.group(1).strip(" ,.") if m else CITY
        if place.lower() in ("today", "tonight", "tomorrow", "now", "me", "a jacket", "a coat"):
            place = CITY
        recent = getattr(self, "place", (0, CITY))
        if not m and (re.search(r"\bthere\b", said.lower()) or "tomorrow" in said.lower()) and time.time() - recent[0] < 120:
            place = recent[1]
        if not place:
            return "I don't know your city yet. Say it with the question, like: what's the weather in Chicago. Or run setup again and pick 5."
        self.place = (time.time(), place)
        city, _, region = (p.strip() for p in place.partition(","))
        try:
            hits = httpx.get("https://geocoding-api.open-meteo.com/v1/search",
                             params={"name": city, "count": 10}, timeout=8).json().get("results") or []
            if not hits:
                return f"I couldn't find a place called {place}."
            spot = next((h for h in hits if region and region.lower() in
                         (str(h.get("admin1", "")).lower(), str(h.get("country", "")).lower())), hits[0])
            d = httpx.get("https://api.open-meteo.com/v1/forecast", params={
                "latitude": spot["latitude"], "longitude": spot["longitude"],
                "current": "temperature_2m,apparent_temperature,weather_code",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "temperature_unit": "fahrenheit", "timezone": "auto", "forecast_days": 2}, timeout=8).json()
            i = 1 if "tomorrow" in said.lower() else 0
            day = d["daily"]
            hi, lo = round(day["temperature_2m_max"][i]), round(day["temperature_2m_min"][i])
            rain = day["precipitation_probability_max"][i]
            chance = f" The chance of rain or snow is {round(rain)} percent." if rain is not None else ""
            if i:
                return f"Tomorrow in {spot['name']}, expect {WMO.get(day['weather_code'][1], 'mixed weather')}, with a high of {hi} and a low of {lo}.{chance}"
            now, feels = round(d["current"]["temperature_2m"]), round(d["current"]["apparent_temperature"])
            feel = f", but it feels like {feels}" if abs(now - feels) >= 4 else ""
            return f"In {spot['name']} it's {now} degrees and {WMO.get(d['current']['weather_code'], 'hard to describe')}{feel}. Today's high is {hi} and the low is {lo}.{chance}"
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
            print(f"  (weather: {type(e).__name__}: {e})", flush=True)
            return "I couldn't reach the weather service. Check your internet."

    # ---- web search, through OpenJarvis's own tool ----
    def search(self, query):
        from openjarvis.tools.web_search import WebSearchTool
        r = WebSearchTool(max_results=4).execute(query=query, max_results=4)
        if not r.success or not r.content.strip():
            print(f"  (search failed: {r.content[:200]})", flush=True)
            return None
        blocks = []
        for b in re.split(r"\n\s*---\s*\n", r.content):
            b = re.sub(r"https?://\S+|Source:|Summary:|[#*]+", " ", b)
            b = re.sub(r"\s+", " ", b).strip()
            if b:
                blocks.append(f"- {b[:350]}")
        return "\n".join(blocks[:4]) or None

    @staticmethod
    def needs_web(said):
        s = said.lower()
        m = re.match(r"^(?:can you |could you |please )*(?:search(?: the web| online| the internet)?(?: for)?|look up|find out)\s+(.+?)[.?!]*$", s)
        if m:
            return m.group(1)
        if re.search(r"\b(news|headlines|latest|score|scores|standings|stock price|who won|"
                     r"what happened|this week|right now|currently|release date|price of|how much (is|are|does))\b", s) \
                or re.search(r"\bwho('s| is) the (current |new )?(president|ceo|governor|mayor|coach|prime minister)\b", s):
            return said.strip(" .?!")
        return None

    # ---- deciding ----
    @staticmethod
    def _tidy(said, lower=True):
        """Drop polite words at the front: "Can you please open Spotify?" becomes "open spotify"."""
        s = said.strip().replace("\u2019", "'")
        s = s.lower() if lower else s
        return re.sub(rf"^(?:(?:hey|ok|okay|please|now|can you|could you|will you|i want you to|go ahead and|{phrases.HER_NAME})[ ,]+)+",
                      "", s, flags=re.I).strip(" .!?")

    def handle(self, said):
        """Return what to say if this is a direct command, otherwise None."""
        s = self._tidy(said)
        taken = lambda name: phrases.is_goodbye(name) or phrases.is_shutdown(name) or self._understands(name)
        return self._about_her(s) or self.meetings.handle(self._tidy(said, lower=False)) or self.routines.edit(s, self._understands, taken) or self.memory.handle(s, said) \
            or self.planner.handle(self._tidy(said, lower=False)) or self._routine(s) or self.agenda.brief(s, self.weather, phrases.OWNER) or self._several(s) or self._one(s) \
            or self.planner.missed(s)

    def _one(self, said):
        """Do a single command.

        Each kind has its own small method. The first one that understands wins, so the order
        matters: "play X on YouTube" has to be checked before "play X".
        """
        s = self._tidy(said)
        # "Open Spotify and play Drake" is really just "play Drake on Spotify"
        s = re.sub(r"^(open|launch|start)( up)? spotify and (play .+)$", r"\3 on spotify", s)
        if re.fullmatch(r"(start|launch)( up)? spotify", s):
            s = "open spotify"

        for command in (self._open_spotify, self._timer, self._clock, self.agenda.handle, self._sound,
                        self._lock, self._youtube, self._play_song, self._google, self._open_things):
            reply = command(s)
            if reply:
                return reply
        return self.weather(said) if self._is_weather(s) else None

    def _understands(self, step):
        """Try a command without doing it. True if it would work."""
        trial = copy.copy(self)
        trial.popup = type("Silent", (), {"send": lambda *a: None})()
        trial._run = lambda *a: None
        trial._find_video = lambda query: None
        trial.weather = lambda said: "ok"
        trial.timers, trial.spotify = list(self.timers), None
        trial.agenda = type("Quick", (), {"handle": lambda _, s: "ok" if self.agenda.understand(s) else None})()
        reply = trial._one(step)
        return bool(reply) and not reply.startswith("I couldn't find an app")

    def _several(self, s):
        """"Open Discord, set the volume to 40 and play Drake" is three commands."""
        parts = split_steps(s)
        if len(parts) < 2 or (len(parts) == 2 and re.match(r"(open|launch|start)( up)? spotify$", parts[0]) and parts[1].startswith("play")):
            return None
        if not all(self.routines.find(p) or self._understands(p) for p in parts):
            return None
        return " ".join(self._routine(p) or self._one(p) or "" for p in parts).strip()

    def _routine(self, s):
        name = self.routines.find(s)
        if not name:
            return None
        hello = f"{name.capitalize()}. Let's go."
        if self.tell:
            self.tell(hello)
        extra = []
        for step in self.routines.all[name]:
            reply = self._one(step) or f"I didn't understand the step: {step}."
            if not reply.startswith(QUIET):
                extra.append(reply)
        end = " ".join(extra) or "All set."
        return end if self.tell else f"{hello} {end}"

    def _about_her(self, s):
        """Who made you, what is your name, who am I."""
        name = rf"([ ,]+{phrases.HER_NAME})?"
        if re.fullmatch(r"(so |and |wait |yo )?who (made|created|built|programmed|designed|developed|invented|coded|set up|is behind) (you|symphony)( up)?" + name, s) \
                or re.fullmatch(r"(so |and )?who('s|'re| is| are)? your (creator|maker|developer|owner|boss|programmer|dad|daddy|father|mom|parents|designer)" + name, s) \
                or re.fullmatch(r"(were you made|did .+ make you|where did you come from|where do you come from|who do you (work for|belong to))( by .+)?" + name, s):
            return random.choice(phrases.WHO_MADE_YOU)
        if re.fullmatch(r"(what('s| is) your name|who are you|what are you called)" + name, s):
            return random.choice(phrases.WHO_ARE_YOU)
        if re.fullmatch(r"(who am i|what('s| is) my name|do you know (who i am|my name))" + name, s):
            return phrases.WHO_AM_I
        return None

    def _open_spotify(self, s):
        """"Open Spotify and play music" opens it first, because it needs a moment to start."""
        if re.fullmatch(r"(open|launch|start)( up)? spotify and (play|start)( (the|my|some))?( (music|it|a song|songs|playing))?", s):
            self._open("spotify")
            return "Opening Spotify. Once it's up, say play the music."
        return None

    def _timer(self, s):
        """Set, check and cancel timers."""
        if "timer" not in s:
            return None
        if re.search(r"\b(cancel|stop|clear|delete|remove)\b", s):
            n, self.timers = len(self.timers), []
            return "Timer cancelled." if n else "There's no timer running."
        secs = self._seconds(s)
        if secs and re.search(r"\b(set|start|make|create|put|give|timer for|timer)\b", s) and "how" not in s:
            name = self._length(secs)
            self.timers.append((time.time() + secs, name))
            return f"Timer set for {name}."
        if self.timers and re.search(r"how (long|much)|\bleft\b|check", s):
            return f"{self._length(max(1, int(min(self.timers)[0] - time.time())))} left on your timer."
        if re.search(r"how (long|much)|\bleft\b|check", s):
            return "There's no timer running."
        if re.match(r"(set|start|make|create|put on)\b", s):
            return "Tell me how long, like: set a 10 minute timer."
        return None

    def _clock(self, s):
        """The time and the date."""
        if re.fullmatch(r"(what('s| is) the time|what time is it|what's the time|tell me the time)( right now| now)?", s):
            return datetime.datetime.now().strftime("It's %-I:%M %p.")
        if re.fullmatch(r"what('s| is) (the date|today's date)( today)?|what day is (it|today)( today)?", s):
            return datetime.datetime.now().strftime("It's %A, %B %-d.")
        return None

    def _sound(self, s):
        """Volume and music. These press the same media keys that a keyboard has.

        The numbers are Windows key codes: 173 mute, 174 down, 175 up, 176 next, 177 back, 179 play or pause.
        """
        m = re.search(r"(?:volume|sound)\s+(?:to|at)\s+(\d+)", s)
        if m:
            v = min(100, int(m.group(1)))
            # Each key press is 2 percent, so go all the way down first and then count up
            self.popup.send("KEYS", "174 50")
            self.popup.send("KEYS", f"175 {round(v / 2)}")
            return f"Volume set to about {v} percent."
        for pattern, key, times, reply in (
            (r"(turn|crank) (it|the (volume|music|sound)|the volume) up|turn up the (volume|music|sound)|volume up|louder|raise the volume", 175, 5, "Turned it up."),
            (r"turn (it|the (volume|music|sound)) down|turn down the (volume|music|sound)|volume down|quieter|lower the volume", 174, 5, "Turned it down."),
            (r"(un)?mute( (it|the (sound|volume|computer|laptop)|my (computer|laptop)))?", 173, 1, "Okay."),
            (r"(next|skip)( (this|the|that))?( (song|track|one))?|(hit |press )(next|skip)|skip it|play the next (song|track)", 176, 1, "Skipping."),
            (r"(previous|last) (song|track)|go back a (song|track)|play the (previous|last) (song|track)", 177, 1, "Going back."),
            (r"(hit |press |click )?(the )?(play|pause|resume|unpause)( button)?( on spotify)?|"
             r"(pause|resume|unpause|stop|play|start|continue|keep playing|start playing|stop playing) "
             r"(it|this|that|((the|my|some|this|that) )?(music|songs?|track|video|spotify|playlist|album))( again)?( on spotify)?|"
             r"(keep|start|stop) playing", 179, 1, "Okay."),
        ):
            if re.fullmatch(pattern, s):
                self.popup.send("KEYS", f"{key} {times}")
                return reply
        return None

    def _lock(self, s):
        """Lock the screen."""
        if re.fullmatch(r"lock (my |the )?(computer|laptop|pc|screen)", s):
            self._run("System32/rundll32.exe", "user32.dll,LockWorkStation")
            return "Locking it."
        return None

    def _youtube(self, s):
        """Find something on YouTube."""
        m = re.match(r"(?:search youtube for|youtube|look up on youtube|play)\s+(.+?)(?:\s+on youtube)?$", s)
        if m and (s.startswith(("search youtube", "youtube", "look up on youtube")) or s.endswith("on youtube")):
            video = self._find_video(m.group(1)) if s.startswith("play") else None
            if video:
                self._url(video)
                return f"Playing {m.group(1)} on YouTube."
            self._url("https://www.youtube.com/results?search_query=" + quote_plus(m.group(1)))
            return f"Here's {m.group(1)} on YouTube."
        return None

    def _play_song(self, s):
        """Play a chosen song, artist or album on Spotify."""
        m = re.match(r"(?:play|put on|search spotify for|start playing)\s+(?:me )?(?:the song |some |a song called )?(.+?)(?:\s+(?:on|in|from) spotify)?$", s)
        if m and not re.search(r"\b(game|games|with me|trivia|chess|a role|devil's advocate|along)\b", s):
            if self.spotify:
                return self.spotify.play(m.group(1), lambda: self._open("spotify"))
            self._url("spotify:search:" + quote(m.group(1)))
            return f"Here's {m.group(1)} on Spotify. Press play on the one you want."
        return None

    def _google(self, s):
        """Open a Google search in the browser."""
        m = re.match(r"(?:google|search google for)\s+(?!calendar|drive|docs|chrome)(.+)$", s)
        if m:
            self._url("https://www.google.com/search?q=" + quote_plus(m.group(1)))
            return f"Here's what Google has for {m.group(1)}."
        return None

    def _open_things(self, s):
        """Open one or more apps or websites by name."""
        m = re.match(r"(open up|open|launch|start|pull up|bring up|go to)\s+(.+)$", s)
        if m:
            opened = self._open(m.group(2))
            if opened:
                return f"Opening {self._pretty(opened)}."
            parts = re.split(r",?\s+and\s+|,\s*", m.group(2))
            if len(parts) > 1:
                got = [(p, self._open(p)) for p in parts]
                ok = [self._pretty(o) for _, o in got if o]
                bad = [p for p, o in got if not o]
                if ok:
                    return f"Opening {' and '.join(ok)}." + (f" I couldn't find {' or '.join(bad)}." if bad else "")
            if m.group(1) in ("open", "open up", "launch"):
                return f"I couldn't find an app or site called {m.group(2)}."
        return None

    @staticmethod
    def _is_weather(s):
        return bool(re.search(r"\b(weather|forecast|umbrella)\b", s) or re.search(r"\b(is it|will it|going to) (rain|snow|raining|snowing)", s)
                    or re.search(r"^(what|how)('s| is| about)? (it |the )?(like )?(for )?tomorrow( there| like)*$|\bhow (hot|cold|warm) (is|will) it\b|\btemperature (outside|today|tonight|tomorrow|right now|in)\b|\bneed a (jacket|coat)\b", s))

    @staticmethod
    def _pretty(name):
        special = {"visual studio code": "VS Code", "youtube": "YouTube", "github": "GitHub", "chatgpt": "ChatGPT",
                   "linkedin": "LinkedIn", "tiktok": "TikTok", "leetcode": "LeetCode", "gmail": "Gmail"}
        return special.get(name, name if "." in name else name.title())
