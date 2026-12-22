"""Optional output adapter for a program's own approved export event. Python 3.9+.
No app, account, network, clipboard or screen access. No polling or background process.
"""
import hashlib
import os
import re
from pathlib import Path
import tempfile
from typing import Union

SOURCES = ('teams-captions', 'fastshot', 'outlook', 'calendar', 'teams-chat', 'wiki', 'files')
MAX = 64 * 1024 * 1024

def publish(outbox: Union[str, Path], source: str, payload: bytes, suffix: str) -> Path:
    """Write a complete export using a content-derived name. Caller supplies the bytes.
    Use the dedicated local Blink-Outbox created from the kit. Return an existing matching
    entry for a repeat. Never replace a modified original. An interrupted write is invisible
    to Blink Desk. A caller can retry with the same arguments.
    """
    if source not in SOURCES or not re.fullmatch(r'[a-zA-Z0-9]{1,12}',suffix):
        raise ValueError('Unknown source or file extension')
    ext=suffix.lower()
    if ext in {'tmp','partial','part','crdownload','download'}:
        raise ValueError('Only completed files can be queued')
    if not isinstance(payload,bytes) or not 1 <= len(payload) <= MAX:
        raise ValueError('Expected 1 byte through 64 MiB of exported bytes')
    root=Path(outbox).absolute()
    if root.name!='Blink-Outbox' or str(root).startswith(('\\\\','//')):
        raise ValueError('Choose the dedicated local Blink-Outbox')
    folder=root/source
    if not folder.is_dir() or folder.resolve()!=folder:
        raise ValueError('Use the matching local directory from the kit')
    digest=hashlib.sha256(payload).hexdigest()
    target=folder/f'{source}-{digest}.{ext}'
    def existing():
        if target.is_symlink() or not target.is_file() or target.stat().st_size!=len(payload) or target.read_bytes()!=payload:
            raise FileExistsError('Target exists with different contents. Original preserved.')
        return target
    if target.exists() or target.is_symlink():return existing()
    with tempfile.NamedTemporaryFile(dir=folder,prefix='.blink-',suffix='.tmp',delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            f.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        # An atomic create without overwrite on NTFS. Never truncate another producer's file.
        try:os.link(tmp,target)
        except FileExistsError:return existing()
        return target
    finally:tmp.unlink(missing_ok=True)

