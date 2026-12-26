"""Opens your coding projects in VS Code: "open CampusMaps".

A project is any folder in one of the places listed in settings.py. She only reads the names of
the folders, never what is inside them.
"""
import difflib
import os
import re
import time
from pathlib import Path

from settings import HOME, PROJECT_PLACES

# Folders that Windows makes in everyone's home folder, so they aren't projects
WINDOWS_FOLDERS = {"appdata", "contacts", "crossdevice", "desktop", "documents", "downloads", "favorites", "links", "music", "new folder",
                   "pictures", "saved games", "searches", "videos", "3d objects", "source", "node_modules", "venv", "__pycache__"}
COUNT = {w: str(n) for n, w in enumerate("zero one two three four five six seven eight nine ten".split())}
COUNT.update({"ii": "2", "iii": "3", "iv": "4"})


def squash(name):
    """How a name sounds: "Hacklanta-ii", "hacklanta 2" and "Hacklanta two" all become "hacklanta2"."""
    return "".join(COUNT.get(w, w) for w in re.findall(r"[^\W\d_]+|\d+", name.lower()))


def quoted(text):
    """Text for PowerShell. It also counts curly quotes as quotes, so those are doubled too."""
    return "'" + re.sub("(['\u2018\u2019\u201a\u201b])", r"\1\1", str(text)) + "'"


class Projects:
    def __init__(self, places=PROJECT_PLACES):
        self.places, self.seen, self.read_at = places, {}, 0.0
        self.home, self.drive = None, ""
        try:
            # Setup saved where the popup is, like C:\Users\Sam\AppData\Local\Symphony\popup.ps1
            m = re.match(r"([A-Za-z]:)(\\.+?)\\AppData\\", (HOME / "popup.path").read_text().strip())
        except (OSError, ValueError):
            m = None
        if m:
            self.drive = m.group(1)
            self.home = self._linux(m.group(1) + m.group(2))

    @staticmethod
    def _linux(path):
        return Path(f"/mnt/{path[0].lower()}{path[2:]}".replace("\\", "/"))

    def windows(self, path):
        """/mnt/c/Users/Sam/CampusMaps is C:\\Users\\Sam\\CampusMaps on the Windows side."""
        return self.drive + str(path)[len(f"/mnt/{self.drive[0].lower()}"):].replace("/", "\\")

    def all(self):
        """Every project as {name: folder}. Looked up again when asked, so new ones work right away."""
        if self.home and time.time() - self.read_at > 10:
            found = {}
            for place in self.places:
                for folder in sorted(self.home.glob(place)) if "*" in place else [self.home / place]:
                    try:
                        inside = sorted(os.scandir(folder), key=lambda f: f.name.lower())
                    except OSError:
                        continue  # this person doesn't have that folder
                    for f in inside:
                        # Links are skipped, because Windows hides some in the home folder that nobody can open
                        if f.is_dir(follow_symlinks=False) and f.name.lower() not in WINDOWS_FOLDERS and not f.name.startswith((".", "_", "$", "OneDrive")):
                            found.setdefault(f.name, Path(f.path))
            for place in self.places:
                found.pop(place, None)  # IdeaProjects holds projects, but isn't one
            self.seen, self.read_at = found, time.time()
        return self.seen

    def exact(self, said):
        """The project with exactly this name, or None. Also None if two are called that, so she can ask."""
        want = squash(said)
        same = [name for name in self.all() if want and squash(name) == want]
        return same[0] if len(same) == 1 else None

    def find(self, said, among=None, sure=False):
        """The names that fit best. More than one means she has to ask. sure means you said it is a project,
        so even a short part of a name counts."""
        sure = sure or bool(among)
        names, want = among or list(self.all()), squash(said)
        if not want:
            return []
        for fits in (lambda n: n == want,
                     lambda n: (sure or len(want) > 3) and n.startswith(want),
                     lambda n: (sure or len(want) > 4) and want in n):
            if hits := [n for n in names if fits(squash(n))]:
                return hits
        close = {squash(n): n for n in names}
        return [close[c] for c in difflib.get_close_matches(want, close, 1, 0.8)]

    def vs_code(self):
        """Where VS Code is, or None."""
        for place in (self.home / "AppData/Local/Programs", self.home.parent.parent / "Program Files", Path("/mnt/c/Program Files")):
            code = place / "Microsoft VS Code/Code.exe"
            if code.exists():
                return code
        return None

    def open(self, name, run):
        """Open it, and return how to say what was opened."""
        folder, code = self.windows(self.all()[name]), self.vs_code()
        if not code:
            run("explorer.exe", folder)
            return f"{name} in File Explorer, since I couldn't find VS Code"
        # Through PowerShell, so VS Code doesn't belong to her and stays open when she is turned off
        run("System32/WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-Command",
            f"Start-Process -FilePath {quoted(self.windows(code))} -ArgumentList ([char]34 + {quoted(folder)} + [char]34)")
        return f"{name} in VS Code"
