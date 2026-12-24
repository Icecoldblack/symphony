# Started hidden by Hey-Symphony.bat. Everything she prints goes to log.txt.
export PATH="$HOME/.local/bin:$PATH" PYTHONSAFEPATH=1 PYTHONUNBUFFERED=1
S="$HOME/.symphony"

# Opening her again restarts her, which is what you want if she ever stops answering
pkill -f '[.]symphony/symphony.py'
for _ in $(seq 10); do pgrep -f '[.]symphony/symphony.py' >/dev/null || break; sleep 0.5; done

[ -f "$S/log.txt" ] && mv -f "$S/log.txt" "$S/log.old.txt"
exec >"$S/log.txt" 2>&1
echo "Started $(date '+%A %-I:%M:%S %p')"

for try in 1 2 3 4 5; do
  # Ollama runs the language model. Start it if it is not already running.
  if ! ollama list >/dev/null 2>&1; then
    nohup ollama serve >"$HOME/ollama.log" 2>&1 &
    for _ in $(seq 120); do ollama list >/dev/null 2>&1 && break; sleep 1; done
  fi
  "$HOME/.openjarvis/.venv/bin/python" "$S/symphony.py"
  code=$?
  # 0 means you turned her off. 130 and 143 mean setup or a new start closed her.
  # Ending with 77 tells keeper.ps1 not to start her again.
  case $code in 0|130|143) exit 77 ;; esac
  echo "  (she stopped with code $code, try $try of 5)"
  sleep $((try * 5))
done
exit 1
