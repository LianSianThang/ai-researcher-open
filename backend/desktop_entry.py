"""Entry point for the bundled desktop sidecar.

Tauri starts this executable with `LOCAL_MODE=true` and a per-app `DATA_DIR`.
Uvicorn binds to localhost only; it is never exposed to the network.
"""

from __future__ import annotations

import logging
import multiprocessing
import os
import sys

import uvicorn

from app.core.config import get_settings
from app.main import create_app


def _ensure_streams() -> None:
    """Windowed PyInstaller builds have no stdout/stderr; give logging somewhere to go."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    devnull = open(os.devnull, "w", encoding="utf-8")
    if sys.stdout is None:
        sys.stdout = devnull
    if sys.stderr is None:
        sys.stderr = devnull


def main() -> None:
    multiprocessing.freeze_support()
    _ensure_streams()
    settings = get_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=str(settings.data_dir / "desktop.log"),
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        encoding="utf-8",
    )
    application = create_app(settings)
    uvicorn.run(
        application,
        host="127.0.0.1",
        port=settings.port,
        log_level="info",
        access_log=False,
        log_config=None,
    )


if __name__ == "__main__":
    main()
