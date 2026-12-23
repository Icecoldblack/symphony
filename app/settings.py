"""Everything you might want to change about Symphony lives here."""
from pathlib import Path

# Who she belongs to
OWNER = "Uyi"
OWNER_SOUNDS_LIKE = "oo-we"      # how the voice should say the name out loud
CITY = "Atlanta, Georgia"        # used when you ask about the weather without a place

# Her voice and hearing
VOICE = "en_GB-jenny_dioco-medium"   # any Piper voice name works here
WHISPER = "base.en"                  # speech to text model. "small.en" is better but slower

# How she behaves
FOLLOW_UP_SECONDS = 6    # how long she keeps listening after an answer
MEMORY = 12              # how many past messages she can see in one chat
MAX_ANSWER_TOKENS = 220  # keeps spoken answers short

# Where her files live inside Linux
HOME = Path.home() / ".symphony"
WINDOWS = Path("/mnt/c/Windows")

# Audio format used everywhere: 16,000 samples a second, handled in 80 ms pieces
RATE = 16000
CHUNK = 1280
