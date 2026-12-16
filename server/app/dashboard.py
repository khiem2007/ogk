"""Serve only the built Dashboard, after all API routes have been registered."""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles


def mount_dashboard(app: FastAPI, directory: Path | None = None) -> bool:
    if directory is None:
        directory = Path(os.environ.get('OGK_DASHBOARD_DIR', Path(__file__).resolve().parents[2] / 'dashboard' / 'dist'))
    if not (directory / 'index.html').is_file():
        return False  # API development and tests need no Node build.
    app.mount('/', StaticFiles(directory=directory, html=True), name='dashboard')
    return True
