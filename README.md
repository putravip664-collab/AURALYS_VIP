# AURALYS VIP

An original, ad-free local music player prototype built with Python + Kivy.

## Features
- Import audio files using Android's system document picker (no broad storage permission).
- Copies selected audio into the app-private music directory.
- Local library and filename search.
- Play/pause and automatic next-track progression.
- Playlists and Favorites.
- Dark green Auralys interface.
- No advertisements inserted by this app.

This app plays local files selected by the user. It does not provide a catalog of copyrighted music, bypass subscriptions, or remove ads from other services.

## Project files
- `main.py`: Kivy UI, library, playlists, import and playback logic.
- `buildozer.spec`: Android packaging configuration.
- `.github/workflows/android-apk.yml`: optional cloud APK build workflow.

## Run on a desktop Python environment
Install Python 3 and Kivy, then:
```bash
python -m pip install kivy
python main.py
```
Desktop playback uses Kivy's available audio provider. Supported formats depend on the provider and installed codecs.

## Termux notes
Termux is suitable for editing source files and running Python scripts. Kivy GUI and Android APK compilation directly inside Termux are not reliably supported on all Android/ARM setups. Buildozer's Android toolchain is designed for a supported Linux build host; its SDK/NDK host tools may not run natively in Termux.

You can still prepare the project in Termux:
```bash
pkg update -y && pkg upgrade -y
pkg install python git nano zip -y
mkdir -p ~/AURALYS_VIP
cd ~/AURALYS_VIP
```
Copy the project files into this directory and edit with `nano main.py`.

For a reliable APK build, use the included GitHub Actions workflow:
1. Create a private or public GitHub repository.
2. Upload all project files, including `.github/workflows/android-apk.yml`.
3. Open the repository's Actions tab.
4. Run the `Build Auralys Android APK` workflow (or push a commit).
5. Download the `AURALYS-VIP-debug-apk` artifact when the workflow finishes.

## Local Linux build (not native Termux)
On Ubuntu 22.04/24.04 x86_64, install Buildozer prerequisites:
```bash
sudo apt update
sudo apt install -y git zip unzip openjdk-17-jdk python3-pip \
  python3-venv build-essential autoconf libtool pkg-config \
  zlib1g-dev libncurses5-dev libncursesw5-dev cmake \
  libffi-dev libssl-dev
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip setuptools wheel
pip install buildozer cython
buildozer android debug
```
First build downloads Android SDK/NDK and can take a long time. APK output is placed in `bin/`.

## Android compatibility
`android.api = 35` is a conservative example compile target for this starter project, not a claim of Android 17 certification. Newer Android releases may require a newer compile SDK / target SDK and updated python-for-android toolchain. Update the SDK target only after confirming that the selected Buildozer/python-for-android versions support it.

## Important implementation notes
- Android playback uses the native `android.media.MediaPlayer` API through PyJNIus.
- Android import uses `ACTION_OPEN_DOCUMENT` and copies the chosen content URI into private app storage.
- Android audio decoder support depends on the device's media codecs.
- The initial version uses filenames as track titles; ID3 tags, album art, lyrics, gapless playback, notification controls and lock-screen media controls are future enhancements.
- Background playback is not guaranteed in this first version; robust background playback requires a foreground media service and Android notification/media-session integration.
