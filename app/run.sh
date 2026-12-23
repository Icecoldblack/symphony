# Started hidden by Hey-Symphony.bat. Everything she prints goes to log.txt.
export PATH="$HOME/.local/bin:$PATH" PYTHONSAFEPATH=1 PYTHONUNBUFFERED=1
exec >"$HOME/.symphony/log.txt" 2>&1

# Ollama runs the language model. Start it if it is not already running.
if ! ollama list >/dev/null 2>&1; then
  nohup ollama serve >"$HOME/ollama.log" 2>&1 &
  for _ in $(seq 60); do ollama list >/dev/null 2>&1 && break; sleep 1; done
fi
exec "$HOME/.openjarvis/.venv/bin/python" "$HOME/.symphony/symphony.py"
