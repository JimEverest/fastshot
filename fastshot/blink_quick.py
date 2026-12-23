"""Hand one file of the local Blink-Outbox to Blink Desk's quick sender. Python 3.9+, standard library only.

Blink Desk 1.12 notes where it is when it starts; before that the usual folder is tried.
"""
import json
import os
import subprocess
import sys
from pathlib import Path


def sender():
    """(python, quick.pyw), or None where Blink Desk 1.12 is not installed."""
    found = []
    try:
        said = json.loads((Path(os.environ.get('LOCALAPPDATA') or Path.home()) / 'BlinkDesk' / 'quick.json').read_text(encoding='utf-8'))
        found.append((Path(said['python']), Path(said['quick'])))
    except (OSError, ValueError, KeyError, TypeError):
        pass
    here = Path(sys.executable)
    windowless = here.with_name('pythonw.exe')
    found.append((windowless if windowless.is_file() else here, Path.home() / 'AI' / 'utils' / 'BlinkDesk' / 'quick.pyw'))
    return next(((python, quick) for python, quick in found if python.is_file() and quick.is_file()), None)


def send(path):
    """Open the full screen page with this file in it. Returns the process: it ends when the page is closed."""
    found = sender()
    if not found:
        raise FileNotFoundError('Blink Desk 1.12 is needed: update it and open it once. The file is in Blink-Outbox.')
    return subprocess.Popen([str(found[0]), str(found[1]), str(path)], cwd=str(found[1].parent))
