# Encore FH3 Avatars

Use the 14 drivers from Forza Horizon 3's character select as animated avatars in Encore 2.1.6 for Windows. The drivers keep their FH3 proportions and are scaled to Encore's avatar height. They use the editor's existing animations.

## Compatibility

- **Host:** Encore 2.1.6 for Windows x64, with the version-specific loader built by this project.
- **Assets:** An existing local copy of FH3 with the Xbox One driver archives. The Opus 1.0.125.0 data was used for testing.
- **Where it runs:** Encore's Avatar Editor. FH3 Mod Platform and an active FH3 session are unnecessary.
- **Scope:** The editor runs locally. Display of these avatars to other players is unverified.

## Build and install

Follow the [build guide](docs/build.md) to create the DLL and compatible loader from your own files. The loader is set up once. The mod itself is one file, `EncoreFH3Avatars.dll`, beside `Encore.exe` in `C:\Users\<yourname>\AppData\Local\Programs\Encore\versions\2.1.6`. Encore extracts the assets to its cache on first launch.

Open Encore normally, then go to **Settings → Profile → Avatar → Choose New Avatar**. The first 14 slots across pages 1–3 follow the FH3 character order. The remaining 86 slots in the standard picker still contain Encore choices. If Encore opens its initial setup picker, finish setup and reopen **Choose New Avatar** from the editor. Encore asks before replacing your saved avatar.

The [build guide](docs/build.md) also covers restoring Encore and troubleshooting. See [CHANGELOG.md](CHANGELOG.md) for project history and [third-party notices](docs/third-party.md) for credits and license information.

This repository contains source code. The local build needs FH3 models and textures plus Encore's stock avatar pack and launcher executable from your installation. Generated binaries and assets stay in the local build output.
