"""Use an explicit Chromium binary, Playwright's installation, or system Chrome."""
import os
from pathlib import Path


def launch(playwright):
    chromium = playwright.chromium
    path = os.environ.get("CHROMIUM_EXECUTABLE")
    if path:
        return chromium.launch(executable_path=path)
    if Path(chromium.executable_path).is_file():
        return chromium.launch()
    return chromium.launch(channel="chrome")
