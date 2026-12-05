"""Install the locally built add-on or restore the original Encore 2.1.6 executable."""

import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

from build import STOCK_HASH, sha256


def copy_atomically(source, destination):
    with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=destination.name + '.', delete=False) as file:
        temporary = Path(file.name)
    try:
        shutil.copyfile(source, temporary)
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--encore-dir", type=Path, required=True, help="Installed Encore 2.1.6 version directory")
    parser.add_argument("--build", type=Path, default=Path("dist"), help="Local build output directory")
    parser.add_argument("--restore", action="store_true", help="Restore Encore.original.exe")
    args = parser.parse_args()
    if sys.platform != "win32":
        raise SystemExit("Install on Windows.")
    app = args.encore_dir / "Encore.exe"
    backup = app.with_name("Encore.original.exe")
    metadata = json.loads((args.build / "loader.json").read_text(encoding="utf-8"))
    if metadata["stock_sha256"] != STOCK_HASH:
        raise SystemExit("The build manifest targets a different Encore executable.")
    host_hash = metadata["host_sha256"]
    active_hash = sha256(app)
    if active_hash not in (STOCK_HASH, host_hash):
        raise SystemExit("The installed Encore.exe does not match the stock or built loader hash.")
    if backup.exists() and sha256(backup) != STOCK_HASH:
        raise SystemExit("Encore.original.exe differs from the original 2.1.6 executable.")
    if args.restore:
        if active_hash != STOCK_HASH:
            copy_atomically(backup, app)
        print("Encore 2.1.6 is using the original executable.")
        return

    if sha256(args.build / app.name) != host_hash:
        raise SystemExit("The built Encore executable differs from the manifest.")
    dll = app.with_name("EncoreFH3Avatars.dll")
    source = args.build / dll.name
    dll_hash = metadata["dll_sha256"]
    if sha256(source) != dll_hash:
        raise SystemExit("The built avatar DLL differs from the manifest.")
    if dll.exists() and sha256(dll) != dll_hash:
        raise SystemExit("A different avatar DLL is already installed. Back it up first.")
    if not backup.exists():
        if active_hash != STOCK_HASH:
            raise SystemExit("The original Encore executable is required as a backup.")
        copy_atomically(app, backup)
    if not dll.exists():
        copy_atomically(source, dll)
    if active_hash == STOCK_HASH:
        copy_atomically(args.build / app.name, app)
    print("Installed EncoreFH3Avatars.dll. Open Encore from its usual shortcut.")


if __name__ == "__main__":
    main()
