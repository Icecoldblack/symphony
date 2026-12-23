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
SCOPES = "user-read-playback-state user-modify-playback-state"
EXPIRED = "Your Spotify sign in ran out. Run Setup Symphony again and pick 2."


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
        self.http = httpx.Client(timeout=10)

    @classmethod
    def load(cls):
        try:
            return cls(json.loads(SAVED.read_text()))
        except (OSError, ValueError):
            return None

    def save(self, token):
        self.saved.update(access=token["access_token"], expires=time.time() + token["expires_in"] - 60,
                          refresh=token.get("refresh_token") or self.saved.get("refresh"))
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
            raise SpotifyError("Spotify needs Premium for that." if "PREMIUM" in r.text.upper() else "Spotify wouldn't let me do that.")
        if r.status_code == 429:
            raise SpotifyError("Spotify is asking me to slow down. Try again in a minute.")
        return r

    # ---- finding music ----
    def _search(self, query, kind):
        r = self.call("GET", "/search", params={"q": query, "type": kind, "limit": 10})
        r.raise_for_status()
        return [x for x in r.json().get(kind + "s", {}).get("items", []) if x]

    def find(self, request):
        """Return (what to call it, playback body) or None."""
        text = request.strip()
        m = re.match(r"(?:the )?album (.+)$", text)
        if m:
            title, _, artist = m.group(1).partition(" by ")
            hits = self._search(f"{title} {artist}".strip(), "album")
            if not hits:
                return None
            a = max(hits, key=lambda x: alike(x["name"], title) + (alike(x["artists"][0]["name"], artist) if artist else 0))
            return f"the album {a['name']} by {a['artists'][0]['name']}", {"context_uri": a["uri"]}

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

    def play(self, request, open_app):
        try:
            found = self.find(request)
            if not found:
                return f"I couldn't find {request} on Spotify."
            name, body = found
            device = self._device()
            if not device:
                open_app()
                for _ in range(20):
                    time.sleep(1)
                    device = self._device()
                    if device:
                        time.sleep(1)
                        break
                else:
                    return "I opened Spotify, but it isn't ready yet. Ask me again in a moment."
            r = self.call("PUT", "/me/player/play", params={"device_id": device["id"]}, json=body)
            if r.status_code == 404:  # the player was asleep; wake it and retry once
                self.call("PUT", "/me/player", json={"device_ids": [device["id"]], "play": False})
                time.sleep(1.5)
                r = self.call("PUT", "/me/player/play", params={"device_id": device["id"]}, json=body)
            if r.status_code >= 400:
                print(f"  (spotify {r.status_code}: {r.text[:200]})", flush=True)
                return "Spotify had trouble starting that."
            return f"Playing {name}."
        except SpotifyError as e:
            return str(e)
        except (httpx.HTTPError, KeyError, ValueError) as e:
            print(f"  (spotify: {type(e).__name__}: {e})", flush=True)
            return "I couldn't reach Spotify."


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
    s = Spotify({"client_id": client})
    s.save(r.json())
    try:
        found = s.find("off the wall by michael jackson")
    except (SpotifyError, httpx.HTTPError) as e:
        print(f"Signed in, but a test search failed: {e}", flush=True)
        return 1
    print(f"\nConnected to Spotify. Test search found: {found and found[0]}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(login())
