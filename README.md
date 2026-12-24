<div align="center">

<img src="docs/icon.png" width="180" alt="The MsCH.mp3 icon">

# MsCH.mp3

**A music player for Windows that looks and sounds the way you want.**

<a href="docs/trailer.mp4"><img src="docs/trailer.webp" width="800" alt="The app: search, artist pages, styles, 3D lyrics, Effects Studio, mixing"></a>

[Video with music](docs/trailer.mp4) · [Download](../../releases) · [What is inside](#what-is-inside) · [Why 1 GB](#why-the-voice-engine-is-so-big)

</div>

## What is inside

### Make it yours

- **17 styles**, from Windows 95 to a glass room in space, light or dark.
- **Your colour** in all of them.
- **Any part on its own:** in Color mode click a button, a window, a title bar or a cover, and give it the shape of another style or its own colour.
- **Layout:** move and resize the windows, add widgets and your own photos.
- **The rest too:** the look of the lyrics, the full screen, even the icon of the app.

| | | |
| :---: | :---: | :---: |
| ![Glass Space](docs/style-glass-space.jpg) | ![Pointy](docs/style-pointy.jpg) | ![Solarpunk](docs/style-solarpunk.jpg) |
| Glass Space | Pointy | Solarpunk |
| ![Flap Board](docs/style-flap-board.jpg) | ![Cassette Futurism](docs/style-cassette.jpg) | ![Windows 95](docs/style-windows-95.jpg) |
| Flap Board | Cassette Futurism | Windows 95 |

Here only the player wears another style:

![The player in another shape](docs/player-shapes.jpg)

### Sing along, word by word

Your PC listens to the singer and lights up every word as it is sung. Lines, colour fill, neon, or letters of real 3D glass.

![Lyrics in 3D glass](docs/lyrics.jpg)

### Bend the sound

| Effects Studio | Mixing |
| :---: | :---: |
| ![Effects Studio](docs/effects.jpg) | ![Mixing](docs/mixing.jpg) |
| Over 60 presets: slowed and reverb, nightcore, 8D, 808, concert hall. Or turn the knobs yourself. | Non-stop: songs run into each other. You say how close to the song, how new, and by whom. |

- **Mashup.** The singer of one song on the music of another, in time and in tune.
- **Karaoke.** Takes the voice out of a song, on your own PC.
- **Even loudness**, smooth transitions, and volume up to 200 %.

### And a lot more

| Authors | Rules |
| :---: | :---: |
| ![An author page](docs/author.jpg) | ![Rules](docs/rules.jpg) |
| Photo, popular songs, albums, and who they made songs with. | *When* a game starts, *then* turn the music down. No code. |

- **Jam.** Friends listen in sync from a link and can add songs.
- **Phone remote**, mini player, music videos, playlists inside playlists, saved MP3s.

## Download

Take `MsCH.mp3-Setup.exe` from [Releases](../../releases) and start it. Windows 10 or 11, no administrator rights needed.

Setup is small. For exact lyrics, karaoke and mashups the player offers the **voice engine** when you first open it: about 1 GB, downloaded in the background and checked. No internet on that PC? Put `AI-Voice-engine.mmdlc` from the same page next to Setup.

### Is it safe?

**[VirusTotal report of `MsCH.mp3-Setup.exe` 1.14.210](https://www.virustotal.com/gui/file/430982b97d0b03e69f458260ea229872a5f3d3d84e712938f853393450a98e5b)**: no detections on the day of release. It is the same file you download. You can check that yourself: its SHA-256 is

```
430982b97d0b03e69f458260ea229872a5f3d3d84e712938f853393450a98e5b
```

The whole code is here: you can read it, or build the app yourself. Setup puts readable files on your PC: the official Python, signed by the Python Software Foundation, and the code of the player next to it. There is no paid signature, so Windows may say it does not know the publisher.

The checksums of all the files are in `SHA256.txt` on the release page.

## Why the voice engine is so big

The voice engine is about 1 GB on purpose. Most players send your music somewhere to be understood. This one brings what it needs, so it happens on your own PC:

| Part | Size | What it does |
| --- | ---: | --- |
| NVIDIA math libraries | 547 MB | make Whisper fast on an NVIDIA card |
| Speech model for 1100+ languages | 303 MB | finds when each word is sung |
| Whisper | 241 MB | hears which line is sung where |
| Speech model tuned on singing | 91 MB | sharper word timing in English |
| Voice separation | 64 MB | karaoke, mashups, lyrics |

(Sizes before packing.) A graphics card makes it quick; without one it still works, only slower.

## Run from source

You need Windows 10 or 11 and Python 3.12 or newer.

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\pip install -r requirements.txt
```
```powershell
.venv\Scripts\python make_dlc.py
```
```powershell
.venv\Scripts\python desktop.py
```

The app opens in its own window. `python app.py` opens it in the browser instead.
Add-ons: **Settings > App > Add-ons** (`make_dlc.py` puts them in `release\add-ons`).

## Build the installer

```powershell
pwsh -File build_all.ps1
```

The result is in `release\`. `MsCH.mp3-Setup.exe` is made with [NSIS 3](https://nsis.sourceforge.io) (`starter\setup.nsi`); set `MAKENSIS` to its `makensis.exe` if it is not installed.

**The voice engine** (exact lyrics, karaoke, mashups) is optional. To build it, make a second environment `.venv312` with Python 3.12
(`onnxruntime-directml`, `numpy`, `faster-whisper`, `uroman`) and unpack `models.zip` from **Releases** into `models\`. Without them the build skips it.

## Your data stays on your PC

There are no accounts, no ads and no telemetry. Playlists and settings are in `mymusic.json` next to the app.
To work, the app asks these services, which therefore see your IP address and what is looked up:

| Service | Used for |
| --- | --- |
| YouTube | search and playback |
| lrclib.net, NetEase Music, KuGou | lyrics |
| Wikipedia, Deezer, iTunes | artists, albums, genres |
| Spotify (public pages) | importing a playlist you paste |
| GitHub / Cloudflare | only if you ask for a public Jam link |

## Safety

- The app listens on your local network so friends and your phone can reach it. They can reach only the Jam
  and the paired-phone pages; the rest answers only to your own PC.
- A Jam or phone connection on the local network is not encrypted. Do not use it on public Wi-Fi.
- **Add-ons are programs.** Install only the ones you trust.
- The builds are not code-signed, so Windows SmartScreen may warn about them.

This is a hobby project that has not had a professional security audit.

## About the music

MsCH.mp3 is not affiliated with YouTube, Google, Spotify, Apple or Deezer. It hosts no music. You are responsible
for how you use it: follow the terms of the services and the copyright law where you live, and save or share only
what you have the right to. The app does not get around YouTube's bot check.

## License

Copyright (C) 2026 Renderr

The code is free software under the [GNU General Public License v3.0](LICENSE): you may use, change and share it,
and what you share must stay open under the same license. It comes with no warranty.

The name **MsCH.mp3**, the logo and the mascot artwork (`assets/logo.png`, `assets/title.png`,
`assets/mascot_*.webp`, `logo.ico`) belong to Renderr and are not covered by the GPL.
If you publish a changed version, give it your own name and pictures.

Some sounds, the preset videos and the Frutiger Aero pictures were made by other people and are not covered by the
GPL either. Their authors, and other people's software, are in [CREDITS.md](CREDITS.md).

Made by Renderr.
