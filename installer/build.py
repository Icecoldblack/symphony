"""Builds Setup-Symphony.bat, one file that installs everything.

Run it with:  python installer/build.py

The result is a Windows batch file with a Linux script glued to the end. Windows runs the top half,
which cuts out the bottom half and hands it to Linux. All of Symphony's files are packed inside.
"""
import base64
import re
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
END = "FILE_END"  # marks where each packed file stops


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def pack_text(source, target):
    """Shell code that writes one text file. The quotes around END stop the shell from changing it."""
    body = read(source) if isinstance(source, str) else source[0]
    assert f"\n{END}\n" not in body
    return f"cat > \"{target}\" <<'{END}'\n{body.rstrip()}\n{END}\n"


def setting(name):
    """Read one value out of app/settings.py, so names are only written down once."""
    return re.search(rf'^{name} = "(.+?)"', read("app/settings.py"), re.M).group(1)


def main(folder=None):
    pick_linux = read("installer/pick_linux.bat.part").rstrip()

    files = [pack_text(f"app/{p.name}", f"$S/{p.name}") for p in sorted((ROOT / "app").glob("*.py"))]
    files += [pack_text(f"app/{n}", f"$S/{n}") for n in ("run.sh", "calendar_script.gs")]
    files += [pack_text(f"windows/{n}", f"$APPDIR/{n}") for n in ("popup.ps1", "popup_basic.ps1", "keeper.ps1", "shortcuts.ps1", "listen.ps1")]

    # The wake word model and the icon are not text, so they are stored as base64
    for source, target in (("app/wakeword.npz", "$S/wakeword.npz"), ("windows/symphony.ico", "$APPDIR/symphony.ico")):
        data = base64.b64encode((ROOT / source).read_bytes()).decode()
        files.append(f"base64 -d > \"{target}\" <<'{END}'\n" + "\n".join(textwrap.wrap(data, 120)) + f"\n{END}\n")

    # Windows batch files need Windows line endings, so sed adds them
    launcher = read("windows/Hey-Symphony.template.bat").replace("{{PICK_LINUX}}", pick_linux)
    files.append(pack_text((launcher,), "$APPDIR/Hey-Symphony.bat")
                 .replace('cat > "$APPDIR/Hey-Symphony.bat"', "sed 's/$/\\r/' > \"$APPDIR/Hey-Symphony.bat\""))

    files.append(pack_text("windows/Hey-Symphony.vbs", "$APPDIR/Hey-Symphony.vbs")
                 .replace('cat > "$APPDIR/Hey-Symphony.vbs"', "sed 's/$/\\r/' > \"$APPDIR/Hey-Symphony.vbs\""))

    packages = [line for line in read("requirements.txt").splitlines() if line and not line.startswith("#")]
    linux = (read("installer/linux_part.sh")
             .replace("{{VOICE}}", setting("VOICE")).replace("{{WHISPER}}", setting("WHISPER"))
             .replace("{{PACKAGES}}", " ".join(f"'{p}'" for p in packages))
             .replace("{{APP_FILES}}", "".join(files).rstrip()))
    windows = read("installer/windows_part.bat").replace("{{PICK_LINUX}}", pick_linux)
    assert "{{" not in windows and "{{" not in re.sub(r"\{\{|\}\}", "", linux)

    out = (folder or ROOT) / "Setup-Symphony.bat"
    data = windows.replace("\n", "\r\n").encode("ascii") + b"#LINUX#\n" + linux.encode("ascii")
    out.write_bytes(data)
    print(f"Built {out} ({len(data) // 1024} KB)")


if __name__ == "__main__":
    main()
