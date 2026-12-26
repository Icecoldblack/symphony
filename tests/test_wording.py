"""The many ways people ask for the same thing, and normal talk that must not set anything off."""
import datetime as dt

import pytest

from wording import volume


class Spotify:
    """Says what it was asked to do."""
    def play(self, request, open_app, shuffle=False):
        return f"{'shuffled' if shuffle else 'song'}: {request}"

    def shuffle(self, on):
        return f"shuffle {on}"

    def list_playlists(self):
        return "your playlists"

    def picked(self, s):
        return False

    def resume(self, open_app):
        return "any music"


@pytest.fixture
def her(skills):
    skills.spotify = Spotify()
    now = dt.datetime.now().astimezone()
    skills.agenda.links = ["pretend"]
    skills.agenda.loaded.set()
    noon = dt.datetime.combine(now.date() + dt.timedelta(1), dt.time(12)).astimezone()
    skills.agenda.events = [{"start": noon, "end": noon + dt.timedelta(hours=1), "all_day": False, "title": "Vet"}]
    return skills


@pytest.mark.parametrize("said", """Play music|Play some music|Put on some music|Put some music on|Play me some music|Can you play music for me?|I want to listen to music|I wanna hear some music
Play something|Play a song|Play some tunes|Turn on some music|Turn the music on|Turn on Spotify|Play Spotify|Let's listen to music|Play music on Spotify|Music please|Play anything
Start the music|Resume my music|Can we get some music?|Put something on|Music""".replace("\n", "|").split("|"))
def test_any_music(her, said):
    assert her.handle(said + ("" if said.endswith("?") else ".")) == "any music"


@pytest.mark.parametrize("said, song", [("Put some Drake on.", "drake"), ("Throw on some jazz.", "jazz"), ("I want to hear Off the Wall by Michael Jackson.", "off the wall by michael jackson"),
                                        ("Play some rap music.", "rap music"), ("Play Drake on Spotify.", "drake"), ("Let's listen to Kendrick Lamar.", "kendrick lamar")])
def test_named_music(her, said, song):
    assert her.handle(said) == f"song: {song}"


def test_music_without_spotify_connected(skills):
    assert skills.handle("Play music.").startswith("Opening Spotify") and "Spotify!ID" in skills.ran[-1]


@pytest.mark.parametrize("said, key", [("Turn off the music.", "179 1"), ("Stop the music.", "179 1"), ("Cut the music.", "179 1"), ("Go to the next song.", "176 1"),
                                       ("Change the song.", "176 1"), ("I don't like this song.", "176 1"), ("Next song please.", "176 1"), ("Play something else.", "176 1")])
def test_stop_and_next(her, said, key):
    assert her.handle(said) and her.popup.sent == [("KEYS", key)]


@pytest.mark.parametrize("said, means", [
    *[(s, ("up", 10)) for s in ("increase the volume", "increase volume", "raise the volume", "volume up", "make it louder", "louder", "put the volume up", "bump the volume up", "it's too quiet",
                                "i can't hear it", "turn it up", "make the music louder", "increase the sound", "i want it louder", "volume up by 10")],
    *[(s, ("down", 10)) for s in ("decrease the volume", "reduce the volume", "lower the volume", "lower it", "bring the volume down", "it's too loud", "that's too loud", "quieter", "turn the music down")],
    *[(s, ("set", 100)) for s in ("max volume", "turn it all the way up", "volume at 100%", "full volume")],
    *[(s, ("set", 50)) for s in ("volume 50", "set the volume to fifty", "set the volume to half", "put the volume at 50%", "turn it down to 50")],
    ("turn it up a little", ("up", 4)), ("turn it up a lot", ("up", 24)), ("increase the volume by 20", ("up", 20)), ("set the volume to twenty five", ("set", 25)),
    ("turn it all the way down", ("set", 0)), ("mute the music", ("mute",)), ("turn off the sound", ("mute",)), ("unmute", ("mute",))])
def test_volume(said, means):
    assert volume(said) == means


@pytest.mark.parametrize("said", """Calendar|Calendar please|Check calendar|My calendar|Calendar for tomorrow|What's happening tomorrow?|What's going on tomorrow?|What events do I have tomorrow?
What do I have?|What events do I have?|When am I free tomorrow?|What's on the calendar tomorrow?""".replace("\n", "|").split("|"))
def test_calendar_means_google_calendar(her, said):
    reply = her.handle(said)
    assert reply == "You have 1 thing tomorrow: Vet at noon." if "tomorrow" in said else reply.startswith("You're free")


def test_calendar_help(her):
    assert her.handle("Are you connected to my calendar?").startswith("Yes, I'm connected to your Google Calendar")
    assert "opened it" in her.handle("Remove the vet from my calendar.") and "calendar.google.com" in her.ran[-1]
    assert "Studying" in her.handle("Block off Friday at 3 for studying.")
    her.agenda.links = []
    assert "pick 6" in her.handle("Are you connected to my calendar?")


@pytest.mark.parametrize("said", """Turn up the heat|What is the volume of a cube?|How do I increase the volume of a cylinder?|Make it better|Set it up|I like music|I love this song|Give me something to eat
I need something|Do you like music?|Who sings this song?|I want to hear a joke|I want to hear about space|Let me hear your opinion|That's too much|Lower the price|Raise my hand|Explain the music industry
What's a calendar?|Who invented the calendar?|What's happening in the world today?|What's going on in Atlanta today?|Move on|Change the subject|Clear my mind|What do I have to do to learn Python?|Tell me more
Continue|Write a song about dogs|This is so good|Change my mind|Is the volume up?|Turn it in|Shut up""".replace("\n", "|").split("|"))
def test_normal_talk_sets_nothing_off(her, said):
    assert her.handle(said) is None and not her.ran and not her.popup.sent


def test_in_a_routine(her):
    assert her.handle("When I say party time, open Discord, increase the volume and play music.") == "Saved. Say party time and I'll open discord, increase the volume and play music."
    her.handle("Party time.")
    assert her.popup.sent == [("KEYS", "175 5")] and "Discord" in her.ran[-1]


@pytest.mark.parametrize("said, reply", [
    ("Play my gym playlist.", "song: my gym playlist"), ("Open my gym playlist.", "song: my gym playlist"), ("Can you put on the playlist gym?", "song: the playlist gym"),
    ("Play my playlist.", "song: my playlist"), ("Play one of my playlists.", "song: one of my playlists"), ("Play some of my liked songs.", "song: my liked songs"),
    ("Shuffle my gym playlist.", "shuffled: my gym playlist"), ("Play my gym playlist on shuffle.", "shuffled: my gym playlist"), ("Play my playlist called late night.", "song: my playlist called late night"),
    ("Turn on shuffle.", "shuffle True"), ("Shuffle my music.", "shuffle True"), ("Shuffle off.", "shuffle False"), ("What playlists do I have?", "your playlists"), ("List my playlists.", "your playlists")])
def test_playlists(her, said, reply):
    assert her.handle(said) == reply
