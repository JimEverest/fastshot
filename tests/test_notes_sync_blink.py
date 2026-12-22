"""Saving for Blink is a destination of its own: one encrypted local file, nothing sent. Submitting leaves no copy."""
import configparser
import json
from types import SimpleNamespace

import pytest

from fastshot import notes_sync

SESSION = {'windows': [{'image_data': 'aGk='}]}


@pytest.fixture
def setup(tmp_path, monkeypatch):
    folder = tmp_path / 'Blink-Outbox' / 'fastshot'
    folder.mkdir(parents=True)
    posts = []

    def post(url, files, headers, timeout):
        posts.append(files['file'][1])
        return SimpleNamespace(status_code=200, text='', json=lambda: {'doc_id': 'd'})

    monkeypatch.setattr(notes_sync, 'requests', SimpleNamespace(post=post))

    def manager(**settings):
        config = configparser.ConfigParser()
        config['NotesSync'] = settings
        return notes_sync.NotesSyncManager(SimpleNamespace(config=config))
    return folder, posts, manager


def test_blink_saves_one_local_file_without_server_or_api_key(setup):
    folder, posts, manager = setup
    m = manager(encryption_key='key', blink_outbox=str(folder.parent))
    assert m.blink_ready and not m.notes_sync_enabled
    path = m.save_session_to_blink(SESSION, {'name': 'my note'})
    file, = folder.iterdir()
    assert str(file) == path and file.suffix == '.png' and not posts
    cover, body = file.read_bytes().split(b'FHDR', 1)
    assert cover.startswith(b'\x89PNG') and len(cover) < 200
    capture = json.loads(bytes(b ^ b'key'[i % 3] for i, b in enumerate(body)))
    assert capture['source'] == 'fastshot' and len(capture['images']) == 1 and capture['client_msg_id']


def test_submitting_leaves_nothing_in_the_outbox(setup):
    folder, posts, manager = setup
    m = manager(notes_sync_enabled='True', ingest_url='https://x/ingest', api_key='k', encryption_key='key', blink_outbox=str(folder.parent))
    assert m.save_session_to_notes(SESSION, {'name': 'n'})
    assert len(posts) == 1 and not list(folder.iterdir())


def test_a_missing_setting_or_folder_is_said(setup, tmp_path):
    folder, posts, manager = setup
    for settings in ({'encryption_key': 'key'}, {'blink_outbox': str(folder.parent)}):
        assert not manager(**settings).blink_ready
        with pytest.raises(Exception, match='Settings'):
            manager(**settings).save_session_to_blink(SESSION, {})
    with pytest.raises(ValueError):
        manager(encryption_key='key', blink_outbox=str(tmp_path / 'x' / 'Blink-Outbox')).save_session_to_blink(SESSION, {})
    with pytest.raises(Exception, match='No image'):
        manager(encryption_key='key', blink_outbox=str(folder.parent)).save_session_to_blink({'windows': []}, {})
    assert not list(folder.iterdir()) and not posts
