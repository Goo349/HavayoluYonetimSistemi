"""Yolcu Yönetimi ekranı: SQL ile yolcu arama, doğum yılı ve aktif bilet filtresi, CRUD ve bilet geçmişi."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any

from db.connection import DatabaseError
from db.repository import AirlineRepository
from ui.styles import COLORS, FONTS
from ui.widgets import (
    ColumnDef,
    DataTable,
    FormDialog,
    FormField,
    create_card_panel,
    parse_int,
)


class YolcuView(tk.Frame):
    """YOLCU tablosu ve seçili yolcunun bilet geçmişi ekranı."""

    def __init__(self, parent: tk.Misc, repo: AirlineRepository) -> None:
        super().__init__(parent, bg=COLORS["bg_app"])
        self.repo = repo

        self._search_var = tk.StringVar()
        self._yil_min_var = tk.StringVar()
        self._yil_max_var = tk.StringVar()
        self._aktif_only_var = tk.BooleanVar(value=False)
        self._count_var = tk.StringVar(value="0 yolcu")
        self._history_title_var = tk.StringVar(value="Bilet geçmişini görmek için bir yolcu seçiniz.")

        self._build_ui()

    def _build_ui(self) -> None:
        # Başlık
        header = tk.Frame(self, bg=COLORS["bg_app"])
        header.pack(fill="x", pady=(0, 10))

        left = tk.Frame(header, bg=COLORS["bg_app"])
        left.pack(side="left")
        ttk.Label(left, text="Yolcu Yönetimi", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            left,
            text="Yolcu kayıtları, arama/filtreleme ve yolcu bazlı uçuş geçmişi sorgulama",
            style="Subtitle.TLabel",
        ).pack(anchor="w")

        actions = tk.Frame(header, bg=COLORS["bg_app"])
        actions.pack(side="right", anchor="center")

        ttk.Button(actions, text="Yeni Yolcu Ekle", style="Primary.TButton", command=self._add_yolcu).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(actions, text="Düzenle", style="Secondary.TButton", command=self._edit_yolcu).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(actions, text="Sil", style="Danger.TButton", command=self._delete_yolcu).pack(side="left")

        # Filtre Paneli
        filter_card = create_card_panel(self, padx=12, pady=10)
        filter_card.pack(fill="x", pady=(0, 10))

        row = tk.Frame(filter_card, bg=COLORS["bg_surface"])
        row.pack(fill="x")

        tk.Label(row, text="Ad / Soyad / E-posta:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        e_search = ttk.Entry(row, textvariable=self._search_var, width=24)
        e_search.pack(side="left", padx=(0, 10))
        e_search.bind("<Return>", lambda _e: self._load_table())

        tk.Label(row, text="Doğum Tarihi (Yıl Min):", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        e_min = ttk.Entry(row, textvariable=self._yil_min_var, width=7)
        e_min.pack(side="left", padx=(0, 8))
        e_min.bind("<Return>", lambda _e: self._load_table())

        tk.Label(row, text="Max:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        e_max = ttk.Entry(row, textvariable=self._yil_max_var, width=7)
        e_max.pack(side="left", padx=(0, 10))
        e_max.bind("<Return>", lambda _e: self._load_table())

        ttk.Checkbutton(
            row,
            text="Aktif Bilet > 0",
            variable=self._aktif_only_var,
            style="Card.TCheckbutton",
            command=self._load_table,
        ).pack(side="left", padx=(0, 10))

        ttk.Button(row, text="SQL ile Filtrele", style="Primary.TButton", command=self._load_table).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(row, text="Temizle", style="Secondary.TButton", command=self._clear_filters).pack(
            side="left"
        )

        tk.Label(
            row,
            textvariable=self._count_var,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_muted"],
            font=FONTS["subtitle"],
        ).pack(side="right")

        # Yolcu Tablosu
        yolcu_cols = [
            ColumnDef("yolcu_id", "Yolcu ID", width=72, anchor="center", stretch=False),
            ColumnDef("ad", "Ad", width=140, anchor="w"),
            ColumnDef("soyad", "Soyad", width=140, anchor="w"),
            ColumnDef("dogum_tarihi", "Doğum Tarihi", width=115, anchor="center"),
            ColumnDef("e_posta", "E-posta", width=220, anchor="w"),
            ColumnDef("aktif_bilet", "Aktif Bilet", width=85, anchor="e"),
            ColumnDef("toplam_bilet", "Toplam Bilet", width=95, anchor="e"),
        ]
        self.table = DataTable(
            self,
            yolcu_cols,
            height=11,
            on_select=self._on_yolcu_selected,
            on_double_click=lambda _row: self._edit_yolcu(),
        )
        self.table.pack(fill="both", expand=True, pady=(0, 10))

        # Alt Bilet Geçmişi Paneli
        hist_panel = create_card_panel(self, padx=12, pady=10)
        hist_panel.pack(fill="x")

        tk.Label(
            hist_panel,
            textvariable=self._history_title_var,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
        ).pack(anchor="w", pady=(0, 8))

        hist_cols = [
            ColumnDef("pnr_kodu", "PNR", width=75, anchor="center"),
            ColumnDef("bilet_no", "Bilet No", width=95, anchor="center"),
            ColumnDef("ucus_no", "Uçuş No", width=85, anchor="center"),
            ColumnDef("guzergah", "Güzergah", width=110, anchor="center"),
            ColumnDef("planli_kalkis", "Planlı Kalkış", width=135, anchor="center"),
            ColumnDef("koltuk_no", "Koltuk", width=70, anchor="center"),
            ColumnDef("durum", "Durum", width=90, anchor="center"),
            ColumnDef("tutar", "Tutar", width=90, anchor="e"),
            ColumnDef("para_birimi", "Kur", width=55, anchor="center", stretch=False),
        ]
        self.history_table = DataTable(hist_panel, hist_cols, height=5)
        self.history_table.pack(fill="x")

    def _clear_filters(self) -> None:
        self._search_var.set("")
        self._yil_min_var.set("")
        self._yil_max_var.set("")
        self._aktif_only_var.set(False)
        self._load_table()

    def _load_table(self) -> None:
        yil_min: int | None = None
        yil_max: int | None = None
        try:
            if self._yil_min_var.get().strip():
                yil_min = parse_int(self._yil_min_var.get(), "Min Doğum Yılı", min_value=1900)
            if self._yil_max_var.get().strip():
                yil_max = parse_int(self._yil_max_var.get(), "Max Doğum Yılı", min_value=1900)
        except ValueError as exc:
            messagebox.showwarning("Filtre Hatası", str(exc), parent=self)
            return

        try:
            rows = self.repo.list_yolcular(
                search=self._search_var.get(),
                dogum_yili_min=yil_min,
                dogum_yili_max=yil_max,
                sadece_aktif_biletli=self._aktif_only_var.get(),
            )
            self.table.set_rows(rows)
            self._count_var.set(f"{len(rows)} yolcu listeleniyor")
            self.history_table.set_rows([])
            self._history_title_var.set("Bilet geçmişini görmek için bir yolcu seçiniz.")
        except DatabaseError as exc:
            messagebox.showerror("Sorgu Hatası", str(exc), parent=self)

    def _on_yolcu_selected(self, row: dict[str, Any] | None) -> None:
        if row is None:
            self.history_table.set_rows([])
            self._history_title_var.set("Bilet geçmişini görmek için bir yolcu seçiniz.")
            return
        try:
            history = self.repo.list_yolcu_bilet_gecmisi(int(row["yolcu_id"]))
            self.history_table.set_rows(history)
            self._history_title_var.set(
                f"Yolcu Bilet Geçmişi: {row['ad']} {row['soyad']} ({len(history)} kayıt)"
            )
        except DatabaseError as exc:
            messagebox.showerror("Sorgu Hatası", str(exc), parent=self)

    def refresh(self) -> None:
        self._load_table()

    def _add_yolcu(self) -> None:
        fields = [
            FormField("ad", "Ad"),
            FormField("soyad", "Soyad"),
            FormField("dogum_tarihi", "Doğum Tarihi", default="1995-01-01", placeholder_hint="YYYY-AA-GG"),
            FormField("e_posta", "E-posta", required=False, placeholder_hint="ornek@sirket.com"),
        ]
        dlg = FormDialog(self, "Yeni Yolcu Ekle", fields, submit_text="Yolcuyu Kaydet")
        if dlg.result is None:
            return

        try:
            self.repo.add_yolcu(
                ad=dlg.result["ad"],
                soyad=dlg.result["soyad"],
                dogum_tarihi=dlg.result["dogum_tarihi"],
                e_posta=dlg.result["e_posta"],
            )
            self._load_table()
        except DatabaseError as exc:
            messagebox.showerror("Yolcu Eklenemedi", str(exc), parent=self)

    def _edit_yolcu(self) -> None:
        selected = self.table.get_selected_row()
        if selected is None:
            messagebox.showinfo("Bilgi", "Lütfen düzenlemek istediğiniz yolcuyu seçiniz.", parent=self)
            return

        fields = [
            FormField("yolcu_id", "Yolcu ID", kind="readonly", default=selected["yolcu_id"]),
            FormField("ad", "Ad", default=selected["ad"]),
            FormField("soyad", "Soyad", default=selected["soyad"]),
            FormField("dogum_tarihi", "Doğum Tarihi", default=selected["dogum_tarihi"]),
            FormField("e_posta", "E-posta", default=selected["e_posta"], required=False),
        ]
        dlg = FormDialog(self, f"Yolcu Düzenle (#{selected['yolcu_id']})", fields, submit_text="Güncelle")
        if dlg.result is None:
            return

        try:
            self.repo.update_yolcu(
                yolcu_id=int(selected["yolcu_id"]),
                ad=dlg.result["ad"],
                soyad=dlg.result["soyad"],
                dogum_tarihi=dlg.result["dogum_tarihi"],
                e_posta=dlg.result["e_posta"],
            )
            self._load_table()
        except DatabaseError as exc:
            messagebox.showerror("Güncelleme Hatası", str(exc), parent=self)

    def _delete_yolcu(self) -> None:
        selected = self.table.get_selected_row()
        if selected is None:
            messagebox.showinfo("Bilgi", "Lütfen silmek istediğiniz yolcuyu seçiniz.", parent=self)
            return

        if not messagebox.askyesno(
            "Silme Onayı",
            f"{selected['ad']} {selected['soyad']} (#{selected['yolcu_id']}) kaydı silinecektir. "
            "Devam etmek istiyor musunuz?",
            parent=self,
        ):
            return

        try:
            self.repo.delete_yolcu(int(selected["yolcu_id"]))
            self._load_table()
        except DatabaseError as exc:
            messagebox.showerror("Silme Hatası", str(exc), parent=self)
