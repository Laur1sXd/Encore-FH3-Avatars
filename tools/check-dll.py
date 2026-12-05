import ctypes as win
import hashlib
import json
import sys
from pathlib import Path
import tempfile


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


stage = Path(sys.argv[1]).resolve()
manifest = json.loads((stage / 'build.json').read_text(encoding='utf-8'))
dll = stage / 'EncoreFH3Avatars.dll'
assert sha256(dll) == manifest['dll_sha256']

with tempfile.TemporaryDirectory(prefix='cache-check-', dir=stage) as temporary:
    local = Path(temporary)
    cache = local / 'Encore' / 'cache' / manifest['cache_folder']
    kernel = win.WinDLL('kernel32', use_last_error=True)
    set_env = kernel.SetEnvironmentVariableW
    set_env.argtypes = [win.c_wchar_p, win.c_wchar_p]
    get_env = kernel.GetEnvironmentVariableW
    get_env.argtypes = [win.c_wchar_p, win.c_wchar_p, win.c_uint32]
    plugin = win.WinDLL(str(dll), use_last_error=True)
    initialize = plugin.EncoreAvatarCatalogInitV1
    initialize.argtypes = [win.c_void_p]
    initialize.restype = win.c_void_p

    assert set_env('LOCALAPPDATA', str(local))
    assert set_env('ENCORE_AVATAR_DIR', 'custom-directory')
    assert not initialize(plugin._handle) and not cache.exists()

    def initialize_and_check():
        assert set_env('ENCORE_AVATAR_DIR', None)
        pointer = initialize(plugin._handle)
        assert pointer, f'Catalog initialization failed (Windows error {win.get_last_error()})'
        assert hashlib.sha256(win.string_at(pointer, 14000)).hexdigest() == manifest['catalog_sha256']
        actual = win.create_unicode_buffer(512)
        assert get_env('ENCORE_AVATAR_DIR', actual, len(actual))
        assert Path(actual.value) == cache

    initialize_and_check()
    files = {path.relative_to(cache).as_posix(): sha256(path) for path in cache.rglob('*') if path.is_file()}
    assert files == manifest['files']
    print(f'Cold cache: {len(files)} files and 14 catalog records match the build')

    toc = cache / 'AvatarAssetPack.toc'
    modified = toc.stat().st_mtime_ns
    initialize_and_check()
    assert toc.stat().st_mtime_ns == modified
    print('Warm cache: reused existing files')

    toc.unlink()
    damaged = cache / 'catalog.json'
    damaged.write_bytes(b'')
    initialize_and_check()
    assert sha256(toc) == files[toc.name]
    assert sha256(damaged) == files[damaged.name]
    assert not list(cache.rglob('*.new'))
    print('Cache repair: restored both missing and truncated files')
