"""Telling the laptop's own sound apart from a person, with made up sounds."""
import threading
import time
import types

import numpy as np
import pytest

import audio
import symphony
from laptop import Laptop

RATE = 16000


def tune(seconds, seed):
    """Something with a changing pitch and loudness, a bit like singing. Each seed sounds different."""
    r, out = np.random.default_rng(seed), []
    while sum(map(len, out)) < seconds * RATE:
        t = np.arange(int(RATE * r.uniform(0.08, 0.3))) / RATE
        pitch = r.uniform(120, 900)
        out.append(sum(np.sin(2 * np.pi * pitch * k * t) / k for k in range(1, 6)) * np.hanning(len(t)) * r.uniform(0.1, 1))
    return np.concatenate(out)[:int(seconds * RATE)]


def pcm(x, loud):
    return (x / np.std(x) * loud).clip(-32768, 32767).astype(np.int16).tobytes()


@pytest.fixture
def laptop():
    one = Laptop.__new__(Laptop)  # without starting anything on Windows
    one.sound, one.lock, one.loud_at, one.low, one.p = bytearray(), threading.Lock(), 0.0, False, None
    return one


def test_a_song_from_the_speakers_is_not_you(laptop):
    song = tune(6, 1)
    laptop._add(pcm(song, 3000))
    late = int(0.3 * RATE)  # the microphone hears it a little later, quieter, and with some noise
    heard = song[-late - 2 * RATE:-late] * 0.2 + np.random.default_rng(0).normal(0, 0.003, 2 * RATE)
    assert laptop.playing and laptop.made(pcm(heard, 400))


def test_you_talking_over_a_song_is_you(laptop):
    song, you = tune(6, 1), tune(2, 2)
    laptop._add(pcm(song, 3000))
    assert not laptop.made(pcm(you / np.std(you) + 0.4 * song[-2 * RATE:] / np.std(song), 1500))


def test_nothing_playing_means_it_is_you(laptop):
    laptop._add(bytes(RATE * 4))
    assert not laptop.playing and not laptop.made(pcm(tune(2, 2), 1500)) and not laptop.made(b"")


def test_other_apps_always_come_back_up(laptop):
    told = []
    laptop._tell = told.append
    laptop.turn_up()
    laptop.turn_down()
    laptop.turn_up()
    laptop.turn_up()
    assert told == ["LOW", "BACK"]


def test_it_reads_the_windows_program(monkeypatch, tmp_path):
    fake = tmp_path / "powershell"
    fake.write_text(f'#!/bin/bash\necho "$@" > {tmp_path}/args\nhead -c 64000 /dev/urandom\nread -r l; echo "$l" > {tmp_path}/told\nsleep 5\n')
    fake.chmod(0o755)
    (tmp_path / "popup.path").write_text("popup.ps1\n")
    import laptop as module
    real = module.subprocess.Popen
    monkeypatch.setattr(module.subprocess, "Popen", lambda *a, **k: real(*a, **{**k, "cwd": tmp_path}))
    monkeypatch.setattr(module, "HOME", tmp_path)
    monkeypatch.setattr(Laptop, "PS", str(fake))
    one, end = Laptop(), time.time() + 5
    while time.time() < end and len(one.sound) < 64000:
        time.sleep(0.02)
    one.turn_down()
    while time.time() < end and not (tmp_path / "told").exists():
        time.sleep(0.02)
    time.sleep(0.05)
    assert one.playing and "listen.ps1 -Mix" in (tmp_path / "args").read_text() and (tmp_path / "told").read_text() == "LOW\n"
    one.p.kill()


class Mic:
    def __init__(self, levels):
        self.levels, self.at = levels, 0

    def read(self):
        self.at += 1
        level = self.levels[min(self.at - 1, len(self.levels) - 1)]
        return pcm(np.random.default_rng(self.at).normal(0, 1, 1280), level)


def test_recording_ends_when_you_stop_even_with_music_on():
    mic = Mic([900] * 6 + [4000, 3500, 1200, 4200, 3000, 1000, 3900] * 4 + [900] * 400)  # she expected a quiet room, but music plays
    assert audio.record_request(mic, 100, 6) and mic.at < 75


def test_music_alone_does_not_keep_her_listening_forever():
    mic = Mic([900] * 400)
    audio.record_request(mic, 100, 6)
    assert mic.at < 90


def test_a_quiet_room_works_like_before():
    mic = Mic([60] * 10 + [3000, 2500, 400, 2800] * 5 + [60] * 400)
    sound = audio.record_request(mic, 60, 6)
    assert sound and mic.at == 44
    assert audio.record_request(Mic([60] * 400), 60, 6) is None


def talk(monkeypatch, sounds, made, said="What's up?", reply=None):
    """Runs a chat. made says for each sound if it came from the laptop. Returns what was answered."""
    heard, answers = iter(sounds), []
    monkeypatch.setattr(symphony, "record_request", lambda *a: next(heard, None))
    monkeypatch.setattr(symphony, "answer", lambda *a: answers.append(a[0]) or reply)
    monkeypatch.setattr(symphony.time, "sleep", lambda s: None)
    quiet = types.SimpleNamespace(send=lambda *a: None)
    skills = types.SimpleNamespace(meetings=types.SimpleNamespace(on=False, ends=lambda s: False))
    laptop = types.SimpleNamespace(made=lambda sound, same: made[sounds.index(sound)])
    ears = types.SimpleNamespace(text=lambda sound: said)
    symphony.chat(types.SimpleNamespace(flush=lambda: None), 0, ears, None, None, quiet, skills, laptop)
    return len(answers), len(list(heard))


def test_she_does_not_answer_a_song(monkeypatch):
    assert talk(monkeypatch, [b"a", b"b", b"c"], [True, False, False]) == (2, 0)
    assert talk(monkeypatch, [b"a", b"b", b"c"], [True, True, False]) == (0, 1)  # it keeps going, so she stops listening


def test_she_lets_the_music_play(monkeypatch):
    assert talk(monkeypatch, [b"a", b"b"], [False, False], reply="Playing Drake.") == (1, 1)
    assert talk(monkeypatch, [b"a", b"b"], [False, False], reply="Turned it up.") == (2, 0)
