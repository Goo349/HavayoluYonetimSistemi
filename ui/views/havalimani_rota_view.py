"""Havalimanı ve Rota Yönetimi ekranı: HAVALIMANI ve ROTA tabloları için tablo uyumlu filtreler ve CRUD."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from db.connection import DatabaseError
from db.repository import AirlineRepository
from ui.styles import COLORS
from ui.widgets import ColumnDef, DataTable, FormDialog, FormField, create_card_panel


class HavalimaniRotaView(tk.Frame):
    """Havalimanları ve uçuş rotaları için sade yönetim ekranı."""

    def __init__(self, parent: tk.Misc, repo: AirlineRepository) -> None:
        super().__init__(parent, bg=COLORS["bg_app"])
        self.repo = repo

        # Havalimanları filtreleri
        self._hl_search = tk.StringVar()
        self._hl_ulke = tk.StringVar(value="Tümü")
        self._hl_saat = tk.StringVar(value="Tümü")

        # Rotalar filtreleri
        self._rota_search = tk.StringVar()
        self._rota_kalkis = tk.StringVar(value="Tümü")
        self._rota_varis = tk.StringVar(value="Tümü")

        self._build_ui()

    def _build_ui(self) -> None:
        header = tk.Frame(self, bg=COLORS["bg_app"])
        header.pack(fill="x", pady=(0, 10))
        ttk.Label(header, text="Havalimanı ve Rotalar", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            text="Havalimanı tanımları ve kalkış-varış uçuş rotaları yönetimi",
            style="Subtitle.TLabel",
        ).pack(anchor="w")

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)

        self._build_havalimani_tab()
        self._build_rota_tab()

    # -------------------------------------------------------------------------
    # Sekme 1: Havalimanları (HAVALIMANI)
    # -------------------------------------------------------------------------
    def _build_havalimani_tab(self) -> None:
        tab = tk.Frame(self.notebook, bg=COLORS["bg_app"], padx=8, pady=10)
        self.notebook.add(tab, text="Havalimanları")

        bar = create_card_panel(tab, padx=12, pady=10)
        bar.pack(fill="x", pady=(0, 8))

        tk.Label(
            bar,
            text="IATA Kodu / Havalimanı Adı / Şehir:",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
        ).pack(side="left", padx=(0, 4))
        e = ttk.Entry(bar, textvariable=self._hl_search, width=20)
        e.pack(side="left", padx=(0, 10))
        e.bind("<Return>", lambda _e: self._load_havalimanlari())

        tk.Label(bar, text="Ülke Kodu:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._hl_ulke_cb = ttk.Combobox(bar, textvariable=self._hl_ulke, state="readonly", width=8)
        self._hl_ulke_cb.pack(side="left", padx=(0, 10))
        self._hl_ulke_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_havalimanlari())

        tk.Label(bar, text="Saat Dilimi:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._hl_saat_cb = ttk.Combobox(bar, textvariable=self._hl_saat, state="readonly", width=16)
        self._hl_saat_cb.pack(side="left", padx=(0, 10))
        self._hl_saat_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_havalimanlari())

        ttk.Button(bar, text="Filtrele", style="Primary.TButton", command=self._load_havalimanlari).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(bar, text="Temizle", style="Secondary.TButton", command=self._clear_hl_filters).pack(
            side="left"
        )

        ttk.Button(bar, text="Sil", style="Danger.TButton", command=self._delete_havalimani).pack(side="right")
        ttk.Button(bar, text="Düzenle", style="Secondary.TButton", command=self._edit_havalimani).pack(
            side="right", padx=(0, 6)
        )
        ttk.Button(bar, text="Havalimanı Ekle", style="Primary.TButton", command=self._add_havalimani).pack(
            side="right", padx=(0, 6)
        )

        cols = [
            ColumnDef("havalimani_id", "ID", width=55, anchor="center", stretch=False),
            ColumnDef("iata_kodu", "IATA Kodu", width=95, anchor="center"),
            ColumnDef("ad", "Havalimanı Adı", width=260, anchor="w"),
            ColumnDef("sehir", "Şehir", width=140, anchor="w"),
            ColumnDef("ulke_kodu", "Ülke Kodu", width=85, anchor="center"),
            ColumnDef("saat_dilimi", "Saat Dilimi", width=170, anchor="w"),
        ]
        self.hl_table = DataTable(tab, cols, height=15, on_double_click=lambda _r: self._edit_havalimani())
        self.hl_table.pack(fill="both", expand=True)

    # -------------------------------------------------------------------------
    # Sekme 2: Rotalar (ROTA)
    # -------------------------------------------------------------------------
    def _build_rota_tab(self) -> None:
        tab = tk.Frame(self.notebook, bg=COLORS["bg_app"], padx=8, pady=10)
        self.notebook.add(tab, text="Rotalar")

        bar = create_card_panel(tab, padx=12, pady=10)
        bar.pack(fill="x", pady=(0, 8))

        tk.Label(bar, text="Güzergah / Şehir:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        e = ttk.Entry(bar, textvariable=self._rota_search, width=20)
        e.pack(side="left", padx=(0, 10))
        e.bind("<Return>", lambda _e: self._load_rotalar())

        tk.Label(bar, text="Kalkış IATA:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._rota_kalkis_cb = ttk.Combobox(bar, textvariable=self._rota_kalkis, state="readonly", width=9)
        self._rota_kalkis_cb.pack(side="left", padx=(0, 10))
        self._rota_kalkis_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_rotalar())

        tk.Label(bar, text="Varış IATA:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._rota_varis_cb = ttk.Combobox(bar, textvariable=self._rota_varis, state="readonly", width=9)
        self._rota_varis_cb.pack(side="left", padx=(0, 10))
        self._rota_varis_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_rotalar())

        ttk.Button(bar, text="Filtrele", style="Primary.TButton", command=self._load_rotalar).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(bar, text="Temizle", style="Secondary.TButton", command=self._clear_rota_filters).pack(
            side="left"
        )

        ttk.Button(bar, text="Sil", style="Danger.TButton", command=self._delete_rota).pack(side="right")
        ttk.Button(bar, text="Rota Ekle", style="Primary.TButton", command=self._add_rota).pack(
            side="right", padx=(0, 6)
        )

        cols = [
            ColumnDef("rota_id", "ID", width=55, anchor="center", stretch=False),
            ColumnDef("guzergah", "Güzergah", width=130, anchor="center"),
            ColumnDef("kalkis_iata", "Kalkış IATA", width=105, anchor="center"),
            ColumnDef("kalkis_sehir", "Kalkış Şehri", width=160, anchor="w"),
            ColumnDef("varis_iata", "Varış IATA", width=105, anchor="center"),
            ColumnDef("varis_sehir", "Varış Şehri", width=160, anchor="w"),
        ]
        self.rota_table = DataTable(tab, cols, height=15)
        self.rota_table.pack(fill="both", expand=True)

    # -------------------------------------------------------------------------
    # Yükleme ve CRUD
    # -------------------------------------------------------------------------
    def _clear_hl_filters(self) -> None:
        self._hl_search.set("")
        self._hl_ulke.set("Tümü")
        self._hl_saat.set("Tümü")
        self._load_havalimanlari()

    def _clear_rota_filters(self) -> None:
        self._rota_search.set("")
        self._rota_kalkis.set("Tümü")
        self._rota_varis.set("Tümü")
        self._load_rotalar()

    def _load_havalimanlari(self) -> None:
        try:
            rows = self.repo.list_havalimanlari(
                search=self._hl_search.get(),
                ulke_kodu=self._hl_ulke.get(),
                saat_dilimi=self._hl_saat.get(),
            )
            self.hl_table.set_rows(rows)
        except DatabaseError as exc:
            messagebox.showerror("Hata", str(exc), parent=self)

    def _load_rotalar(self) -> None:
        try:
            rows = self.repo.list_rotalar(
                search=self._rota_search.get(),
                kalkis_iata=self._rota_kalkis.get(),
                varis_iata=self._rota_varis.get(),
            )
            self.rota_table.set_rows(rows)
        except DatabaseError as exc:
            messagebox.showerror("Hata", str(exc), parent=self)

    def refresh(self) -> None:
        try:
            ulkeler = ["Tümü"] + self.repo.list_ulkeler()
            self._hl_ulke_cb.configure(values=ulkeler)
            if self._hl_ulke.get() not in ulkeler:
                self._hl_ulke.set("Tümü")

            saatler = ["Tümü"] + self.repo.list_saat_dilimleri()
            self._hl_saat_cb.configure(values=saatler)
            if self._hl_saat.get() not in saatler:
                self._hl_saat.set("Tümü")

            iata_list = ["Tümü"] + [h["iata_kodu"] for h in self.repo.list_havalimanlari()]
            self._rota_kalkis_cb.configure(values=iata_list)
            self._rota_varis_cb.configure(values=iata_list)
            if self._rota_kalkis.get() not in iata_list:
                self._rota_kalkis.set("Tümü")
            if self._rota_varis.get() not in iata_list:
                self._rota_varis.set("Tümü")

            self._load_havalimanlari()
            self._load_rotalar()
        except DatabaseError as exc:
            messagebox.showerror("Veritabanı Hatası", str(exc), parent=self)

    def _add_havalimani(self) -> None:
        fields = [
            FormField("iata_kodu", "IATA Kodu", placeholder_hint="3 harf (Örn: ESB)"),
            FormField("ad", "Havalimanı Adı", placeholder_hint="Örn: Esenboğa Havalimanı"),
            FormField("sehir", "Şehir", placeholder_hint="Örn: Ankara"),
            FormField("ulke_kodu", "Ülke Kodu", default="TR", placeholder_hint="2 harf (Örn: TR)"),
            FormField("saat_dilimi", "Saat Dilimi", default="Europe/Istanbul"),
        ]
        dlg = FormDialog(self, "Yeni Havalimanı Ekle", fields, submit_text="Kaydet")
        if dlg.result is None:
            return
        try:
            self.repo.add_havalimani(**dlg.result)
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Kayıt Hatası", str(exc), parent=self)

    def _edit_havalimani(self) -> None:
        sel = self.hl_table.get_selected_row()
        if sel is None:
            messagebox.showinfo("Bilgi", "Düzenlemek için bir havalimanı seçiniz.", parent=self)
            return
        fields = [
            FormField("iata_kodu", "IATA Kodu", default=sel["iata_kodu"]),
            FormField("ad", "Havalimanı Adı", default=sel["ad"]),
            FormField("sehir", "Şehir", default=sel["sehir"]),
            FormField("ulke_kodu", "Ülke Kodu", default=sel["ulke_kodu"]),
            FormField("saat_dilimi", "Saat Dilimi", default=sel["saat_dilimi"]),
        ]
        dlg = FormDialog(self, f"Havalimanı Düzenle ({sel['iata_kodu']})", fields, submit_text="Güncelle")
        if dlg.result is None:
            return
        try:
            self.repo.update_havalimani(havalimani_id=int(sel["havalimani_id"]), **dlg.result)
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Güncelleme Hatası", str(exc), parent=self)

    def _delete_havalimani(self) -> None:
        sel = self.hl_table.get_selected_row()
        if sel is None:
            messagebox.showinfo("Bilgi", "Silmek için bir havalimanı seçiniz.", parent=self)
            return
        if not messagebox.askyesno("Silme Onayı", f"{sel['iata_kodu']} ({sel['ad']}) silinsin mi?", parent=self):
            return
        try:
            self.repo.delete_havalimani(int(sel["havalimani_id"]))
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Silme Hatası", str(exc), parent=self)

    def _add_rota(self) -> None:
        airports = self.repo.list_havalimanlari()
        if len(airports) < 2:
            messagebox.showwarning("Eksik Veri", "Rota oluşturmak için en az 2 havalimanı gereklidir.", parent=self)
            return
        amap = {f"{h['iata_kodu']} - {h['sehir']} ({h['ad']})": int(h["havalimani_id"]) for h in airports}
        opts = list(amap.keys())
        fields = [
            FormField("kalkis", "Kalkış Havalimanı", kind="combobox", default=opts[0], options=opts),
            FormField("varis", "Varış Havalimanı", kind="combobox", default=opts[1], options=opts),
        ]
        dlg = FormDialog(self, "Yeni Rota Ekle", fields, submit_text="Kaydet")
        if dlg.result is None:
            return
        try:
            self.repo.add_rota(amap[dlg.result["kalkis"]], amap[dlg.result["varis"]])
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Kayıt Hatası", str(exc), parent=self)

    def _delete_rota(self) -> None:
        sel = self.rota_table.get_selected_row()
        if sel is None:
            messagebox.showinfo("Bilgi", "Silmek için bir rota seçiniz.", parent=self)
            return
        if not messagebox.askyesno("Silme Onayı", f"{sel['guzergah']} rotası silinsin mi?", parent=self):
            return
        try:
            self.repo.delete_rota(int(sel["rota_id"]))
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Silme Hatası", str(exc), parent=self)
