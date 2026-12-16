"""SQL Sorgu ve Rapor Konsolu: Hazır analitik raporlar, özel SQL yürütme ve uygulama SQL geçmişi."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any

from db.connection import DatabaseError, DatabaseManager
from db.repository import HAZIR_SQL_RAPORLARI
from ui.styles import COLORS, FONTS
from ui.widgets import ColumnDef, DataTable, create_card_panel


class SqlConsoleView(tk.Frame):
    """Doğrudan SQL sorgusu çalıştırmak ve sistemin yürüttüğü sorguları incelemek için konsol ekranı."""

    def __init__(self, parent: tk.Misc, db: DatabaseManager) -> None:
        super().__init__(parent, bg=COLORS["bg_app"])
        self.db = db

        report_names = list(HAZIR_SQL_RAPORLARI.keys())
        self._preset_var = tk.StringVar(value=report_names[0] if report_names else "")
        self._allow_write_var = tk.BooleanVar(value=False)
        self._status_var = tk.StringVar(value="Hazır. Bir rapor seçin veya SQL sorgusu yazıp çalıştırın.")

        self._build_ui()

    def _build_ui(self) -> None:
        # Başlık
        header = tk.Frame(self, bg=COLORS["bg_app"])
        header.pack(fill="x", pady=(0, 10))
        ttk.Label(header, text="SQL Sorgu ve Rapor Konsolu", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Hazır kurumsal SQL raporları, özel sorgu yürütme ve canlı SQL işlem geçmişi",
            style="Subtitle.TLabel",
        ).pack(anchor="w")

        # SQL Editör Kartı
        editor_card = create_card_panel(self, padx=12, pady=10)
        editor_card.pack(fill="x", pady=(0, 10))

        top_bar = tk.Frame(editor_card, bg=COLORS["bg_surface"])
        top_bar.pack(fill="x", pady=(0, 8))

        tk.Label(top_bar, text="Hazır Rapor:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 6)
        )
        preset_cb = ttk.Combobox(
            top_bar,
            textvariable=self._preset_var,
            values=list(HAZIR_SQL_RAPORLARI.keys()),
            state="readonly",
            width=46,
        )
        preset_cb.pack(side="left", padx=(0, 8))

        ttk.Button(
            top_bar,
            text="Yükle ve Çalıştır",
            style="Secondary.TButton",
            command=self._load_and_run_preset,
        ).pack(side="left")

        ttk.Button(
            top_bar,
            text="Çalıştır (F5)",
            style="Primary.TButton",
            command=self._execute_editor_sql,
        ).pack(side="right")
        ttk.Button(
            top_bar,
            text="Temizle",
            style="Secondary.TButton",
            command=self._clear_editor,
        ).pack(side="right", padx=(0, 6))

        # SQL Metin Kutusu
        text_wrap = tk.Frame(
            editor_card,
            bg=COLORS["bg_surface"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
        )
        text_wrap.pack(fill="x", pady=(0, 8))

        self.sql_text = tk.Text(
            text_wrap,
            height=7,
            font=FONTS["mono"],
            bg="#FBFCFD",
            fg=COLORS["text_primary"],
            insertbackground=COLORS["text_primary"],
            relief="flat",
            padx=8,
            pady=6,
            wrap="none",
        )
        self.sql_text.pack(side="left", fill="x", expand=True)
        txt_scroll = ttk.Scrollbar(text_wrap, orient="vertical", command=self.sql_text.yview)
        txt_scroll.pack(side="right", fill="y")
        self.sql_text.configure(yscrollcommand=txt_scroll.set)
        self.sql_text.bind("<F5>", lambda _e: self._execute_editor_sql())

        # Alt seçenek ve durum satırı
        opt_bar = tk.Frame(editor_card, bg=COLORS["bg_surface"])
        opt_bar.pack(fill="x")

        ttk.Checkbutton(
            opt_bar,
            text="Yazma sorgularına izin ver (INSERT / UPDATE / DELETE)",
            variable=self._allow_write_var,
            style="Card.TCheckbutton",
        ).pack(side="left")

        tk.Label(
            opt_bar,
            textvariable=self._status_var,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["subtitle"],
        ).pack(side="right")

        # Sonuç ve SQL Geçmişi Sekmeleri
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)

        # Sekme 1: Dinamik Sonuç Tablosu
        self._result_tab = tk.Frame(self.notebook, bg=COLORS["bg_app"], padx=2, pady=8)
        self.notebook.add(self._result_tab, text="Sorgu Sonucu")

        result_wrap = tk.Frame(
            self._result_tab,
            bg=COLORS["bg_surface"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
        )
        result_wrap.pack(fill="both", expand=True)

        self.result_tree = ttk.Treeview(
            result_wrap,
            show="headings",
            style="Corporate.Treeview",
            selectmode="browse",
        )
        self.result_tree.tag_configure("even", background=COLORS["bg_surface"])
        self.result_tree.tag_configure("odd", background=COLORS["bg_subtle"])

        y_sc = ttk.Scrollbar(result_wrap, orient="vertical", command=self.result_tree.yview)
        x_sc = ttk.Scrollbar(result_wrap, orient="horizontal", command=self.result_tree.xview)
        self.result_tree.configure(yscrollcommand=y_sc.set, xscrollcommand=x_sc.set)

        self.result_tree.grid(row=0, column=0, sticky="nsew")
        y_sc.grid(row=0, column=1, sticky="ns")
        x_sc.grid(row=1, column=0, sticky="ew")
        result_wrap.grid_rowconfigure(0, weight=1)
        result_wrap.grid_columnconfigure(0, weight=1)

        # Sekme 2: Uygulama SQL Geçmişi
        hist_tab = tk.Frame(self.notebook, bg=COLORS["bg_app"], padx=2, pady=8)
        self.notebook.add(hist_tab, text="Son Çalıştırılan SQL Geçmişi")

        hist_top = tk.Frame(hist_tab, bg=COLORS["bg_app"])
        hist_top.pack(fill="x", pady=(0, 6))
        tk.Label(
            hist_top,
            text="Editöre kopyalamak için geçmiş satırına çift tıklayınız.",
            bg=COLORS["bg_app"],
            fg=COLORS["text_muted"],
            font=FONTS["subtitle"],
        ).pack(side="left")
        ttk.Button(hist_top, text="Geçmişi Yenile", style="Secondary.TButton", command=self._load_history).pack(
            side="right"
        )

        hist_cols = [
            ColumnDef("timestamp", "Saat", width=75, anchor="center", stretch=False),
            ColumnDef("duration_ms", "Süre (ms)", width=80, anchor="e", stretch=False),
            ColumnDef("row_count", "Satır", width=65, anchor="e", stretch=False),
            ColumnDef("sql", "SQL Sorgusu", width=520, anchor="w"),
            ColumnDef("params", "Parametreler", width=180, anchor="w"),
        ]
        self.history_table = DataTable(
            hist_tab,
            hist_cols,
            height=10,
            on_double_click=self._copy_history_sql,
        )
        self.history_table.pack(fill="both", expand=True)

        # Başlangıçta ilk raporu editöre yükle
        first_sql = HAZIR_SQL_RAPORLARI.get(self._preset_var.get(), "")
        self.sql_text.insert("1.0", first_sql)

    def _clear_editor(self) -> None:
        self.sql_text.delete("1.0", "end")

    def _load_and_run_preset(self) -> None:
        sql = HAZIR_SQL_RAPORLARI.get(self._preset_var.get(), "")
        self.sql_text.delete("1.0", "end")
        self.sql_text.insert("1.0", sql)
        self._execute_editor_sql()

    def _execute_editor_sql(self) -> None:
        sql = self.sql_text.get("1.0", "end").strip()
        try:
            columns, rows, row_count, elapsed_ms = self.db.execute_custom_sql(
                sql,
                allow_write=self._allow_write_var.get(),
            )
        except DatabaseError as exc:
            messagebox.showerror("SQL Hatası", str(exc), parent=self)
            return

        self._render_result(columns, rows)
        if columns:
            self._status_var.set(f"{row_count} satır döndü ({elapsed_ms:.2f} ms)")
        else:
            self._status_var.set(f"Sorgu tamamlandı. Etkilenen satır: {row_count} ({elapsed_ms:.2f} ms)")

        self.notebook.select(0)
        self._load_history()

    def _render_result(self, columns: list[str], rows: list[tuple[Any, ...]]) -> None:
        self.result_tree.delete(*self.result_tree.get_children())
        self.result_tree.configure(columns=columns)
        for col in columns:
            self.result_tree.heading(col, text=col, anchor="w")
            self.result_tree.column(col, width=max(95, min(220, len(col) * 11 + 24)), anchor="w")

        for idx, row in enumerate(rows):
            formatted = ["" if v is None else str(v) for v in row]
            tag = "even" if idx % 2 == 0 else "odd"
            self.result_tree.insert("", "end", values=formatted, tags=(tag,))

    def _load_history(self) -> None:
        rows = [
            {
                "timestamp": entry.timestamp,
                "duration_ms": f"{entry.duration_ms:.2f}",
                "row_count": entry.row_count,
                "sql": entry.sql,
                "params": str(entry.params) if entry.params else "-",
            }
            for entry in self.db.query_history
        ]
        self.history_table.set_rows(rows)

    def _copy_history_sql(self, row: dict[str, Any]) -> None:
        self.sql_text.delete("1.0", "end")
        self.sql_text.insert("1.0", str(row["sql"]))

    def refresh(self) -> None:
        self._load_history()
        if not self.result_tree.get_children() and self.sql_text.get("1.0", "end").strip():
            self._execute_editor_sql()
