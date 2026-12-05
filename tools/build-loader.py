"""Build the Encore 2.1.6 loader against a local stock executable."""

import hashlib
import os
import json
from pathlib import Path
import runpy
import struct
import subprocess

import pefile

ROOT = Path(os.environ["ENCORE_BUILD_WORK"])
STAGE = Path(os.environ["ENCORE_BUILD_OUTPUT"])
TOOLS = Path(__file__).resolve().parent
STOCK_EXE = Path(os.environ["ENCORE_STOCK_EXE"])
STOCK_HASH = "c069c1d9f38ef0caaaea7cb063c97cd6fdf40038d76620b0dd699d287d67f35d"
PICKER = 0x493333
PICKER_INSTRUCTION = bytes.fromhex("488d9e90070000")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def align(number, boundary):
    return (number + boundary - 1) & -boundary


def make_host():
    exe = STOCK_EXE
    assert sha(exe) == STOCK_HASH, "Unsupported Encore.exe"
    data = bytearray(exe.read_bytes())
    pe = pefile.PE(data=data, fast_load=True)
    pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"]])
    names = {"GetModuleFileNameW", "LoadLibraryExW", "GetProcAddress"}
    imports = {item.name.decode(): item.address - pe.OPTIONAL_HEADER.ImageBase
               for module in pe.DIRECTORY_ENTRY_IMPORT for item in module.imports
               if item.name and item.name.decode() in names}
    host_object = ROOT / "host.obj"
    subprocess.run([os.environ["ENCORE_ZIG"], "-cc1as", "-triple", "x86_64-pc-windows-msvc",
                    "-filetype", "obj", str(TOOLS.parent / "src/host.s"), "-o", str(host_object)], check=True)
    coff = host_object.read_bytes()
    machine, count, _, _, _, opt, _ = struct.unpack_from("<HHIIIHH", coff)
    assert machine == 0x8664 and opt == 0
    code = None
    for index in range(count):
        name, _, _, size, raw, _, _, relocations, _, _ = struct.unpack_from("<8sIIIIIIHHI", coff, 20 + 40 * index)
        if name.rstrip(b"\0") == b".text":
            assert relocations == 0, "Unresolved bridge relocations"
            code = bytearray(coff[raw:raw + size])
            break
    assert code is not None
    marker = code.index(b"PICKMARK")
    code[marker:marker + 8] = b"\x90" * 8
    last = pe.sections[-1]
    sa, fa = pe.OPTIONAL_HEADER.SectionAlignment, pe.OPTIONAL_HEADER.FileAlignment
    bridge = align(last.VirtualAddress + max(last.Misc_VirtualSize, last.SizeOfRawData), sa)
    shader = runpy.run_path(str(TOOLS / "retarget-shader.py"))
    stock_offset, enhanced = shader["vertex_shader"](ROOT, data)
    stock_rva = pe.get_rva_from_offset(stock_offset)
    pointer = shader["POINTER_INSTRUCTION"]
    at = pe.get_offset_from_rva(pointer)
    assert data[at:at + 3] == b"\x48\x8d\x05"
    assert struct.unpack_from("<i", data, at + 3)[0] + pointer + 7 == stock_rva
    struct.pack_into("<i", data, at + 3, bridge + len(code) - pointer - 7)
    at = pe.get_offset_from_rva(shader["LENGTH_INSTRUCTION"])
    assert data[at:at + 8] == bytes.fromhex("48c78424a0000000")
    assert struct.unpack_from("<I", data, at + 8)[0] == shader["SHADER_LENGTH"]
    struct.pack_into("<I", data, at + 8, len(enhanced))
    code.extend(enhanced)
    state = align(bridge + len(code), sa)
    original_entry = pe.OPTIONAL_HEADER.AddressOfEntryPoint
    targets = [imports["GetModuleFileNameW"], imports["LoadLibraryExW"], imports["GetProcAddress"],
               state, original_entry, state]
    for index, target in enumerate(targets, 1):
        signature = struct.pack("<I", 0x60606000 + index)
        assert code.count(signature) == 1
        at = code.index(signature)
        struct.pack_into("<i", code, at, target - bridge - at - 4)

    patch = pe.get_offset_from_rva(PICKER)
    assert data[patch:patch + 7] == PICKER_INSTRUCTION
    picker_entry = bridge + marker + 8
    data[patch:patch + 7] = b"\xe8" + struct.pack("<i", picker_entry - PICKER - 5) + b"\x90\x90"
    table = last.get_file_offset() + 40
    assert table + 80 <= pe.OPTIONAL_HEADER.SizeOfHeaders
    for index, (tag, content, va, flags) in enumerate(((b".avhost", code, bridge, 0x60000020),
                                                        (b".avstate", bytes(8), state, 0xC0000040))):
        raw = align(len(data), fa)
        raw_size = align(len(content), fa)
        at = table + 40 * index
        data[at:at + 40] = struct.pack("<8sIIIIIIHHI", tag, len(content), va, raw_size, raw, 0, 0, 0, 0, flags)
        data += bytes(raw - len(data)) + content + bytes(raw_size - len(content))
    updates = {"AddressOfEntryPoint": bridge, "SizeOfImage": state + sa}
    for name, value in updates.items():
        struct.pack_into("<I", data, pe.OPTIONAL_HEADER.get_field_absolute_offset(name), value)
    struct.pack_into("<H", data, pe.FILE_HEADER.get_field_absolute_offset("NumberOfSections"), len(pe.sections) + 2)
    checked = pefile.PE(data=data, fast_load=True)
    checksum = checked.OPTIONAL_HEADER.get_field_absolute_offset("CheckSum")
    struct.pack_into("<I", data, checksum, checked.generate_checksum())
    (STAGE / "Encore.exe").write_bytes(data)
    return dict(picker_rva=picker_entry, entry_rva=bridge, original_entry_rva=original_entry,
                state_rva=state, stock_sha256=STOCK_HASH, host_sha256=sha(STAGE / "Encore.exe"),
                dll_sha256=sha(STAGE / "EncoreFH3Avatars.dll"))


manifest = make_host()
(STAGE / "loader.json").write_text(json.dumps(manifest, indent=2) + "\n")
print("Built the Encore 2.1.6 loader")
