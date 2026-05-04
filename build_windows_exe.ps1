$ErrorActionPreference = "Stop"

$AppName = "ETC-Linkam-T95-FTIR600"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvDir = if ($env:VENV_DIR) { $env:VENV_DIR } else { Join-Path $ScriptDir ".venv-windows-build" }
$PythonBin = if ($env:PYTHON_BIN) { $env:PYTHON_BIN } else { "python" }

Set-Location $ScriptDir

$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    & $PythonBin -m venv $VenvDir
}

& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -r requirements.txt "pyinstaller>=6"
& $VenvPython -m PyInstaller --noconfirm --clean ETC-Linkam-T95-FTIR600-windows.spec

$ExePath = Join-Path $ScriptDir "dist\$AppName.exe"
if (-not (Test-Path $ExePath)) {
    throw "Expected executable was not created: $ExePath"
}

Write-Host "Created $ExePath"
