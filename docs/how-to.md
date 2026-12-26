# How to use her

[Back to the main page](../README.md)

* [Talk to her](#talk-to-her)
* [Keyboard shortcut](#keyboard-shortcut)
* [Music and volume](#music-and-volume)
* [Coding projects](#coding-projects)
* [Routines](#routines)
* [Google Calendar](#google-calendar)
* [Meeting notes](#meeting-notes)
* [Memory](#memory)
* [Make it yours](#make-it-yours)

## Talk to her

1. Say "Hey Symphony" and wait for the island, or say it all in one go: "Hey Symphony, what's the weather?"
2. After she answers, she listens for a few more seconds, so you can follow up without saying her name again.
3. Say "see ya" to hide her. She keeps listening for her name.
4. Say "shut down" or click the X to turn her off. To start her again, double click **Hey Symphony** on your desktop.

The [main page](../README.md#what-she-can-do) has a list of things to say.

## Keyboard shortcut

Press **Ctrl + Alt + Y** in any app and start talking. You don't have to say her name. It's handy in loud rooms, where she misses
"Hey Symphony" more often.

* It skips the voice check, since whoever presses it is already at your laptop.
* During a meeting recording it only reminds you that she is recording.
* To change it or turn it off, run setup, type 7 and pick a number. If another app already uses the same keys, she tells you.
* Shift + ` is one of the choices, but then you can't type ~ in any app while she is on.
* The simpler popup, which only shows up if the island can't run, doesn't have the shortcut.

## Music and volume

You don't need exact words. "Play music", "put something on" and "I want to listen to music" all go to Spotify and carry on with
what you had on last. If there is nothing to carry on with, she plays the last thing you asked her for.

* "Play Drake", "play something by Drake" or "put some Drake on"
* "Play my gym playlist", "playlist late night drives", "play my liked songs" or "what playlists do I have?"
* "Shuffle my gym playlist", "shuffle on" or "shuffle off"
* "Play some jazz" or "play music for studying" finds a public playlist
* "Change the song" or "I don't like this song" skips it, and "turn off the music" pauses it
* "Increase the volume", "make it louder", "it's too loud", "volume 50" or "turn it all the way up"

To see your own playlists she needs your permission. If you connected Spotify before this was added, run setup, type 2 and sign in once more.

While you talk to her, music and other apps get quieter, and they come back up when she is done. She also checks if a sound came out
of the laptop itself, so a song shouldn't wake her up or be taken for a question. This only works for sound from this laptop, not
for a TV or a phone.

## Coding projects

"Open CampusMaps" opens that folder in VS Code. You can also say "open the CampusMaps project" or "let's work on CampusMaps", and
part of the name is enough. If more than one fits, she asks which one.

She looks at the folders in your Windows home folder, Desktop, Documents and the usual places for code, like `source/repos` and
`IdeaProjects`. To add a place, change `PROJECT_PLACES` in [app/settings.py](../app/settings.py). If an app or website has the same name, that opens
first, so add the word "project".

## Routines

She starts with "work mode" and "study mode". Make or change one by voice:

> When I say game time, open Discord, set the volume to 60 and play Kendrick Lamar.

You can also ask "what routines do I have", "what does work mode do" or "delete work mode".

## Google Calendar

Once it is [connected](setup.md#step-4-connect-google-calendar-optional), you can ask about it:

* "What do I have today?" or "What does my week look like?"
* "Am I free Friday at 3?"
* "What's my next meeting?"
* "When is my exam?"
* "What's happening tomorrow?" or just "Calendar"
* "Good morning" or "Give me my brief" for the date, the weather and your day. After 8 PM it covers tomorrow.

And add to it, in whatever words come out:

* "Remind me to pick up the dog on Thursday at 5"
* "Add gym to my calendar on Friday at 6 PM"
* "I have to call the bank tomorrow, can you remind me?"
* "Undo that", within two minutes, takes it back off

If you leave out the day, she asks. If you leave out the time, reminders go off at 9 AM and she tells you so. "Remind me in
20 minutes to check the oven" is spoken by her instead, so she has to be on. She can't make repeating events yet, and she
can't change or delete things on your calendar. If you ask, she opens it so you can.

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

## Make it yours

Run setup again and type 5 to change your name or city. For her voice or the speech model, change
[app/settings.py](../app/settings.py), build a new setup file with `python installer/build.py`, and run it. Her personality and fixed lines are in [app/phrases.py](../app/phrases.py).
