#!/usr/bin/env bash
# Builds the FastAPI sidecar with PyInstaller and places the onedir bundle where
# Tauri expects a resource: src-tauri/sidecar/ai-researcher-api
#
# Run from the frontend folder: npm run package:sidecar:unix
# Prerequisites: backend dependencies installed in the repository .venv.
set -euo pipefail

script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
project_root="$(cd "${script_dir}/../.." && pwd)"
frontend="$(cd "${script_dir}/.." && pwd)"
python="${project_root}/.venv/bin/python"
backend="${project_root}/backend"
dist="${backend}/build/sidecar-dist"
work="${backend}/build/sidecar-work"

if [[ ! -x "${python}" ]]; then
  echo "Python virtual environment not found at ${python}." >&2
  exit 1
fi

if ! "${python}" -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('PyInstaller') else 1)"; then
  echo "PyInstaller is missing; installing it into the project venv..."
  "${python}" -m pip install pyinstaller
fi

cd "${backend}"
"${python}" -m PyInstaller \
  --noconfirm \
  --clean \
  --onedir \
  --name ai-researcher-api \
  --distpath "${dist}" \
  --workpath "${work}" \
  --specpath "${work}" \
  --paths "${backend}" \
  --collect-all uvicorn \
  --collect-all fastapi \
  --collect-all starlette \
  --collect-all pydantic \
  --collect-all pydantic_settings \
  --collect-all sqlalchemy \
  --collect-all pymupdf \
  --collect-all trafilatura \
  --collect-all docx \
  --collect-all feedparser \
  desktop_entry.py

source_dir="${dist}/ai-researcher-api"
target="${frontend}/src-tauri/sidecar"
if [[ ! -f "${source_dir}/ai-researcher-api" ]]; then
  echo "PyInstaller output not found at ${source_dir}." >&2
  exit 1
fi
rm -rf "${target}"
cp -R "${source_dir}" "${target}"

echo "Sidecar ready: ${target}"
