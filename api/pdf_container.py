"""Experimental single-job operator launcher; not a hosted sandbox or broker."""
import argparse
import asyncio
import json
import os
import stat
from pathlib import Path
import secrets
import sys

from api.pdf_process import MAX_FILE, MAX_OUTPUT, PDFError, TIMEOUT, _validate

JOURNAL_DIR = Path.home() / '.rtl-pdf-operator'

IMAGE = 'sha256:381a86d1962100ec94f29e6a92adee917788fb64f2f82fa124be7ce7555891c6'


def _journal_dir():
    try:
        JOURNAL_DIR.mkdir(mode=0o700, exist_ok=True)
        info = JOURNAL_DIR.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise PDFError('Operator journal directory must be owned and private')
    except OSError as exc:
        raise PDFError('Operator journal unavailable') from exc


def _sync_dir():
    fd = os.open(JOURNAL_DIR, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _pending_error():
    try:
        record = json.loads((JOURNAL_DIR / 'pending.json').read_text())
        name = record['job_id']
        if not isinstance(name, str) or not name.startswith('rtl-pdf-') or len(name) != 40 or any(c not in '0123456789abcdef' for c in name[8:]):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError):
        raise PDFError('Operator journal is unreadable; manual recovery required') from None
    return PDFError(f'Pending job {name}; manual recovery required')


def _claim(name):
    _journal_dir()
    temporary = JOURNAL_DIR / ('.pending-' + secrets.token_hex(16))
    try:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as file:
            json.dump({'job_id': name, 'state': 'pending-create'}, file)
            file.flush()
            os.fsync(file.fileno())
        try:
            os.link(temporary, JOURNAL_DIR / 'pending.json')
        except FileExistsError:
            raise _pending_error() from None
        _sync_dir()
    except PDFError:
        raise
    except OSError as exc:
        if (JOURNAL_DIR / 'pending.json').exists():
            raise _pending_error() from exc
        raise PDFError('Operator journal unavailable; manual inspection required') from exc
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def _resolve(name):
    try:
        if json.loads((JOURNAL_DIR / 'pending.json').read_text()) != {'job_id': name, 'state': 'pending-create'}:
            raise PDFError('Operator journal changed; manual recovery required')
        (JOURNAL_DIR / 'pending.json').unlink()
        _sync_dir()
    except (OSError, ValueError) as exc:
        raise PDFError(f'Could not resolve pending job {name}; manual recovery required') from exc


def _arguments(name):
    return ['docker', 'run', '--rm', '-i', '--pull', 'never', '--name', name,
            '--network', 'none', '--read-only', '--tmpfs', '/tmp:rw,noexec,nosuid,nodev,size=16m',
            '--user', '65532:65532', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--pids-limit', '32', '--memory', '512m', '--cpus', '1', '--log-driver', 'none', IMAGE]


async def _spawn(*args, **kwargs):
    # A cancellation during process creation must not lose the child handle.
    task = asyncio.create_task(asyncio.create_subprocess_exec(*args, **kwargs))
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        proc = await task
        proc.kill()
        await proc.wait()
        raise


async def _remove(name):
    try:
        proc = await asyncio.create_subprocess_exec('docker', 'rm', '-f', name,
            stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE)
        try:
            _, error = await asyncio.wait_for(proc.communicate(), 5)
            if proc.returncode and b'No such container' not in error:
                raise PDFError('Container cleanup failed')
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
    except (OSError, asyncio.TimeoutError) as exc:
        raise PDFError('Container cleanup unavailable') from exc


async def _verify_removed(name):
    try:
        proc = await asyncio.create_subprocess_exec('docker', 'container', 'inspect', name,
            stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE)
        try:
            _, error = await asyncio.wait_for(proc.communicate(), 5)
            if proc.returncode == 0 or b'No such container' not in error:
                raise PDFError(f'Cannot verify removal of pending job {name}')
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
    except (OSError, asyncio.TimeoutError) as exc:
        raise PDFError(f'Cannot verify removal of pending job {name}') from exc


async def _job(data, operation, page, name, started):
    inspect = await _spawn('docker', 'image', 'inspect', '--format', '{{.Id}}', IMAGE,
        stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    try:
        # inspect output is bounded as well as time-limited by the enclosing deadline.
        output = await inspect.stdout.read(256)
        if await inspect.wait() != 0 or output.strip() != IMAGE.encode():
            raise PDFError('Worker image verification failed')
    finally:
        if inspect.returncode is None:
            inspect.kill()
            await inspect.wait()
    _claim(name)
    started.append(True)
    proc = await _spawn(*_arguments(name), stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
    try:
        async def send():
            proc.stdin.write(json.dumps({'operation': operation, 'page': page}).encode() + b'\n' + data)
            await proc.stdin.drain()
            proc.stdin.close()
            await proc.stdin.wait_closed()

        async def receive():
            output = bytearray()
            while chunk := await proc.stdout.read(min(65536, MAX_OUTPUT + 1 - len(output))):
                output.extend(chunk)
                if len(output) > MAX_OUTPUT:
                    raise PDFError('PDF output exceeds limit')
            return output

        _, output = await asyncio.gather(send(), receive())
        if await proc.wait() != 0:
            raise PDFError('PDF worker failed')
        try:
            response = json.loads(output, parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
        except (ValueError, UnicodeError, RecursionError):
            raise PDFError('Invalid worker response') from None
        if not isinstance(response, dict) or type(response.get('ok')) is not bool:
            raise PDFError('Invalid worker response')
        if response['ok'] is False:
            if set(response) != {'ok', 'error'} or not isinstance(response['error'], str) or len(response['error']) > 1000:
                raise PDFError('Invalid worker response')
            raise PDFError(response['error'])
        if set(response) != {'ok', 'result'}:
            raise PDFError('Invalid worker response')
        _validate(response['result'], operation, data, page)
        return response['result']
    finally:
        if proc.returncode is None:
            proc.kill()
        await proc.wait()


async def run_container_pdf(data, operation, page=0):
    if (not isinstance(data, bytes) or len(data) > MAX_FILE or not data.startswith(b'%PDF-')
        or operation not in ('count', 'inspect', 'evidence') or type(page) is not int
        or not -(2**63) <= page < 2**63):
        raise PDFError('Invalid PDF request')
    _journal_dir()
    if (JOURNAL_DIR / 'pending.json').exists():
        raise _pending_error()
    name = 'rtl-pdf-' + secrets.token_hex(16)
    started = []
    succeeded = False
    try:
        try:
            result = await asyncio.wait_for(_job(data, operation, page, name, started), TIMEOUT)
            succeeded = True
            return result
        except asyncio.TimeoutError:
            raise PDFError('PDF processing timed out') from None
        except (OSError, BrokenPipeError) as exc:
            raise PDFError('Docker worker unavailable') from exc
    finally:
        # Shield cleanup from cancellation, including repeated cancellation requests.
        cleanup = asyncio.create_task(_remove(name)) if started else None
        cancelled = False
        while cleanup is not None and not cleanup.done():
            try:
                await asyncio.shield(cleanup)
            except asyncio.CancelledError:
                cancelled = True
            except Exception:
                break
        if cleanup is not None:
            try:
                cleanup.result()
            except Exception as exc:
                raise PDFError(f'Cleanup uncertain for pending job {name}; manual recovery required') from exc
        if succeeded and not cancelled and started:
            await _verify_removed(name)
            _resolve(name)
        elif started:
            error = sys.exc_info()[1]
            if isinstance(error, PDFError):
                error.args = (f'{error}; pending job {name}; manual recovery required',)
        if cancelled:
            raise asyncio.CancelledError


def main():
    parser = argparse.ArgumentParser(description='Run one experimental containerised PDF job')
    parser.add_argument('pdf', type=Path)
    parser.add_argument('operation', choices=('count', 'inspect', 'evidence'))
    parser.add_argument('--page', type=int, default=0)
    args = parser.parse_args()
    try:
        with args.pdf.open('rb') as file:
            data = file.read(MAX_FILE + 1)
        result = asyncio.run(run_container_pdf(data, args.operation, args.page))
        print(json.dumps(result, ensure_ascii=False, allow_nan=False))
    except (OSError, PDFError) as exc:
        print(f'PDF job failed: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
