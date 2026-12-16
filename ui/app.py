"""Ana uygulama penceresi, sol kurumsal menü, ekran yönetimi ve SQL durum çubuğu."""

from __future__ import annotations

from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox

from db.connection import DatabaseError, DatabaseManager, QueryLogEntry
from db.repository import AirlineRepository
from ui.styles import COLORS, FONTS, apply_corporate_theme
from ui.views.bilet_view import BiletView
from ui.views.checkin_bagaj_view import CheckinBagajView
from ui.views.dashboard_view import DashboardView
from ui.views.havalimani_rota_view import HavalimaniRotaView
from ui.views.sefer_view import SeferView
from ui.views.sql_console_view import SqlConsoleView
from ui.views.ucak_view import UcakYonetimiView
from ui.views.yolcu_view import YolcuView


class AirlineManagementApp:
    """Havayolu Operasyon Yönetim Sistemi ana masaüstü uygulaması."""

    def __init__(self, root: tk.Tk, db: DatabaseManager) -> None:
        self.root = root
        self.db = db
        self.repo = AirlineRepository(db)

        self.root.title("Havayolu Operasyon Yönetim Sistemi")
        self.root.geometry("1480x880")
        self.root.minsize(1200, 740)

        apply_corporate_theme(self.root)

        self._nav_buttons: dict[str, tk.Button] = {}
        self._views: dict[str, tk.Frame] = {}
        self._active_key: str | None = None

        self._db_label_var = tk.StringVar(value=f"Veritabanı: {self.db.db_path.name}")
        self._sql_status_var = tk.StringVar(value="Hazır")

        self._build_layout()
        self.db.add_query_listener(self._on_sql_executed)

        # Başlangıç ekranını aç
        self.navigate("dashboard")

    def _build_layout(self) -> None:
        # Ana üst gövde (Sol menü + Sağ içerik)
        body = tk.Frame(self.root, bg=COLORS["bg_app"])
        body.pack(fill="both", expand=True)

        # Sol Kurumsal Menü
        sidebar = tk.Frame(body, bg=COLORS["bg_sidebar"], width=275)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=COLORS["bg_sidebar"], padx=18, pady=18)
        brand.pack(fill="x")
        tk.Label(
            brand,
            text="HAVAYOLU YÖNETİM",
            bg=COLORS["bg_sidebar"],
            fg="#FFFFFF",
            font=("Segoe UI", 11, "bold"),
            anchor="w",
        ).pack(fill="x")
        tk.Label(
            brand,
            text="Operasyon ve Bilet Merkezi",
            bg=COLORS["bg_sidebar"],
            fg=COLORS["text_on_dark_muted"],
            font=("Segoe UI", 8),
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        tk.Frame(sidebar, bg="#334155", height=1).pack(fill="x", padx=14, pady=(0, 10))

        nav_items = [
            ("dashboard", "Genel Bakış"),
            ("sefer", "Uçuş Yönetimi"),
            ("ucak", "Uçak Yönetimi"),
            ("havalimani", "Havalimanı ve Rotalar"),
            ("bilet", "Rezervasyon ve Bilet"),
            ("checkin", "Check-in ve Bagaj"),
            ("yolcu", "Yolcu Yönetimi"),
            ("sql", "SQL Sorgu Konsolu"),
        ]

        nav_container = tk.Frame(sidebar, bg=COLORS["bg_sidebar"])
        nav_container.pack(fill="x", padx=8)

        for key, label in nav_items:
            btn = tk.Button(
                nav_container,
                text=label,
                command=lambda k=key: self.navigate(k),
                bg=COLORS["bg_sidebar"],
                fg=COLORS["text_on_dark"],
                activebackground=COLORS["bg_sidebar_active"],
                activeforeground="#FFFFFF",
                font=FONTS["nav"],
                anchor="w",
                relief="flat",
                bd=0,
                padx=14,
                pady=10,
                cursor="hand2",
            )
            btn.pack(fill="x", pady=1)
            self._nav_buttons[key] = btn

        # Sol alt veritabanı bilgisi ve değiştirme düğmesi
        db_footer = tk.Frame(sidebar, bg=COLORS["bg_sidebar"], padx=14, pady=14)
        db_footer.pack(side="bottom", fill="x")

        tk.Frame(db_footer, bg="#334155", height=1).pack(fill="x", pady=(0, 10))
        tk.Label(
            db_footer,
            textvariable=self._db_label_var,
            bg=COLORS["bg_sidebar"],
            fg=COLORS["text_on_dark_muted"],
            font=("Segoe UI", 8),
            anchor="w",
            wraplength=195,
            justify="left",
        ).pack(fill="x", pady=(0, 8))

        tk.Button(
            db_footer,
            text="Veritabanı Seç...",
            command=self._choose_database,
            bg="#2B3748",
            fg=COLORS["text_on_dark"],
            activebackground=COLORS["bg_sidebar_active"],
            activeforeground="#FFFFFF",
            font=("Segoe UI", 8, "bold"),
            relief="flat",
            bd=0,
            padx=10,
            pady=6,
            cursor="hand2",
        ).pack(fill="x")

        # Sağ İçerik Alanı
        self.content_area = tk.Frame(body, bg=COLORS["bg_app"], padx=18, pady=16)
        self.content_area.pack(side="left", fill="both", expand=True)

        # Tüm modül ekranlarını oluştur
        self._views = {
            "dashboard": DashboardView(self.content_area, self.repo),
            "sefer": SeferView(self.content_area, self.repo),
            "ucak": UcakYonetimiView(self.content_area, self.repo),
            "havalimani": HavalimaniRotaView(self.content_area, self.repo),
            "bilet": BiletView(self.content_area, self.repo),
            "checkin": CheckinBagajView(self.content_area, self.repo),
            "yolcu": YolcuView(self.content_area, self.repo),
            "sql": SqlConsoleView(self.content_area, self.db),
        }

        # Alt Kurumsal Durum Çubuğu
        status_bar = tk.Frame(
            self.root,
            bg=COLORS["bg_surface"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            padx=14,
            pady=5,
        )
        status_bar.pack(side="bottom", fill="x")

        tk.Label(
            status_bar,
            textvariable=self._sql_status_var,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_muted"],
            font=FONTS["mono"],
            anchor="w",
        ).pack(side="left", fill="x", expand=True)

    def navigate(self, key: str) -> None:
        """Seçilen modül ekranını aktif hale getirir ve verilerini yeniler."""
        if key not in self._views:
            return

        if self._active_key is not None and self._active_key in self._views:
            self._views[self._active_key].pack_forget()
            self._nav_buttons[self._active_key].configure(
                bg=COLORS["bg_sidebar"],
                fg=COLORS["text_on_dark"],
                font=FONTS["nav"],
            )

        self._active_key = key
        self._nav_buttons[key].configure(
            bg=COLORS["bg_sidebar_active"],
            fg="#FFFFFF",
            font=FONTS["nav_active"],
        )

        view = self._views[key]
        view.pack(fill="both", expand=True)
        refresh_fn = getattr(view, "refresh", None)
        if callable(refresh_fn):
            refresh_fn()

    def _choose_database(self) -> None:
        selected_file = filedialog.askopenfilename(
            parent=self.root,
            title="SQLite Havayolu Veritabanı Seç",
            initialdir=str(self.db.db_path.parent),
            filetypes=[("SQLite Veritabanı", "*.db *.sqlite *.sqlite3"), ("Tüm Dosyalar", "*.*")],
        )
        if not selected_file:
            return
        try:
            self.db.switch_database(Path(selected_file))
            self._db_label_var.set(f"Veritabanı: {self.db.db_path.name}")
            if self._active_key:
                self.navigate(self._active_key)
        except DatabaseError as exc:
            messagebox.showerror("Veritabanı Açılamadı", str(exc), parent=self.root)

    def _on_sql_executed(self, entry: QueryLogEntry) -> None:
        snippet = entry.sql if len(entry.sql) <= 115 else entry.sql[:112] + "..."
        self._sql_status_var.set(
            f"[{entry.timestamp}] ({entry.duration_ms:.1f} ms | {entry.row_count} satır)  {snippet}"
        )
