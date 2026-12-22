import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def run(command):
    print(f"\n$ {' '.join(command)}")
    return subprocess.run(command, cwd=ROOT).returncode


def main():
    python_status = run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-p", "site_validation_test.py", "-v"]
    )
    node_status = run(["node", "--test", "tests/chatbot.test.mjs"])
    return 0 if python_status == 0 and node_status == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
