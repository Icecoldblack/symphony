# How it works

[Back to the main page](../README.md)

```mermaid
flowchart LR
    mic([Microphone]) --> wake[Wake word]
    wake --> id[Voice ID]
    id --> stt[Speech to text]
    key(["Ctrl + Alt + Y"]) --> stt
    stt --> cmd{Direct command?}
    cmd -- yes --> do[Do it on Windows]
    cmd -- needs live facts --> web[Web search]
    cmd -- no --> llm[Language model]
    web --> llm
    do --> tts[Her voice]
    llm --> tts
    tts --> out([Speakers and island])
```

Everything except the island runs in Linux through [WSL](https://learn.microsoft.com/windows/wsl/about). The parts I found most interesting:

* **A custom wake word.** No ready made model listens for "Hey Symphony", so this one is trained from
  scratch in NumPy using 904 computer voices. The first version was fooled by background talk, so I
  trained it again on the sounds that fooled it. See [training](../training).
* **Voice ID.** Two speaker models are combined, because together they make fewer mistakes. You say the
  phrase 10 times, echo is added to copies of it so she also knows you from across the room, and the
  cutoff is fitted to your voice.
* **Fast answers.** Commands are matched by rules and never wait for the language model. For music and volume she looks at which
  words are there, in any order, so "make it a bit louder" works without anyone listing it. Longer answers
  are spoken one sentence at a time while the rest is still being written.
* **Ignoring the laptop's own sound.** A small Windows program sends her what the speakers are playing. She compares how loud 12
  pitches are over time with what the microphone heard, and if they match, it wasn't you. In a test with 24 made up songs she
  ignored all 24, and she still heard a person who was clearly louder than the song 23 out of 24 times.
* **The island.** It is a WPF window written in C# inside a PowerShell script, so nothing has to be
  compiled or installed on Windows. If it cannot run, a simpler popup takes over.

![The island in four states: greeting, thinking, answering, and a longer answer](island.png)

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
| `REC seconds`, `REC off` | Show or hide the red recording dot and its timer |
| `SHORTCUT hold key name` | Ask Windows for the keyboard shortcut |

The island answers with `TALK` when the shortcut is pressed, `STOP` when the red dot is clicked, and `SHORTCUT taken` if another app
already has those keys. If the X is clicked, it closes with exit code 10 and Symphony turns off too.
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

## Project layout

```
app/         the assistant, which runs in Linux
windows/     the island, the simple popup and the start file
installer/   builds the single setup file
training/    how the wake word model is made
tests/       run with: python -m pytest tests
```

The tests need `numpy`, `httpx`, `pyopen-wakeword`, `icalendar`, `recurring-ical-events` and `pytest`, and run on Linux or WSL. They use a pretend Spotify and a pretend Windows.
