"""Opening coding projects in VS Code, on a pretend Windows with folders like a real student's."""
from pathlib import Path

import pytest

import projects
from projects import Projects, quoted, squash

IN_HOME = ["CampusMap", "CampusMaps", "RoomSplit-Final", "Sanctum", "hacklanta-ii", "Hacklanta-extension", "progsu-platform", "Progsu-Extension",
           "progsu.com", "cs-gsu_backend", "MAD", "MAD-Mental-Zen", "ICW_3", "ICW3", "ICW-13", "my_app1", "Postman", "Notepad", "airbnb clone", "Inclass-01-part2",
           "AppData/Local/Programs/Microsoft VS Code", "Music", "Documents", ".vscode", "venv", "IdeaProjects/Practicing Java", "Desktop/please-hire-me",
           "Desktop/stockbot", "Desktop/_to_delete", "OneDrive - School/Documents/Thesis's app"]
CODE = "'C:\\Users\\Sam\\AppData\\Local\\Programs\\Microsoft VS Code\\Code.exe'"


@pytest.fixture
def her(skills, tmp_path, monkeypatch):
    home = tmp_path / "Users/Sam"
    for name in IN_HOME:
        (home / name).mkdir(parents=True)
    (home / "AppData/Local/Programs/Microsoft VS Code/Code.exe").touch()
    (home / "notes.txt").touch()
    (home / "Cookies").symlink_to("/nowhere")
    (tmp_path / "popup.path").write_text("C:\\Users\\Sam\\AppData\\Local\\Symphony\\popup.ps1\n")
    monkeypatch.setattr(Projects, "_linux", staticmethod(lambda path: tmp_path / path[3:].replace("\\", "/")))
    monkeypatch.setattr(Projects, "windows", lambda self, path: "C:\\" + str(Path(path).relative_to(tmp_path)).replace("/", "\\"))
    skills.projects = Projects()
    return skills


def opened(her):
    """The folder that VS Code was started with."""
    assert len(her.ran) == 1 and her.ran[0].startswith("System32/WindowsPowerShell/v1.0/powershell.exe -NoProfile -Command Start-Process -FilePath " + CODE)
    return her.ran.pop().split("[char]34 + '")[1].split("' + [char]34")[0].replace("''", "'")


@pytest.mark.parametrize("said, name, folder", [
    ("Open CampusMaps.", "CampusMaps", "CampusMaps"), ("Open campus maps.", "CampusMaps", "CampusMaps"), ("Can you open Campus Map?", "CampusMap", "CampusMap"),
    ("Open room split.", "RoomSplit-Final", "RoomSplit-Final"), ("Open Hacklanta 2.", "hacklanta-ii", "hacklanta-ii"), ("Open Hacklanta two.", "hacklanta-ii", "hacklanta-ii"),
    ("Open my app one.", "my_app1", "my_app1"), ("Open mental zen.", "MAD-Mental-Zen", "MAD-Mental-Zen"), ("Open mad.", "MAD", "MAD"),
    ("Open sanctom.", "Sanctum", "Sanctum"), ("Pull up the Airbnb clone project.", "airbnb clone", "airbnb clone"), ("Open Sanctum in VS Code.", "Sanctum", "Sanctum"),
    ("Open my project called Sanctum.", "Sanctum", "Sanctum"), ("Let's work on Sanctum.", "Sanctum", "Sanctum"), ("Start working on the stock bot project.", "stockbot", "Desktop\\stockbot"),
    ("Open Please Hire Me.", "please-hire-me", "Desktop\\please-hire-me"), ("Open practicing Java.", "Practicing Java", "IdeaProjects\\Practicing Java"),
    ("Open the Postman project.", "Postman", "Postman"), ("Open the notepad project.", "Notepad", "Notepad"), ("Start Sanctum.", "Sanctum", "Sanctum"),
    ("Open Thesis's app.", "Thesis's app", "OneDrive - School\\Documents\\Thesis's app")])
def test_opens_the_right_folder(her, said, name, folder):
    assert her.handle(said) == f"Opening {name} in VS Code."
    assert opened(her) == "C:\\Users\\Sam\\" + folder


@pytest.mark.parametrize("said, ran", [("Open Notepad.", "notepad.exe"), ("Open VS Code.", "Visual Studio Code!ID"), ("Open Spotify.", "Spotify!ID"),
                                       ("Open Discord.", "Discord!ID"), ("Open GitHub.", "github.com"), ("Open progsu.com.", "https://progsu.com")])
def test_apps_and_sites_go_first(her, said, ran):
    assert her.handle(said).startswith("Opening") and ran in her.ran[-1] and "Start-Process" not in her.ran[-1]


@pytest.mark.parametrize("said", ["Go to class.", "Let's work on my essay.", "What does work on mean?", "How do I open a project in Java?", "Start over."])
def test_other_talk_opens_nothing(her, said):
    assert her.handle(said) is None and not her.ran


@pytest.mark.parametrize("said", ["Open the banana project.", "Open banana in VS Code.", "Open Music.", "Open homework."])
def test_says_when_there_is_no_such_project(her, said):
    assert her.handle(said).startswith("I couldn't find a") and not her.ran


@pytest.mark.parametrize("reply, name", [("The platform one.", "progsu-platform"), ("Progsu extension.", "Progsu-Extension"), ("The second one.", "progsu-platform"),
                                         ("Open Sanctum.", "Sanctum")])
def test_asks_when_more_than_one_fits(her, reply, name):
    assert her.handle("Open Progsu.") == "Which one? I found Progsu-Extension, progsu-platform and progsu.com."
    assert not her.ran
    assert her.handle(reply) == f"Opening {name} in VS Code."
    her.ran.clear()
    assert her.handle("The first one.") is None  # the question is over


def test_two_folders_that_sound_the_same(her):
    assert her.handle("Open ICW 3.") == "Which one? I found ICW3 and ICW_3."
    assert her.handle("The second one.") == "Opening ICW_3 in VS Code."


def test_together_with_other_commands_and_in_routines(her):
    her.handle("Open campus maps and set the volume to 40.")
    assert opened(her).endswith("CampusMaps") and her.popup.sent[-1] == ("KEYS", "175 20")
    assert her.handle("When I say map time, open campus maps and play lofi girl.").startswith("Saved")
    assert not her.ran  # trying the steps must not open anything
    her.handle("Map time.")
    assert "CampusMaps" in her.ran[0]
    assert "didn't get this part" in her.handle("When I say club time, open progsu.")


def test_finds_a_project_made_a_moment_ago(her, tmp_path):
    assert "couldn't find" in her.handle("Open Moonbeam.")
    (tmp_path / "Users/Sam/Moonbeam").mkdir()
    her.projects.read_at = 0
    assert her.handle("Open Moonbeam.") == "Opening Moonbeam in VS Code."


def test_without_vs_code_it_shows_the_folder(her, tmp_path, monkeypatch):
    monkeypatch.setattr(Projects, "vs_code", lambda self: None)
    assert her.handle("Open Sanctum.") == "Opening Sanctum in File Explorer, since I couldn't find VS Code."
    assert her.ran == ["explorer.exe C:\\Users\\Sam\\Sanctum"]


def test_real_windows_paths(monkeypatch, tmp_path):
    (tmp_path / "popup.path").write_text("D:\\Users\\Zoë K\\AppData\\Local\\Symphony\\popup.ps1\n")
    monkeypatch.setattr(projects, "HOME", tmp_path)
    p = Projects()
    assert str(p.home) == "/mnt/d/Users/Zoë K" and p.windows(p.home / "My App") == "D:\\Users\\Zoë K\\My App"
    assert p.all() == {}
    (tmp_path / "popup.path").unlink()
    assert Projects().find("sanctum") == []


def test_names_cannot_break_out_of_the_command():
    assert quoted("it's; calc") == "'it''s; calc'" and quoted("a\u2019b") == "'a\u2019\u2019b'"
    assert squash("Hacklanta-ii") == squash("hacklanta two") == "hacklanta2"
