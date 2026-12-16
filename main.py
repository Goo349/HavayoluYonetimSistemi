"""Havayolu Operasyon Yönetim Sistemi uygulama giriş noktası."""

from __future__ import annotations

import ctypes
from pathlib import Path
import sys
import tkinter as tk
from tkinter import messagebox

from db.connection import DatabaseError, DatabaseManager
from ui.app import AirlineManagementApp


def _enable_windows_dpi_awareness() -> None:
    """Windows yüksek çözünürlüklü ekranlarda keskin yazı tipi görünümü sağlar."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass


def main() -> None:
    _enable_windows_dpi_awareness()

    base_dir = Path(__file__).resolve().parent
    db_path = base_dir / "havayolu.db"
    schema_path = base_dir / "schema.sql"

    root = tk.Tk()
    try:
        db = DatabaseManager(db_path=db_path, schema_path=schema_path)
    except DatabaseError as exc:
        messagebox.showerror("Başlatma Hatası", str(exc), parent=root)
        root.destroy()
        sys.exit(1)

    AirlineManagementApp(root, db)
    root.mainloop()


if __name__ == "__main__":
    main()
