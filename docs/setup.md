# Setup

[Back to the main page](../README.md)

New to WSL? Start at step 1. If you already have Ubuntu or Debian in WSL, skip to step 2.

## What you need

* Windows 11, or Windows 10 build 19044 or newer. To check, press Win + R, type `winver` and press Enter.
* 16 GB of memory or more, and about 20 GB of free space.
* A microphone and speakers.
* Optional: Spotify Premium, if you want her to play songs you ask for.

## Step 1: Turn on WSL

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

## Step 2: Install Symphony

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
   | 2 | Connect Spotify, or sign in again (see step 3 first) |
   | 3 | Do both |
   | 4 | Test your microphone and speakers |
   | 5 | Change your name or city |
   | 6 | Connect Google Calendar (see step 4) |
   | 7 | Change the [keyboard shortcut](how-to.md#keyboard-shortcut) |

She starts when setup is done. Give her about a minute. When the island drops down and says "I'm up", say "Hey Symphony".

## Step 3: Connect Spotify (optional)

1. Sign in at [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard) and choose **Create app**.
   Any name is fine.
2. For the redirect address, enter exactly `http://127.0.0.1:8898/callback`. Tick **Web API** and save.
3. Copy the **Client ID**. You do not need the Client Secret, so keep that to yourself.
4. Run `Setup-Symphony.bat` again, type 2 and paste the Client ID.

## Step 4: Connect Google Calendar (optional)

There are two parts, and neither one needs your password. You can do just the first.

**So she can read it:** your calendar's private link, which only allows reading.

1. Run `Setup-Symphony.bat` and type 6. Your browser opens Google Calendar's settings.
2. On the left, under **Settings for my calendars**, click your calendar.
3. Scroll to **Secret address in iCal format**, copy it, and paste it into the setup window.

Anyone who has that link can read your calendar, so treat it like a password. If it ever leaks, press **Reset** next to it
in the same place. Some schools and jobs turn this link off. New events can take a few minutes to show up.

**So she can add things:** answer `y` when setup asks. It copies a [small script](../app/calendar_script.gs) for you and walks
you through putting it in your own Google account at [script.google.com](https://script.google.com). The script can add events and
remove ones it added, and nothing else. If you skip this, she opens Google Calendar with everything filled in and you
press Save.

Google will warn you that the script isn't verified, because you just made it yourself, and it asks for access to your
whole calendar because this kind of script has no smaller option. You can [read the script](../app/calendar_script.gs) first. To turn it off,
delete it in your Google account.

## Step 5: Start her with Windows (optional)

Press Win + R, type `shell:startup` and press Enter. Copy the **Hey Symphony** shortcut from your desktop into that folder.

From then on she works like any other background app: she starts hidden when you sign in, reconnects after sleep, and a
small keeper starts her again within a minute or so if Linux restarts or something crashes.

To start her by hand, double click **Hey Symphony** on your desktop. Clicking the X or saying "shut down" turns
her off until you start her again. Do that before `wsl --shutdown`, or she will start Linux again. She can't hear you while the
laptop is asleep.

Next, see [how to use her](how-to.md). If something isn't working, see [help](help.md).
