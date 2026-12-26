"""Song search and playback against a pretend Spotify, so no account is needed."""
import http.server
import json
import threading
import time
from urllib.parse import parse_qs, urlparse

import pytest

import spotify


def track(name, artist, uri):
    return {"name": name, "artists": [{"name": artist}], "uri": "spotify:track:" + uri, "album": {"uri": "spotify:album:" + uri}}


TRACKS = [track("Off the Wall - Live at Wembley", "Michael Jackson", "LIVE"),
          track("Off the Wall (Karaoke)", "Party Tyme", "KARAOKE"),
          track("Off the Wall - Remastered", "Michael Jackson", "RIGHT")]


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, data=None):
        self.send_response(code)
        self.end_headers()
        if data is not None:
            self.wfile.write(json.dumps(data).encode())

    def body(self):
        return self.rfile.read(int(self.headers["content-length"])).decode()

    def do_POST(self):
        self.body()
        self.server.refreshed += 1
        self.reply(200, {"access_token": "new", "expires_in": 3600, "refresh_token": "kept"})

    def do_GET(self):
        if "devices" in self.path:
            return self.reply(200, {"devices": self.server.devices})
        if self.path == "/me/player":
            return self.reply(200, {"is_playing": True}) if self.server.playing else self.reply(204)
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        items = [t for t in TRACKS if "wall" in q["q"].lower()] if q["type"] == "track" else []
        if q["type"] == "artist":
            items = [{"name": n, "uri": "spotify:artist:" + n} for n in ("Drake", "Jazz") if n.lower() in q["q"].lower()]
        if q["type"] == "playlist":
            items = [None, {"name": q["q"].title() + " Mix", "uri": "spotify:playlist:" + q["q"].replace(" ", "_")}]  # Spotify really does send empty ones
        self.reply(200, {q["type"] + "s": {"items": items}})

    def do_PUT(self):
        data = json.loads(self.body()) if int(self.headers.get("content-length") or 0) else None
        if not self.server.premium:
            return self.reply(403, {"error": {"reason": "PREMIUM_REQUIRED"}})
        if data is None and not self.server.can_resume:
            return self.reply(403, {"error": {"message": "Player command failed: Restriction violated"}})
        self.server.played.append(data)
        self.reply(204)


@pytest.fixture
def server(monkeypatch, tmp_path):
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    s.devices = [{"id": "PC", "type": "Computer", "is_active": False, "is_restricted": False}]
    s.premium, s.played, s.refreshed, s.playing, s.can_resume = True, [], 0, False, True
    threading.Thread(target=s.serve_forever, daemon=True).start()
    address = f"http://127.0.0.1:{s.server_port}"
    monkeypatch.setattr(spotify, "API", address)
    monkeypatch.setattr(spotify, "ACCOUNTS", address)
    monkeypatch.setattr(spotify, "SAVED", tmp_path / "spotify.json")
    monkeypatch.setattr(spotify.time, "sleep", lambda seconds: None)
    spotify.SAVED.write_text(json.dumps({"client_id": "a" * 32, "access": "x", "refresh": "y", "expires": time.time() + 999}))
    yield s
    s.shutdown()


def test_picks_the_studio_version(server):
    assert "Off the Wall" in spotify.Spotify.load().play("off the wall by michael jackson", None)
    assert "RIGHT" in json.dumps(server.played[-1])


def test_opens_spotify_when_it_is_closed(server):
    ready, server.devices = server.devices, []
    spotify.Spotify.load().play("off the wall", lambda: setattr(server, "devices", ready))
    assert server.played


def test_song_not_found(server):
    spotify.Spotify.load().play("zzzz by nobody", None)
    assert not server.played


def test_free_account_gets_a_clear_message(server):
    server.premium = False
    assert "premium" in spotify.Spotify.load().play("off the wall", None).lower()


def test_refreshes_an_old_sign_in(server):
    sp = spotify.Spotify.load()
    sp.saved["expires"] = 0
    sp.play("off the wall", None)
    assert server.refreshed == 1 and server.played


def test_play_music_carries_on_with_the_last_thing(server):
    assert spotify.Spotify.load().resume(None) == "Playing your music."
    assert server.played == [None]


def test_play_music_opens_spotify_first_when_it_is_closed(server):
    ready, server.devices = server.devices, []
    assert spotify.Spotify.load().resume(lambda: setattr(server, "devices", ready)) == "Playing your music."


def test_play_music_does_not_pause_what_is_already_on(server):
    server.playing = True
    assert spotify.Spotify.load().resume(None) == "It's already playing." and not server.played


def test_play_music_with_nothing_to_carry_on_with(server):
    server.can_resume = False
    assert spotify.Spotify.load().resume(None) == "Playing the playlist Lofi Beats Mix."
    spotify.Spotify.load().play("drake", None)
    assert spotify.Spotify.load().resume(None) == "Playing Drake."  # remembered, even after a restart


def test_play_music_without_premium(server):
    server.premium = False
    assert "Premium" in spotify.Spotify.load().resume(None)


@pytest.mark.parametrize("asked, name", [("drake", "Drake"), ("drake songs", "Drake"), ("something by drake", "Drake"), ("songs by drake", "Drake"),
                                         ("jazz", "the playlist Jazz Mix"), ("rap music", "the playlist Rap Music Mix"), ("chill music", "the playlist Chill Music Mix"),
                                         ("music for studying", "the playlist Music For Studying Mix"), ("off the wall", "Off the Wall by Michael Jackson")])
def test_artists_kinds_and_songs(server, asked, name):
    assert spotify.Spotify.load().play(asked, None) == f"Playing {name}."
