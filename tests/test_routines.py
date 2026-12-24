"""Routines, and several commands in one sentence."""
import pytest

from routines import Routines, split_steps


def test_work_mode(skills):
    assert skills.handle("Work mode.").startswith("Work mode. Let's go.")
    assert any("Visual Studio Code!ID" in r for r in skills.ran) and any("github.com" in r for r in skills.ran)
    assert ("KEYS", "175 15") in skills.popup.sent


@pytest.mark.parametrize("said", ["Start work mode.", "Turn on work mode please.", "Workmode.", "Symphony, do my work mode routine."])
def test_ways_to_start_one(skills, said):
    assert "Let's go" in skills.handle(said)


def test_make_one_by_voice(skills):
    said = "When I say game time, open Discord, set the volume to 60 and play Kendrick Lamar."
    assert skills.handle(said).startswith("Saved. Say game time")
    assert not skills.ran and not skills.popup.sent  # saving must not run it
    assert Routines(skills.routines.path).all["game time"] == ["open discord", "set the volume to 60", "play kendrick lamar"]
    skills.handle("Game time.")
    assert any("Discord!ID" in r for r in skills.ran)


def test_other_way_to_make_one(skills):
    skills.handle("Make a routine called movie night that opens Netflix and sets the volume to 80.")
    assert skills.routines.all["movie night"][0] == "open netflix"


def test_does_not_save_steps_it_cannot_do(skills):
    assert "didn't get this part" in skills.handle("When I say party time, open flurbnax and play Drake.")
    assert "party time" not in skills.routines.all


@pytest.mark.parametrize("name", ["goodbye", "mute", "shut down", "open Spotify"])
def test_cannot_take_over_a_real_command(skills, name):
    assert "already means something" in skills.handle(f"When I say {name}, open Discord.")


def test_list_explain_delete(skills):
    assert "work mode" in skills.handle("What routines do I have?")
    assert "open vs code" in skills.handle("What does work mode do?")
    assert skills.handle("Delete work mode.") == "Work mode is gone."
    assert "work mode" not in Routines(skills.routines.path).all


def test_several_commands_at_once(skills):
    assert skills.handle("Open Discord, set the volume to 40 and set a 5 minute timer.") == \
        "Opening Discord. Volume set to about 40 percent. Timer set for 5 minutes."


@pytest.mark.parametrize("said, parts", [
    ("open word and excel", 1), ("play salt and pepper", 1), ("open discord and play drake", 2),
    ("open discord, then mute", 2), ("open leetcode.com and pause", 2),
])
def test_splitting(said, parts):
    assert len(split_steps(said)) == parts


def test_titles_with_command_words_stay_whole(skills):
    assert "Turn The Page And Start Me Up".lower() in skills.handle("Play turn the page and start me up.").lower()
