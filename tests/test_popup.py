"""If the island cannot run, the simple popup has to take over."""
import time

import pytest

import popup


@pytest.mark.filterwarnings("ignore::pytest.PytestUnraisableExceptionWarning")  # the dead popup's pipe
def test_falls_back_to_the_simple_popup(monkeypatch, tmp_path):
    log = tmp_path / "log"
    fake = tmp_path / "powershell"  # stands in for Windows PowerShell
    fake.write_text(f'#!/bin/bash\nif [[ "$5" == *basic* ]]; then while read -r l; do echo "$l" >> {log}; done; else exit 3; fi\n')
    fake.chmod(0o755)
    (tmp_path / "popup.path").write_text("C:\\Symphony\\popup.ps1\n")
    real = popup.subprocess.Popen
    monkeypatch.setattr(popup.subprocess, "Popen", lambda *a, **k: real(*a, **{**k, "cwd": tmp_path}))
    monkeypatch.setattr(popup, "HOME", tmp_path)
    monkeypatch.setattr(popup.Popup, "PS", str(fake))
    p = popup.Popup()
    p.send("READY")
    end = time.time() + 5
    while time.time() < end and "SAY hi there" not in (log.read_text() if log.exists() else ""):
        p.send("SAY", "hi\nthere")
        time.sleep(0.1)
    assert "SAY hi there" in log.read_text()
    p.p.terminate()
