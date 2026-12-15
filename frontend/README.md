# Tauri desktop frontend

Tauri 2 + React shell for the local-first desktop product. It starts and talks
to the Python sidecar in `../backend` on port 8787, and reuses the same design
language as the hosted PWA without depending on the `PWA/` folder at build time.

```text
frontend/
  src/                  React UI (projects, library, ask, debate, export)
  src/components/       Design-system components
  src/lib/              API client, Tauri detection, types and formatters
  src-tauri/            Rust shell, sidecar lifecycle, app-data paths
  scripts/              Backend launcher and PyInstaller packaging
  public/               Icons and static assets
```

Desktop-only surfaces:

- Local library across all projects (`/api/library`, `/api/recall`).
- PDF upload and URL ingestion with full-text status.
- Grounded `Ask` over locally indexed passages.
- Local model management (Ollama, custom OpenAI-compatible endpoints).
- App-data directory ownership and automatic sidecar startup.

## Prerequisites

- Node.js 20+ and npm (use `npm.cmd` on Windows).
- Rust stable. `src-tauri/rust-toolchain.toml` selects the MSVC host target;
  install the Visual Studio C++ Build Tools for the linker.
- The Python virtual environment described in the repository README, because
  both `dev:backend` and `package:sidecar` use it.

```powershell
cd frontend
npm.cmd install
```

## Development

Run the API and the shell in two terminals:

```powershell
npm.cmd run dev:backend
```

```powershell
npm.cmd run tauri:dev
```

`tauri:dev` starts Vite on `http://localhost:1420` and opens the Tauri window.
The Rust shell probes `/api/health` on `127.0.0.1:8787`; if a local-mode API is
already running it reuses it, otherwise it tries to spawn the packaged sidecar.
During ordinary source development the sidecar binary is usually absent, so the
separate `dev:backend` process is the expected path.

To work on the UI in a regular browser instead:

```powershell
npm.cmd run dev
```

Vite proxies `/api` to `127.0.0.1:8787`. API calls go directly to
`http://127.0.0.1:8787/api` when the page runs inside Tauri.

## Sidecar lifecycle

`src-tauri/src/lib.rs`:

1. Checks whether a local-mode API is already healthy on port 8787.
2. Resolves the per-user app-data directory and passes it as `DATA_DIR`.
3. Spawns the bundled `sidecar/ai-researcher-api` process with `LOCAL_MODE=true`
   and `ENVIRONMENT=production`.
4. Keeps the release window hidden until `/api/health` answers, then shows it.
   Routed pages are also held behind a startup panel until health succeeds, so
   their first queries never race the sidecar.
5. Kills the sidecar process when the app exits.

The CSP allows only `self`, the local API on `127.0.0.1:8787` and the Vite dev
server/HMR socket. The desktop-only CORS defaults include `tauri.localhost`,
`tauri://localhost` and the Vite origins.

## Packaging a release

Windows (PowerShell):

```powershell
npm.cmd run package:sidecar
npm.cmd run tauri:build
```

macOS (bash, from the repository root with a `.venv`):

```bash
npm run package:sidecar:unix
npm run tauri:build -- --bundles app,dmg
```

- `package:sidecar` builds `backend/desktop_entry.py` with PyInstaller in
  onedir mode and copies the bundle to `src-tauri/sidecar/`. Tauri ships that
  folder as an app resource, and the Rust shell starts
  `sidecar/ai-researcher-api(.exe)` directly. Onedir starts in a few seconds;
  the older onefile format re-extracted the whole runtime on every launch.
  The folder is gitignored and rebuilt for each platform.
- `package:sidecar:unix` is the macOS/Linux equivalent and uses
  `.venv/bin/python`.
- `tauri:build` runs the production Vite build and compiles the Rust shell.
  Installers land in `src-tauri/target/release/bundle/` (MSI and NSIS on
  Windows, `.app` and `.dmg` on macOS). The target list in
  `src-tauri/tauri.conf.json` is `all`, so each host builds its native formats.
- The bundled Python process writes its SQLite database, documents, generated
  secrets and `desktop.log` to the per-user app-data directory. Set
  `AI_RESEARCHER_DATA_DIR` before launch to relocate it (portable builds and
  tests).


## Checks

```powershell
npm.cmd run typecheck
npm.cmd run build
cd src-tauri
cargo check
```
