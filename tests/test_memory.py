"""Remembering, recalling and forgetting."""
import datetime

import pytest

from memory import Memory, to_you, with_dates


def test_remembers_after_a_restart(skills):
    assert skills.handle("Remember that my exam is on January 14th.") == "Got it. Your exam is on January 14th."
    assert Memory(skills.memory.path).facts[0]["text"] == "my exam is on January 14th"
    assert "your exam is on January 14th" in skills.handle("What do you remember?")
    assert "your exam" in skills.handle("What do you remember about my exam?")


@pytest.mark.parametrize("said", [
    "Can you remember that I parked on level 3?", "Hey Symphony, remember I parked on level 3.",
    "Don't forget that I parked on level 3.", "Keep in mind I parked on level 3.",
])
def test_ways_to_say_remember(skills, said):
    skills.handle(said.replace("3?", "3."))
    assert [f["text"] for f in skills.memory.facts] == ["I parked on level 3"]


@pytest.mark.parametrize("said", ["Remember when we built this?", "Do you remember my exam?", "Remember how funny that was."])
def test_does_not_save_chatting(skills, said):
    skills.handle(said)
    assert not skills.memory.facts


def test_memory_keeps_the_whole_sentence(skills):
    skills.handle("Remember to call my mom and play the song she likes.")
    assert skills.memory.facts[0]["text"] == "to call my mom and play the song she likes"
    assert not skills.ran


def test_refuses_passwords(skills):
    assert "password manager" in skills.handle("Remember my wifi password is banana.")
    assert not skills.memory.facts


def test_forgets_one_thing(skills):
    skills.handle("Remember my locker is 212.")
    skills.handle("Remember my exam is Friday.")
    assert "Forgotten" in skills.handle("Forget about my exam.")
    assert [f["text"] for f in skills.memory.facts] == ["my locker is 212"]
    skills.handle("Remember my car is blue.")
    assert "Forgotten" in skills.handle("Forget that.")
    skills.handle("Remember my locker is 212.")
    skills.memory.saved_at -= 300
    assert skills.handle("Forget it.") is None  # by now it just means never mind


def test_asks_before_forgetting_everything(skills):
    skills.handle("Remember my locker is 212.")
    assert "Say yes" in skills.handle("Forget everything.")
    skills.handle("What time is it?")
    skills.handle("Yes.")
    assert skills.memory.facts
    skills.handle("Forget everything.")
    skills.handle("Yes.")
    assert not skills.memory.facts


def test_asks_which_one(skills):
    skills.handle("Remember my math exam is Monday.")
    skills.handle("Remember my history exam is Tuesday.")
    assert "Which one" in skills.handle("Forget my exam.")
    assert len(skills.memory.facts) == 2


def test_dates():
    day = datetime.date(2026, 12, 23)  # a Wednesday
    assert with_dates("my flight is tomorrow", day) == "my flight is tomorrow (Thursday, December 24)"
    assert with_dates("my exam is Friday", day) == "my exam is Friday (December 25)"
    assert with_dates("gym every Friday", day) == "gym every Friday"
    assert with_dates("due Friday the 8th", day) == "due Friday the 8th"


def test_says_it_back_right():
    assert to_you("I'm at my mom's at 10 am and I was late") == "you're at your mom's at 10 am and you were late"


def test_knows_when_a_question_is_about_a_memory(skills):
    skills.handle("Remember my exam is on the 14th.")
    assert skills.memory.knows("When is my exam this week?")
    assert not skills.memory.knows("What's the latest news?")


def test_asks_what_to_remember(skills):
    assert skills.handle("Remember that.").startswith("Remember what?")
    skills.handle("Note to self, my locker is 212.")
    assert [f["text"] for f in skills.memory.facts] == ["my locker is 212"]


def test_model_only_gets_facts_that_fit(skills):
    skills.handle("Remember my locker is 212.")
    skills.handle("Remember my exam is on the 14th.")
    assert "14th" in skills.memory.for_model("How should I study for my exam?")
    assert "212" not in skills.memory.for_model("How should I study for my exam?")
    assert skills.memory.for_model("Explain recursion.") == ""
