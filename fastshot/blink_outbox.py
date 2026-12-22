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

def readable(name: str) -> str:
    """A title as a Windows file name: what cannot be in one becomes a space, and it stays short."""
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]+', ' ', str(name or ''))
    return ' '.join(name.split())[:80].strip(' .')


def publish(outbox: Union[str, Path], source: str, payload: bytes, suffix: str, name: str = '') -> Path:
    """Write a complete export. With a name the file is `<name>.<source>.<suffix>`, and ` (2)` is added when that name
    holds other contents; without one the name comes from the contents. The source stays in the name: the phone reads it.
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
    title=readable(name)
    if title:
        targets=[folder/f"{title}{f' ({n})' if n>1 else ''}.{source}.{ext}" for n in range(1,1000)]
    else:
        targets=[folder/f'{source}-{hashlib.sha256(payload).hexdigest()}.{ext}']
    def same(target):
        return (not target.is_symlink() and target.is_file() and target.stat().st_size==len(payload)
                and target.read_bytes()==payload)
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
        for target in targets:
            try:os.link(tmp,target)
            except FileExistsError:
                if same(target):return target
                continue
            return target
        raise FileExistsError('Target exists with different contents. Original preserved.')
    finally:tmp.unlink(missing_ok=True)

