"""Everything you might want to change about Symphony lives here."""
import json
from pathlib import Path

# Who made her, and how the voice should say it out loud
MAKER = "Uyi"
MAKER_SOUNDS_LIKE = "oo-we"

# Her voice and hearing
VOICE = "en_GB-jenny_dioco-medium"   # any Piper voice name works here
WHISPER = "base.en"                  # speech to text model. "small.en" is better but slower

# How she behaves
FOLLOW_UP_SECONDS = 6    # how long she keeps listening after an answer
MEMORY = 12              # how many past messages she can see in one chat
MAX_ANSWER_TOKENS = 220  # keeps spoken answers short
SHORTCUT = "Ctrl+Alt+Y"  # wakes her up from the keyboard. Setup can change it

# Where she looks for coding projects, starting from your Windows home folder. "." is the home folder itself
PROJECT_PLACES = [".", "Desktop", "Documents", "Projects", "Code", "dev", "repos", "source/repos", "GitHub", "Documents/GitHub",
                  "IdeaProjects", "PycharmProjects", "WebstormProjects", "AndroidStudioProjects",
                  "OneDrive*/Desktop", "OneDrive*/Documents", "OneDrive*/Documents/GitHub"]

# Where her files live inside Linux
HOME = Path.home() / ".symphony"
WINDOWS = Path("/mnt/c/Windows")

# Who is using her. Setup asks for these and saves them in me.json. They can be empty.
try:
    _me = json.loads((HOME / "me.json").read_text())
except (OSError, ValueError):
    _me = {}
OWNER = _me.get("name", "")
OWNER_SOUNDS_LIKE = _me.get("sounds_like", "") or OWNER
CITY = _me.get("city", "")  # used when you ask about the weather without a place

# Audio format used everywhere: 16,000 samples a second, handled in 80 ms pieces
RATE = 16000
CHUNK = 1280
