# MsCH.mp3: builds the voice engine, the add-ons, Setup and Update (release\). Made by Renderr.
# Needs: .venv (the app, Python 3.15) and .venv312 (the voice engine: Python 3.12 + onnxruntime-directml + faster-whisper + uroman).
# No one-file packer: Setup is made with NSIS, and the app is the official, signed Python with readable code (see starter\, pack_app.py, pack_voice.py).
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$py = '.venv\Scripts\python.exe'; $py312 = '.venv312\Scripts\python.exe'
New-Item -ItemType Directory -Force release | Out-Null
if ((Test-Path $py312) -and (Test-Path 'models\UVR-MDX-NET-Voc_FT.onnx')) {
  & $py312 pack_voice.py build_voice
  if ($LASTEXITCODE) { throw 'voice engine failed' }
} else { 'voice engine: skipped (.venv312 or models\ missing)' }
& $py make_dlc.py
if ($LASTEXITCODE) { throw 'make_dlc failed' }
& $py pack_setup.py
if ($LASTEXITCODE) { throw 'pack_setup failed' }
Remove-Item -Recurse -Force build_voice -ErrorAction SilentlyContinue
'BUILD DONE'
Get-ChildItem release | Where-Object { -not $_.PSIsContainer } | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize
