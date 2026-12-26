"""Talks to the island window on the Windows side.

The window is a separate Windows program (windows/popup.ps1). We start it and send it one short
command per line, such as "SHOW" or "SAY Opening Spotify." See the table in docs/how-it-works.md.
"""
import os
import subprocess
import threading
import time

from settings import HOME, WINDOWS


class Popup:
    PS = str(WINDOWS / "System32/WindowsPowerShell/v1.0/powershell.exe")

    def __init__(self):
        self.p, self.lock, self.ready = None, threading.Lock(), False
        self.recording, self.on_exit, self.on_stop = None, lambda: None, lambda: None
        self.shortcut, self.on_talk, self.on_taken = None, lambda: None, lambda: None
        self._open("popup.ps1")

    def _open(self, name):
        try:
            path = (HOME / "popup.path").read_text().strip().replace("popup.ps1", name)
            self.p = subprocess.Popen(
                [self.PS, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", path],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, cwd="/mnt/c")
            threading.Thread(target=self._hear, args=(self.p,), daemon=True).start()
            threading.Thread(target=self._watch, args=(self.p, name), daemon=True).start()
        except OSError as e:
            print(f"  (no popup window: {e})", flush=True)  # she still works, just without a window

    def _hear(self, p):
        """The popup can talk back: STOP when the red dot is clicked, TALK when the shortcut is pressed."""
        for line in p.stdout:
            text = line.decode(errors="replace").strip()
            if text == "STOP":
                print("  (the red dot was clicked)", flush=True)
                self.on_stop()
            elif text == "TALK":
                self.on_talk()
            elif text == "SHORTCUT taken":
                print("  (another app already uses the shortcut)", flush=True)
                self.on_taken()
            elif text:
                print(f"  (popup: {text})", flush=True)

    def _watch(self, p, name):
        code = p.wait()
        if code == 10:  # the X was clicked, or "Turn Symphony off" in the tray menu
            print("Turned off from the popup.", flush=True)
            self.on_exit()  # keep the notes of a meeting that was being recorded
            os._exit(0)
        if name == "popup.ps1":  # the island could not run here, so use the simpler card
            print(f"  (the island closed with code {code}, opening the simple popup)", flush=True)
            self._open("popup_basic.ps1")
            if self.shortcut:
                print("  (the simple popup can't use the keyboard shortcut)", flush=True)
            if self.ready:
                self.send("READY")
            if self.recording:
                self.record(self.recording)

    @property
    def alive(self):
        return bool(self.p) and self.p.poll() is None

    def record(self, began):
        """Show the red dot with a clock while recording. None hides it."""
        self.recording = began
        self.send("REC", str(int(time.time() - began)) if began else "off")

    def listen_for(self, keys):
        """Ask for the keyboard shortcut. keys comes from shortcut.py. Only the island can do this."""
        self.shortcut = keys
        if keys:
            self.send("SHORTCUT", "{} {} {}".format(*keys))

    def send(self, cmd, text=""):
        self.ready = self.ready or cmd == "READY"
        if self.p and self.p.poll() is None:
            try:
                with self.lock:  # several threads send at once
                    self.p.stdin.write(f"{cmd} {' '.join(text.split())}\n".encode())
                    self.p.stdin.flush()
            except (OSError, ValueError):
                pass  # the window just closed

    def show(self, text, status):
        self.send("SHOW")
        self.send("CLEAR")
        self.send("SAY", text)
        self.send("STATUS", status)
