"""Experimental single-job operator launcher; not a hosted sandbox or broker."""
import argparse
import asyncio
import json
from pathlib import Path
import secrets
import sys

from api.pdf_process import MAX_FILE, MAX_OUTPUT, PDFError, TIMEOUT, _validate

IMAGE = 'sha256:381a86d1962100ec94f29e6a92adee917788fb64f2f82fa124be7ce7555891c6'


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
    name = 'rtl-pdf-' + secrets.token_hex(16)
    started = []
    try:
        try:
            return await asyncio.wait_for(_job(data, operation, page, name, started), TIMEOUT)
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
        if cleanup is not None:
            cleanup.result()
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
