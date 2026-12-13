# AI Researcher Open

A local-first, open-source AI research companion for Windows (macOS later).
This folder is a self-contained public repository: a Python FastAPI sidecar
wrapped by a Tauri 2 desktop shell.

```text
Ai-Researcher-Open/
  backend/            FastAPI + SQLAlchemy + SQLite FTS5 local RAG
  frontend/           Tauri 2 desktop shell + React UI
```

## What it does

- Local project library: PDFs, web pages and previous research projects.
- SQLite FTS5 keyword retrieval with optional OpenAI/Ollama embeddings.
- Grounded `Ask` over the documents in a project, with extractive answers that
  work without any model key.
- Harvard (Cite Them Right-style) in-text citations and reference lists.
- Multi-agent debate with configurable agents, rounds and source minimums.
- Export to Markdown, HTML, DOCX and BibTeX.
- BYOK for OpenAI, Anthropic, custom OpenAI-compatible APIs and local Ollama.
- No account or login in local mode. Works offline for retrieval and extractive
  answers, with LLM synthesis when a key or local model is configured.

## Requirements

- Windows 10/11 with the WebView2 runtime (installed by the Tauri bundle if missing).
- Python 3.11+ (3.12 recommended).
- Node.js 20+ and npm.
- Rust stable with the MSVC target and Visual Studio C++ Build Tools.
  `src-tauri/rust-toolchain.toml` pins the MSVC toolchain because the Tauri
  Windows build uses it.

## Development quick start

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item .env.example .env
```

Start the API and the desktop shell in two terminals:

```powershell
cd frontend
npm.cmd install
npm.cmd run dev:backend      # FastAPI on http://127.0.0.1:8787
```

```powershell
cd frontend
npm.cmd run tauri:dev        # Vite on :1420 + Tauri window
```

In this mode the Tauri shell looks for an API that is already healthy on port
8787 and reuses it. `frontend/README.md` covers the sidecar lifecycle, packaging
and release builds.

### Backend-only workflow

You can develop the desktop UI in a normal browser while the API runs:

```powershell
cd frontend
npm.cmd run dev:backend
npm.cmd run dev              # http://127.0.0.1:1420
```

Vite proxies `/api` to `127.0.0.1:8787`.

### API and tests

- Health: `http://127.0.0.1:8787/api/health`
- OpenAPI docs: `http://127.0.0.1:8787/docs`
- Admin dashboard is disabled in local mode.
- Tests:

  ```powershell
  cd backend
  ..\.venv\Scripts\python.exe -m pytest
  ```

## Production build

```powershell
cd frontend
npm.cmd install
npm.cmd run package:sidecar   # PyInstaller onedir -> src-tauri/sidecar
npm.cmd run tauri:build
```

`package:sidecar` installs PyInstaller into the repository `.venv` on first use.
The Tauri installer (MSI/NSIS) is written under
`frontend/src-tauri/target/release/bundle/`.

The packaged app stores its database, secrets and imported documents in the
per-user app-data directory (`%APPDATA%\org.airesearcher.open` on Windows), not
inside the installation folder. Set `AI_RESEARCHER_DATA_DIR` before launch to
use a different folder.

## Local-first privacy

- Data stays in `DATA_DIR`: SQLite database, uploaded documents and extracted text.
- In local mode the backend generates strong JWT and AES secrets once and keeps
  them in `DATA_DIR/secrets.json`; no public development defaults are used.
- API keys are encrypted at rest with AES-256-GCM using `APP_ENCRYPTION_KEY`
  (or the generated local secret).
- Documents are scoped to projects; retrieval never crosses projects.
- The sidecar binds to `127.0.0.1` only and is never exposed to the network.

## License

AGPL-3.0-or-later. See `LICENSE`.
