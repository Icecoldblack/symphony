"""The keyboard shortcut that wakes her up."""
import io
import types

import pytest

import shortcut
import symphony
from popup import Popup


@pytest.mark.parametrize("typed, keys", [
    ("Ctrl+Alt+Y", (3, 89, "Ctrl + Alt + Y")), ("control + alt + y", (3, 89, "Ctrl + Alt + Y")), ("alt ctrl 5", (3, 53, "Ctrl + Alt + 5")),
    ("ctrl+shift+space", (6, 32, "Ctrl + Shift + Space")), ("win+alt+f9", (9, 120, "Win + Alt + F9")),
    ("shift+`", (4, 192, "Shift + `")), ("Shift and `", (4, 192, "Shift + `")), ("shift+~", (4, 192, "Shift + `")), ("alt + backtick", (1, 192, "Alt + `"))])
def test_reads_shortcuts(typed, keys):
    assert shortcut.read_keys(typed) == keys


@pytest.mark.parametrize("typed", ["", "+", "y", "`", "~", "ctrl", "ctrl+c", "shift+a", "ctrl+ctrl+c", "ctrl+control+c", "ctrl+alt", "ctrl+alt+f12", "ctrl+alt+delete", "cat+alt+y"])
def test_refuses_shortcuts_that_would_get_in_the_way(typed):
    assert shortcut.read_keys(typed) is None


def test_changing_it_in_setup(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(shortcut, "HOME", tmp_path)
    monkeypatch.setattr(shortcut, "SAVED", tmp_path / "shortcut.txt")
    assert shortcut.load() == (3, 89, "Ctrl + Alt + Y")
    monkeypatch.setattr("sys.stdin", io.StringIO("ctrl+c\nctrl+alt+j\n"))  # the first one is refused, so it asks again
    shortcut.main()
    assert "won't work" in capsys.readouterr().out and shortcut.load()[2] == "Ctrl + Alt + J"
    monkeypatch.setattr("sys.stdin", io.StringIO("\n"))
    shortcut.main()
    assert shortcut.load()[2] == "Ctrl + Alt + J"
    monkeypatch.setattr("sys.stdin", io.StringIO("alt+`\n"))
    shortcut.main()
    assert "can't type" not in capsys.readouterr().out and shortcut.load() == (1, 192, "Alt + `")
    monkeypatch.setattr("sys.stdin", io.StringIO("shift+`\n"))
    shortcut.main()
    assert "can't type" in capsys.readouterr().out and shortcut.load() == (4, 192, "Shift + `")
    monkeypatch.setattr("sys.stdin", io.StringIO("off\n"))
    shortcut.main()
    assert shortcut.load() is None
    shortcut.SAVED.write_text("banana")  # a broken file falls back to the usual one
    assert shortcut.load()[2] == "Ctrl + Alt + Y"


@pytest.mark.parametrize("typed, name", [("1", "Shift + `"), ("~", "Shift + `"), ("2", "Alt + `"), ("3", "Ctrl + Alt + Y"), ("4", None), ("", "Ctrl + Alt + Y")])
def test_picking_a_number_in_setup(monkeypatch, tmp_path, typed, name):
    monkeypatch.setattr(shortcut, "HOME", tmp_path)
    monkeypatch.setattr(shortcut, "SAVED", tmp_path / "shortcut.txt")
    monkeypatch.setattr("sys.stdin", io.StringIO(typed + "\n"))
    shortcut.main()
    keys = shortcut.load()
    assert (keys and keys[2]) == name


def test_the_popup_passes_it_on():
    p, heard = Popup.__new__(Popup), []
    p.on_talk, p.on_taken = lambda: heard.append("talk"), lambda: heard.append("taken")
    p._hear(types.SimpleNamespace(stdout=[b"TALK\r\n", b"SHORTCUT taken\r\n"]))
    p.send = lambda *what: heard.append(what)
    p.listen_for((3, 89, "Ctrl + Alt + Y"))
    p.listen_for(None)
    assert heard == ["talk", "taken", ("SHORTCUT", "3 89 Ctrl + Alt + Y")]


class Stop(Exception):
    pass


@pytest.fixture
def run(monkeypatch, tmp_path):
    """Runs the real main loop with everything around it pretend. steps[i] happens before sound number i."""
    def go(steps, recording=False, trouble=False, says_her_name=(), song=False, right_voice=False):
        shown, chats, at = [], [], iter(range(1000))
        popup = types.SimpleNamespace(send=lambda *a: None, show=lambda text, status: shown.append(text), listen_for=lambda keys: shown.append(keys))

        class Mic:
            def read(self):
                self.trouble, now = trouble, next(at)
                if now > max(steps) + 3:
                    raise Stop
                steps.get(now, lambda p: None)(popup)
                popup.now = now
                return bytes(2560)

            def flush(self):
                pass

        def chat(*a):
            chats.append(popup.now)
            popup.on_talk()  # an impatient second press while she is talking
            return True

        meetings = types.SimpleNamespace(on=recording, notices=[], room=None, check=lambda: None, ready=lambda: None)
        voice = types.SimpleNamespace(limit=0.4, score=lambda pcm: 0.9 if right_voice else 0.0)
        volume = []
        laptop = types.SimpleNamespace(playing=song, made=lambda sound: song, turn_down=lambda: volume.append("down"), turn_up=lambda: volume.append("up"))
        monkeypatch.setattr(symphony, "Laptop", lambda: laptop)
        go.volume = volume
        monkeypatch.setattr(symphony, "HOME", tmp_path)
        monkeypatch.setattr(symphony, "Popup", lambda: popup)
        monkeypatch.setattr(symphony, "Skills", lambda p: types.SimpleNamespace(memory=None, meetings=meetings, due=lambda: []))
        monkeypatch.setattr(symphony, "VoiceID", types.SimpleNamespace(load=lambda: voice))
        monkeypatch.setattr(symphony, "Speaker", lambda p: None)
        monkeypatch.setattr(symphony, "Ears", lambda: None)
        monkeypatch.setattr(symphony, "Brain", lambda m: types.SimpleNamespace(warm_up=lambda: None, history=[]))
        monkeypatch.setattr(symphony, "Wake", lambda extra: types.SimpleNamespace(heard=lambda c: popup.now in says_her_name, reset=lambda: None))
        monkeypatch.setattr(symphony, "Mic", Mic)
        monkeypatch.setattr(symphony, "chime", lambda: None)
        monkeypatch.setattr(symphony, "chat", chat)
        monkeypatch.setattr("sys.argv", ["symphony.py"])
        monkeypatch.setattr(shortcut, "SAVED", tmp_path / "shortcut.txt")
        with pytest.raises(Stop):
            symphony.main()
        return shown + meetings.notices, chats
    return go


def press(popup):
    popup.on_talk()


def test_pressing_it_starts_one_chat_without_checking_the_voice(run):
    shown, chats = run({2: press})
    assert chats == [2] and (3, 89, "Ctrl + Alt + Y") in shown


def test_it_works_again_after_a_chat(run):
    assert run({2: press, 5: press})[1] == [2, 5]


def test_saying_her_name_still_checks_the_voice(run):
    assert run({2: lambda p: None}, says_her_name=(1, 2))[1] == []


def test_it_does_not_interrupt_a_recording(run):
    shown, chats = run({2: press}, recording=True)
    assert not chats and any("red dot" in str(s) for s in shown)


def test_it_says_so_when_the_microphone_is_gone(run):
    shown, chats = run({2: press}, trouble=True)
    assert not chats and str(shown[-1]).startswith("I can't hear your microphone")


def test_she_tells_you_when_another_app_has_it(run):
    shown, _ = run({2: lambda p: p.on_taken()})
    assert shown[-1] == "Another app already uses Ctrl + Alt + Y, so I can't. Run setup and pick 7 to choose a different one."


def test_a_song_that_says_something_like_her_name(run):
    assert run({2: lambda p: None}, says_her_name=(1,), right_voice=True)[1] == [1]
    assert run.volume == ["down", "up"]  # other apps are only quieter during the chat
    assert run({2: lambda p: None}, says_her_name=(1,), right_voice=True, song=True)[1] == [] and not run.volume
    assert run({2: press}, song=True)[1] == [2]  # the shortcut always works
