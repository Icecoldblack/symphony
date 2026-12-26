# Privacy and limits

[Back to the main page](../README.md)

## Privacy

* Sound is never saved. What you say to her is turned into text on the laptop and written to `log.txt` there.
  The log is replaced each time she starts.
* Your name, city, voiceprint, routines, Spotify sign in and what you ask her to remember stay in `~/.symphony` and are ignored by git.
* She also gets a copy of what the laptop is playing, to tell a song apart from you. The last half a minute of it stays in memory
  and is never saved, turned into text or sent anywhere. Only meeting notes, which you have to start, turn it into text.
* Windows only tells her when the keyboard shortcut is pressed. She never sees anything else you type.
* Your calendar links stay in `~/.symphony` too. Event names are never sent to a web search or given to the language
  model, since anyone can write anything in an invite.
* These things do go online: reading and adding to your calendar, web searches, song and video searches, and the place you ask the weather for.

## Limits

* The language model is small and runs without a graphics card, so answers to open questions can take 10 seconds
  or more. It can be wrong, and it is weak at hard math and long tasks.
* She checks your voice only on "Hey Symphony", not on what comes after it or when you use the keyboard shortcut.
* She can add to your calendar but not edit or delete things you made, and she cannot read your files or email. To open a
  project she only looks at the names of your folders.
