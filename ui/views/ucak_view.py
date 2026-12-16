"""Uçak Yönetimi ekranı: Filo (UCAK), Uçak Tipleri (UCAK_TIPI), Koltuk Düzeni (KOLTUK) ve uçak sefer geçmişi."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any

from db.connection import DatabaseError
from db.repository import KABIN_SINIFLARI, UCAK_DURUMLARI, AirlineRepository
from ui.styles import COLORS, FONTS
from ui.widgets import (
    ColumnDef,
    DataTable,
    FormDialog,
    FormField,
    MetricCard,
    create_card_panel,
    parse_int,
)


class UcakYonetimiView(tk.Frame):
    """Uçak ekleme, bakım/aktif durum yönetimi, uçak tipleri ve koltuk düzeni ekranı."""

    def __init__(self, parent: tk.Misc, repo: AirlineRepository) -> None:
        super().__init__(parent, bg=COLORS["bg_app"])
        self.repo = repo

        # Uçaklar (UCAK) filtreleri - tablo sütunlarıyla birebir uyumlu
        self._ucak_search = tk.StringVar()
        self._ucak_tip = tk.StringVar(value="Tümü")
        self._ucak_durum = tk.StringVar(value="Tümü")
        self._ucak_tip_map: dict[str, int | None] = {"Tümü": None}
        self._ucak_sefer_title = tk.StringVar(value="Atanmış seferleri görmek için bir uçak seçiniz.")

        # Uçak Tipleri (UCAK_TIPI) filtreleri
        self._tip_search = tk.StringVar()
        self._tip_uretici = tk.StringVar(value="Tümü")

        # Koltuklar (KOLTUK) filtreleri
        self._koltuk_tip = tk.StringVar(value="Tümü")
        self._koltuk_kabin = tk.StringVar(value="Tümü")
        self._koltuk_search = tk.StringVar()

        self._build_ui()

    def _build_ui(self) -> None:
        # Başlık ve Hızlı İşlemler
        header = tk.Frame(self, bg=COLORS["bg_app"])
        header.pack(fill="x", pady=(0, 10))

        left = tk.Frame(header, bg=COLORS["bg_app"])
        left.pack(side="left")
        ttk.Label(left, text="Uçak Yönetimi", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            left,
            text="Filo yönetimi, uçak bakım/aktif durum kontrolü, uçak tipleri ve kabin koltuk düzeni",
            style="Subtitle.TLabel",
        ).pack(anchor="w")

        quick = tk.Frame(header, bg=COLORS["bg_app"])
        quick.pack(side="right", anchor="center")
        ttk.Button(quick, text="Yeni Uçak Ekle", style="Primary.TButton", command=self._add_ucak).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(quick, text="Yeni Uçak Tipi Ekle", style="Secondary.TButton", command=self._add_ucak_tipi).pack(
            side="left"
        )

        # Filo Özet KPI Kartları
        kpi = tk.Frame(self, bg=COLORS["bg_app"])
        kpi.pack(fill="x", pady=(0, 10))

        self.card_toplam = MetricCard(kpi, "Toplam Uçak", "0")
        self.card_aktif = MetricCard(kpi, "AKTIF", "0")
        self.card_bakim = MetricCard(kpi, "BAKIMDA / HIZMET_DISI", "0 / 0")
        self.card_kapasite = MetricCard(kpi, "Toplam Koltuk Kapasitesi", "0")

        for idx, card in enumerate((self.card_toplam, self.card_aktif, self.card_bakim, self.card_kapasite)):
            kpi.grid_columnconfigure(idx, weight=1, uniform="fkpi")
            padx = (0, 8) if idx < 3 else (0, 0)
            card.grid(row=0, column=idx, sticky="nsew", padx=padx)

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True)

        self._build_ucak_tab()
        self._build_ucak_tipi_tab()
        self._build_koltuk_tab()

    # -------------------------------------------------------------------------
    # Sekme 1: Filo / Uçaklar (UCAK)
    # -------------------------------------------------------------------------
    def _build_ucak_tab(self) -> None:
        tab = tk.Frame(self.notebook, bg=COLORS["bg_app"], padx=8, pady=10)
        self.notebook.add(tab, text="Filo (Uçaklar)")

        bar = create_card_panel(tab, padx=12, pady=8)
        bar.pack(fill="x", pady=(0, 8))

        r1 = tk.Frame(bar, bg=COLORS["bg_surface"])
        r1.pack(fill="x", pady=(0, 6))

        tk.Label(
            r1,
            text="Kuyruk Kodu / Üretici / Model:",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
        ).pack(side="left", padx=(0, 4))
        e = ttk.Entry(r1, textvariable=self._ucak_search, width=18)
        e.pack(side="left", padx=(0, 10))
        e.bind("<Return>", lambda _e: self._load_ucaklar())

        tk.Label(r1, text="Tip Kodu:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._ucak_tip_cb = ttk.Combobox(r1, textvariable=self._ucak_tip, state="readonly", width=10)
        self._ucak_tip_cb.pack(side="left", padx=(0, 10))
        self._ucak_tip_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_ucaklar())

        tk.Label(r1, text="Durum:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        cb_d = ttk.Combobox(
            r1,
            textvariable=self._ucak_durum,
            values=("Tümü", *UCAK_DURUMLARI),
            state="readonly",
            width=12,
        )
        cb_d.pack(side="left", padx=(0, 10))
        cb_d.bind("<<ComboboxSelected>>", lambda _e: self._load_ucaklar())

        ttk.Button(r1, text="Filtrele", style="Primary.TButton", command=self._load_ucaklar).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(r1, text="Temizle", style="Secondary.TButton", command=self._clear_ucak_filters).pack(
            side="left"
        )

        r2 = tk.Frame(bar, bg=COLORS["bg_surface"])
        r2.pack(fill="x")
        ttk.Button(r2, text="Düzenle", style="Secondary.TButton", command=self._edit_ucak).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(r2, text="Durum Değiştir", style="Secondary.TButton", command=self._change_ucak_durum).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(r2, text="Sil", style="Danger.TButton", command=self._delete_ucak).pack(side="left")

        cols = [
            ColumnDef("ucak_id", "Uçak ID", width=65, anchor="center", stretch=False),
            ColumnDef("kuyruk_kodu", "Kuyruk Kodu", width=115, anchor="center"),
            ColumnDef("tip_kodu", "Tip Kodu", width=95, anchor="center"),
            ColumnDef("ucak_modeli", "Üretici / Model", width=210, anchor="w"),
            ColumnDef("durum", "Durum", width=115, anchor="center"),
            ColumnDef("koltuk_kapasitesi", "Koltuk Kapasitesi", width=120, anchor="e"),
            ColumnDef("aktif_sefer_sayisi", "Aktif Sefer", width=90, anchor="e"),
        ]
        self.ucak_table = DataTable(
            tab,
            cols,
            height=6,
            on_select=self._on_ucak_selected,
            on_double_click=lambda _r: self._edit_ucak(),
        )
        self.ucak_table.pack(fill="both", expand=True, pady=(0, 8))

        # Alt panel: Seçili uçağın seferleri
        sefer_panel = create_card_panel(tab, padx=12, pady=10)
        sefer_panel.pack(fill="x")

        tk.Label(
            sefer_panel,
            textvariable=self._ucak_sefer_title,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
        ).pack(anchor="w", pady=(0, 6))

        sefer_cols = [
            ColumnDef("sefer_id", "Sefer ID", width=70, anchor="center", stretch=False),
            ColumnDef("ucus_no", "Uçuş No", width=95, anchor="center"),
            ColumnDef("guzergah", "Güzergah", width=120, anchor="center"),
            ColumnDef("planli_kalkis", "Planlı Kalkış", width=140, anchor="center"),
            ColumnDef("planli_varis", "Planlı Varış", width=140, anchor="center"),
            ColumnDef("durum", "Durum", width=105, anchor="center"),
            ColumnDef("satilan_bilet", "Satılan Bilet", width=95, anchor="e"),
        ]
        self.ucak_sefer_table = DataTable(sefer_panel, sefer_cols, height=4)
        self.ucak_sefer_table.pack(fill="x")

    # -------------------------------------------------------------------------
    # Sekme 2: Uçak Tipleri (UCAK_TIPI)
    # -------------------------------------------------------------------------
    def _build_ucak_tipi_tab(self) -> None:
        tab = tk.Frame(self.notebook, bg=COLORS["bg_app"], padx=8, pady=10)
        self.notebook.add(tab, text="Uçak Tipleri")

        bar = create_card_panel(tab, padx=12, pady=10)
        bar.pack(fill="x", pady=(0, 8))

        tk.Label(bar, text="Tip Kodu / Model:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        e = ttk.Entry(bar, textvariable=self._tip_search, width=20)
        e.pack(side="left", padx=(0, 10))
        e.bind("<Return>", lambda _e: self._load_ucak_tipleri())

        tk.Label(bar, text="Üretici:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._tip_uretici_cb = ttk.Combobox(bar, textvariable=self._tip_uretici, state="readonly", width=14)
        self._tip_uretici_cb.pack(side="left", padx=(0, 10))
        self._tip_uretici_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_ucak_tipleri())

        ttk.Button(bar, text="Filtrele", style="Primary.TButton", command=self._load_ucak_tipleri).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(bar, text="Temizle", style="Secondary.TButton", command=self._clear_tip_filters).pack(
            side="left"
        )

        ttk.Button(bar, text="Sil", style="Danger.TButton", command=self._delete_ucak_tipi).pack(side="right")
        ttk.Button(bar, text="Düzenle", style="Secondary.TButton", command=self._edit_ucak_tipi).pack(
            side="right", padx=(0, 6)
        )
        ttk.Button(bar, text="Tip Ekle", style="Primary.TButton", command=self._add_ucak_tipi).pack(
            side="right", padx=(0, 6)
        )

        cols = [
            ColumnDef("ucak_tipi_id", "ID", width=55, anchor="center", stretch=False),
            ColumnDef("tip_kodu", "Tip Kodu", width=110, anchor="center"),
            ColumnDef("uretici", "Üretici", width=140, anchor="w"),
            ColumnDef("model", "Model", width=170, anchor="w"),
            ColumnDef("koltuk_sayisi", "Koltuk Sayısı", width=110, anchor="e"),
            ColumnDef("ucak_sayisi", "Uçak Sayısı", width=100, anchor="e"),
        ]
        self.tip_table = DataTable(tab, cols, height=14, on_double_click=lambda _r: self._edit_ucak_tipi())
        self.tip_table.pack(fill="both", expand=True)

    # -------------------------------------------------------------------------
    # Sekme 3: Koltuk Düzeni (KOLTUK)
    # -------------------------------------------------------------------------
    def _build_koltuk_tab(self) -> None:
        tab = tk.Frame(self.notebook, bg=COLORS["bg_app"], padx=8, pady=10)
        self.notebook.add(tab, text="Koltuk Düzeni")

        bar = create_card_panel(tab, padx=12, pady=10)
        bar.pack(fill="x", pady=(0, 8))

        tk.Label(bar, text="Tip Kodu:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._koltuk_tip_cb = ttk.Combobox(bar, textvariable=self._koltuk_tip, state="readonly", width=11)
        self._koltuk_tip_cb.pack(side="left", padx=(0, 10))
        self._koltuk_tip_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_koltuklar())

        tk.Label(bar, text="Kabin Sınıfı:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        cb_k = ttk.Combobox(
            bar,
            textvariable=self._koltuk_kabin,
            values=("Tümü", *KABIN_SINIFLARI),
            state="readonly",
            width=12,
        )
        cb_k.pack(side="left", padx=(0, 10))
        cb_k.bind("<<ComboboxSelected>>", lambda _e: self._load_koltuklar())

        tk.Label(bar, text="Koltuk No:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        e_k = ttk.Entry(bar, textvariable=self._koltuk_search, width=12)
        e_k.pack(side="left", padx=(0, 10))
        e_k.bind("<Return>", lambda _e: self._load_koltuklar())

        ttk.Button(bar, text="Filtrele", style="Primary.TButton", command=self._load_koltuklar).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(bar, text="Temizle", style="Secondary.TButton", command=self._clear_koltuk_filters).pack(
            side="left"
        )

        ttk.Button(bar, text="Sil", style="Danger.TButton", command=self._delete_koltuk).pack(side="right")
        ttk.Button(bar, text="Toplu Koltuk Oluştur", style="Secondary.TButton", command=self._add_koltuk_toplu).pack(
            side="right", padx=(0, 6)
        )
        ttk.Button(bar, text="Koltuk Ekle", style="Primary.TButton", command=self._add_koltuk).pack(
            side="right", padx=(0, 6)
        )

        cols = [
            ColumnDef("koltuk_id", "ID", width=65, anchor="center", stretch=False),
            ColumnDef("tip_kodu", "Tip Kodu", width=120, anchor="center"),
            ColumnDef("koltuk_no", "Koltuk No", width=120, anchor="center"),
            ColumnDef("kabin_sinifi", "Kabin Sınıfı", width=150, anchor="center"),
        ]
        self.koltuk_table = DataTable(tab, cols, height=14)
        self.koltuk_table.pack(fill="both", expand=True)

    # -------------------------------------------------------------------------
    # Yükleme ve Filtre Metotları
    # -------------------------------------------------------------------------
    def _clear_ucak_filters(self) -> None:
        self._ucak_search.set("")
        self._ucak_tip.set("Tümü")
        self._ucak_durum.set("Tümü")
        self._load_ucaklar()

    def _clear_tip_filters(self) -> None:
        self._tip_search.set("")
        self._tip_uretici.set("Tümü")
        self._load_ucak_tipleri()

    def _clear_koltuk_filters(self) -> None:
        self._koltuk_tip.set("Tümü")
        self._koltuk_kabin.set("Tümü")
        self._koltuk_search.set("")
        self._load_koltuklar()

    def _load_ucaklar(self) -> None:
        try:
            rows = self.repo.list_ucaklar(
                search=self._ucak_search.get(),
                durum=self._ucak_durum.get(),
                ucak_tipi_id=self._ucak_tip_map.get(self._ucak_tip.get()),
            )
            self.ucak_table.set_rows(rows)
            self.ucak_sefer_table.set_rows([])
            self._ucak_sefer_title.set("Atanmış seferleri görmek için bir uçak seçiniz.")
        except DatabaseError as exc:
            messagebox.showerror("Hata", str(exc), parent=self)

    def _on_ucak_selected(self, row: dict[str, Any] | None) -> None:
        if row is None:
            self.ucak_sefer_table.set_rows([])
            self._ucak_sefer_title.set("Atanmış seferleri görmek için bir uçak seçiniz.")
            return
        try:
            seferler = self.repo.list_ucak_seferleri(int(row["ucak_id"]))
            self.ucak_sefer_table.set_rows(seferler)
            self._ucak_sefer_title.set(
                f"Uçak Sefer Kayıtları: {row['kuyruk_kodu']} ({row['tip_kodu']} - {row['durum']}) | {len(seferler)} sefer"
            )
        except DatabaseError as exc:
            messagebox.showerror("Hata", str(exc), parent=self)

    def _load_ucak_tipleri(self) -> None:
        try:
            rows = self.repo.list_ucak_tipleri(
                search=self._tip_search.get(),
                uretici=self._tip_uretici.get(),
            )
            self.tip_table.set_rows(rows)
        except DatabaseError as exc:
            messagebox.showerror("Hata", str(exc), parent=self)

    def _load_koltuklar(self) -> None:
        try:
            rows = self.repo.list_koltuklar(
                ucak_tipi_id=self._ucak_tip_map.get(self._koltuk_tip.get()),
                kabin_sinifi=self._koltuk_kabin.get(),
                search=self._koltuk_search.get(),
            )
            self.koltuk_table.set_rows(rows)
        except DatabaseError as exc:
            messagebox.showerror("Hata", str(exc), parent=self)

    def refresh(self) -> None:
        try:
            ozet = self.repo.get_filo_ozeti()
            self.card_toplam.set_metric(str(ozet.get("toplam_ucak", 0)), "Kayıtlı filo büyüklüğü")
            self.card_aktif.set_metric(str(ozet.get("aktif_ucak", 0)), "Operasyona hazır")
            self.card_bakim.set_metric(
                f"{ozet.get('bakimda_ucak', 0)} / {ozet.get('hizmet_disi_ucak', 0)}",
                "BAKIMDA / HIZMET_DISI",
            )
            self.card_kapasite.set_metric(str(ozet.get("toplam_koltuk", 0)), "Toplam tanımlı koltuk")

            tipler = self.repo.list_ucak_tipleri()
            self._ucak_tip_map = {"Tümü": None}
            for t in tipler:
                self._ucak_tip_map[t["tip_kodu"]] = int(t["ucak_tipi_id"])
            tip_opts = list(self._ucak_tip_map.keys())
            self._ucak_tip_cb.configure(values=tip_opts)
            self._koltuk_tip_cb.configure(values=tip_opts)
            if self._ucak_tip.get() not in tip_opts:
                self._ucak_tip.set("Tümü")
            if self._koltuk_tip.get() not in tip_opts:
                self._koltuk_tip.set("Tümü")

            ureticiler = ["Tümü"] + self.repo.list_ureticiler()
            self._tip_uretici_cb.configure(values=ureticiler)
            if self._tip_uretici.get() not in ureticiler:
                self._tip_uretici.set("Tümü")

            self._load_ucaklar()
            self._load_ucak_tipleri()
            self._load_koltuklar()
        except DatabaseError as exc:
            messagebox.showerror("Veritabanı Hatası", str(exc), parent=self)

    # -------------------------------------------------------------------------
    # Uçak CRUD İşlemleri
    # -------------------------------------------------------------------------
    def _add_ucak(self) -> None:
        tipler = self.repo.list_ucak_tipleri()
        if not tipler:
            messagebox.showwarning("Eksik Veri", "Önce en az bir uçak tipi tanımlamalısınız.", parent=self)
            return
        tmap = {f"{t['tip_kodu']} ({t['uretici']} {t['model']})": int(t["ucak_tipi_id"]) for t in tipler}
        fields = [
            FormField("tip", "Tip Kodu", kind="combobox", options=list(tmap.keys())),
            FormField("kuyruk_kodu", "Kuyruk Kodu", placeholder_hint="Örn: TC-JZA"),
            FormField("durum", "Durum", kind="combobox", default="AKTIF", options=list(UCAK_DURUMLARI)),
        ]
        dlg = FormDialog(self, "Yeni Uçak Ekle", fields, submit_text="Uçağı Kaydet")
        if dlg.result is None:
            return
        try:
            self.repo.add_ucak(tmap[dlg.result["tip"]], dlg.result["kuyruk_kodu"], dlg.result["durum"])
            self.notebook.select(0)
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Kayıt Hatası", str(exc), parent=self)

    def _edit_ucak(self) -> None:
        sel = self.ucak_table.get_selected_row()
        if sel is None:
            messagebox.showinfo("Bilgi", "Düzenlemek için bir uçak seçiniz.", parent=self)
            return
        tipler = self.repo.list_ucak_tipleri()
        tmap = {f"{t['tip_kodu']} ({t['uretici']} {t['model']})": int(t["ucak_tipi_id"]) for t in tipler}
        current_tip = next((k for k, v in tmap.items() if v == sel["ucak_tipi_id"]), list(tmap.keys())[0])
        fields = [
            FormField("tip", "Tip Kodu", kind="combobox", default=current_tip, options=list(tmap.keys())),
            FormField("kuyruk_kodu", "Kuyruk Kodu", default=sel["kuyruk_kodu"]),
            FormField("durum", "Durum", kind="combobox", default=sel["durum"], options=list(UCAK_DURUMLARI)),
        ]
        dlg = FormDialog(self, f"Uçak Düzenle ({sel['kuyruk_kodu']})", fields, submit_text="Güncelle")
        if dlg.result is None:
            return
        try:
            self.repo.update_ucak(
                ucak_id=int(sel["ucak_id"]),
                ucak_tipi_id=tmap[dlg.result["tip"]],
                kuyruk_kodu=dlg.result["kuyruk_kodu"],
                durum=dlg.result["durum"],
            )
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Güncelleme Hatası", str(exc), parent=self)

    def _change_ucak_durum(self) -> None:
        sel = self.ucak_table.get_selected_row()
        if sel is None:
            messagebox.showinfo("Bilgi", "Durumunu değiştirmek için bir uçak seçiniz.", parent=self)
            return
        fields = [
            FormField("info", "Uçak", kind="readonly", default=f"{sel['kuyruk_kodu']} ({sel['ucak_modeli']})"),
            FormField("durum", "Yeni Durum", kind="combobox", default=sel["durum"], options=list(UCAK_DURUMLARI)),
        ]
        dlg = FormDialog(self, "Uçak Durumu Güncelle", fields, submit_text="Uygula")
        if dlg.result is None:
            return
        try:
            self.repo.update_ucak_durum(int(sel["ucak_id"]), dlg.result["durum"])
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Güncelleme Hatası", str(exc), parent=self)

    def _delete_ucak(self) -> None:
        sel = self.ucak_table.get_selected_row()
        if sel is None:
            messagebox.showinfo("Bilgi", "Silmek için bir uçak seçiniz.", parent=self)
            return
        if not messagebox.askyesno("Silme Onayı", f"{sel['kuyruk_kodu']} uçağı silinsin mi?", parent=self):
            return
        try:
            self.repo.delete_ucak(int(sel["ucak_id"]))
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Silme Hatası", str(exc), parent=self)

    # -------------------------------------------------------------------------
    # Uçak Tipi & Koltuk CRUD İşlemleri
    # -------------------------------------------------------------------------
    def _add_ucak_tipi(self) -> None:
        fields = [
            FormField("tip_kodu", "Tip Kodu", placeholder_hint="Örn: B77W"),
            FormField("uretici", "Üretici", placeholder_hint="Örn: Boeing"),
            FormField("model", "Model", placeholder_hint="Örn: 777-300ER"),
        ]
        dlg = FormDialog(self, "Yeni Uçak Tipi Ekle", fields, submit_text="Kaydet")
        if dlg.result is None:
            return
        try:
            self.repo.add_ucak_tipi(**dlg.result)
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Kayıt Hatası", str(exc), parent=self)

    def _edit_ucak_tipi(self) -> None:
        sel = self.tip_table.get_selected_row()
        if sel is None:
            messagebox.showinfo("Bilgi", "Düzenlemek için bir uçak tipi seçiniz.", parent=self)
            return
        fields = [
            FormField("tip_kodu", "Tip Kodu", default=sel["tip_kodu"]),
            FormField("uretici", "Üretici", default=sel["uretici"]),
            FormField("model", "Model", default=sel["model"]),
        ]
        dlg = FormDialog(self, f"Uçak Tipi Düzenle ({sel['tip_kodu']})", fields, submit_text="Güncelle")
        if dlg.result is None:
            return
        try:
            self.repo.update_ucak_tipi(ucak_tipi_id=int(sel["ucak_tipi_id"]), **dlg.result)
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Güncelleme Hatası", str(exc), parent=self)

    def _delete_ucak_tipi(self) -> None:
        sel = self.tip_table.get_selected_row()
        if sel is None:
            messagebox.showinfo("Bilgi", "Silmek için bir uçak tipi seçiniz.", parent=self)
            return
        if not messagebox.askyesno("Silme Onayı", f"{sel['tip_kodu']} uçak tipi silinsin mi?", parent=self):
            return
        try:
            self.repo.delete_ucak_tipi(int(sel["ucak_tipi_id"]))
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Silme Hatası", str(exc), parent=self)

    def _add_koltuk(self) -> None:
        tipler = self.repo.list_ucak_tipleri()
        if not tipler:
            messagebox.showwarning("Eksik Veri", "Önce bir uçak tipi tanımlayınız.", parent=self)
            return
        tmap = {f"{t['tip_kodu']} ({t['uretici']} {t['model']})": int(t["ucak_tipi_id"]) for t in tipler}
        fields = [
            FormField("tip", "Tip Kodu", kind="combobox", options=list(tmap.keys())),
            FormField("koltuk_no", "Koltuk No", placeholder_hint="Örn: 14A"),
            FormField("kabin_sinifi", "Kabin Sınıfı", kind="combobox", default="EKONOMI", options=list(KABIN_SINIFLARI)),
        ]
        dlg = FormDialog(self, "Yeni Koltuk Ekle", fields, submit_text="Kaydet")
        if dlg.result is None:
            return
        try:
            self.repo.add_koltuk(tmap[dlg.result["tip"]], dlg.result["koltuk_no"], dlg.result["kabin_sinifi"])
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Kayıt Hatası", str(exc), parent=self)

    def _add_koltuk_toplu(self) -> None:
        tipler = self.repo.list_ucak_tipleri()
        if not tipler:
            messagebox.showwarning("Eksik Veri", "Önce bir uçak tipi tanımlayınız.", parent=self)
            return
        tmap = {f"{t['tip_kodu']} ({t['uretici']} {t['model']})": int(t["ucak_tipi_id"]) for t in tipler}
        fields = [
            FormField("tip", "Tip Kodu", kind="combobox", options=list(tmap.keys())),
            FormField("baslangic", "Başlangıç Sıra No", default="5"),
            FormField("bitis", "Bitiş Sıra No", default="8"),
            FormField("harfler", "Koltuk Harfleri", default="ABCDEF", placeholder_hint="Örn: ABCDEF"),
            FormField("kabin_sinifi", "Kabin Sınıfı", kind="combobox", default="EKONOMI", options=list(KABIN_SINIFLARI)),
        ]

        def validate(vals: dict[str, object]) -> str | None:
            try:
                b1 = parse_int(str(vals["baslangic"]), "Başlangıç Sıra", min_value=1)
                b2 = parse_int(str(vals["bitis"]), "Bitiş Sıra", min_value=1)
                if b2 < b1:
                    return "Bitiş sıra numarası başlangıçtan küçük olamaz."
                if b2 - b1 > 60:
                    return "Tek seferde en fazla 60 sıra eklenebilir."
            except ValueError as err:
                return str(err)
            return None

        dlg = FormDialog(self, "Toplu Koltuk Oluştur", fields, submit_text="Oluştur", validator=validate)
        if dlg.result is None:
            return
        try:
            eklenen = self.repo.add_koltuk_toplu(
                ucak_tipi_id=tmap[dlg.result["tip"]],
                baslangic_sira=parse_int(dlg.result["baslangic"], "Başlangıç Sıra"),
                bitis_sira=parse_int(dlg.result["bitis"], "Bitiş Sıra"),
                harfler=dlg.result["harfler"],
                kabin_sinifi=dlg.result["kabin_sinifi"],
            )
            messagebox.showinfo("Tamamlandı", f"{eklenen} adet yeni koltuk eklendi.", parent=self)
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Kayıt Hatası", str(exc), parent=self)

    def _delete_koltuk(self) -> None:
        sel = self.koltuk_table.get_selected_row()
        if sel is None:
            messagebox.showinfo("Bilgi", "Silmek için bir koltuk seçiniz.", parent=self)
            return
        if not messagebox.askyesno("Silme Onayı", f"{sel['tip_kodu']} - {sel['koltuk_no']} koltuğu silinsin mi?", parent=self):
            return
        try:
            self.repo.delete_koltuk(int(sel["koltuk_id"]))
            self.refresh()
        except DatabaseError as exc:
            messagebox.showerror("Silme Hatası", str(exc), parent=self)
