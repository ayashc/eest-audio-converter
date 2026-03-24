
# Eest Audio Converter (WIP, Early Pre-Release)

Desktop FLAC to MP3 converter with metadata and cover art preservation.

## Features
- Convert FLAC to MP3 (for now onlu tjat option is available)
- Preserve tags
- Preserve embedded cover art
- Folder conversion
- Recursive scan
- Select output folder
- Windows desktop UI

## Download
Download the latest Windows build from the Releases page.

## Usage
1. Open the app
2. Choose a FLAC file or folder
3. Choose output folder
4. Select bitrate (optional)
5. Click Convert

## Build from source
```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m PyInstaller --noconfirm --clean --windowed --onefile --name "EestAudioConverter" --icon assets\eest_audio_converter.ico app.py
=======
# eest-audio-converter
Desktop FLAC to MP3 converter with metadata and cover art preservation

