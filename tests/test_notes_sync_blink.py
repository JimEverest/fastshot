"""A saved session also goes to the Blink outbox, the same encrypted capture under a tiny cover; the outbox never costs the live upload."""
import configparser
from types import SimpleNamespace

import pytest

from fastshot import notes_sync

SESSION = {'windows': [{'image_data': 'aGk='}]}


@pytest.fixture
def setup(tmp_path, monkeypatch):
    folder = tmp_path / 'Blink-Outbox' / 'fastshot'
    folder.mkdir(parents=True)
    posts, answers = [], []

    def post(url, files, headers, timeout):
        posts.append(files['file'][1])
        code = answers.pop(0) if answers else 200
        return SimpleNamespace(status_code=code, text='', json=lambda: {'doc_id': 'd'})

    monkeypatch.setattr(notes_sync, 'requests', SimpleNamespace(post=post))
    monkeypatch.setattr(notes_sync.time, 'sleep', lambda _: None)

    def manager(outbox):
        config = configparser.ConfigParser()
        config['NotesSync'] = dict(notes_sync_enabled='True', ingest_url='https://x/ingest', api_key='k', encryption_key='x',
                                   **({'blink_outbox': str(outbox)} if outbox else {}))
        return notes_sync.NotesSyncManager(SimpleNamespace(config=config))
    return folder, posts, answers, manager


def test_same_capture_both_ways_and_one_file_for_all_retries(setup):
    folder, posts, answers, manager = setup
    answers += [502, 502]
    manager(folder.parent).save_session_to_notes(SESSION, {'name': 'n'})
    file, = folder.iterdir()
    copy = file.read_bytes()
    cover, capture = copy.split(b'FHDR', 1)
    assert cover.startswith(b'\x89PNG') and len(cover) < 200 and file.suffix == '.png'
    assert len(posts) == 3 and all(p.startswith(b'\x89PNG') and p.split(b'FHDR', 1)[1] == capture for p in posts)


def test_when_the_upload_fails_the_user_is_told_where_the_copy_is(setup):
    folder, posts, answers, manager = setup
    answers += [502] * 3
    with pytest.raises(Exception, match='Blink outbox'):
        manager(folder.parent).save_session_to_notes(SESSION, {})
    assert len(list(folder.iterdir())) == 1


def test_no_outbox_or_a_broken_one_changes_nothing(setup, tmp_path):
    folder, posts, answers, manager = setup
    for outbox in ('', tmp_path / 'nowhere' / 'Blink-Outbox'):
        assert manager(outbox).save_session_to_notes(SESSION, {})
    assert len(posts) == 2 and not list(folder.iterdir())
