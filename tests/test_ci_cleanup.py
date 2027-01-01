from scripts.inspect_e2e_cleanup import inspect


def test_cleanup_detects_retained_directory_and_server_processes(tmp_path):
    proc = tmp_path / 'proc'
    proc.mkdir()
    assert inspect(tmp_path, proc)
    remaining = tmp_path / 'rtl-e2e-retained'
    remaining.mkdir()
    assert not inspect(tmp_path, proc)
    remaining.rmdir()
    process = proc / '123'
    process.mkdir()
    for args in (b'python\0-m\0uvicorn\0api.main:app\0', b'next-server (v16)\0'):
        (process / 'cmdline').write_bytes(args)
        assert not inspect(tmp_path, proc)
    (process / 'cmdline').write_bytes(b'python\0unrelated\0')
    assert inspect(tmp_path, proc)
