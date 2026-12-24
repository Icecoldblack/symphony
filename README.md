# Symphony

A voice assistant for Windows that runs on my own laptop. I say "Hey Symphony", she checks that it is
my voice, and a small black island drops down at the top of the screen to answer.

There is no subscription and no API key for the AI. The language model, speech to text, voice ID and
her voice all run on the laptop's CPU, with no graphics card needed.

![The island in four states: greeting, thinking, answering, and a longer answer](docs/island.png)

*Rendered from the popup's real drawing code.*

## What she can do

| Say | What happens |
| --- | --- |
| "Open VS Code and Spotify" | Opens any installed app or common website |
| "Play Off the Wall by Michael Jackson" | Plays that song on Spotify (needs Premium) |
| "Pause the music", "Set the volume to 40" | Controls sound and media |
| "Set a 10 minute timer" | Chimes and tells you when it is done |
| "Do I need a jacket?" | Checks the forecast |
| "Open Discord, set the volume to 40 and play Drake" | Does all three |
| "Work mode" | Runs a routine, and you can make your own by voice |
| "Remember my exam is on the 14th" | Keeps it, so you can ask about it weeks later |
| "Look up the best laptops for college" | Searches the web and sums it up |
| "Explain recursion to me" | Asks the language model, and you can follow up |
| "See ya" | Hides her until next time |
| "Shut down" | Turns her off |

## How it works

```mermaid
flowchart LR
    mic([Microphone]) --> wake[Wake word]
    wake --> id[Voice ID]
    id --> stt[Speech to text]
    stt --> cmd{Direct command?}
    cmd -- yes --> do[Do it on Windows]
    cmd -- needs live facts --> web[Web search]
    cmd -- no --> llm[Language model]
    web --> llm
    do --> tts[Her voice]
    llm --> tts
    tts --> out([Speakers and island])
```

Everything except the island runs in Linux through WSL. The parts I found most interesting:

* **A custom wake word.** No ready made model listens for "Hey Symphony", so this one is trained from
  scratch in NumPy using 904 computer voices. The first version was fooled by background talk, so I
  trained it again on the sounds that fooled it. See [training](training).
* **Voice ID.** Two speaker models are combined, because together they make fewer mistakes. You say the
  phrase 10 times, echo is added to copies of it so she also knows you from across the room, and the
  cutoff is fitted to your voice.
* **Fast answers.** Commands are matched by rules and never wait for the language model. Longer answers
  are spoken one sentence at a time while the rest is still being written.
* **The island.** It is a WPF window written in C# inside a PowerShell script, so nothing has to be
  compiled or installed on Windows. If it cannot run, a simpler popup takes over.

<details>
<summary>The commands the listener sends to the island</summary>

One line of text per command, sent through a pipe:

| Command | Meaning |
| --- | --- |
| `READY` | She is awake and listening for her name |
| `SHOW`, `HIDE`, `CLEAR` | Open, close or empty the island |
| `YOU text` | What you said |
| `SAY text` | Add a sentence of her answer |
| `STATUS text` | Listening, thinking or speaking |
| `LEVEL number` | How loud the sound is, which moves the dots |
| `KEYS code times` | Press a media key |

If the X is clicked, the island closes with exit code 10 and Symphony turns off too.
</details>

## How well it works

**Wake word**, tested on 124 computer voices that were not used in training:

| Test | She woke up | Goal |
| --- | --- | --- |
| "Hey Symphony", no talk or music behind it | 98% | High |
| Light talking or music behind it | 84% | High |
| Loud talking or music behind it | 49% | High |
| Similar phrases, like "Hey sympathy" | 15% | Low |
| Other sentences | 1% | Low |
| 24 minutes of only talking and music | 3 times | Low |

**Voice ID**, also with computer voices, at a cutoff of 0.40: it accepted the right person 94% of the
time in a quiet room, 83% from far away and 69% with other people talking. It also let in 16% of
strangers. Treat it as a convenience, not a lock.

These are not tests with real people, so expect different numbers in real life.

## Install

You need Windows 10 or 11, WSL2 with Ubuntu or Debian, about 20 GB free, and 16 GB of memory or more.

1. If you don't have WSL yet, open PowerShell as administrator, run `wsl --install -d Ubuntu`, restart, and
   pick a Linux username and password.
2. Download [Setup-Symphony.bat](https://github.com/Icecoldblack/symphony/raw/main/Setup-Symphony.bat) and double
   click it. Windows may warn you because it is a script from the internet. You can read all of it in a text
   editor first. The first install downloads several GB.
3. It asks for your name and city, so she knows what to call you and where to check the weather.
4. When the menu shows, type 1 to teach her your voice, 2 to connect Spotify, or 3 for both. You can skip both, but
   then she answers to anyone. Spotify needs Premium and your own free Client ID from
   [developer.spotify.com](https://developer.spotify.com/dashboard), with `http://127.0.0.1:8898/callback` as the
   redirect address.
5. To start her with Windows, press Win + R, type `shell:startup`, and copy `Hey-Symphony.bat` from
   your desktop into that folder.

Running setup again updates her and keeps your name, voice, Spotify sign in, memory and routines.

The full install from an empty computer has only been tested with stand ins for the big downloads.
The version on my laptop was installed in smaller steps.

## Make it yours

Run setup again and type 5 to change your name or city. For her voice or the speech model, change
[app/settings.py](app/settings.py), build a new setup file with `python installer/build.py`, and run it. Her personality and fixed lines are in [app/phrases.py](app/phrases.py).

## Routines and memory

She starts with "work mode" and "study mode". Make or change one by voice:

> When I say game time, open Discord, set the volume to 60 and play Kendrick Lamar.

You can also ask "what routines do I have", "what does work mode do" or "delete work mode".

For memory, say "remember that my locker is 212", "what do you remember", "forget about my locker" or
"forget everything". She keeps up to 40 things and refuses passwords and card numbers.

## Privacy

* Recordings are never saved. What you say is turned into text on the laptop and written to `log.txt` there.
  The log is replaced each time she starts.
* Your name, city, voiceprint, routines, Spotify sign in and what you ask her to remember stay in `~/.symphony` and are ignored by git.
* These things do go online: web searches, song and video searches, and the place you ask the weather for.

## Limits

* The language model is small and runs without a graphics card, so answers to open questions can take 10 seconds
  or more. It can be wrong, and it is weak at hard math and long tasks.
* She checks your voice only on "Hey Symphony", not on what comes after it.
* She cannot see your files, email or calendar.

## Project layout

```
app/         the assistant, which runs in Linux
windows/     the island, the simple popup and the start file
installer/   builds the single setup file
training/    how the wake word model is made
tests/       run with: python -m pytest tests
```

The tests need `numpy`, `httpx`, `pyopen-wakeword` and `pytest`, and run on Linux or WSL. They use a pretend Spotify and a pretend Windows.

## Credits

Symphony stands on a lot of open source work, mainly [OpenJarvis](https://github.com/open-jarvis/OpenJarvis),
[Ollama](https://github.com/ollama/ollama), [openWakeWord](https://github.com/dscripka/openWakeWord),
[faster-whisper](https://github.com/SYSTRAN/faster-whisper), [Piper](https://github.com/OHF-Voice/piper1-gpl) and
[sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx). Her voice is
[Jenny (Dioco)](https://github.com/dioco-group/jenny-tts-dataset). The full list with licenses is in
[THIRD_PARTY.md](THIRD_PARTY.md).

My own code is under the [MIT license](LICENSE).
