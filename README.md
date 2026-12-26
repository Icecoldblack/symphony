# Symphony

![An animated desktop. After "Hey Symphony" the island drops down. "Work mode" opens an editor and a browser, sets the volume and starts music. "Remind me to pick up the dog on Friday at 5" puts an event in Google Calendar, and "What do I have on Friday?" reads the day back.](docs/demo.gif)

*The white bubbles are what I say. This is an animation, not a screen recording: the island is drawn by its real code, and the desktop, calendar and events around it are illustrated.*

A voice assistant for Windows that runs on my own laptop. I say "Hey Symphony", she checks that it is
my voice, and a small black island drops down at the top of the screen to answer. In a loud room, or when I don't want
to say her name, I press Ctrl + Alt + Y instead.

The AI is free to use, with no subscription and no API key. The language model, speech to text, voice ID
and her voice all run on the laptop's CPU, with no graphics card needed.

She can also read your Google Calendar and add to it, so "remind me to pick up the dog on Thursday at 5" ends up on
your phone.

**Works on Windows 10 and 11 through WSL**, which is Microsoft's free way to run Linux inside Windows. It does
not work on a Mac. New to WSL? The [setup guide](docs/setup.md) starts from zero.

## Guides

| Page | What's in it |
| --- | --- |
| [Setup](docs/setup.md) | Installing her, step by step, with Spotify and Google Calendar |
| [How to use her](docs/how-to.md) | The shortcut, routines, calendar, meeting notes, memory and changing how she acts |
| [Help](docs/help.md) | Fixing problems, updating and removing her |
| [How it works](docs/how-it-works.md) | The wake word, voice ID, the island, test results and project layout |
| [Privacy and limits](docs/privacy.md) | What stays on your laptop, what goes online and what she can't do |
| [Contributing](CONTRIBUTING.md) | Running the tests, sending a pull request and ideas to work on |

## What she can do

| Say | What happens |
| --- | --- |
| "Open VS Code and Spotify" | Opens any installed app or common website |
| "Open the CampusMaps project" | Opens that folder in VS Code |
| "Play music" or "Play my gym playlist" | Carries on with your music, or plays your playlist |
| "Play Off the Wall by Michael Jackson" | Plays that song on Spotify (needs Premium) |
| "Pause the music", "Turn it up a little", "Volume 40" | Controls sound and media |
| "Set a 10 minute timer" | Chimes and tells you when it is done |
| "Do I need a jacket?" | Checks the forecast |
| "Good morning" or "Give me my brief" | Tells you the date, the weather and what is on your calendar |
| "What do I have tomorrow?", "Am I free Friday at 3?" | Checks your Google Calendar |
| "Remind me to pick up the dog on Thursday at 5" | Adds it to your Google Calendar |
| "Open Discord, set the volume to 40 and play Drake" | Does all three |
| "Record this meeting" | Writes down who said what, and sums it up when you say "stop recording" |
| "Work mode" | Runs a routine, and you can make your own by voice |
| "Remember my exam is on the 14th" | Keeps it, so you can ask about it weeks later |
| "Look up the best laptops for college" | Searches the web and sums it up |
| "Explain recursion to me" | Asks the language model, and you can follow up |
| Ctrl + Alt + Y | Wakes her up without saying her name |
| "See ya" | Hides her until next time |
| "Shut down" | Turns her off |

## Quick start

You need Windows 10 or 11, 16 GB of memory or more, about 20 GB of free space, and a microphone.

1. Turn on WSL: open PowerShell as administrator, run `wsl --install -d Ubuntu`, and restart. Then open **Ubuntu** and make up a
   username and password.
2. Download [Setup-Symphony.bat](https://github.com/Icecoldblack/symphony/raw/main/Setup-Symphony.bat) and double click it.
3. At the menu, type 1 to teach her your voice. When the island says "I'm up", say "Hey Symphony".

The [setup guide](docs/setup.md) explains every step.

## Privacy

Sound is never saved, and what you say is turned into text on the laptop. Web searches, weather, music and your calendar do go
online. See [privacy and limits](docs/privacy.md) for the details.

## Contributing

Pull requests are welcome. [CONTRIBUTING.md](CONTRIBUTING.md) explains how to run the tests, what I look for, and has a
list of ideas to work on.

## Credits

Symphony stands on a lot of open source work, mainly [OpenJarvis](https://github.com/open-jarvis/OpenJarvis),
[Ollama](https://github.com/ollama/ollama), [openWakeWord](https://github.com/dscripka/openWakeWord),
[faster-whisper](https://github.com/SYSTRAN/faster-whisper), [Piper](https://github.com/OHF-Voice/piper1-gpl) and
[sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx). Her voice is
[Jenny (Dioco)](https://github.com/dioco-group/jenny-tts-dataset). The full list with licenses is in
[THIRD_PARTY.md](THIRD_PARTY.md).

My own code is under the [MIT license](LICENSE).
