# Installs Stentor into this folder: Python, packages, the speech model and a Start menu shortcut.
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
Set-Location $root

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    throw 'Stentor needs uv. Install it with: winget install astral-sh.uv'
}
$env:UV_PYTHON_INSTALL_DIR = "$root\.python"
$env:UV_LINK_MODE = 'copy'

uv python install 3.11
if ($LASTEXITCODE) { throw 'Python install failed.' }
uv venv --clear --managed-python --python 3.11 .venv
if ($LASTEXITCODE) { throw 'Creating the environment failed.' }
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
if ($LASTEXITCODE) { throw 'Package install failed.' }

function Install-Model($group, $name, $folder, $check, $size, $hash) {
    if (Test-Path "$root\models\$folder\$check") { return }
    $archive = "$root\models\$name.tar.bz2"
    New-Item -ItemType Directory -Force "$root\models" | Out-Null
    Write-Host "Downloading $name ($size)..."
    curl.exe -L --fail -o $archive "https://github.com/k2-fsa/sherpa-onnx/releases/download/$group/$name.tar.bz2"
    if ($LASTEXITCODE) { throw 'Model download failed.' }
    tar.exe -xjf $archive -C "$root\models"
    if ($LASTEXITCODE) { throw 'Unpacking the model failed.' }
    Remove-Item $archive
    # Refuse a model that is not the exact file Stentor was tested with.
    if ((Get-FileHash "$root\models\$name\$check" -Algorithm SHA256).Hash -ne $hash) {
        Remove-Item -Recurse -Force "$root\models\$name"
        throw "$name does not match the expected file, so it was deleted."
    }
    Rename-Item "$root\models\$name" $folder
}
Install-Model 'asr-models' 'sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8' 'parakeet-v2' 'encoder.int8.onnx' '482 MB' `
    '92a10bd9c23936ea0566c29f963bc57c2a5df4261b6a8921c39abea66557ca8b'
Install-Model 'punctuation-models' 'sherpa-onnx-online-punct-en-2024-08-06' 'punct-en' 'model.int8.onnx' '31 MB' `
    '9d611f445fe4a46186080fe161be6059d87d72eb88d3a8cb00c1a06e83a6067e'

.venv\Scripts\python.exe scripts\make_icon.py
if ($LASTEXITCODE) { throw 'Making the icon failed.' }
$python = .venv\Scripts\python.exe -c "import sys; print(sys.base_prefix)"
$link = (New-Object -ComObject WScript.Shell).CreateShortcut(
    "$([Environment]::GetFolderPath('Programs'))\Stentor.lnk")
$link.TargetPath = "$python\pythonw.exe"
$link.Arguments = "`"$root\stentor.pyw`""
$link.WorkingDirectory = $root
$link.IconLocation = "$root\data\stentor.ico"
$link.Description = 'Hold a key, talk, and the text lands at your cursor'
$link.Save()
Write-Host 'Done. Open Stentor from the Start menu.'
