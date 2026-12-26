"""Say "Hey Symphony", or press the shortcut, and talk. This is the main program that ties everything together.

The loop is simple:
  1. Listen for the wake phrase or the keyboard shortcut.
  2. Check that it is the owner's voice. The shortcut skips this.
  3. Record the request and turn it into text.
  4. If it is a command, do it. If it needs live facts, search the web. Otherwise ask the model.
  5. Say the answer, then wait a few seconds for a follow up.
"""
import collections
import fcntl
import queue
import random
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))  # find our own files even in Python's safe mode

import numpy as np

import phrases
import shortcut
from audio import Mic, chime, loudness, record_request
from brain import Brain
from laptop import SAME_ASKED, Laptop
from popup import Popup
from settings import FOLLOW_UP_SECONDS, HOME, RATE
from skills import Skills
from speech import Ears, Speaker
from voiceid import WINDOW, VoiceID
from wakeword import Wake

READY = 'Listening for "Hey Symphony". Say "goodbye" to end a chat. Say "shut down" to turn it off.'
MUSIC_ON = ("Playing ", "Skipping", "It's already playing")  # answers that mean music is on now
ALMOST = 0.28  # a voice match above this, but under the cutoff, gets a second chance


def answer(said, brain, speaker, popup, skills):
    """Work out an answer and say it, one sentence at a time. Returns what she did, if it was a command."""
    sentences: queue.Queue = queue.Queue()

    def talk():  # runs beside the model, so she speaks while the rest is still being written
        while (s := sentences.get()) is not None:
            try:
                speaker.say(s)
            except Exception as e:
                print(f"\n  (could not speak: {e})", flush=True)

    talking = threading.Thread(target=talk, daemon=True)
    talking.start()

    def emit(s):
        print(s, end=" ", flush=True)
        popup.send("STATUS", "Speaking")
        popup.send("SAY", s)
        sentences.put(s)

    print("Symphony: ", end="", flush=True)
    done = None
    started = time.time()
    skills.tell = emit  # so a routine can say something before it is finished
    try:
        done = skills.handle(said)
        search_for = None if done or skills.memory.knows(said) else skills.needs_web(said)
        if done:
            emit(done)
        elif search_for:
            emit("Let me check.")
            popup.send("STATUS", "Searching the web...")
            facts = skills.search(search_for)
            if facts:
                brain.reply(said, emit, facts)
            else:
                emit("I couldn't get any results from the web.")
        else:
            brain.reply(said, emit)
    except Exception as e:
        emit("Sorry, something went wrong.")
        print(f"\n  ({type(e).__name__}: {e})")
    print(f"\n  (took {time.time() - started:.1f} seconds)", end="", flush=True)
    sentences.put(None)
    talking.join()
    print(flush=True)
    return done


def announce_timer(text, speaker, popup):
    print(f"\n{text}", flush=True)
    popup.show(text, "Timer")
    for _ in range(3):
        chime()
        time.sleep(0.35)
    speaker.say(text)
    time.sleep(2)
    popup.send("HIDE")


def chat(mic, room_noise, ears, brain, speaker, popup, skills, laptop=None) -> bool:
    """One conversation. Returns False when she was told to shut down."""
    not_you = 0
    while (sound := record_request(mic, room_noise, FOLLOW_UP_SECONDS, popup)) is not None:
        # Without this she would answer the words of a song
        if laptop and laptop.made(sound, SAME_ASKED):
            not_you += 1
            if not_you == 2:
                break  # it keeps playing, so stop listening
            continue
        not_you = 0
        popup.send("STATUS", "Thinking...")
        said = ears.text(sound)
        if not said:
            popup.send("STATUS", "Listening...")
            mic.flush()
            continue
        print(f"You:    {said}", flush=True)
        popup.send("YOU", said)
        if phrases.is_shutdown(said):
            speaker.say(random.choice(phrases.SHUTDOWNS))
            return False
        if phrases.is_goodbye(said) and not skills.meetings.ends(said):
            bye = random.choice(phrases.GOODBYES)
            popup.send("SAY", bye)
            speaker.say(bye)
            break
        done = answer(said, brain, speaker, popup, skills)
        if skills.meetings.on:
            break  # a meeting is being recorded now, so stop listening for more
        if done and done.startswith(MUSIC_ON):
            break  # let the music play instead of listening over it
        time.sleep(0.3)  # let the speakers go quiet
        mic.flush()      # so she does not hear herself
        popup.send("STATUS", "Listening for a follow up...")
        print("  (listening for a follow up)", flush=True)
    return True


def quiet_stop(mic, room_noise, ears, skills, voice, heard):
    """During a meeting she stays in the background. The only thing she reacts to is being told to stop."""
    if voice and voice.score(heard) < voice.limit - 0.08:
        return
    sound = record_request(mic, room_noise, 4)
    said = ears.text(sound) if sound else ""
    if said and skills.meetings.on and skills.meetings.is_stop(said):
        print(f"You:    {said}", flush=True)
        skills.meetings.notices.append(skills.meetings.stop())


def check():
    """Used by the installer to test the speakers and microphone."""
    print("Playing a test. You should hear a voice.", flush=True)
    Speaker().say("Hey, it's Symphony. If you can hear me, the speakers work.")
    print("Now say anything for 5 seconds...", flush=True)
    mic, peak, got = Mic(), 0.0, 0
    end = time.time() + 6
    while time.time() < end:
        try:
            peak = max(peak, loudness(mic.q.get(timeout=1)))
            got += 1
        except queue.Empty:
            pass
    print(f"Microphone: {got} pieces of audio, loudest level {peak:.0f}")
    if not got:
        print("PROBLEM: no microphone audio reached Linux. Try 'wsl --update' in PowerShell, then restart.")
    elif peak < 250:
        print("PROBLEM: the microphone is silent or very quiet. In Windows Settings, Privacy and security,")
        print("Microphone, turn on 'Let desktop apps access your microphone', and check the input volume.")
    else:
        print("Microphone works.")
    return 0 if peak >= 250 else 1


def main():
    if "--check" in sys.argv:
        return check()
    lock = open(HOME / "lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)  # only one Symphony at a time
    except OSError:
        print("Symphony is already running. Just say Hey Symphony.")
        return 0

    popup = Popup()
    print("Waking Symphony up. This takes a little while...", flush=True)
    skills, voice = Skills(popup), VoiceID.load()
    speaker, ears, brain = Speaker(popup), Ears(), Brain(skills.memory)
    brain.warm_up()
    wake = Wake(extra=0.0 if voice else 0.15)  # pickier when nothing else checks who is talking
    mic = Mic()
    mic.also = skills.meetings.room
    laptop = Laptop()
    recent = collections.deque(maxlen=WINDOW)  # the last two seconds of sound
    volumes = collections.deque(maxlen=60)     # used to learn how loud the room is
    almost, hide_at = 0.0, 0.0
    called, keys = threading.Event(), shortcut.load()  # called is set when the shortcut is pressed
    popup.on_talk = called.set
    popup.on_taken = lambda: skills.meetings.notices.append(phrases.SHORTCUT_TAKEN.format(keys=keys[2]))
    popup.listen_for(keys)
    print("\n" + READY + (f" Or press {keys[2]}." if keys else ""), flush=True)
    popup.send("READY")
    popup.show(phrases.IM_UP, "Ready")  # so you know when you can start talking to her
    hide_at, told_deaf = time.time() + 5, False

    while True:
        chunk = mic.read()
        if mic.trouble and not told_deaf:
            print("  (no sound from the microphone for a while)", flush=True)
            popup.show(phrases.CANT_HEAR, "No microphone")
            hide_at, told_deaf = time.time() + 10, True
        elif told_deaf and not mic.trouble:
            told_deaf = False
        recent.append(chunk)
        volumes.append(loudness(chunk))
        if hide_at and time.time() > hide_at:
            hide_at = 0.0
            popup.send("HIDE")
        for text in skills.due():
            if skills.meetings.on:
                skills.meetings.notices.append(text)  # never make noise during a meeting
                continue
            laptop.turn_down()
            announce_timer(text, speaker, popup)
            laptop.turn_up()
            mic.flush()
        skills.meetings.check()
        if skills.meetings.notices and not hide_at:
            text = skills.meetings.notices.pop(0)
            print(f"  ({text})", flush=True)
            popup.show(text, "Notes")  # shown without a sound, in case you are in another call
            hide_at = time.time() + 9
        pressed = called.is_set()
        if pressed:
            called.clear()
            print("\n  (the shortcut was pressed)", flush=True)
            if skills.meetings.on or mic.trouble:  # she can't talk now, so say why
                popup.show(phrases.ONLY_RECORDING if skills.meetings.on else phrases.CANT_HEAR, "Busy")
                hide_at = time.time() + 6
                continue
            almost = hide_at = 0.0
        elif not wake.heard(chunk):
            continue
        if skills.meetings.on:
            quiet_stop(mic, float(np.percentile(volumes, 25)), ears, skills, voice, b"".join(recent))
            wake.reset()
            continue

        if not pressed and laptop.made(b"".join(recent)[-3 * RATE:]):  # the last second and a half
            wake.reset()
            continue
        if voice and not pressed:  # whoever pressed it is already sitting at your laptop
            match = voice.score(b"".join(recent))
            second_try = match >= ALMOST and time.time() - almost < 10
            if match < voice.limit and not second_try:
                print(f"  (heard Hey Symphony, but the voice match was {match:.2f} and needs {voice.limit:.2f})", flush=True)
                if match >= ALMOST:
                    almost, hide_at = time.time(), time.time() + 3
                    popup.show(phrases.NOT_SURE_ITS_YOU, "Listening...")
                wake.reset()
                continue
            almost = hide_at = 0.0
            print(f"  (your voice: match {match:.2f})", flush=True)

        print("\nYes?", flush=True)
        # Turn the music down first, and expect the room to be that much quieter
        room_noise = float(np.percentile(volumes, 25)) * (0.3 if laptop.playing else 1)
        laptop.turn_down()
        popup.show(random.choice(phrases.GREETINGS), "Listening...")
        chime()
        keep_going = chat(mic, room_noise, ears, brain, speaker, popup, skills, laptop)
        laptop.turn_up()
        if not keep_going:
            skills.meetings.close()
            return 0
        skills.meetings.ready()
        popup.send("HIDE")
        brain.history = []
        mic.flush()
        wake.reset()
        volumes.clear()
        called.clear()  # pressing it during a chat should not start another one
        print("\n" + READY, flush=True)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nSymphony is off.")
