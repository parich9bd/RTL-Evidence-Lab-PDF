"""Check CI for retained E2E data and server processes on Linux."""
import os
from pathlib import Path


def inspect(tmpdir, proc_root=Path('/proc')):
    remaining = list(tmpdir.glob('rtl-e2e-*'))
    print(f'E2E run directories remaining: {len(remaining)}')
    processes = []
    for proc in proc_root.iterdir():
        if not proc.name.isdigit():
            continue
        try:
            args = (proc / 'cmdline').read_bytes().split(b'\0')
        except (OSError, PermissionError):
            continue
        if any(b'uvicorn' in arg and b'api.main:app' in b' '.join(args) for arg in args) or any(b'next-server' in arg for arg in args):
            processes.append(proc.name)
    print(f'Remaining matching server processes: {len(processes)}')
    return not remaining and not processes


if __name__ == '__main__':
    raise SystemExit(0 if inspect(Path(os.environ['TMPDIR'])) else 1)
