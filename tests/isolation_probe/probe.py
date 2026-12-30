"""Synthetic worker: reports observations through the normal worker error envelope."""
import errno
import json
import os
import socket
import subprocess
import sys
import time

request = json.loads(sys.stdin.buffer.readline())
config = json.loads(sys.stdin.buffer.read()[5:])
if request['page'] == 1:
    time.sleep(60)
if request['page'] == 3:
    chunks = []
    while True:
        chunks.append(bytearray(8 * 1024 * 1024))
if request['page'] == 2:
    sys.stdout.write('x' * (9 * 1024 * 1024))
    sys.stdout.flush()
    sys.exit()

def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError as exc:
        return 'error:' + str(exc.errno)

status = dict(line.split(':', 1) for line in read('/proc/self/status').splitlines() if ':' in line)
report = {'uid': os.getuid(), 'gid': os.getgid(), 'caps': status['CapEff'].strip(),
          'seccomp': status['Seccomp'].strip(), 'nnp': status['NoNewPrivs'].strip(),
          'memory': read('/sys/fs/cgroup/memory.max'), 'cpu': read('/sys/fs/cgroup/cpu.max'),
          'pids': read('/sys/fs/cgroup/pids.max'),
          'host_marker': os.path.exists(config['marker']),
          'host_account_file': os.path.exists(config['account_path']),
          'host_account_marker': config['account_marker'] in read('/etc/passwd'),
          'env_marker': 'RTL_SYNTHETIC_MARKER' in os.environ,
          'docker_sock': os.path.exists('/var/run/docker.sock'),
          'home_docker': os.path.exists('/root/.docker/config.json')}
try:
    with open('/rtl-probe', 'w') as f:
        f.write('synthetic')
    report['root_write'] = 'allowed'
except OSError as exc:
    report['root_write'] = errno.errorcode.get(exc.errno, str(exc.errno))
try:
    with socket.create_connection((config['address'], config['port']), timeout=2) as sock:
        sock.sendall(b'GET / HTTP/1.0\r\nHost: test\r\n\r\n')
        report['network'] = 'connected' if sock.recv(128) else 'empty'
except OSError as exc:
    report['network'] = errno.errorcode.get(exc.errno, str(exc.errno))
try:
    with open('/tmp/exec-probe', 'w') as f:
        f.write('#!/bin/sh\nexit 0\n')
    os.chmod('/tmp/exec-probe', 0o755)
    subprocess.run(['/tmp/exec-probe'], check=True)
    report['tmp_exec'] = 'allowed'
except OSError as exc:
    report['tmp_exec'] = errno.errorcode.get(exc.errno, str(exc.errno))
finally:
    os.unlink('/tmp/exec-probe')
try:
    raw = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)
    raw.close()
    report['raw_socket'] = 'allowed'
except OSError as exc:
    report['raw_socket'] = errno.errorcode.get(exc.errno, str(exc.errno))
written = 0
try:
    with open('/tmp/fill', 'wb') as f:
        chunk = b'x' * 1048576
        while written < 18 * 1048576:
            f.write(chunk)
            written += len(chunk)
except OSError as exc:
    report['scratch_errno'] = errno.errorcode.get(exc.errno, str(exc.errno))
finally:
    try:
        os.unlink('/tmp/fill')
    except FileNotFoundError:
        pass
report['scratch_bytes'] = written
# Fill the PID cgroup with children that wait until the parent releases them.
children = []
read_fd, write_fd = os.pipe()
try:
    while len(children) < 40:
        try:
            child = os.fork()
        except OSError as exc:
            report['fork_error'] = errno.errorcode.get(exc.errno, str(exc.errno))
            break
        if child == 0:
            os.close(write_fd)
            os.read(read_fd, 1)
            os._exit(0)
        children.append(child)
finally:
    os.close(write_fd)
    os.close(read_fd)
    for child in children:
        os.waitpid(child, 0)
report['forked'] = len(children)
print(json.dumps({'ok': False, 'error': json.dumps(report, separators=(',', ':'))}))
