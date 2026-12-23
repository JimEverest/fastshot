"""The Blink button: saved to the outbox, the sender opened, the image windows out of its way until it is closed."""
import json
import sys
import tkinter as tk
from types import SimpleNamespace

import pytest

from fastshot import blink_quick, image_window_gallery, notes_sync, session_manager


class Window:
    def __init__(self, hidden=False):
        self.is_hidden, self.img_window = hidden, SimpleNamespace(winfo_exists=lambda: True)

    def hide(self):
        self.is_hidden = True

    def show(self):
        self.is_hidden = False


@pytest.fixture
def root():
    root = tk.Tk()
    yield root
    root.destroy()


def settle(root, done):
    for _ in range(100):
        root.update()
        if done():
            return
        root.after(20)
    raise AssertionError('nothing happened')


def test_images_stay_away_until_the_page_is_closed(root, monkeypatch):
    seen, hidden, page, sent, said = Window(), Window(hidden=True), SimpleNamespace(code=None), [], []
    page.poll = lambda: page.code
    app = SimpleNamespace(root=root, windows=[seen, hidden], notes_sync=SimpleNamespace(
        blink_ready=True, save_session_to_blink=lambda data, meta: said.append((data, meta['name'])) or 'saved.png'))
    m = session_manager.SessionManager.__new__(session_manager.SessionManager)
    m.app, m._prepare_session_data = app, lambda windows: len(windows)
    monkeypatch.setattr(blink_quick, 'send', lambda path: sent.append(path) or page)
    m.blink_windows([seen, hidden], 'kick-off')
    settle(root, lambda: sent)
    m.blink_windows([seen])                                  # a second click while it is open does nothing
    assert said == [(2, 'kick-off')] and sent == ['saved.png'] and seen.is_hidden
    page.code = 0
    settle(root, lambda: not seen.is_hidden)
    assert hidden.is_hidden and not m._blinking
    monkeypatch.setattr(session_manager.messagebox, 'showerror', lambda title, text: said.append(text))
    monkeypatch.setattr(blink_quick, 'send', lambda path: (_ for _ in ()).throw(FileNotFoundError('Blink Desk 1.12 is needed')))
    m.blink_windows([seen])
    settle(root, lambda: said[-1] == 'Blink Desk 1.12 is needed')
    assert not seen.is_hidden


def test_the_header_of_a_session_has_the_button(root):
    pressed = []
    header = image_window_gallery.SessionHeader(root, 0, 'one', 2, False, on_blink=lambda: pressed.append(1))
    button, = [b for f in header.winfo_children() for b in f.winfo_children() if b.winfo_class() == 'Button' and b['text'] == 'Blink']
    button.invoke()
    assert pressed == [1]


def test_the_sender_is_found_where_blink_desk_says(tmp_path, monkeypatch):
    monkeypatch.setenv('LOCALAPPDATA', str(tmp_path))
    monkeypatch.setenv('HOME', str(tmp_path))
    with pytest.raises(FileNotFoundError, match='1.12'):
        blink_quick.send('x')
    quick = tmp_path / 'quick.pyw'
    quick.write_text('import sys, pathlib; pathlib.Path("got").write_text(sys.argv[1])')
    (tmp_path / 'BlinkDesk').mkdir()
    (tmp_path / 'BlinkDesk/quick.json').write_text(json.dumps({'python': sys.executable, 'quick': str(quick)}))
    assert blink_quick.send('会议 1.png').wait(10) == 0 and (tmp_path / 'got').read_text() == '会议 1.png'


def test_the_faster_encryption_gives_the_same_bytes():
    m = notes_sync.NotesSyncManager.__new__(notes_sync.NotesSyncManager)
    m.encryption_key = 'kéy'
    key = m.encryption_key.encode()
    for data in (b'', b'a', bytes(range(256)) * 3):
        assert m._encrypt_data(data) == bytes(b ^ key[i % len(key)] for i, b in enumerate(data))
