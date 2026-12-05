"""Build the single-file FH3 add-on from the existing local avatar pack."""

import ctypes as C
import os
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import subprocess

ROOT = Path(os.environ["ENCORE_BUILD_WORK"])
SOURCE = Path(__file__).resolve().parents[1] / "src"
PACK = ROOT / "encore-driver-addons-retargeted"
STAGE = Path(os.environ["ENCORE_BUILD_OUTPUT"])
STAGE.mkdir(exist_ok=True)
DLL = STAGE / "EncoreFH3Avatars.dll"
CHUNK_SIZE = 1024 * 1024
SUFFIX = b"\x00\x00"
DWORD = C.c_ulong
SIZE = C.c_size_t
HANDLE = C.c_void_p


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


catalog = json.loads((PACK / "catalog.json").read_text())
records = [(PACK / item["metadata"]).read_bytes() for item in catalog]
assert len(records) == 14 and all(len(record) == 1000 for record in records)
metadata = b"".join(records)
(STAGE / "catalog.inc").write_text("\n".join(
    ", ".join(f"0x{byte:02x}" for byte in metadata[pos:pos + 20]) + ","
    for pos in range(0, len(metadata), 20)))

paths = {p.relative_to(PACK).as_posix(): p for p in PACK.rglob("*") if p.is_file()}
archive = STAGE / "avatar-payload.bin"
cabinet = C.WinDLL("cabinet", use_last_error=True)
cabinet.CreateCompressor.argtypes = [DWORD, C.c_void_p, C.POINTER(HANDLE)]
cabinet.CreateCompressor.restype = C.c_int
cabinet.Compress.argtypes = [HANDLE, C.c_void_p, SIZE, C.c_void_p, SIZE, C.POINTER(SIZE)]
cabinet.Compress.restype = C.c_int
cabinet.CloseCompressor.argtypes = [HANDLE]
compressor = HANDLE()
if not cabinet.CreateCompressor(4, None, C.byref(compressor)):
    raise C.WinError(C.get_last_error())
buffer = C.create_string_buffer(CHUNK_SIZE * 2)


def padded(output, value):
    output.write(value)
    output.write(bytes(-len(value) % 4))


print(f"Compressing {len(paths)} pack files", flush=True)
try:
    with archive.open("wb") as output:
        output.write(struct.pack("<I", len(paths)))
        for name, path in sorted(paths.items(), key=lambda item: (item[0] == "manifest.json", item[0])):
            path_parts = PurePosixPath(name).parts
            assert all(part not in ("", ".", "..") and not any(c in part for c in ":\\") for part in path_parts)
            encoded = ("\\" + "\\".join(path_parts)).encode("utf-16-le") + SUFFIX
            size = path.stat().st_size
            output.write(struct.pack("<III", len(encoded), size, (size + CHUNK_SIZE - 1) // CHUNK_SIZE))
            padded(output, encoded)
            with path.open("rb") as stream:
                while original := stream.read(CHUNK_SIZE):
                    stored_size = SIZE()
                    okay = cabinet.Compress(compressor, original, len(original), buffer, len(buffer), C.byref(stored_size))
                    if not okay:
                        raise C.WinError(C.get_last_error())
                    stored = buffer.raw[:stored_size.value] if stored_size.value < len(original) else original
                    output.write(struct.pack("<II", len(original), len(stored)))
                    padded(output, stored)
finally:
    cabinet.CloseCompressor(compressor)

folder = "fh3-avatar-" + sha(archive)[:16]
(STAGE / "cache-key.h").write_text(f'#define CACHE_FOLDER L"{folder}"\n')
(STAGE / "payload.s").write_text(f'.section .rdata,"dr"\n.balign 16\n.globl avatar_payload\navatar_payload:\n.incbin "{archive.as_posix()}"\n')

zig = os.environ["ENCORE_ZIG"]
sdk = Path(os.environ["ENCORE_WINDOWS_SDK_LIB"])


def compile(*args):
    subprocess.run([str(zig), *map(str, args)], check=True)


compile("-cc1", "-triple", "x86_64-pc-windows-msvc", "-std=c11", "-fdeclspec", "-O2", "-emit-obj",
        "-I", STAGE, SOURCE / "single-catalog.c", "-o", STAGE / "catalog.obj")
compile("-cc1as", "-triple", "x86_64-pc-windows-msvc", "-filetype", "obj",
        STAGE / "payload.s", "-o", STAGE / "payload.obj")
compile("lld-link", "/dll", "/noentry", "/nodefaultlib", "/machine:x64", "/Brepro", f"/out:{DLL}",
        STAGE / "catalog.obj", STAGE / "payload.obj", sdk / "kernel32.lib", sdk / "cabinet.lib")
(STAGE / "build.json").write_text(json.dumps({
    "cache_folder": folder, "dll_sha256": sha(DLL), "catalog_sha256": hashlib.sha256(metadata).hexdigest(),
    "files": {name: sha(path) for name, path in paths.items()},
}, indent=2) + "\n")
print(f"Built {DLL.name}, {DLL.stat().st_size:,} bytes")
