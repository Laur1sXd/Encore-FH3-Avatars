# Build and install on Windows

## Requirements

- Python 3.11 or newer, the .NET 9 SDK, Zig, and a Windows SDK with the x64 `kernel32.lib` and `cabinet.lib` import libraries.
- A local checkout of [ForzaTechStudio](https://github.com/D3FEKT/ForzaTechStudio) at `4f373c5fb192551ce5249e320dd79b1399b693ca`. Its ModelImporter and bundled Windows texture reader are used by the local build.
- Your local FH3 data folder containing `media/drivers/fd1.zip` through `fd7.zip`, `md1.zip` through `md7.zip`, and `media/_library/Textures.zip`.
- The original Windows x64 `Encore.exe` for Encore 2.1.6. An existing `Encore.original.exe` backup from this mod is also suitable.
- Your stock Encore avatar pack. Open the Avatar Editor in stock Encore once to populate the cache. Use the directory under `%LOCALAPPDATA%\Encore\cache\avatar` that contains `AvatarAssetPack.toc`, `manifest.json`, and `tables\skeleton.bin`.

## Build

From the repository folder in PowerShell, substitute your local paths for the examples below.

```powershell
python -m pip install -r requirements.txt
git clone https://github.com/D3FEKT/ForzaTechStudio.git
git -C ForzaTechStudio checkout 4f373c5fb192551ce5249e320dd79b1399b693ca

$versionDir = Join-Path $env:LOCALAPPDATA 'Programs\Encore\versions\2.1.6'
$stockPack = Join-Path $env:LOCALAPPDATA 'Encore\cache\avatar\YOUR_PACK_FOLDER'
python build.py --fh3 'D:\Games\FH3\Mount' --stock-pack $stockPack `
  --encore-exe (Join-Path $versionDir 'Encore.exe') --studio .\ForzaTechStudio `
  --zig 'C:\Tools\zig\zig.exe'
```

The builder checks the exact Encore executable hash, converts all 14 drivers, and writes the DLL, patched launcher, and checksum manifests to `dist`. It runs a cold-cache extraction check, verifies every file and catalog record, and tests cache reuse and repair before copying the final files into `dist`.

## Install

Close Encore. The following command checks the local build and target installation, backs up the stock launcher as `Encore.original.exe`, and puts the DLL and loader in the Encore version folder.

```powershell
python install.py --encore-dir $versionDir
```

Launch Encore normally, then use **Settings → Profile → Avatar → Choose New Avatar**.

## Restore

Save a standard Encore avatar first if a converted driver is selected. Close Encore and run the command below using the same build folder. Restore puts the original launcher back. You can remove the unused `EncoreFH3Avatars.dll` from the version folder afterward.

```powershell
python install.py --encore-dir $versionDir --restore
```

## Troubleshooting

- **Unsupported Encore executable.** Verify that the input is the original x64 version of Encore 2.1.6. If it is already patched, provide the `Encore.original.exe` backup to `build.py`.
- **SDK libraries missing.** Install a Windows SDK or pass its `um\x64` library directory with `--sdk-lib`.
- **The picker shows stock avatars.** Use **Choose New Avatar** after initial setup. Check that the generated loader and `EncoreFH3Avatars.dll` sit together in the active Encore version directory. An `ENCORE_AVATAR_DIR` override takes precedence over the mod.
- **Asset pack error.** Check that the input pack came from stock Encore and is complete. A local `dist\build.json` lists the expected asset hashes. If a custom pack was already cached, close Encore and rename its `%LOCALAPPDATA%\Encore\cache\fh3-avatar-*` folder to let the DLL rebuild it.
- **Build failure.** Open a [bug report](https://github.com/Laur1sXd/Encore-FH3-Avatars/issues/new?template=bug_report.md) with the relevant error, input versions, and steps to reproduce it. Keep local game files and account information out of reports.
