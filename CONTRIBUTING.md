# Contributing to Symphony

Thanks for wanting to help. Bug reports, fixes and new features are all welcome, and so are small ones like a
typo or a clearer sentence.

I review every pull request myself before anything is merged, so give me a few days to get to yours.

## Report a bug or suggest something

[Open an issue](https://github.com/Icecoldblack/symphony/issues). For a bug, tell me:

* what you said or did, what you expected, and what happened
* your version of Windows
* the last lines of her log, from `wsl --cd ~ tail -n 20 .symphony/log.txt`

The log has the things you said to her in it, so read it and take out anything private first. Never post
`spotify.json`, `voiceprint.json` or `calendar.json`.

## Make a change

For anything big, open an issue first so we can agree on it before you spend time on it.

1. Click **Fork** at the top of the repo, then clone your copy. Work in Linux or WSL.
2. Make a branch: `git checkout -b my-change`
3. Install what the tests need and run them:

   ```bash
   pip install numpy httpx pyopen-wakeword icalendar recurring-ical-events pytest
   python -m pytest tests
   ```

4. Make your change, and add a test if it changes what she does.
5. Push your branch and open a pull request that says what you changed, why, and how you tried it.

One test, `test_setup_file_is_up_to_date`, will fail if you changed anything in `app/`, `windows/` or `installer/`.
That is expected. **Please leave `Setup-Symphony.bat` out of your pull request.** All the code is packed inside it, which
makes it hard to review, so I rebuild it myself after merging.

To try your change for real, run `python installer/build.py`, run the setup file it makes, and then undo the change
to that file with `git checkout Setup-Symphony.bat` before you commit.

## What I look for

* **Simple code.** Clear names, short methods, and comments that say why.
* **Private by default.** Nothing gets sent online unless the feature needs it, and the [privacy page](docs/privacy.md) has to say so.
* **Safe commands.** She can't delete files, close apps or shut down the computer, and I want to keep it that way.
  Nothing from a web page should ever be able to run a command.
* **Free to use.** No feature should need a paid AI service.
* **No secrets.** Check that you didn't commit a key, a password or your own voiceprint.

## Where things are

| To change | Look in |
| --- | --- |
| What she can do | `app/skills.py` |
| Her personality and fixed lines | `app/phrases.py` |
| How people ask for music and volume | `app/wording.py`, `app/spotify.py` |
| Coding projects | `app/projects.py` |
| Routines and memory | `app/routines.py`, `app/memory.py` |
| Meeting notes | `app/meetings.py`, `windows/listen.ps1` |
| Google Calendar | `app/agenda.py`, `app/planner.py` |
| Ignoring music and turning it down | `app/laptop.py`, `windows/listen.ps1` |
| Hearing and voice | `app/wakeword.py`, `app/voiceid.py`, `app/speech.py` |
| The popup | `windows/popup.ps1` |
| Keyboard shortcut | `app/shortcut.py`, `windows/popup.ps1` |
| The setup | `installer/` |

## Ideas to work on

* Letting you interrupt her while she talks
* A heads up before something on your calendar starts
* Reminders that repeat, like every Monday
* Understanding commands that are worded in unusual ways, without slowing her down
* Celsius for the weather
* Wake word tests with real voices, since mine were computer voices

By opening a pull request, you agree that your work is shared under the same [MIT license](LICENSE) as the rest of
the project.
