"""Lets Symphony play a chosen song on Spotify (needs Spotify Premium).

Signing in uses OAuth with PKCE, so there is no client secret to store. The browser sends a one time
code back to a tiny web server on this computer, and we trade it for a token that is saved in
~/.symphony/spotify.json where only you can read it.
"""
import base64
import difflib
import hashlib
import http.server
import json
import os
import re
import secrets
import sys
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

import httpx

sys.path.insert(0, str(Path(__file__).parent))  # find our own files even in Python's safe mode
from settings import HOME

SAVED = HOME / "spotify.json"
API, ACCOUNTS = "https://api.spotify.com/v1", "https://accounts.spotify.com"
PORT = 8898
REDIRECT = f"http://127.0.0.1:{PORT}/callback"
SCOPES = "user-read-playback-state user-modify-playback-state playlist-read-private playlist-read-collaborative user-library-read"
SIGN_IN_AGAIN = "I can't see your own playlists yet. Run setup again, pick 2, and sign in to Spotify once more."
NOT_READY = "I opened Spotify, but it isn't ready yet. Ask me again in a moment."
NOT_ALLOWED = "Spotify wouldn't let me do that."
EXPIRED = "Your Spotify sign in ran out. Run Setup Symphony again and pick 2."


# Kinds of music and moods. For these a playlist is a better answer than a song with that name
KINDS = set("""rap hip hop hiphop r&b rnb jazz pop rock country gospel lofi lo-fi classical house techno edm drill trap soul reggae afrobeats afrobeat amapiano kpop k-pop
    latin salsa indie metal punk blues funk disco folk christian worship chill sad happy workout gym study studying focus party sleep sleeping relaxing calm hype upbeat love
    old new school throwback throwbacks driving morning christmas holiday summer winter coding cooking cleaning running piano instrumental acoustic dance 80s 90s 2000s
    and the for to a good best top hits vibe vibes beats""".split())
MUSIC_WORDS = r"(?:music|songs?|tunes|playlist|mix|vibes|beats|radio)"
# "My gym playlist", "playlist gym", "the playlist called gym" or just "my playlist"
PLAYLIST = re.compile(r"(?:one of )?(?:my |the |a )?(?:spotify )?playlists?(?: (?:called |named )?(?P<a>.+))?|(?:one of )?(?:my |the |a )?(?P<b>.+?) playlist")
ANSWER = re.compile(r"^(?:the|play|my)\s+|\s+(?:one|playlist|please)$")  # what is around the name in "the gym one"
LIKED = re.compile(r"(?:(?:my|the) )?(?:(?:liked|saved|favou?rite)(?: songs?| music| tracks?| playlist)|(?:likes|favou?rites))|(?:the )?(?:songs|music) (?:that )?i(?:'ve)? liked?|songs i saved")
SOMETHING = "lofi beats"  # what she plays for "play music" if you have never played anything


class SpotifyError(Exception):
    """The message is something Symphony can say out loud."""


def norm(s):
    """Make titles easy to compare: lower case, no brackets, no "- Remastered 2015"."""
    s = re.sub(r"\(.*?\)|\[.*?\]| - .*$", " ", s.lower()).replace("&", "and")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]+", "", s.replace("-", " "))).strip()


def alike(a, b):
    """How similar two names are, from 0 to 1."""
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


class Spotify:
    def __init__(self, saved):
        self.saved = saved
        self.mine, self.mine_at = [], 0.0  # your playlists as (name, address), and when they were read
        self.asked = 0.0                   # when she asked which playlist you want
        self.http = httpx.Client(timeout=10)

    @classmethod
    def load(cls):
        try:
            return cls(json.loads(SAVED.read_text()))
        except (OSError, ValueError):
            return None

    def save(self, token):
        self.saved.update(scope=token.get("scope") or self.saved.get("scope", ""), access=token["access_token"], expires=time.time() + token["expires_in"] - 60,
                          refresh=token.get("refresh_token") or self.saved.get("refresh"))
        self._keep()

    def _keep(self):
        temp = SAVED.with_suffix(".tmp")
        with open(os.open(temp, os.O_CREAT | os.O_WRONLY | os.O_TRUNC, 0o600), "w") as f:
            json.dump(self.saved, f)
        temp.replace(SAVED)

    def call(self, method, path, **kw):
        if time.time() > self.saved.get("expires", 0):
            r = self.http.post(ACCOUNTS + "/api/token", data={
                "grant_type": "refresh_token", "refresh_token": self.saved["refresh"], "client_id": self.saved["client_id"]})
            if r.status_code in (400, 401):
                raise SpotifyError(EXPIRED)
            r.raise_for_status()
            self.save(r.json())
        r = self.http.request(method, API + path, headers={"Authorization": "Bearer " + self.saved["access"]}, **kw)
        if r.status_code == 401:
            raise SpotifyError(EXPIRED)
        if r.status_code == 403:
            print(f"  (spotify 403: {r.text[:200]})", flush=True)
            raise SpotifyError("Spotify needs Premium for that." if "PREMIUM" in r.text.upper() else NOT_ALLOWED)
        if r.status_code == 429:
            raise SpotifyError("Spotify is asking me to slow down. Try again in a minute.")
        return r

    # ---- finding music ----
    def _search(self, query, kind):
        r = self.call("GET", "/search", params={"q": query, "type": kind, "limit": 10})
        r.raise_for_status()
        return [x for x in r.json().get(kind + "s", {}).get("items", []) if x]

    def playlists(self):
        """The names of your own playlists and the ones you saved. None if the sign in doesn't allow it yet."""
        if "playlist-read-private" not in self.saved.get("scope", ""):
            return None
        if time.time() - self.mine_at > 300:
            found, start = [], 0
            while start < 400:
                r = self.call("GET", "/me/playlists", params={"limit": 50, "offset": start})
                r.raise_for_status()
                page = r.json().get("items") or []
                found += [(p["name"], p["uri"]) for p in page if p and p.get("name")]
                if len(page) < 50:
                    break
                start += 50
            self.mine, self.mine_at = found, time.time()
        return self.mine

    def my_playlist(self, name, sure):
        """Your playlist with this name, or None. sure means you said it is a playlist, so close is good enough."""
        want, best, top = norm(name), None, 0.0
        for title, uri in self.playlists() or ():
            has = norm(title)
            if not has or not want:
                continue
            score = max(alike(title, name), alike(title.replace(" ", ""), name.replace(" ", "")))
            if sure and set(want.split()) <= set(has.split()):
                score = max(score, 0.9 + 0.05 * len(want) / len(has))  # "gym" is enough for "Gym 2026"
            if score > top:
                best, top = (title, uri), score
        return best if top >= (0.7 if sure else 0.93) else None

    def _names(self):
        names = [n for n, _ in self.playlists() or ()]
        shown = ", ".join(names[:6])
        return f"{shown}, and {len(names) - 6} more" if len(names) > 6 else shown

    def list_playlists(self):
        """Answers "what playlists do I have"."""
        try:
            if self.playlists() is None:
                return SIGN_IN_AGAIN
            self.asked = time.time()
            return f"You have {self._names()}. Say one and I'll play it." if self.mine else "You don't have any playlists on Spotify yet."
        except (SpotifyError, httpx.HTTPError, KeyError, ValueError) as e:
            print(f"  (spotify: {type(e).__name__}: {e})", flush=True)
            return str(e) if isinstance(e, SpotifyError) else "I couldn't reach Spotify."

    def picked(self, s):
        """After she named your playlists, just saying one is enough."""
        if time.time() - self.asked > 60:
            return False
        try:
            return bool(self.my_playlist(ANSWER.sub("", s), sure=True))
        except (SpotifyError, httpx.HTTPError, KeyError, ValueError):
            return False

    def _own(self, text):
        """Your own playlists and liked songs. Returns something to play, or None if it isn't about those."""
        if LIKED.fullmatch(text):
            if "user-library-read" not in self.saved.get("scope", ""):
                raise SpotifyError(SIGN_IN_AGAIN)
            songs = []
            for start in (0, 50):
                r = self.call("GET", "/me/tracks", params={"limit": 50, "offset": start})
                r.raise_for_status()
                songs += [i["track"]["uri"] for i in r.json().get("items") or [] if i.get("track")]
            if not songs:
                raise SpotifyError("You don't have any liked songs yet.")
            return "your liked songs", {"uris": songs}
        m = PLAYLIST.fullmatch(text)
        said = bool(m) or time.time() - self.asked < 60
        name = (m.group("a") or m.group("b") or "") if m else ANSWER.sub("", text) if said else text
        yours = bool(m) and bool(re.match(r"(?:one of )?my\b", text))
        if m and self.playlists() is None and (yours or not name):
            raise SpotifyError(SIGN_IN_AGAIN)
        if not name:
            self.asked = time.time()
            raise SpotifyError(f"Which one? You have {self._names()}." if self.mine else "You don't have any playlists on Spotify yet.")
        try:
            found = self.my_playlist(name, sure=said)
        except (SpotifyError, httpx.HTTPError):
            if m:
                raise
            found = None  # a song by name should still play if your playlists can't be read
        if found:
            self.asked = 0.0
            return f"your playlist {found[0]}", {"context_uri": found[1]}
        if yours:
            self.asked = time.time()
            raise SpotifyError(f"I couldn't find a playlist of yours called {name}." + (f" You have {self._names()}." if self.mine else ""))
        return None

    def find(self, request):
        """Return (what to call it, playback body) or None."""
        text = request.strip()
        if own := self._own(text):
            return own
        # "The playlist RapCaviar" isn't one of yours, so look for it on the rest of Spotify
        text = re.sub(r"^(?:the |a )?playlist (?:called |named )?(.+)$", r"\1 playlist", text)
        m = re.match(r"(?:the )?album (.+)$", text)
        if m:
            title, _, artist = m.group(1).partition(" by ")
            hits = self._search(f"{title} {artist}".strip(), "album")
            if not hits:
                return None
            a = max(hits, key=lambda x: alike(x["name"], title) + (alike(x["artists"][0]["name"], artist) if artist else 0))
            return f"the album {a['name']} by {a['artists'][0]['name']}", {"context_uri": a["uri"]}

        # "Songs by Drake" and "Drake songs" mean the artist, "rap" and "music for studying" mean a playlist
        m = re.match(rf"(?:some |any )?(?:{MUSIC_WORDS}|something|anything|stuff) (?:by|from) (.+)$", text)
        who = m.group(1) if m else re.sub(rf"\s+{MUSIC_WORDS}$", "", text)
        kind = all(w in KINDS for w in who.split())
        if who != text and not kind:
            hits = self._search(who, "artist")
            best = max(hits, key=lambda x: alike(x["name"], who), default=None)
            if best and alike(best["name"], who) > 0.8:
                return best["name"], {"context_uri": best["uri"]}
        if kind or re.search(r"\bplaylist$|^(?:music|songs|beats) (?:for|to)\b", text):
            hits = self._search(text if kind and who == text else text.replace(" playlist", ""), "playlist")
            if hits:
                return f"the playlist {hits[0]['name']}", {"context_uri": hits[0]["uri"]}

        title, _, artist = text.rpartition(" by ") if " by " in text else (text, "", "")
        if not artist:
            hits = self._search(text, "artist")
            best = max(hits, key=lambda x: alike(x["name"], text), default=None)
            if best and alike(best["name"], text) > 0.9:
                # A song can share a name with an artist, so only pick the artist when it is well matched
                return best["name"], {"context_uri": best["uri"]}
        hits = self._search(f"{title} {artist}".strip(), "track")
        if not hits:
            return None

        def score(i_t):
            i, t = i_t
            s = alike(t["name"], title) - i * 0.02  # Spotify's own order breaks ties
            if artist:
                s += max(alike(x["name"], artist) for x in t["artists"])
            for word in ("live", "remix", "karaoke", "instrumental", "sped up", "slowed", "cover"):
                if word in t["name"].lower() and word not in text:
                    s -= 0.3
            return s

        t = max(enumerate(hits), key=score)[1]
        body = {"uris": [t["uri"]]}
        if t.get("album", {}).get("uri"):  # carry on with the album afterwards
            body = {"context_uri": t["album"]["uri"], "offset": {"uri": t["uri"]}}
        return f"{re.sub(r' - .*$', '', t['name'])} by {t['artists'][0]['name']}", body

    # ---- playing ----
    def _device(self):
        devices = [d for d in self.call("GET", "/me/player/devices").json().get("devices", [])
                   if d.get("id") and not d.get("is_restricted")]
        computers = [d for d in devices if d["type"] == "Computer"]
        return next((d for d in devices if d["is_active"]), (computers or devices or [None])[0])

    def _ready(self, open_app):
        """Something to play on. Opens Spotify if it is closed. None if it takes too long."""
        device = self._device()
        if device:
            return device
        open_app()
        for _ in range(20):
            time.sleep(1)
            device = self._device()
            if device:
                time.sleep(1)
                return device
        return None

    def _press_play(self, device, body=None):
        """Without a body, Spotify carries on with what was on before."""
        r = self.call("PUT", "/me/player/play", params={"device_id": device["id"]}, json=body)
        if r.status_code == 404:  # the player was asleep; wake it and retry once
            self.call("PUT", "/me/player", json={"device_ids": [device["id"]], "play": False})
            time.sleep(1.5)
            r = self.call("PUT", "/me/player/play", params={"device_id": device["id"]}, json=body)
        return r

    def shuffle(self, on, device=None):
        """Turn shuffle on or off."""
        try:
            self.call("PUT", "/me/player/shuffle", params={"state": "true" if on else "false", **({"device_id": device["id"]} if device else {})})
            return f"Shuffle is {'on' if on else 'off'}."
        except (SpotifyError, httpx.HTTPError) as e:
            return str(e) if isinstance(e, SpotifyError) else "I couldn't reach Spotify."

    def resume(self, open_app):
        """"Play music": carry on with what was on last. If there is nothing, play what she played last."""
        try:
            now = self.call("GET", "/me/player")
            if now.status_code == 200 and now.json().get("is_playing"):
                return "It's already playing."
            device = self._ready(open_app)
            if not device:
                return NOT_READY
            try:
                if self._press_play(device).status_code < 400:
                    return "Playing your music."
            except SpotifyError as e:
                if str(e) != NOT_ALLOWED:
                    raise
            # Spotify says no when it has nothing to carry on with
            last = self.saved.get("last")
            return self._start(*last, open_app) if last else self.play(SOMETHING, open_app)
        except SpotifyError as e:
            return str(e)
        except (httpx.HTTPError, KeyError, ValueError) as e:
            print(f"  (spotify: {type(e).__name__}: {e})", flush=True)
            return "I couldn't reach Spotify."

    def play(self, request, open_app, shuffle=False):
        try:
            found = self.find(request)
            if not found:
                return f"I couldn't find {request} on Spotify."
            return self._start(*found, open_app, shuffle)
        except SpotifyError as e:
            return str(e)
        except (httpx.HTTPError, KeyError, ValueError) as e:
            print(f"  (spotify: {type(e).__name__}: {e})", flush=True)
            return "I couldn't reach Spotify."

    def _start(self, name, body, open_app, shuffle=False):
        device = self._ready(open_app)
        if not device:
            return NOT_READY
        r = self._press_play(device, body)
        if r.status_code >= 400:
            print(f"  (spotify {r.status_code}: {r.text[:200]})", flush=True)
            return "Spotify had trouble starting that."
        if shuffle:
            self.shuffle(True, device)
        self.saved["last"] = [name, body]
        self._keep()
        return f"Playing {name}."


def login():
    """One time sign in. The browser sends a code back to this computer only."""
    old = {}
    try:
        old = json.loads(SAVED.read_text())
    except (OSError, ValueError):
        pass
    while True:
        hint = f" (press Enter to keep {old['client_id'][:6]}...)" if old.get("client_id") else ""
        print(f"\nPaste your Spotify Client ID here and press Enter{hint}:", flush=True)
        client = sys.stdin.readline().strip() or old.get("client_id", "")
        if re.fullmatch(r"[0-9a-f]{32}", client):
            break
        print("That doesn't look like a Client ID. It is 32 letters and numbers.", flush=True)

    verifier, state = secrets.token_urlsafe(64), secrets.token_urlsafe(16)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    url = ACCOUNTS + "/authorize?" + urlencode({
        "client_id": client, "response_type": "code", "redirect_uri": REDIRECT, "scope": SCOPES,
        "state": state, "code_challenge_method": "S256", "code_challenge": challenge})
    got, done = {}, threading.Event()

    def accept(address):
        q = {k: v[0] for k, v in parse_qs(urlparse(address.strip()).query).items()}
        if q.get("state") != state or not ("code" in q or "error" in q):
            return False
        got.update(q)
        done.set()
        return True

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            ok = urlparse(self.path).path == "/callback" and accept(self.path)
            self.send_response(200 if ok else 404)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h2>Done. You can close this tab and go back to the setup window.</h2>" if ok else b"")

        def log_message(self, *a):
            pass

    try:
        server = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
    except OSError:
        print("(Could not listen for the browser, so you will need to paste the address below.)", flush=True)

    def typed():
        for line in sys.stdin:
            if done.is_set() or accept(line):
                return
            if line.strip():
                print("That address didn't match. Copy the whole address from the browser.", flush=True)

    threading.Thread(target=typed, daemon=True).start()
    from skills import open_url
    print("\nYour browser is opening. Sign in to Spotify and click Agree.", flush=True)
    print("If the page then says it can't be reached, copy its whole address, paste it here and press Enter.", flush=True)
    open_url(url)
    if not done.wait(600):
        print("STOPPED: nobody signed in for 10 minutes. Run this again.", flush=True)
        return 1
    if "code" not in got:
        print(f"STOPPED: Spotify said: {got.get('error')}", flush=True)
        return 1
    r = httpx.post(ACCOUNTS + "/api/token", timeout=20, data={
        "grant_type": "authorization_code", "code": got["code"], "redirect_uri": REDIRECT,
        "client_id": client, "code_verifier": verifier})
    if r.status_code != 200:
        print(f"STOPPED: Spotify refused the sign in: {r.text[:200]}", flush=True)
        return 1
    s = Spotify({"client_id": client, **({"last": old["last"]} if old.get("last") else {})})
    s.save(r.json())
    try:
        found = s.find("off the wall by michael jackson")
    except (SpotifyError, httpx.HTTPError) as e:
        print(f"Signed in, but a test search failed: {e}", flush=True)
        return 1
    print(f"\nConnected to Spotify. Test search found: {found and found[0]}", flush=True)
    try:
        print(f"She can see {len(s.playlists() or [])} of your playlists.", flush=True)
    except (SpotifyError, httpx.HTTPError, KeyError, ValueError) as e:
        print(f"She could not read your playlists: {e}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(login())
