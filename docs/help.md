# Help

[Back to the main page](../README.md)

## If something goes wrong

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

## Update or remove

Running a newer setup file updates her and keeps your name, voice, Spotify, calendar, memory and routines.

To remove her, delete the **Hey Symphony** shortcut from your desktop and Startup folder, then run
`wsl --cd ~ rm -r .symphony` in PowerShell. That also deletes your voiceprint, memory, Spotify sign in and calendar link.
OpenJarvis and Ollama stay installed.

## Has this been tested?

She runs on my laptop, which was set up in smaller steps. The full install from an empty computer has only been
tested with stand ins for the big downloads. If you try it, please
[open an issue](https://github.com/Icecoldblack/symphony/issues) and tell me how it went.
