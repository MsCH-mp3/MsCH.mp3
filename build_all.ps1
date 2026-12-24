# MsCH.COM: builds the app, the voice separation worker, Uninstall, Setup and Update (release\). Made by Renderr.
# Raise the last number in version.txt by hand before every build.
# Needs: .venv (the app, Python 3.15) and .venv312 (the voice separation: Python 3.12 + onnxruntime-directml + numpy + pyinstaller),
# models\UVR-MDX-NET-Voc_FT.onnx.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
New-Item -ItemType Directory -Force release | Out-Null
$py = '.venv\Scripts\python.exe'
$py312 = '.venv312\Scripts\python.exe'
$ver = (Get-Content version.txt -Raw).Trim()
"version $ver"
& $py version_info.py   # (name, version and author shown in the Properties of each .exe)
if ($LASTEXITCODE) { throw 'version info failed' }

# the voice separation engine (sep.exe + the AI model), its own Python 3.12; make_dlc.py packs it as the hidden "voice" add-on
# (installed only with Karaoke / Mashup). Raise its "version" in make_dlc.py when sepworker.py or the model changes.
$S = 'build_sep'
if ((Test-Path $py312) -and (Test-Path models\UVR-MDX-NET-Voc_FT.onnx)) {   # (voice separation is optional)
if (Test-Path $S) { Remove-Item -Recurse -Force $S }
& $py312 -m PyInstaller --noconfirm --clean --onedir --windowed --name sep --icon "$PWD\logo.ico" --version-file "$PWD\build_info\sep.txt" --collect-binaries onnxruntime --hidden-import w2valign --collect-all uroman --collect-all faster_whisper --collect-all ctranslate2 --collect-all tokenizers --exclude-module tkinter --exclude-module torch `
  --specpath $S --workpath "$S\w" --distpath "$S\out" sepworker.py
if ($LASTEXITCODE) { throw 'sep build failed' }
New-Item -ItemType Directory -Force "$S\out\sep\models" | Out-Null
Copy-Item models\*.onnx,models\*_vocab.json "$S\out\sep\models\" -Force; foreach ($d in 'whisper-small', 'cuda') { if (Test-Path models\$d) { Copy-Item models\$d "$S\out\sep\models\" -Recurse -Force } }
} else { Write-Warning 'No .venv312 or model: building without voice separation' }

& $py make_dlc.py
if ($LASTEXITCODE) { throw 'make_dlc failed' }

& $py -m PyInstaller --noconfirm --clean --onefile --windowed --name 'MsCH.COM' --icon logo.ico --version-file "$PWD\build_info\app.txt" `
  --add-data 'index.html;.' --add-data 'overlay.html;.' --add-data 'guest.html;.' --add-data 'phone.html;.' `
  --add-data 'songs.txt;.' --add-data 'mixes.txt;.' --add-data 'songseed.json;.' --add-data 'assets;assets' --add-data 'logo.ico;.' --add-data 'version.txt;.' `
  --hidden-import mashdsp --hidden-import numpy --collect-all yt_dlp --collect-all imageio_ffmpeg --collect-all winrt --exclude-module vosk --exclude-module sounddevice --exclude-module _sounddevice desktop.py
if ($LASTEXITCODE) { throw 'main build failed' }

$W = 'build_installer'
if (Test-Path $W) { Remove-Item -Recurse -Force $W }
New-Item -ItemType Directory -Force "$W\payload\add-ons" | Out-Null
Copy-Item release\add-ons\*.mmdlc "$W\payload\add-ons\" -Force -Exclude "Misaki*.mmdlc"   # (Misaki is only a separate add-on file: not in Setup, not in Update)

& $py -m PyInstaller --noconfirm --clean --onefile --windowed --name Uninstall --icon "$PWD\logo.ico" --version-file "$PWD\build_info\uninstall.txt" `
  --add-data "$PWD\logo.ico;." --add-data "$PWD\version.txt;." --add-data "$PWD\dlc_src\visuals\title2.png;assets" `
  --specpath $W --workpath "$W\w1" --distpath "$W\out" installer.py
if ($LASTEXITCODE) { throw 'uninstaller build failed' }

Copy-Item dist\MsCH.COM.exe "$W\payload\MsCH.COM.exe" -Force
Copy-Item "$W\out\Uninstall.exe" "$W\payload\Uninstall.exe" -Force
Copy-Item logo.ico "$W\payload\logo.ico" -Force

& $py -m PyInstaller --noconfirm --clean --onefile --windowed --name 'MsCH.COM Setup' --icon "$PWD\logo.ico" --version-file "$PWD\build_info\setup.txt" `
  --add-data "$PWD\logo.ico;." --add-data "$PWD\version.txt;." --add-data "$PWD\dlc_src\visuals\title2.png;assets" --add-data "$PWD\$W\payload;payload" `
  --specpath $W --workpath "$W\w2" --distpath dist installer.py
if ($LASTEXITCODE) { throw 'setup build failed' }

Copy-Item 'dist\MsCH.COM Setup.exe' 'release\MsCH.COM Setup.exe' -Force
Copy-Item "$W\payload\Uninstall.exe" 'release\Uninstall.exe' -Force
Copy-Item 'release\MsCH.COM Setup.exe' 'release\Update.exe' -Force
(Get-FileHash 'release\Update.exe' -Algorithm SHA256).Hash.ToLower() | Set-Content 'release\Update.exe.sha256' -NoNewline
Remove-Item -Recurse -Force build, build_installer, build_sep, build_info -ErrorAction SilentlyContinue
'BUILD DONE'
Get-ChildItem release | Where-Object { -not $_.PSIsContainer } | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize
