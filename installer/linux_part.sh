# Installs or updates everything on the Linux side. Safe to run again: finished steps are skipped.
set -euo pipefail
trap 'echo; echo "STOPPED: something went wrong on line $LINENO. The log is symphony-log.txt."' ERR
stop() { echo; echo "STOPPED: $1"; exit 1; }

S="$HOME/.symphony"
PY="$HOME/.openjarvis/.venv/bin/python"
MODEL="qwen3.5:4b"
VOICE="{{VOICE}}"
WHISPER="{{WHISPER}}"

# Work from the home folder, and never let Python load files that happen to be in Downloads
cd "$HOME"
export PYTHONSAFEPATH=1 PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"

[ "$(id -u)" -ne 0 ] || stop "Your Linux signs in as root. A regular user is needed."
case "$(uname -r)" in
  *-Microsoft) stop "This Linux is WSL1. In PowerShell run: wsl --set-version Ubuntu 2" ;;
esac

echo "[1/5] Linux tools. Type your LINUX password if asked (it stays invisible)."
MISSING=""
for p in git curl zstd build-essential pulseaudio-utils; do dpkg -s "$p" >/dev/null 2>&1 || MISSING="$MISSING $p"; done
if [ -n "$MISSING" ]; then
  sudo apt-get update -q
  sudo apt-get install -y $MISSING
fi

echo "[2/5] OpenJarvis and the language model."
if [ ! -x "$PY" ]; then
  FREE_GB=$(df -Pk "$HOME" | awk 'NR==2 {print int($4/1048576)}')
  [ "$FREE_GB" -ge 20 ] || stop "Only ${FREE_GB} GB free. Please free up at least 20 GB."
  curl -fsSL https://open-jarvis.github.io/OpenJarvis/install.sh -o openjarvis-install.sh
  # Skip its starter model and its background downloads, which can include a very large model
  bash openjarvis-install.sh --no-analytics --minimal --no-bg-orchestrator
  if ! ollama list >/dev/null 2>&1; then
    nohup ollama serve >"$HOME/ollama.log" 2>&1 &
    for _ in $(seq 60); do ollama list >/dev/null 2>&1 && break; sleep 1; done
  fi
  ollama pull "$MODEL"
  jarvis config set engine.default ollama
  jarvis config set intelligence.default_model "$MODEL"
  # The secret scanner is written in Rust and has to be built once
  R="$HOME/.openjarvis/.scripts"
  { bash "$R/install-rust.sh" && bash "$R/build-extension.sh"; } || echo "The Rust part did not build. Chat still works."
fi

echo "[3/5] Voice packages and models (about 300 MB the first time)."
# Move an older install to the new folder, keeping your voice and Spotify sign in
pkill -f '[h]ey_jarvis.py' || true
pkill -f '[h]ey-jarvis/symphony.py' || true
pkill -f '[.]symphony/symphony.py' || true
if [ -d "$HOME/.hey-jarvis" ] && [ ! -e "$S" ]; then mv "$HOME/.hey-jarvis" "$S"; fi
mkdir -p "$S/voices"
if [ -f "$S/voiceprint_symphony.json" ]; then mv "$S/voiceprint_symphony.json" "$S/voiceprint.json"; fi

"$HOME/.local/bin/uv" pip install -q --python "$PY" {{PACKAGES}}
if [ ! -s "$S/voices/$VOICE.onnx" ] || [ ! -s "$S/voices/$VOICE.onnx.json" ]; then
  "$PY" -m piper_tts.download_voices --download-dir "$S/voices" "$VOICE"
fi
"$PY" -c "from faster_whisper import WhisperModel; WhisperModel('$WHISPER', device='cpu', compute_type='int8')"

get() {  # name, address, checksum
  if ! echo "$3  $S/$1" | sha256sum -c --status 2>/dev/null; then
    curl -fL --progress-bar "$2" -o "$S/$1.part"
    echo "$3  $S/$1.part" | sha256sum -c --status || stop "The download of $1 was damaged. Run this again."
    mv "$S/$1.part" "$S/$1"
  fi
}
M=https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models
get speaker_a.onnx "$M/3dspeaker_speech_campplus_sv_en_voxceleb_16k.onnx" 98daf9bcf1c8abf3db374fec4c27a5eda7c58705bb3f180d057b085a72a88bb5
get speaker_b.onnx "$M/wespeaker_en_voxceleb_resnet34_LM.onnx" ce2c5db3fb2c438f1d58de35577c951bc27ea0d41ef74968de4a480a1a59e39b

echo "[4/5] Installing Symphony."
{{APP_FILES}}
wslpath -w "$APPDIR/popup.ps1" > "$S/popup.path"
"$PY" -c "import sys; sys.path.insert(0, '$S'); from wakeword import Wake; Wake().heard(bytes(2560))"

echo "[5/5] Extras"
[ -s "$S/me.json" ] || "$PY" -u "$S/me.py"
[ -s "$S/voiceprint.json" ] && echo "  Your voice: taught" || echo "  Your voice: not taught yet, so she answers to anyone"
[ -s "$S/spotify.json" ] && echo "  Spotify: connected" || echo "  Spotify: not connected"
[ -s "$S/calendar.json" ] && echo "  Google Calendar: connected" || echo "  Google Calendar: not connected"
"$PY" "$S/meetings.py" || true
echo
echo "  1 = teach her my voice"
echo "  2 = connect Spotify"
echo "  3 = both"
echo "  4 = test my microphone and speakers"
echo "  5 = change my name or city"
echo "  6 = connect Google Calendar, to read it and add reminders"
echo "  7 = change the keyboard shortcut"
echo "Type a number and press Enter, or just press Enter to skip:"
read -r PICK || PICK=""
case "$PICK" in *6*) "$PY" -u "$S/agenda.py" || echo "Your calendar is not connected yet. Run this again to retry." ;; esac
case "$PICK" in *7*) "$PY" -u "$S/shortcut.py" ;; esac
case "$PICK" in *5*) "$PY" -u "$S/me.py" ;; esac
case "$PICK" in *4*) "$PY" -u "$S/symphony.py" --check || true ;; esac
case "$PICK" in *2*|*3*) "$PY" -u "$S/spotify.py" || echo "Spotify is not connected yet. Run this again to retry." ;; esac
case "$PICK" in *1*|*3*) "$PY" -u "$S/voiceid.py" || echo "Run this again to retry." ;; esac
echo ok > "$APPDIR/installed.txt"
echo "Installed."
