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
not work on a Mac. New to WSL? The [setup guide](#setup) starts from zero.

## What she can do

| Say | What happens |
| --- | --- |
| "Open VS Code and Spotify" | Opens any installed app or common website |
| "Play Off the Wall by Michael Jackson" | Plays that song on Spotify (needs Premium) |
| "Pause the music", "Set the volume to 40" | Controls sound and media |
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
| "See ya" | Hides her until next time |
| "Shut down" | Turns her off |

## How it works

```mermaid
flowchart LR
    mic([Microphone]) --> wake[Wake word]
    wake --> id[Voice ID]
    id --> stt[Speech to text]
    key([Ctrl + Alt + Y]) --> stt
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
  trained it again on the sounds that fooled it. See [training](training).
* **Voice ID.** Two speaker models are combined, because together they make fewer mistakes. You say the
  phrase 10 times, echo is added to copies of it so she also knows you from across the room, and the
  cutoff is fitted to your voice.
* **Fast answers.** Commands are matched by rules and never wait for the language model. Longer answers
  are spoken one sentence at a time while the rest is still being written.
* **The island.** It is a WPF window written in C# inside a PowerShell script, so nothing has to be
  compiled or installed on Windows. If it cannot run, a simpler popup takes over.

![The island in four states: greeting, thinking, answering, and a longer answer](docs/island.png)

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

## Setup

### What you need

* Windows 11, or Windows 10 build 19044 or newer. To check, press Win + R, type `winver` and press Enter.
* 16 GB of memory or more, and about 20 GB of free space.
* A microphone and speakers.
* Optional: Spotify Premium, if you want her to play songs you ask for.

### Step 1: Turn on WSL

Skip this if you already have Ubuntu or Debian in WSL.

1. Click Start, type `PowerShell`, right click it and choose **Run as administrator**.
2. Run this, then restart your computer:

   ```powershell
   wsl --install -d Ubuntu
   ```

3. Open **Ubuntu** from the Start menu. It asks you to make up a Linux username and password. The password
   stays invisible while you type. Remember it, because Symphony's setup asks for it once.

To check that it worked, run this in PowerShell. Your Ubuntu should be listed with a 2 under VERSION:

```powershell
wsl --list --verbose
```

If it says 1, run `wsl --set-version Ubuntu 2`.

### Step 2: Install Symphony

1. Download [Setup-Symphony.bat](https://github.com/Icecoldblack/symphony/raw/main/Setup-Symphony.bat). If the
   browser shows it as text, right click the page and save it as `Setup-Symphony.bat`.
2. Double click it. Windows may warn you because it is a script from the internet. You can read all of it in
   Notepad first.
3. Type your **Linux** password if it asks. The first install downloads several GB, so give it time.
4. Answer the questions about your name and city. She uses them to talk to you and to check the weather.
5. When the menu shows, type a number:

   | Type | To |
   | --- | --- |
   | 1 | Teach her your voice. Without this she answers to anyone. |
   | 2 | Connect Spotify (see step 3 first) |
   | 3 | Do both |
   | 4 | Test your microphone and speakers |
   | 5 | Change your name or city |
   | 6 | Connect Google Calendar (see step 4) |
   | 7 | Change the [keyboard shortcut](#keyboard-shortcut) |

She starts when setup is done. Give her about a minute. When the island drops down and says "I'm up", say "Hey Symphony".

### Step 3: Connect Spotify (optional)

1. Sign in at [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard) and choose **Create app**.
   Any name is fine.
2. For the redirect address, enter exactly `http://127.0.0.1:8898/callback`. Tick **Web API** and save.
3. Copy the **Client ID**. You do not need the Client Secret, so keep that to yourself.
4. Run `Setup-Symphony.bat` again, type 2 and paste the Client ID.

### Step 4: Connect Google Calendar (optional)

There are two parts, and neither one needs your password. You can do just the first.

**So she can read it:** your calendar's private link, which only allows reading.

1. Run `Setup-Symphony.bat` and type 6. Your browser opens Google Calendar's settings.
2. On the left, under **Settings for my calendars**, click your calendar.
3. Scroll to **Secret address in iCal format**, copy it, and paste it into the setup window.

Anyone who has that link can read your calendar, so treat it like a password. If it ever leaks, press **Reset** next to it
in the same place. Some schools and jobs turn this link off. New events can take a few minutes to show up.

**So she can add things:** answer `y` when setup asks. It copies a [small script](app/calendar_script.gs) for you and walks
you through putting it in your own Google account at [script.google.com](https://script.google.com). The script can add events and
remove ones it added, and nothing else. If you skip this, she opens Google Calendar with everything filled in and you
press Save.

Google will warn you that the script isn't verified, because you just made it yourself, and it asks for access to your
whole calendar because this kind of script has no smaller option. You can [read the script](app/calendar_script.gs) first. To turn it off,
delete it in your Google account.

### Step 5: Start her with Windows (optional)

Press Win + R, type `shell:startup` and press Enter. Copy the **Hey Symphony** shortcut from your desktop into that folder.

From then on she works like any other background app: she starts hidden when you sign in, reconnects after sleep, and a
small keeper starts her again within a minute or so if Linux restarts or something crashes.

To start her by hand, double click **Hey Symphony** on your desktop. Clicking the X or saying "shut down" turns
her off until you start her again. Do that before `wsl --shutdown`, or she will start Linux again. She can't hear you while the
laptop is asleep.

### If something goes wrong

| Problem | Try this |
| --- | --- |
| `wsl --install` only shows a help page | WSL is already there. Run `wsl --install -d Ubuntu`. |
| The Ubuntu download is stuck at 0% | Run `wsl --install --web-download -d Ubuntu` |
| She does not hear you | Run setup and type 4. In Windows Settings, open Privacy and security, then Microphone, and let desktop apps use it. |
| Still no sound | Run `wsl --update`, then `wsl --shutdown`, and start her again |
| She hears you but does not answer | Run setup and type 1 to teach her your voice again, somewhere quiet |
| She stops answering, or didn't wake up with Windows | Double click **Hey Symphony** on your desktop. It restarts her. |
| Something else | Run the command below to see her log. Setup also saves `symphony-log.txt` next to the setup file. |

```powershell
wsl --cd ~ tail -n 20 .symphony/log.txt
```

### Update or remove

Running a newer setup file updates her and keeps your name, voice, Spotify, calendar, memory and routines.

To remove her, delete the **Hey Symphony** shortcut from your desktop and Startup folder, then run
`wsl --cd ~ rm -r .symphony` in PowerShell. That also deletes your voiceprint, memory, Spotify sign in and calendar link.
OpenJarvis and Ollama stay installed.

### Has this been tested?

She runs on my laptop, which was set up in smaller steps. The full install from an empty computer has only been
tested with stand ins for the big downloads. If you try it, please
[open an issue](https://github.com/Icecoldblack/symphony/issues) and tell me how it went.

## Make it yours

Run setup again and type 5 to change your name or city. For her voice or the speech model, change
[app/settings.py](app/settings.py), build a new setup file with `python installer/build.py`, and run it. Her personality and fixed lines are in [app/phrases.py](app/phrases.py).

## Keyboard shortcut

Press **Ctrl + Alt + Y** in any app and start talking. You don't have to say her name. It's handy in loud rooms, where she misses
"Hey Symphony" more often.

* It skips the voice check, since whoever presses it is already at your laptop.
* During a meeting recording it only reminds you that she is recording.
* To change it or turn it off, run setup and type 7. If another app already uses the same keys, she tells you.
* Shift + ` works too, but then you can't type ~ in any app while she is on.
* The simpler popup, which only shows up if the island can't run, doesn't have the shortcut.

## Routines

She starts with "work mode" and "study mode". Make or change one by voice:

> When I say game time, open Discord, set the volume to 60 and play Kendrick Lamar.

You can also ask "what routines do I have", "what does work mode do" or "delete work mode".

## Google Calendar

Once it is [connected](#step-4-connect-google-calendar-optional), you can ask about it:

* "What do I have today?" or "What does my week look like?"
* "Am I free Friday at 3?"
* "What's my next meeting?"
* "When is my exam?"
* "Good morning" or "Give me my brief" for the date, the weather and your day. After 8 PM it covers tomorrow.

And add to it, in whatever words come out:

* "Remind me to pick up the dog on Thursday at 5"
* "Add gym to my calendar on Friday at 6 PM"
* "I have to call the bank tomorrow, can you remind me?"
* "Undo that", within two minutes, takes it back off

If you leave out the day, she asks. If you leave out the time, reminders go off at 9 AM and she tells you so. "Remind me in
20 minutes to check the oven" is spoken by her instead, so she has to be on. She can't make repeating events yet.

## Meeting notes

Say "record this meeting", or give it a name: "start recording, call it ColorStack meeting". If you don't, she uses the name of
what is on your calendar. She hears your microphone and what the laptop is playing, so people on a call are included.

* The island shrinks to a red dot and a timer the whole time. If she can't show the dot, she won't record.
* She stays quiet in the background and answers nothing else until it is over. Timers show up without a sound.
* Click the red dot, or say "Hey Symphony, stop recording", to end it. She also stops after 20 minutes without talking, or after 4 hours.
* The notes go in **Downloads, Symphony Notes**: a summary and to dos on top, then the transcript with times.
* Then say "open my meeting notes" or "what was my last meeting about".
* "Delete the recording" stops it and throws the notes away.

The sound is turned into text in pieces while you talk and is never saved. Everything happens on the laptop, so nothing is
uploaded, unless your Downloads folder syncs to a cloud. The summary comes from a small model and can take several
minutes after a long meeting. Words, names and who said what can be wrong, so check anything important.

**Tell everyone before you record.** Many places require it, and schools and jobs can have their own rules.

## Memory

Say "remember that my locker is 212", "what do you remember", "forget about my locker" or
"forget everything". She keeps up to 40 things and refuses passwords and card numbers.

## Privacy

* Sound is never saved. What you say to her is turned into text on the laptop and written to `log.txt` there.
  The log is replaced each time she starts.
* Your name, city, voiceprint, routines, Spotify sign in and what you ask her to remember stay in `~/.symphony` and are ignored by git.
* Windows only tells her when the keyboard shortcut is pressed. She never sees anything else you type.
* Your calendar links stay in `~/.symphony` too. Event names are never sent to a web search or given to the language
  model, since anyone can write anything in an invite.
* These things do go online: reading and adding to your calendar, web searches, song and video searches, and the place you ask the weather for.

## Limits

* The language model is small and runs without a graphics card, so answers to open questions can take 10 seconds
  or more. It can be wrong, and it is weak at hard math and long tasks.
* She checks your voice only on "Hey Symphony", not on what comes after it or when you use the keyboard shortcut.
* She can add to your calendar but not edit or delete things you made, and she cannot see your files or email.

## Project layout

```
app/         the assistant, which runs in Linux
windows/     the island, the simple popup and the start file
installer/   builds the single setup file
training/    how the wake word model is made
tests/       run with: python -m pytest tests
```

The tests need `numpy`, `httpx`, `pyopen-wakeword`, `icalendar`, `recurring-ical-events` and `pytest`, and run on Linux or WSL. They use a pretend Spotify and a pretend Windows.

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
