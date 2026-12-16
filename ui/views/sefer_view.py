"""Uçuş Yönetimi ekranı: Planlı Seferler (SEFER) ve Tarifeli Uçuşlar (TARIFELI_UCUS) tam yönetimi."""

from __future__ import annotations

from datetime import datetime, timedelta
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any

from db.connection import DatabaseError
from db.repository import KABIN_SINIFLARI, SEFER_DURUMLARI, AirlineRepository
from ui.styles import COLORS, FONTS
from ui.widgets import ColumnDef, DataTable, FormDialog, FormField, create_card_panel


class SeferView(tk.Frame):
    """Uçuş ekleme, sefer planlama, durum güncelleme, müsait koltuklar ve tarifeli uçuş yönetimi."""

    def __init__(self, parent: tk.Misc, repo: AirlineRepository) -> None:
        super().__init__(parent, bg=COLORS["bg_app"])
        self.repo = repo

        # Planlı Seferler (SEFER) filtreleri - tablo sütunlarıyla birebir uyumlu
        self._search_var = tk.StringVar()
        self._guzergah_var = tk.StringVar(value="Tümü")
        self._ucak_var = tk.StringVar(value="Tümü")
        self._tip_var = tk.StringVar(value="Tümü")
        self._durum_var = tk.StringVar(value="Tümü")
        self._tarih_bas_var = tk.StringVar()
        self._tarih_bit_var = tk.StringVar()
        self._count_var = tk.StringVar(value="0 sefer")
        self._ucak_filter_map: dict[str, int | None] = {"Tümü": None}

        # Tarifeli Uçuşlar (TARIFELI_UCUS) filtreleri - tablo sütunlarıyla birebir uyumlu
        self._tu_search_var = tk.StringVar()
        self._tu_guzergah_var = tk.StringVar(value="Tümü")
        self._tu_kalkis_var = tk.StringVar(value="Tümü")
        self._tu_varis_var = tk.StringVar(value="Tümü")
        self._tu_count_var = tk.StringVar(value="0 tarifeli uçuş")

        self._build_ui()

    def _build_ui(self) -> None:
        # Üst Başlık
        header = tk.Frame(self, bg=COLORS["bg_app"])
        header.pack(fill="x", pady=(0, 10))

        left = tk.Frame(header, bg=COLORS["bg_app"])
        left.pack(side="left")
        ttk.Label(left, text="Uçuş Yönetimi", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            left,
            text="Yeni uçuş/sefer ekleme, tarifeli uçuş tanımlama, durum takibi ve müsait koltuk sorgulama",
            style="Subtitle.TLabel",
        ).pack(anchor="w")

        quick_actions = tk.Frame(header, bg=COLORS["bg_app"])
        quick_actions.pack(side="right", anchor="center")
        ttk.Button(
            quick_actions,
            text="Yeni Uçuş / Sefer Ekle",
            style="Primary.TButton",
            command=self._add_sefer,
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            quick_actions,
            text="Yeni Tarifeli Uçuş Tanımla",
            style="Secondary.TButton",
            command=self._add_tarifeli_ucus,
        ).pack(side="left")

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)

        self._build_sefer_tab()
        self._build_tarifeli_ucus_tab()

    # -------------------------------------------------------------------------
    # Sekme 1: Planlı Seferler (SEFER)
    # -------------------------------------------------------------------------
    def _build_sefer_tab(self) -> None:
        tab = tk.Frame(self.notebook, bg=COLORS["bg_app"], padx=8, pady=10)
        self.notebook.add(tab, text="Planlı Uçuşlar (Seferler)")

        # Filtre ve İşlem Kartı
        filter_card = create_card_panel(tab, padx=12, pady=10)
        filter_card.pack(fill="x", pady=(0, 10))

        row1 = tk.Frame(filter_card, bg=COLORS["bg_surface"])
        row1.pack(fill="x", pady=(0, 6))

        tk.Label(
            row1,
            text="Uçuş No / Güzergah / Uçak:",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
        ).pack(side="left", padx=(0, 4))
        e_search = ttk.Entry(row1, textvariable=self._search_var, width=20)
        e_search.pack(side="left", padx=(0, 10))
        e_search.bind("<Return>", lambda _e: self._load_table())

        tk.Label(row1, text="Güzergah:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._guzergah_cb = ttk.Combobox(row1, textvariable=self._guzergah_var, state="readonly", width=13)
        self._guzergah_cb.pack(side="left", padx=(0, 10))
        self._guzergah_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_table())

        tk.Label(row1, text="Uçak:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._ucak_cb = ttk.Combobox(row1, textvariable=self._ucak_var, state="readonly", width=11)
        self._ucak_cb.pack(side="left", padx=(0, 10))
        self._ucak_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_table())

        tk.Label(row1, text="Tip:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._tip_cb = ttk.Combobox(row1, textvariable=self._tip_var, state="readonly", width=9)
        self._tip_cb.pack(side="left", padx=(0, 10))
        self._tip_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_table())

        tk.Label(row1, text="Durum:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._durum_cb = ttk.Combobox(
            row1,
            textvariable=self._durum_var,
            values=("Tümü", *SEFER_DURUMLARI),
            state="readonly",
            width=13,
        )
        self._durum_cb.pack(side="left")
        self._durum_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_table())

        row2 = tk.Frame(filter_card, bg=COLORS["bg_surface"])
        row2.pack(fill="x")

        tk.Label(
            row2,
            text="Planlı Kalkış (Başlangıç):",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
        ).pack(side="left", padx=(0, 4))
        e_bas = ttk.Entry(row2, textvariable=self._tarih_bas_var, width=12)
        e_bas.pack(side="left", padx=(0, 8))
        e_bas.bind("<Return>", lambda _e: self._load_table())

        tk.Label(row2, text="Bitiş (YYYY-AA-GG):", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        e_bit = ttk.Entry(row2, textvariable=self._tarih_bit_var, width=12)
        e_bit.pack(side="left", padx=(0, 10))
        e_bit.bind("<Return>", lambda _e: self._load_table())

        ttk.Button(row2, text="SQL ile Filtrele", style="Primary.TButton", command=self._load_table).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(row2, text="Temizle", style="Secondary.TButton", command=self._clear_filters).pack(
            side="left"
        )

        # Sağ işlem butonları
        ttk.Button(row2, text="Sil", style="Danger.TButton", command=self._delete_sefer).pack(side="right")
        ttk.Button(
            row2,
            text="Müsait Koltuklar",
            style="Secondary.TButton",
            command=self._show_available_seats,
        ).pack(side="right", padx=(0, 6))
        ttk.Button(
            row2,
            text="Durum Güncelle",
            style="Secondary.TButton",
            command=self._change_status,
        ).pack(side="right", padx=(0, 6))
        ttk.Button(row2, text="Düzenle", style="Secondary.TButton", command=self._edit_sefer).pack(
            side="right", padx=(0, 6)
        )

        # Sefer Tablosu
        columns = [
            ColumnDef("sefer_id", "Sefer ID", width=65, anchor="center", stretch=False),
            ColumnDef("ucus_no", "Uçuş No", width=85, anchor="center"),
            ColumnDef("guzergah", "Güzergah", width=105, anchor="center"),
            ColumnDef("kuyruk_kodu", "Uçak", width=85, anchor="center"),
            ColumnDef("ucak_tipi", "Tip", width=70, anchor="center"),
            ColumnDef("planli_kalkis", "Planlı Kalkış", width=135, anchor="center"),
            ColumnDef("planli_varis", "Planlı Varış", width=135, anchor="center"),
            ColumnDef("checkin_acilis", "Check-in Açılış", width=135, anchor="center"),
            ColumnDef("checkin_kapanis", "Check-in Kapanış", width=135, anchor="center"),
            ColumnDef("durum", "Durum", width=95, anchor="center"),
            ColumnDef("satilan_bilet", "Satılan", width=65, anchor="e"),
            ColumnDef("kapasite", "Kapasite", width=72, anchor="e"),
        ]
        self.table = DataTable(
            tab,
            columns,
            height=15,
            on_double_click=lambda _row: self._edit_sefer(),
        )
        self.table.pack(fill="both", expand=True)

        tk.Label(
            tab,
            textvariable=self._count_var,
            bg=COLORS["bg_app"],
            fg=COLORS["text_muted"],
            font=FONTS["subtitle"],
            anchor="e",
        ).pack(fill="x", pady=(6, 0))

    # -------------------------------------------------------------------------
    # Sekme 2: Tarifeli Uçuşlar (TARIFELI_UCUS)
    # -------------------------------------------------------------------------
    def _build_tarifeli_ucus_tab(self) -> None:
        tab = tk.Frame(self.notebook, bg=COLORS["bg_app"], padx=8, pady=10)
        self.notebook.add(tab, text="Tarifeli Uçuş Numaraları")

        filter_card = create_card_panel(tab, padx=12, pady=10)
        filter_card.pack(fill="x", pady=(0, 10))

        row = tk.Frame(filter_card, bg=COLORS["bg_surface"])
        row.pack(fill="x")

        tk.Label(
            row,
            text="Uçuş No / Parkur:",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
        ).pack(side="left", padx=(0, 4))
        e_tu = ttk.Entry(row, textvariable=self._tu_search_var, width=20)
        e_tu.pack(side="left", padx=(0, 10))
        e_tu.bind("<Return>", lambda _e: self._load_tarifeli_ucuslar())

        tk.Label(row, text="Güzergah:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._tu_guzergah_cb = ttk.Combobox(row, textvariable=self._tu_guzergah_var, state="readonly", width=13)
        self._tu_guzergah_cb.pack(side="left", padx=(0, 10))
        self._tu_guzergah_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_tarifeli_ucuslar())

        tk.Label(row, text="Kalkış IATA:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._tu_kalkis_cb = ttk.Combobox(row, textvariable=self._tu_kalkis_var, state="readonly", width=9)
        self._tu_kalkis_cb.pack(side="left", padx=(0, 10))
        self._tu_kalkis_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_tarifeli_ucuslar())

        tk.Label(row, text="Varış IATA:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._tu_varis_cb = ttk.Combobox(row, textvariable=self._tu_varis_var, state="readonly", width=9)
        self._tu_varis_cb.pack(side="left", padx=(0, 10))
        self._tu_varis_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_tarifeli_ucuslar())

        ttk.Button(row, text="Filtrele", style="Primary.TButton", command=self._load_tarifeli_ucuslar).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(row, text="Temizle", style="Secondary.TButton", command=self._clear_tu_filters).pack(
            side="left"
        )

        ttk.Button(row, text="Sil", style="Danger.TButton", command=self._delete_tarifeli_ucus).pack(side="right")
        ttk.Button(row, text="Düzenle", style="Secondary.TButton", command=self._edit_tarifeli_ucus).pack(
            side="right", padx=(0, 6)
        )
        ttk.Button(row, text="Tarifeli Uçuş Ekle", style="Primary.TButton", command=self._add_tarifeli_ucus).pack(
            side="right", padx=(0, 6)
        )

        tu_cols = [
            ColumnDef("tarifeli_ucus_id", "ID", width=55, anchor="center", stretch=False),
            ColumnDef("ucus_no", "Uçuş No", width=110, anchor="center"),
            ColumnDef("guzergah", "Güzergah", width=120, anchor="center"),
            ColumnDef("kalkis_iata", "Kalkış IATA", width=100, anchor="center"),
            ColumnDef("varis_iata", "Varış IATA", width=100, anchor="center"),
            ColumnDef("sehir_parkuru", "Parkur", width=220, anchor="w"),
        ]
        self.tu_table = DataTable(
            tab,
            tu_cols,
            height=15,
            on_double_click=lambda _r: self._edit_tarifeli_ucus(),
        )
        self.tu_table.pack(fill="both", expand=True)

        tk.Label(
            tab,
            textvariable=self._tu_count_var,
            bg=COLORS["bg_app"],
            fg=COLORS["text_muted"],
            font=FONTS["subtitle"],
            anchor="e",
        ).pack(fill="x", pady=(6, 0))

    # -------------------------------------------------------------------------
    # Veri Yükleme ve Filtreleme
    # -------------------------------------------------------------------------
    def _clear_filters(self) -> None:
        self._search_var.set("")
        self._guzergah_var.set("Tümü")
        self._ucak_var.set("Tümü")
        self._tip_var.set("Tümü")
        self._durum_var.set("Tümü")
        self._tarih_bas_var.set("")
        self._tarih_bit_var.set("")
        self._load_table()

    def _clear_tu_filters(self) -> None:
        self._tu_search_var.set("")
        self._tu_guzergah_var.set("Tümü")
        self._tu_kalkis_var.set("Tümü")
        self._tu_varis_var.set("Tümü")
        self._load_tarifeli_ucuslar()

    def _load_table(self) -> None:
        try:
            rows = self.repo.list_seferler(
                search=self._search_var.get(),
                durum=self._durum_var.get(),
                guzergah=self._guzergah_var.get(),
                ucak_id=self._ucak_filter_map.get(self._ucak_var.get()),
                ucak_tipi=self._tip_var.get(),
                tarih_baslangic=self._tarih_bas_var.get(),
                tarih_bitis=self._tarih_bit_var.get(),
            )
            self.table.set_rows(rows)
            self._count_var.set(f"{len(rows)} planlı sefer listeleniyor")
        except DatabaseError as exc:
            messagebox.showerror("Sorgu Hatası", str(exc), parent=self)

    def _load_tarifeli_ucuslar(self) -> None:
        try:
            rows = self.repo.list_tarifeli_ucuslar(
                search=self._tu_search_var.get(),
                kalkis_iata=self._tu_kalkis_var.get(),
                varis_iata=self._tu_varis_var.get(),
                guzergah=self._tu_guzergah_var.get(),
            )
            self.tu_table.set_rows(rows)
            self._tu_count_var.set(f"{len(rows)} tarifeli uçuş listeleniyor")
        except DatabaseError as exc:
            messagebox.showerror("Sorgu Hatası", str(exc), parent=self)

    def refresh(self) -> None:
        try:
            guzergahlar = ["Tümü"] + self.repo.list_guzergahlar()
            self._guzergah_cb.configure(values=guzergahlar)
            self._tu_guzergah_cb.configure(values=guzergahlar)
            if self._guzergah_var.get() not in guzergahlar:
                self._guzergah_var.set("Tümü")
            if self._tu_guzergah_var.get() not in guzergahlar:
                self._tu_guzergah_var.set("Tümü")

            ucaklar = self.repo.list_ucaklar()
            self._ucak_filter_map = {"Tümü": None}
            for u in ucaklar:
                self._ucak_filter_map[u["kuyruk_kodu"]] = int(u["ucak_id"])
            ucak_opts = list(self._ucak_filter_map.keys())
            self._ucak_cb.configure(values=ucak_opts)
            if self._ucak_var.get() not in ucak_opts:
                self._ucak_var.set("Tümü")

            tipler = ["Tümü"] + [t["tip_kodu"] for t in self.repo.list_ucak_tipleri()]
            self._tip_cb.configure(values=tipler)
            if self._tip_var.get() not in tipler:
                self._tip_var.set("Tümü")

            airports = ["Tümü"] + [h["iata_kodu"] for h in self.repo.list_havalimanlari()]
            self._tu_kalkis_cb.configure(values=airports)
            self._tu_varis_cb.configure(values=airports)
            if self._tu_kalkis_var.get() not in airports:
                self._tu_kalkis_var.set("Tümü")
            if self._tu_varis_var.get() not in airports:
                self._tu_varis_var.set("Tümü")

            self._load_table()
            self._load_tarifeli_ucuslar()
        except DatabaseError as exc:
            messagebox.showerror("Veritabanı Hatası", str(exc), parent=self)

    # -------------------------------------------------------------------------
    # Sefer CRUD İşlemleri
    # -------------------------------------------------------------------------
    def _build_lookup_options(self) -> tuple[dict[str, int], dict[str, int]]:
        ucuslar = self.repo.list_tarifeli_ucuslar()
        ucaklar = self.repo.list_ucaklar()
        ucus_map = {
            f"{u['ucus_no']} ({u['guzergah']}) [ID:{u['tarifeli_ucus_id']}]": int(u["tarifeli_ucus_id"])
            for u in ucuslar
        }
        ucak_map = {
            f"{a['kuyruk_kodu']} - {a['tip_kodu']} ({a['durum']}) [ID:{a['ucak_id']}]": int(a["ucak_id"])
            for a in ucaklar
        }
        return ucus_map, ucak_map

    def _add_sefer(self) -> None:
        try:
            ucus_map, ucak_map = self._build_lookup_options()
        except DatabaseError as exc:
            messagebox.showerror("Hata", str(exc), parent=self)
            return

        if not ucus_map or not ucak_map:
            messagebox.showwarning(
                "Eksik Tanım",
                "Sefer eklemek için en az bir tarifeli uçuş ve bir aktif uçak tanımlı olmalıdır.",
                parent=self,
            )
            return

        now = datetime.now().replace(minute=0, second=0, microsecond=0) + timedelta(days=1)
        default_kalkis = now.strftime("%Y-%m-%d %H:%M")
        default_varis = (now + timedelta(hours=3)).strftime("%Y-%m-%d %H:%M")
        default_ci_ac = (now - timedelta(hours=24)).strftime("%Y-%m-%d %H:%M")
        default_ci_kap = (now - timedelta(minutes=45)).strftime("%Y-%m-%d %H:%M")

        fields = [
            FormField("tarifeli_ucus", "Tarifeli Uçuş", kind="combobox", options=list(ucus_map.keys())),
            FormField("ucak", "Uçak", kind="combobox", options=list(ucak_map.keys())),
            FormField("planli_kalkis", "Planlı Kalkış", default=default_kalkis, placeholder_hint="YYYY-AA-GG SS:DD"),
            FormField("planli_varis", "Planlı Varış", default=default_varis, placeholder_hint="YYYY-AA-GG SS:DD"),
            FormField("checkin_acilis", "Check-in Açılış", default=default_ci_ac, placeholder_hint="YYYY-AA-GG SS:DD"),
            FormField("checkin_kapanis", "Check-in Kapanış", default=default_ci_kap, placeholder_hint="YYYY-AA-GG SS:DD"),
            FormField("durum", "Durum", kind="combobox", default="PLANLANDI", options=list(SEFER_DURUMLARI)),
        ]

        dlg = FormDialog(self, "Yeni Uçuş / Sefer Ekle", fields, submit_text="Uçuşu Kaydet")
        if dlg.result is None:
            return

        try:
            self.repo.add_sefer(
                tarifeli_ucus_id=ucus_map[dlg.result["tarifeli_ucus"]],
                ucak_id=ucak_map[dlg.result["ucak"]],
                planli_kalkis=dlg.result["planli_kalkis"],
                planli_varis=dlg.result["planli_varis"],
                checkin_acilis=dlg.result["checkin_acilis"],
                checkin_kapanis=dlg.result["checkin_kapanis"],
                durum=dlg.result["durum"],
            )
            self.notebook.select(0)
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Uçuş Eklenemedi", str(exc), parent=self)

    def _edit_sefer(self) -> None:
        selected = self.table.get_selected_row()
        if selected is None:
            messagebox.showinfo("Bilgi", "Lütfen düzenlemek istediğiniz seferi seçiniz.", parent=self)
            return

        try:
            ucus_map, ucak_map = self._build_lookup_options()
        except DatabaseError as exc:
            messagebox.showerror("Hata", str(exc), parent=self)
            return

        current_ucus = next(
            (k for k, v in ucus_map.items() if v == selected["tarifeli_ucus_id"]),
            list(ucus_map.keys())[0],
        )
        current_ucak = next(
            (k for k, v in ucak_map.items() if v == selected["ucak_id"]),
            list(ucak_map.keys())[0],
        )

        fields = [
            FormField("sefer_id", "Sefer ID", kind="readonly", default=selected["sefer_id"]),
            FormField(
                "tarifeli_ucus",
                "Tarifeli Uçuş",
                kind="combobox",
                default=current_ucus,
                options=list(ucus_map.keys()),
            ),
            FormField(
                "ucak",
                "Uçak",
                kind="combobox",
                default=current_ucak,
                options=list(ucak_map.keys()),
            ),
            FormField("planli_kalkis", "Planlı Kalkış", default=selected["planli_kalkis"]),
            FormField("planli_varis", "Planlı Varış", default=selected["planli_varis"]),
            FormField("checkin_acilis", "Check-in Açılış", default=selected["checkin_acilis"]),
            FormField("checkin_kapanis", "Check-in Kapanış", default=selected["checkin_kapanis"]),
            FormField(
                "durum",
                "Durum",
                kind="combobox",
                default=selected["durum"],
                options=list(SEFER_DURUMLARI),
            ),
        ]

        dlg = FormDialog(self, f"Sefer Düzenle (#{selected['sefer_id']})", fields, submit_text="Güncelle")
        if dlg.result is None:
            return

        try:
            self.repo.update_sefer(
                sefer_id=int(selected["sefer_id"]),
                tarifeli_ucus_id=ucus_map[dlg.result["tarifeli_ucus"]],
                ucak_id=ucak_map[dlg.result["ucak"]],
                planli_kalkis=dlg.result["planli_kalkis"],
                planli_varis=dlg.result["planli_varis"],
                checkin_acilis=dlg.result["checkin_acilis"],
                checkin_kapanis=dlg.result["checkin_kapanis"],
                durum=dlg.result["durum"],
            )
            self._load_table()
        except DatabaseError as exc:
            messagebox.showerror("Güncelleme Hatası", str(exc), parent=self)

    def _change_status(self) -> None:
        selected = self.table.get_selected_row()
        if selected is None:
            messagebox.showinfo("Bilgi", "Lütfen durumunu değiştirmek istediğiniz seferi seçiniz.", parent=self)
            return

        fields = [
            FormField(
                "info",
                "Sefer",
                kind="readonly",
                default=f"{selected['ucus_no']} ({selected['guzergah']}) - {selected['planli_kalkis']}",
            ),
            FormField(
                "durum",
                "Yeni Durum",
                kind="combobox",
                default=selected["durum"],
                options=list(SEFER_DURUMLARI),
            ),
        ]
        dlg = FormDialog(self, "Sefer Durumu Güncelle", fields, submit_text="Uygula")
        if dlg.result is None:
            return

        try:
            self.repo.update_sefer_durum(int(selected["sefer_id"]), dlg.result["durum"])
            self._load_table()
        except DatabaseError as exc:
            messagebox.showerror("Güncelleme Hatası", str(exc), parent=self)

    def _delete_sefer(self) -> None:
        selected = self.table.get_selected_row()
        if selected is None:
            messagebox.showinfo("Bilgi", "Lütfen silmek istediğiniz seferi seçiniz.", parent=self)
            return

        confirmed = messagebox.askyesno(
            "Silme Onayı",
            f"#{selected['sefer_id']} numaralı {selected['ucus_no']} ({selected['planli_kalkis']}) "
            "seferi kalıcı olarak silinecektir. Devam etmek istiyor musunuz?",
            parent=self,
        )
        if not confirmed:
            return

        try:
            self.repo.delete_sefer(int(selected["sefer_id"]))
            self._load_table()
        except DatabaseError as exc:
            messagebox.showerror("Silme Hatası", str(exc), parent=self)

    def _show_available_seats(self) -> None:
        selected = self.table.get_selected_row()
        if selected is None:
            messagebox.showinfo("Bilgi", "Müsait koltukları görmek için bir sefer seçiniz.", parent=self)
            return

        sefer_id = int(selected["sefer_id"])
        win = tk.Toplevel(self)
        win.title(f"Müsait Koltuklar - {selected['ucus_no']} (#{sefer_id})")
        win.configure(bg=COLORS["bg_app"])
        win.geometry("560x400")
        win.transient(self.winfo_toplevel())

        top = tk.Frame(win, bg=COLORS["bg_app"], padx=14, pady=10)
        top.pack(fill="x")

        tk.Label(
            top,
            text=f"{selected['ucus_no']} | {selected['guzergah']} | {selected['planli_kalkis']}",
            bg=COLORS["bg_app"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
        ).pack(side="left")

        kabin_var = tk.StringVar(value="Tümü")
        cb = ttk.Combobox(
            top,
            textvariable=kabin_var,
            values=("Tümü", *KABIN_SINIFLARI),
            state="readonly",
            width=12,
        )
        cb.pack(side="right")
        tk.Label(top, text="Kabin Sınıfı:", bg=COLORS["bg_app"], fg=COLORS["text_secondary"]).pack(
            side="right", padx=(0, 6)
        )

        body = tk.Frame(win, bg=COLORS["bg_app"], padx=14)
        body.pack(fill="both", expand=True, pady=(0, 12))

        cols = [
            ColumnDef("koltuk_id", "Koltuk ID", width=80, anchor="center", stretch=False),
            ColumnDef("koltuk_no", "Koltuk No", width=110, anchor="center"),
            ColumnDef("kabin_sinifi", "Kabin Sınıfı", width=140, anchor="center"),
            ColumnDef("ucus_no", "Uçuş No", width=100, anchor="center"),
        ]
        seat_table = DataTable(body, cols, height=12)
        seat_table.pack(fill="both", expand=True)

        info_var = tk.StringVar()
        tk.Label(
            win,
            textvariable=info_var,
            bg=COLORS["bg_app"],
            fg=COLORS["text_muted"],
            font=FONTS["subtitle"],
            padx=14,
            pady=6,
        ).pack(anchor="w")

        def load_seats(_event: Any = None) -> None:
            try:
                rows = self.repo.list_musait_koltuklar(sefer_id, kabin_var.get())
                seat_table.set_rows(rows)
                info_var.set(f"Müsait koltuk sayısı: {len(rows)} (vw_musait_koltuklar)")
            except DatabaseError as exc:
                messagebox.showerror("Sorgu Hatası", str(exc), parent=win)

        cb.bind("<<ComboboxSelected>>", load_seats)
        load_seats()

    # -------------------------------------------------------------------------
    # Tarifeli Uçuş (TARIFELI_UCUS) CRUD İşlemleri
    # -------------------------------------------------------------------------
    def _add_tarifeli_ucus(self) -> None:
        rotalar = self.repo.list_rotalar()
        if not rotalar:
            messagebox.showwarning("Eksik Veri", "Önce Havalimanı ve Rotalar ekranından bir rota tanımlayınız.", parent=self)
            return
        rmap = {f"{r['guzergah']} ({r['kalkis_sehir']} - {r['varis_sehir']}) [ID:{r['rota_id']}]": int(r["rota_id"]) for r in rotalar}
        fields = [
            FormField("rota", "Güzergah (Rota)", kind="combobox", options=list(rmap.keys())),
            FormField("ucus_no", "Uçuş No", placeholder_hint="Örn: TK2150"),
        ]
        dlg = FormDialog(self, "Yeni Tarifeli Uçuş Tanımla", fields, submit_text="Kaydet")
        if dlg.result is None:
            return
        try:
            self.repo.add_tarifeli_ucus(rmap[dlg.result["rota"]], dlg.result["ucus_no"])
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Kayıt Hatası", str(exc), parent=self)

    def _edit_tarifeli_ucus(self) -> None:
        sel = self.tu_table.get_selected_row()
        if sel is None:
            messagebox.showinfo("Bilgi", "Düzenlemek için bir tarifeli uçuş seçiniz.", parent=self)
            return
        rotalar = self.repo.list_rotalar()
        rmap = {f"{r['guzergah']} ({r['kalkis_sehir']} - {r['varis_sehir']}) [ID:{r['rota_id']}]": int(r["rota_id"]) for r in rotalar}
        current = next((k for k, v in rmap.items() if v == sel["rota_id"]), list(rmap.keys())[0])
        fields = [
            FormField("rota", "Güzergah (Rota)", kind="combobox", default=current, options=list(rmap.keys())),
            FormField("ucus_no", "Uçuş No", default=sel["ucus_no"]),
        ]
        dlg = FormDialog(self, f"Tarifeli Uçuş Düzenle ({sel['ucus_no']})", fields, submit_text="Güncelle")
        if dlg.result is None:
            return
        try:
            self.repo.update_tarifeli_ucus(
                int(sel["tarifeli_ucus_id"]),
                rmap[dlg.result["rota"]],
                dlg.result["ucus_no"],
            )
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Güncelleme Hatası", str(exc), parent=self)

    def _delete_tarifeli_ucus(self) -> None:
        sel = self.tu_table.get_selected_row()
        if sel is None:
            messagebox.showinfo("Bilgi", "Silmek için bir tarifeli uçuş seçiniz.", parent=self)
            return
        if not messagebox.askyesno("Silme Onayı", f"{sel['ucus_no']} ({sel['guzergah']}) silinsin mi?", parent=self):
            return
        try:
            self.repo.delete_tarifeli_ucus(int(sel["tarifeli_ucus_id"]))
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Silme Hatası", str(exc), parent=self)
