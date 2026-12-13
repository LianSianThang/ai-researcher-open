# Builds the FastAPI sidecar with PyInstaller and places the onedir bundle where
# Tauri expects a resource: src-tauri/sidecar/ai-researcher-api(.exe)
#
# Run from the frontend folder: npm run package:sidecar
# Prerequisites: backend dependencies installed in the repository .venv.

$ErrorActionPreference = 'Stop'

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot '..\..')
$frontend = Resolve-Path (Join-Path $PSScriptRoot '..')
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$backend = Join-Path $projectRoot 'backend'
$dist = Join-Path $backend 'build\sidecar-dist'
$work = Join-Path $backend 'build\sidecar-work'

if (-not (Test-Path $python)) {
    throw "Python virtual environment not found at $python."
}

$running = Get-Process -Name 'ai-researcher-api*' -ErrorAction SilentlyContinue
if ($running) {
    throw "Stop the running sidecar first (process $($running.Id -join ', '))."
}

& $python -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('PyInstaller') else 1)"
if ($LASTEXITCODE -ne 0) {
    Write-Host 'PyInstaller is missing; installing it into the project venv...'
    & $python -m pip install pyinstaller
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not install PyInstaller.'
    }
}

Push-Location $backend
try {
    & $python -m PyInstaller `
        --noconfirm `
        --clean `
        --onedir `
        --noconsole `
        --name ai-researcher-api `
        --distpath $dist `
        --workpath $work `
        --specpath $work `
        --paths $backend `
        --collect-all uvicorn `
        --collect-all fastapi `
        --collect-all starlette `
        --collect-all pydantic `
        --collect-all pydantic_settings `
        --collect-all sqlalchemy `
        --collect-all pymupdf `
        --collect-all trafilatura `
        --collect-all docx `
        --collect-all feedparser `
        desktop_entry.py
    if ($LASTEXITCODE -ne 0) {
        throw 'PyInstaller failed.'
    }
}
finally {
    Pop-Location
}

$source = Join-Path $dist 'ai-researcher-api'
$target = Join-Path $frontend 'src-tauri\sidecar'
if (-not (Test-Path (Join-Path $source 'ai-researcher-api.exe'))) {
    throw "PyInstaller output not found at $source."
}
if (Test-Path $target) {
    Remove-Item -Recurse -Force $target
}
Copy-Item $source $target -Recurse

Write-Host "Sidecar ready: $target"
