# Starts the Python sidecar for desktop UI development.
# Run from the frontend folder: npm run dev:backend

$ErrorActionPreference = 'Stop'

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot '..\..')
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$backend = Join-Path $projectRoot 'backend'

if (-not (Test-Path $python)) {
    throw "Python virtual environment not found at $python. Create it first: python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt"
}

$env:LOCAL_MODE = 'true'
$env:ENVIRONMENT = 'development'
$env:HOST = '127.0.0.1'
$env:PORT = '8787'

Push-Location $backend
try {
    & $python -m uvicorn app.main:app --host 127.0.0.1 --port 8787 --reload
}
finally {
    Pop-Location
}
