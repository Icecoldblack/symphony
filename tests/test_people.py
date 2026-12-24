"""She uses the name of whoever installed her, but always knows who made her."""
import io
import json
import os
import subprocess
import sys
from pathlib import Path

import me

ROOT = Path(__file__).resolve().parent.parent


def lines_for(tmp_path, **person):
    """Load her lines in a fresh Python, as if this person had installed her."""
    if person:
        (tmp_path / ".symphony").mkdir()
        (tmp_path / ".symphony/me.json").write_text(json.dumps(person))
    code = "import json, phrases as p; print(json.dumps({k: v for k, v in vars(p).items() if k.isupper() and isinstance(v, (str, tuple))}))"
    out = subprocess.run([sys.executable, "-c", code], env={**os.environ, "HOME": str(tmp_path), "PYTHONPATH": str(ROOT / "app")},
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def test_someone_else(tmp_path):
    p = lines_for(tmp_path, name="Sam", city="Chicago")
    assert "What's good, Sam?" in p["GREETINGS"] and "You're Sam" in p["WHO_AM_I"]
    assert "talking to Sam." in p["SYSTEM"] and "that Uyi made" in p["SYSTEM"]
    assert not any("Uyi" in line for line in p["GREETINGS"] + p["GOODBYES"] + p["SHUTDOWNS"])
    assert any("Uyi" in line for line in p["WHO_MADE_YOU"])


def test_no_name(tmp_path):
    p = lines_for(tmp_path)
    assert "What's good?" in p["GREETINGS"] and "Later." in p["GOODBYES"]
    assert not any("NAME" in line for k in ("GREETINGS", "GOODBYES", "SHUTDOWNS") for line in p[k])
    assert "NAME" not in p["NOT_SURE_ITS_YOU"] and "Uyi" not in "".join(p["GREETINGS"])


def test_her_maker(tmp_path):
    assert "you made me" in lines_for(tmp_path, name="Uyi")["WHO_AM_I"]


def test_setup_questions(monkeypatch, tmp_path):
    monkeypatch.setattr(me, "HOME", tmp_path / "new")
    monkeypatch.setattr("sys.stdin", io.StringIO("Zoë {x}\n\nChicago, Illinois\n"))
    me.main()
    assert json.loads((tmp_path / "new/me.json").read_text()) == {"name": "Zoë x", "sounds_like": "", "city": "Chicago, Illinois"}


def test_weather_without_a_city(skills, monkeypatch):
    from skills import Skills
    monkeypatch.setattr("skills.CITY", "")
    assert "don't know your city" in Skills.weather(skills, "What's the weather?")


def test_setup_file_is_up_to_date(tmp_path):
    """The ready made setup file has to match the code. If this fails, run: python installer/build.py"""
    sys.path.insert(0, str(ROOT / "installer"))
    import build
    build.main(tmp_path)
    assert (tmp_path / "Setup-Symphony.bat").read_bytes() == (ROOT / "Setup-Symphony.bat").read_bytes()
