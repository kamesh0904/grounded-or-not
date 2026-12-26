"""One command for a fresh clone. Only installs dependencies inside .venv."""
from pathlib import Path
import os
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv"
PYTHON = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
REQUIREMENTS = ROOT / "requirements.txt"
STAMP = ENV / ".installed"


def main():
    if sys.version_info < (3, 11):
        sys.exit("Use Python 3.11 or newer.")
    if not PYTHON.exists():
        venv.create(ENV, with_pip=True)
    if not STAMP.exists() or STAMP.read_bytes() != REQUIREMENTS.read_bytes():
        subprocess.run([PYTHON, "-m", "pip", "install", "-q", "-r", REQUIREMENTS],
                       stdout=sys.stderr, check=True)
        STAMP.write_bytes(REQUIREMENTS.read_bytes())

    args = sys.argv[1:]
    if args[:1] == ["test"]:
        cmd = ["-m", "unittest", "discover", "-s", "test", "-v"]
    elif args[:1] == ["evaluate"]:
        cmd = ["evaluate.py", *args[1:]]
    else:
        cmd = ["app.py", *args]
    # Keep paths to user-supplied files relative to the caller.
    if cmd[0].endswith(".py"):
        cmd[0] = str(ROOT / cmd[0])
    sys.exit(subprocess.call([PYTHON, *cmd], cwd=ROOT if cmd[0] == "-m" else None))


if __name__ == "__main__":
    main()
