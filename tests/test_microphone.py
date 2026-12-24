"""The microphone at its worst: missing, silent or frozen, like right after Windows starts."""
import time

import pytest

from audio import Mic

SOURCES = {"real": "1\\tRDPSink.monitor\\tx\\n2\\tRDPSource\\tx\\n", "none": "1\\tRDPSink.monitor\\tx\\n"}


@pytest.fixture
def fake(monkeypatch, tmp_path):
    """Pretend parec and pactl. files: sources says what exists, mode says what the microphone sends."""
    def write(name, text):
        (tmp_path / name).write_text(text)
        (tmp_path / name).chmod(0o755)
    write("pactl", f'#!/bin/bash\nif [ "$(cat {tmp_path}/sources)" = real ]; then printf "{SOURCES["real"]}"; else printf "{SOURCES["none"]}"; fi\n')
    write("parec", f'''#!/bin/bash
echo "$1" >> {tmp_path}/started
mode=$(cat {tmp_path}/mode)
[ "$mode" = frozen ] && exec sleep 60
[ "$mode" = zeros ] && from=/dev/zero || from=/dev/urandom
while head -c 2560 $from; do sleep 0.01; done
''')
    monkeypatch.setenv("PATH", f"{tmp_path}:/usr/bin:/bin")
    monkeypatch.setattr(Mic, "ZEROS", 0.8)
    monkeypatch.setattr(Mic, "FROZEN", 0.5)
    set_to = lambda name, value: (tmp_path / name).write_text(value)
    set_to("sources", "real")
    set_to("mode", "sound")
    yield set_to, tmp_path / "started"
    set_to("sources", "none")


def hears(mic, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if any(mic.read()):
            return True
    return False


def test_uses_the_real_microphone(fake):
    mic = Mic()
    assert hears(mic, 3) and fake[1].read_text().startswith("--device=RDPSource")
    mic.p.kill()


@pytest.mark.parametrize("name, value", [("sources", "none"), ("mode", "zeros"), ("mode", "frozen")])
def test_recovers_by_itself(fake, name, value):
    set_to, _ = fake
    set_to(name, value)
    mic = Mic()
    assert not hears(mic, 1.2)
    set_to("sources", "real")
    set_to("mode", "sound")
    assert hears(mic, 8) and mic.worked
    mic.p.kill()


def test_comes_back_after_going_silent_later(fake):
    set_to, _ = fake
    mic = Mic()
    assert hears(mic, 3)
    set_to("mode", "frozen")
    mic.p.kill()
    mic.flush()
    time.sleep(1.5)
    mic.flush()
    assert not hears(mic, 1)
    set_to("mode", "sound")
    assert hears(mic, 8)
    mic.p.kill()


def test_a_quiet_room_is_not_trouble(fake):
    set_to, started = fake
    mic = Mic()
    assert hears(mic, 3)
    set_to("mode", "zeros")
    mic.p.kill()
    time.sleep(2)
    before = started.read_text().count("\n")
    mic.last_sound -= 100
    mic.flush()
    mic.read()
    time.sleep(1.5)
    assert started.read_text().count("\n") == before and not mic.trouble


def test_missing_microphone_is_trouble(fake):
    fake[0]("sources", "none")
    mic = Mic()
    mic.read()
    mic.last_sound -= 100
    assert mic.trouble
