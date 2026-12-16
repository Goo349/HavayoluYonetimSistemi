"""Genel Bakış (Dashboard) ekranı: KPI özetleri, sefer doluluk ve güzergah gelir raporları."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from db.connection import DatabaseError
from db.repository import SEFER_DURUMLARI, AirlineRepository
from ui.styles import COLORS, FONTS
from ui.widgets import ColumnDef, DataTable, MetricCard, create_card_panel


class DashboardView(tk.Frame):
    """Şirket yöneticileri için operasyonel özet ve anlık doluluk/gelir ekranı."""

    def __init__(self, parent: tk.Misc, repo: AirlineRepository) -> None:
        super().__init__(parent, bg=COLORS["bg_app"])
        self.repo = repo

        self._search_var = tk.StringVar()
        self._guzergah_var = tk.StringVar(value="Tümü")
        self._ucak_var = tk.StringVar(value="Tümü")
        self._durum_var = tk.StringVar(value="Tümü")

        self._build_ui()

    def _build_ui(self) -> None:
        # Üst başlık
        header = tk.Frame(self, bg=COLORS["bg_app"])
        header.pack(fill="x", pady=(0, 12))

        title_box = tk.Frame(header, bg=COLORS["bg_app"])
        title_box.pack(side="left")
        ttk.Label(title_box, text="Operasyon Özeti", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            title_box,
            text="Anlık sefer doluluk oranları, bilet gelirleri ve güzergah performansı",
            style="Subtitle.TLabel",
        ).pack(anchor="w")

        ttk.Button(
            header,
            text="Verileri Yenile",
            style="Secondary.TButton",
            command=self.refresh,
        ).pack(side="right", anchor="center")

        # KPI Kartları (5 sütun eşit genişlik)
        kpi_frame = tk.Frame(self, bg=COLORS["bg_app"])
        kpi_frame.pack(fill="x", pady=(0, 12))

        self.card_sefer = MetricCard(kpi_frame, "Aktif / Toplam Sefer", "0 / 0")
        self.card_bilet = MetricCard(kpi_frame, "Aktif Bilet", "0")
        self.card_yolcu = MetricCard(kpi_frame, "Kayıtlı Yolcu", "0")
        self.card_doluluk = MetricCard(kpi_frame, "Ortalama Doluluk", "%0")
        self.card_gelir = MetricCard(kpi_frame, "Toplam Gelir", "0")

        cards = [
            self.card_sefer,
            self.card_bilet,
            self.card_yolcu,
            self.card_doluluk,
            self.card_gelir,
        ]
        for idx, card in enumerate(cards):
            kpi_frame.grid_columnconfigure(idx, weight=1, uniform="kpi")
            padx = (0, 8) if idx < len(cards) - 1 else (0, 0)
            card.grid(row=0, column=idx, sticky="nsew", padx=padx)

        # Sefer Doluluk ve Gelir Tablosu (vw_sefer_doluluk_ve_gelir)
        sefer_panel = create_card_panel(self)
        sefer_panel.pack(fill="both", expand=True, pady=(0, 10))

        tk.Label(
            sefer_panel,
            text="Sefer Bazlı Doluluk ve Gelir Durumu",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
        ).pack(anchor="w", pady=(0, 6))

        filter_box = tk.Frame(sefer_panel, bg=COLORS["bg_surface"])
        filter_box.pack(fill="x", pady=(0, 8))

        tk.Label(
            filter_box,
            text="Uçuş No / Uçak:",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
        ).pack(side="left", padx=(0, 4))
        search_entry = ttk.Entry(filter_box, textvariable=self._search_var, width=16)
        search_entry.pack(side="left", padx=(0, 10))
        search_entry.bind("<Return>", lambda _e: self._load_sefer_raporu())

        tk.Label(filter_box, text="Güzergah:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._guzergah_cb = ttk.Combobox(filter_box, textvariable=self._guzergah_var, state="readonly", width=12)
        self._guzergah_cb.pack(side="left", padx=(0, 10))
        self._guzergah_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_sefer_raporu())

        tk.Label(filter_box, text="Uçak:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._ucak_cb = ttk.Combobox(filter_box, textvariable=self._ucak_var, state="readonly", width=10)
        self._ucak_cb.pack(side="left", padx=(0, 10))
        self._ucak_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_sefer_raporu())

        tk.Label(filter_box, text="Durum:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        durum_cb = ttk.Combobox(
            filter_box,
            textvariable=self._durum_var,
            values=("Tümü", *SEFER_DURUMLARI),
            state="readonly",
            width=12,
        )
        durum_cb.pack(side="left", padx=(0, 10))
        durum_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_sefer_raporu())

        ttk.Button(
            filter_box,
            text="Filtrele",
            style="Primary.TButton",
            command=self._load_sefer_raporu,
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            filter_box,
            text="Temizle",
            style="Secondary.TButton",
            command=self._clear_filters,
        ).pack(side="left")

        sefer_cols = [
            ColumnDef("sefer_id", "ID", width=42, anchor="center", stretch=False),
            ColumnDef("ucus_no", "Uçuş No", width=78, anchor="center"),
            ColumnDef("guzergah", "Güzergah", width=95, anchor="center"),
            ColumnDef("planli_kalkis", "Planlı Kalkış", width=130, anchor="center"),
            ColumnDef("sefer_durumu", "Durum", width=88, anchor="center"),
            ColumnDef("kuyruk_kodu", "Uçak", width=78, anchor="center"),
            ColumnDef("toplam_kapasite", "Kapasite", width=68, anchor="e"),
            ColumnDef("satilan_bilet_sayisi", "Satılan", width=62, anchor="e"),
            ColumnDef("bos_koltuk_sayisi", "Boş", width=50, anchor="e"),
            ColumnDef("doluluk_orani_yuzde", "Doluluk (%)", width=82, anchor="e"),
            ColumnDef("bilet_geliri", "Bilet Geliri", width=88, anchor="e"),
            ColumnDef("bagaj_asim_geliri", "Bagaj Aşım", width=82, anchor="e"),
            ColumnDef("toplam_gelir", "Toplam Gelir", width=92, anchor="e"),
        ]
        self.sefer_table = DataTable(sefer_panel, sefer_cols, height=6)
        self.sefer_table.pack(fill="both", expand=True)

        # Alt Güzergah Özeti Paneli
        route_panel = create_card_panel(self)
        route_panel.pack(fill="x")

        tk.Label(
            route_panel,
            text="Güzergah Bazlı Performans Özeti (SQL GROUP BY)",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
        ).pack(anchor="w", pady=(0, 6))

        route_cols = [
            ColumnDef("guzergah", "Güzergah", width=150, anchor="center"),
            ColumnDef("sefer_sayisi", "Sefer Sayısı", width=110, anchor="e"),
            ColumnDef("satilan_bilet", "Toplam Satılan Bilet", width=150, anchor="e"),
            ColumnDef("ort_doluluk", "Ortalama Doluluk (%)", width=150, anchor="e"),
            ColumnDef("toplam_gelir", "Toplam Gelir", width=140, anchor="e"),
        ]
        self.route_table = DataTable(route_panel, route_cols, height=4)
        self.route_table.pack(fill="x")

    def _clear_filters(self) -> None:
        self._search_var.set("")
        self._guzergah_var.set("Tümü")
        self._ucak_var.set("Tümü")
        self._durum_var.set("Tümü")
        self._load_sefer_raporu()

    def _load_sefer_raporu(self) -> None:
        try:
            rows = self.repo.list_sefer_doluluk_ve_gelir(
                durum=self._durum_var.get(),
                search=self._search_var.get(),
                guzergah=self._guzergah_var.get(),
                kuyruk_kodu=self._ucak_var.get(),
            )
            self.sefer_table.set_rows(rows)
        except DatabaseError as exc:
            messagebox.showerror("Sorgu Hatası", str(exc), parent=self)

    def refresh(self) -> None:
        """Tüm KPI kartlarını ve rapor tablolarını SQL sorgularıyla günceller."""
        try:
            guzergahlar = ["Tümü"] + self.repo.list_guzergahlar()
            self._guzergah_cb.configure(values=guzergahlar)
            if self._guzergah_var.get() not in guzergahlar:
                self._guzergah_var.set("Tümü")

            ucaklar = ["Tümü"] + [u["kuyruk_kodu"] for u in self.repo.list_ucaklar()]
            self._ucak_cb.configure(values=ucaklar)
            if self._ucak_var.get() not in ucaklar:
                self._ucak_var.set("Tümü")

            summary = self.repo.get_dashboard_summary()
            self.card_sefer.set_metric(
                f"{summary.get('aktif_sefer', 0)} / {summary.get('toplam_sefer', 0)}",
                f"Aktif uçak: {summary.get('aktif_ucak', 0)} / {summary.get('toplam_ucak', 0)}",
            )
            self.card_bilet.set_metric(
                str(summary.get("aktif_bilet", 0)),
                f"Check-in yapılan: {summary.get('checkin_sayisi', 0)}",
            )
            self.card_yolcu.set_metric(
                str(summary.get("toplam_yolcu", 0)),
                f"Toplam bagaj: {summary.get('toplam_bagaj_kg', 0):.1f} kg",
            )
            self.card_doluluk.set_metric(
                f"%{summary.get('ortalama_doluluk', 0):.1f}",
                "İptal hariç aktif sefer ort.",
            )
            self.card_gelir.set_metric(
                f"{summary.get('toplam_gelir', 0):,.2f}",
                "Bilet + bagaj aşım toplamı",
            )

            self._load_sefer_raporu()
            self.route_table.set_rows(self.repo.get_guzergah_gelir_raporu())
        except DatabaseError as exc:
            messagebox.showerror("Veritabanı Hatası", str(exc), parent=self)
