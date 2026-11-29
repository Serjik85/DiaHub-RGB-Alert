"""Verify frozen-app startup and graceful shutdown without connecting HID."""

import argparse
import subprocess
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="diahub-smoke-") as temp:
        directory = Path(temp)
        screenshot = directory / "window.png"
        result = subprocess.run(
            [
                str(args.executable.resolve()),
                "--data-dir",
                str(directory / "data"),
                "--screenshot",
                str(screenshot),
            ],
            timeout=45,
            check=False,
        )
        if result.returncode != 0 or not screenshot.is_file() or screenshot.stat().st_size < 1000:
            raise SystemExit("Frozen application startup or screenshot failed")
        if (directory / "data/application.lock").exists():
            raise SystemExit("Application did not release its instance lock")
    print("Frozen application startup, screenshot and graceful shutdown passed.")


if __name__ == "__main__":
    main()
