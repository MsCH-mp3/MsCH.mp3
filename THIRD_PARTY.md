# Third-party software

Not stored in this repository; installed by `pip`, downloaded when needed, or added by whoever builds the app.

| Part | License | Used for |
| --- | --- | --- |
| [Flask](https://github.com/pallets/flask) and its dependencies | BSD-3-Clause | the local server |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | Unlicense | search and stream addresses |
| [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) | BSD-2-Clause | ships an FFmpeg program |
| [FFmpeg](https://ffmpeg.org) (the gyan.dev build inside imageio-ffmpeg) | GPL-3.0 | audio and video work |
| [NumPy](https://numpy.org) | BSD-3-Clause | sound analysis |
| [pywebview](https://github.com/r0x0r/pywebview) | BSD-3-Clause | the app window |
| [pythonnet](https://github.com/pythonnet/pythonnet) | MIT | used by pywebview on Windows |
| [PyInstaller](https://pyinstaller.org) | GPL-2.0 with an exception for built programs | building the .exe |
| [ONNX Runtime](https://github.com/microsoft/onnxruntime) (optional) | MIT | voice separation |
| UVR-MDX-NET-Voc_FT model, [Ultimate Vocal Remover](https://github.com/Anjok07/ultimatevocalremovergui) (optional) | credit the UVR authors | voice separation |
| [wav2vec2-base-960h](https://huggingface.co/facebook/wav2vec2-base-960h) (Meta), tuned further on singing, `w2v_align.onnx` (optional) | Apache-2.0 | when a word is sung |
| MMS forced aligner ([torchaudio MMS_FA](https://pytorch.org/audio/stable/pipelines.html), Meta), made smaller, `mms_align.onnx` (optional) | CC-BY-NC-4.0: not for commercial use | the same in other languages |
| [Whisper small](https://github.com/openai/whisper) through [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (optional) | MIT | which line is sung where |
| NVIDIA cuBLAS (in the built Setup) | NVIDIA CUDA EULA | Whisper on an NVIDIA card |
| [cloudflared](https://github.com/cloudflare/cloudflared) (downloaded only on request) | Apache-2.0 | public Jam link |

If you give a built `.exe` to other people, it contains FFmpeg under the GPL: keep the source available.

## Sounds and pictures

The sounds in `assets/sfx_*.mp3`, the videos `dlc_src/layout/preset*.mp4` and the pictures `dlc_src/styles/aero-*`
were made by other people and are not covered by the project's license: authors and sources are in
[CREDITS.md](CREDITS.md).

Windows, YouTube, Spotify and other product names belong to their owners.
