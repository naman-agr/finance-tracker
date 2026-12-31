"""Downloads the latest version of the app from GitHub and replaces the old files.

Run it by double-clicking 'Update Finance Tracker.bat'. Balances aren't touched: they
live in a different folder. If anything goes wrong while downloading, nothing changes."""

import io
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path

import requests

LATEST = "https://github.com/naman-agr/finance-tracker/archive/refs/heads/main.zip"
APP_FOLDER = Path(__file__).resolve().parent


def app_is_open():
    try:
        return requests.get("http://localhost:8765/_stcore/health", timeout=2).ok
    except requests.RequestException:
        return False


def update():
    if (APP_FOLDER / ".git").exists():
        return "This copy came from GitHub Desktop, so update it there: Fetch origin, then Pull origin."
    if app_is_open():
        return "The app is open. Close its window first, then run this again."

    print("Checking for a new version...")
    try:
        response = requests.get(LATEST, timeout=60)
        response.raise_for_status()
        download = zipfile.ZipFile(io.BytesIO(response.content))
    except (requests.RequestException, zipfile.BadZipFile):
        return "Couldn't download the update, so nothing was changed. Check your internet connection."

    with tempfile.TemporaryDirectory() as folder:
        download.extractall(folder)
        new_version = next(Path(folder).iterdir())  # the ZIP holds one folder with everything in it
        if not (new_version / "app.py").exists():
            return "The download didn't look right, so nothing was changed."
        changed = 0
        for new_file in new_version.rglob("*"):
            old_file = APP_FOLDER / new_file.relative_to(new_version)
            if new_file.is_dir():
                continue
            if old_file.exists() and old_file.read_bytes() == new_file.read_bytes():
                continue
            old_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(new_file, old_file)
            changed += 1

    if not changed:
        return "You already have the latest version."
    return "Updated. Open Finance Tracker to use the new version."


if __name__ == "__main__":
    try:
        print(update())
    except OSError as problem:
        sys.exit(f"Couldn't finish the update: {problem}\nClose any open windows of the app and try again.")
