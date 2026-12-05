"""Build the Encore avatar add-on on Windows using the caller's local assets."""

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


TOOLS = Path(__file__).resolve().parent / "tools"
STOCK_HASH = "c069c1d9f38ef0caaaea7cb063c97cd6fdf40038d76620b0dd699d287d67f35d"
DRIVERS = [f"{gender}d{number}" for gender in "fm" for number in range(1, 8)]


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fh3", required=True, type=Path, help="FH3 directory containing media/")
    parser.add_argument("--stock-pack", required=True, type=Path, help="Encore cache folder with AvatarAssetPack.toc")
    parser.add_argument("--encore-exe", required=True, type=Path, help="Original Encore 2.1.6 executable")
    probe = parser.add_mutually_exclusive_group(required=True)
    probe.add_argument("--studio", type=Path, help="Local ForzaTechStudio checkout")
    probe.add_argument("--probe", type=Path, help="Previously built ModelProbe.dll")
    parser.add_argument("--zig", default="zig", help="Zig executable path")
    parser.add_argument("--sdk-lib", type=Path, help="Windows SDK um/x64 library directory")
    parser.add_argument("--output", type=Path, default=Path("dist"), help="Local output directory")
    return parser.parse_args()


def main():
    args = arguments()
    if sys.platform != "win32" or sys.maxsize <= 2**32:
        raise SystemExit("Build on Windows with an x64 Python interpreter.")
    fh3 = args.fh3.resolve()
    pack = args.stock_pack.resolve()
    original = args.encore_exe.resolve()
    if not original.is_file() or sha256(original) != STOCK_HASH:
        raise SystemExit("The executable must be the original, supported Encore 2.1.6 Windows x64 build.")
    archives = [fh3 / "media/drivers" / f"{driver}.zip" for driver in DRIVERS]
    inputs = [*archives, fh3 / "media/_library/Textures.zip", pack / "AvatarAssetPack.toc",
              pack / "manifest.json", pack / "tables/skeleton.bin"]
    missing = [str(path) for path in inputs if not path.is_file()]
    if missing:
        raise SystemExit("Missing build inputs\n" + "\n".join(missing))
    zig = shutil.which(args.zig)
    if not zig or not shutil.which("dotnet"):
        raise SystemExit("Zig and dotnet must be available.")
    sdk = args.sdk_lib
    if sdk is None:
        libraries = Path(os.environ["ProgramFiles(x86)"]) / "Windows Kits/10/Lib"
        versions = [path for path in libraries.glob("*.*.*.*") if (path / "um/x64/cabinet.lib").is_file()]
        if not versions:
            raise SystemExit("Install the Windows SDK or pass its library directory with --sdk-lib.")
        sdk = max(versions, key=lambda version: tuple(map(int, version.name.split(".")))) / "um/x64"
    if any(not (sdk / name).is_file() for name in ("cabinet.lib", "kernel32.lib")):
        raise SystemExit("The SDK library directory must contain cabinet.lib and kernel32.lib.")

    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    build_dir = Path(__file__).resolve().parent / "build"
    build_dir.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="local-", dir=build_dir) as temporary:
        work = Path(temporary)
        probe = args.probe.resolve() if args.probe else work / "probe" / "ModelProbe.dll"
        if args.studio:
            project = TOOLS / "ModelProbe/ModelProbe.csproj"
            subprocess.run(["dotnet", "build", str(project), "-c", "Release", "-o", str(probe.parent),
                            f"-p:ForzaTechStudioDir={args.studio.resolve()}"], check=True,
                           env=dict(os.environ, DOTNET_CLI_TELEMETRY_OPTOUT="1"))
        if not probe.is_file():
            raise SystemExit(f"ModelProbe.dll was not found at {probe}")

        env = dict(os.environ, ENCORE_BUILD_WORK=str(work), ENCORE_BUILD_OUTPUT=str(work / "out"),
                   ENCORE_MODEL_PROBE=str(probe), ENCORE_FH3_ROOT=str(fh3), ENCORE_STOCK_PACK=str(pack),
                   ENCORE_STOCK_EXE=str(original), ENCORE_ZIG=zig, ENCORE_WINDOWS_SDK_LIB=str(sdk.resolve()))

        def run(script, *arguments):
            subprocess.run([sys.executable, str(TOOLS / script), *arguments], check=True, env=env)

        for driver, archive in zip(DRIVERS, archives):
            subprocess.run(["dotnet", str(probe), str(archive), str(work / f"{driver}-extract.json")], check=True)
            run("extract-driver-textures.py", driver)
            if driver == "md1":
                run("bake-driver-clothes.py")
            else:
                run("bake-extra-driver.py", driver)
            run("build-encore-addons.py", driver, "--assets-only", "--retargeted")
        run("assemble-driver-catalog.py", "--retargeted")
        run("build-dll.py")
        run("build-loader.py")
        run("check-dll.py", env["ENCORE_BUILD_OUTPUT"])

        for name in ("EncoreFH3Avatars.dll", "Encore.exe", "build.json", "loader.json"):
            shutil.copyfile(work / "out" / name, output / name)
    print(f"Verified build saved to {output}")


if __name__ == "__main__":
    main()
