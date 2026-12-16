"""Rezervasyon ve Bilet Yönetimi ekranı: SQL tabanlı arama, filtreleme, biletleme, iptal/iade ve silme."""

from __future__ import annotations

from datetime import datetime
import random
import string
import tkinter as tk
from tkinter import messagebox, ttk

from db.connection import DatabaseError
from db.repository import BILET_DURUMLARI, PARA_BIRIMLERI, AirlineRepository
from ui.styles import COLORS, FONTS
from ui.widgets import (
    ColumnDef,
    DataTable,
    FormDialog,
    FormField,
    create_card_panel,
    parse_float,
)


def _generate_pnr() -> str:
    chars = string.ascii_uppercase + string.digits
    return "".join(random.choices(chars, k=6))


class BiletView(tk.Frame):
    """REZERVASYON ve BILET tabloları için yönetim ekranı."""

    def __init__(self, parent: tk.Misc, repo: AirlineRepository) -> None:
        super().__init__(parent, bg=COLORS["bg_app"])
        self.repo = repo

        self._search_var = tk.StringVar()
        self._ucus_var = tk.StringVar(value="Tümü")
        self._guzergah_var = tk.StringVar(value="Tümü")
        self._durum_var = tk.StringVar(value="Tümü")
        self._para_var = tk.StringVar(value="Tümü")
        self._min_tutar_var = tk.StringVar()
        self._max_tutar_var = tk.StringVar()
        self._count_var = tk.StringVar(value="0 bilet")

        self._build_ui()

    def _build_ui(self) -> None:
        # Başlık ve Aksiyonlar
        header = tk.Frame(self, bg=COLORS["bg_app"])
        header.pack(fill="x", pady=(0, 10))

        left = tk.Frame(header, bg=COLORS["bg_app"])
        left.pack(side="left")
        ttk.Label(left, text="Rezervasyon ve Biletler", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            left,
            text="PNR rezervasyon oluşturma, bilet kesme, fiyat/durum filtreleme ve iptal işlemleri",
            style="Subtitle.TLabel",
        ).pack(anchor="w")

        actions = tk.Frame(header, bg=COLORS["bg_app"])
        actions.pack(side="right", anchor="center")

        ttk.Button(
            actions,
            text="Yeni Rezervasyon / Bilet",
            style="Primary.TButton",
            command=self._add_bilet,
        ).pack(side="left", padx=(0, 6))
        ttk.Button(actions, text="Düzenle", style="Secondary.TButton", command=self._edit_bilet).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(
            actions,
            text="İptal / İade",
            style="Secondary.TButton",
            command=self._cancel_bilet,
        ).pack(side="left", padx=(0, 6))
        ttk.Button(actions, text="Sil", style="Danger.TButton", command=self._delete_bilet).pack(side="left")

        # Filtre Paneli
        filter_card = create_card_panel(self, padx=12, pady=10)
        filter_card.pack(fill="x", pady=(0, 10))

        row1 = tk.Frame(filter_card, bg=COLORS["bg_surface"])
        row1.pack(fill="x", pady=(0, 6))

        tk.Label(
            row1,
            text="PNR / Bilet No / Yolcu / Koltuk No:",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
        ).pack(side="left", padx=(0, 4))
        e_search = ttk.Entry(row1, textvariable=self._search_var, width=22)
        e_search.pack(side="left", padx=(0, 10))
        e_search.bind("<Return>", lambda _e: self._load_table())

        tk.Label(row1, text="Uçuş No:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._ucus_cb = ttk.Combobox(row1, textvariable=self._ucus_var, state="readonly", width=10)
        self._ucus_cb.pack(side="left", padx=(0, 10))
        self._ucus_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_table())

        tk.Label(row1, text="Güzergah:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._guzergah_cb = ttk.Combobox(row1, textvariable=self._guzergah_var, state="readonly", width=13)
        self._guzergah_cb.pack(side="left", padx=(0, 10))
        self._guzergah_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_table())

        tk.Label(row1, text="Durum:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        durum_cb = ttk.Combobox(
            row1,
            textvariable=self._durum_var,
            values=("Tümü", *BILET_DURUMLARI),
            state="readonly",
            width=12,
        )
        durum_cb.pack(side="left")
        durum_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_table())

        row2 = tk.Frame(filter_card, bg=COLORS["bg_surface"])
        row2.pack(fill="x")

        tk.Label(row2, text="Para Birimi:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        para_cb = ttk.Combobox(
            row2,
            textvariable=self._para_var,
            values=("Tümü", *PARA_BIRIMLERI),
            state="readonly",
            width=8,
        )
        para_cb.pack(side="left", padx=(0, 10))
        para_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_table())

        tk.Label(row2, text="Bilet Tutarı (Min):", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        e_min = ttk.Entry(row2, textvariable=self._min_tutar_var, width=10)
        e_min.pack(side="left", padx=(0, 10))
        e_min.bind("<Return>", lambda _e: self._load_table())

        tk.Label(row2, text="Max:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        e_max = ttk.Entry(row2, textvariable=self._max_tutar_var, width=10)
        e_max.pack(side="left", padx=(0, 12))
        e_max.bind("<Return>", lambda _e: self._load_table())

        ttk.Button(row2, text="SQL ile Filtrele", style="Primary.TButton", command=self._load_table).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(row2, text="Temizle", style="Secondary.TButton", command=self._clear_filters).pack(
            side="left"
        )

        tk.Label(
            row2,
            textvariable=self._count_var,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_muted"],
            font=FONTS["subtitle"],
        ).pack(side="right")

        # Tablo
        columns = [
            ColumnDef("bilet_id", "ID", width=50, anchor="center", stretch=False),
            ColumnDef("pnr_kodu", "PNR", width=75, anchor="center"),
            ColumnDef("bilet_no", "Bilet No", width=95, anchor="center"),
            ColumnDef("yolcu_adi", "Yolcu", width=150, anchor="w"),
            ColumnDef("ucus_no", "Uçuş No", width=78, anchor="center"),
            ColumnDef("guzergah", "Güzergah", width=100, anchor="center"),
            ColumnDef("planli_kalkis", "Planlı Kalkış", width=128, anchor="center"),
            ColumnDef("koltuk_no", "Koltuk No", width=72, anchor="center"),
            ColumnDef("durum", "Durum", width=85, anchor="center"),
            ColumnDef("tutar", "Bilet Tutarı", width=88, anchor="e"),
            ColumnDef("bagaj_asim_ucreti", "Bagaj Aşım", width=85, anchor="e"),
            ColumnDef("genel_toplam", "Genel Toplam", width=95, anchor="e"),
            ColumnDef("para_birimi", "Para Birimi", width=76, anchor="center", stretch=False),
        ]
        self.table = DataTable(
            self,
            columns,
            height=16,
            on_double_click=lambda _row: self._edit_bilet(),
        )
        self.table.pack(fill="both", expand=True)

    def _clear_filters(self) -> None:
        self._search_var.set("")
        self._ucus_var.set("Tümü")
        self._guzergah_var.set("Tümü")
        self._durum_var.set("Tümü")
        self._para_var.set("Tümü")
        self._min_tutar_var.set("")
        self._max_tutar_var.set("")
        self._load_table()

    def _load_table(self) -> None:
        min_tutar: float | None = None
        max_tutar: float | None = None
        try:
            if self._min_tutar_var.get().strip():
                min_tutar = parse_float(self._min_tutar_var.get(), "Bilet Tutarı (Min)", min_value=0)
            if self._max_tutar_var.get().strip():
                max_tutar = parse_float(self._max_tutar_var.get(), "Bilet Tutarı (Max)", min_value=0)
        except ValueError as exc:
            messagebox.showwarning("Filtre Hatası", str(exc), parent=self)
            return

        try:
            rows = self.repo.list_biletler(
                search=self._search_var.get(),
                durum=self._durum_var.get(),
                ucus_no=self._ucus_var.get(),
                guzergah=self._guzergah_var.get(),
                para_birimi=self._para_var.get(),
                min_tutar=min_tutar,
                max_tutar=max_tutar,
            )
            self.table.set_rows(rows)
            self._count_var.set(f"{len(rows)} bilet listeleniyor")
        except DatabaseError as exc:
            messagebox.showerror("Sorgu Hatası", str(exc), parent=self)

    def refresh(self) -> None:
        try:
            ucuslar = ["Tümü"] + [u["ucus_no"] for u in self.repo.list_tarifeli_ucuslar()]
            self._ucus_cb.configure(values=ucuslar)
            if self._ucus_var.get() not in ucuslar:
                self._ucus_var.set("Tümü")

            guzergahlar = ["Tümü"] + self.repo.list_guzergahlar()
            self._guzergah_cb.configure(values=guzergahlar)
            if self._guzergah_var.get() not in guzergahlar:
                self._guzergah_var.set("Tümü")

            self._load_table()
        except DatabaseError as exc:
            messagebox.showerror("Veritabanı Hatası", str(exc), parent=self)

    def _add_bilet(self) -> None:
        try:
            yolcular = self.repo.list_yolcular()
            seferler = self.repo.list_seferler()
        except DatabaseError as exc:
            messagebox.showerror("Hata", str(exc), parent=self)
            return

        if not yolcular or not seferler:
            messagebox.showwarning(
                "Eksik Veri",
                "Bilet oluşturmak için sistemde en az bir yolcu ve bir sefer bulunmalıdır.",
                parent=self,
            )
            return

        yolcu_map = {
            f"{y['ad']} {y['soyad']} ({y['dogum_tarihi']}) [ID:{y['yolcu_id']}]": int(y["yolcu_id"])
            for y in yolcular
        }
        sefer_map = {
            f"#{s['sefer_id']} {s['ucus_no']} {s['guzergah']} | {s['planli_kalkis']} ({s['durum']})": int(
                s["sefer_id"]
            )
            for s in seferler
        }

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        suggested_bilet_no = f"235-{random.randint(2000, 9999)}"

        fields = [
            FormField("pnr_kodu", "PNR Kodu", default=_generate_pnr(), placeholder_hint="6 karakter (mevcut veya yeni)"),
            FormField("yolcu", "Yolcu", kind="combobox", options=list(yolcu_map.keys())),
            FormField("sefer", "Sefer", kind="combobox", options=list(sefer_map.keys())),
            FormField("bilet_no", "Bilet No", default=suggested_bilet_no, required=False, placeholder_hint="Örn: 235-1004"),
            FormField("durum", "Bilet Durumu", kind="combobox", default="KESILDI", options=["REZERVE", "KESILDI"]),
            FormField("tutar", "Bilet Tutarı", default="5500"),
            FormField("para_birimi", "Para Birimi", kind="combobox", default="TRY", options=list(PARA_BIRIMLERI)),
            FormField("bagaj_hakki_kg", "Bagaj Hakkı (kg)", default="20"),
            FormField("fazla_kg_ucreti", "Fazla Bagaj Ücreti (kg)", default="200"),
            FormField("satis_zamani", "Satış Zamanı", default=now_str, required=False, placeholder_hint="YYYY-AA-GG SS:DD"),
        ]

        def validate(vals: dict[str, object]) -> str | None:
            pnr = str(vals["pnr_kodu"]).strip()
            if len(pnr) != 6:
                return "PNR kodu tam olarak 6 karakter olmalıdır."
            try:
                parse_float(str(vals["tutar"]), "Bilet Tutarı", min_value=0)
                parse_float(str(vals["bagaj_hakki_kg"]), "Bagaj Hakkı (kg)", min_value=0)
                parse_float(str(vals["fazla_kg_ucreti"]), "Fazla Bagaj Ücreti", min_value=0)
            except ValueError as err:
                return str(err)
            return None

        dlg = FormDialog(
            self,
            "Yeni Rezervasyon ve Bilet Oluştur",
            fields,
            submit_text="Bileti Oluştur",
            validator=validate,
        )
        if dlg.result is None:
            return

        try:
            self.repo.create_rezervasyon_ve_bilet(
                pnr_kodu=dlg.result["pnr_kodu"],
                yolcu_id=yolcu_map[dlg.result["yolcu"]],
                sefer_id=sefer_map[dlg.result["sefer"]],
                bilet_no=dlg.result["bilet_no"],
                durum=dlg.result["durum"],
                satis_zamani=dlg.result["satis_zamani"],
                tutar=parse_float(dlg.result["tutar"], "Bilet Tutarı", min_value=0),
                para_birimi=dlg.result["para_birimi"],
                bagaj_hakki_kg=parse_float(dlg.result["bagaj_hakki_kg"], "Bagaj Hakkı", min_value=0),
                fazla_kg_ucreti=parse_float(dlg.result["fazla_kg_ucreti"], "Fazla Bagaj Ücreti", min_value=0),
                olusturma_zamani=now_str,
            )
            self._load_table()
        except DatabaseError as exc:
            messagebox.showerror("Bilet Oluşturulamadı", str(exc), parent=self)

    def _edit_bilet(self) -> None:
        selected = self.table.get_selected_row()
        if selected is None:
            messagebox.showinfo("Bilgi", "Lütfen düzenlemek istediğiniz bileti seçiniz.", parent=self)
            return

        fields = [
            FormField("bilgi", "PNR / Yolcu", kind="readonly", default=f"{selected['pnr_kodu']} - {selected['yolcu_adi']}"),
            FormField("bilet_no", "Bilet No", default=selected["bilet_no"], required=False),
            FormField(
                "durum",
                "Durum",
                kind="combobox",
                default=selected["durum"],
                options=list(BILET_DURUMLARI),
            ),
            FormField("tutar", "Bilet Tutarı", default=str(selected["tutar"])),
            FormField(
                "para_birimi",
                "Para Birimi",
                kind="combobox",
                default=selected["para_birimi"],
                options=list(PARA_BIRIMLERI),
            ),
            FormField("bagaj_hakki_kg", "Bagaj Hakkı (kg)", default=str(selected["bagaj_hakki_kg"])),
            FormField("fazla_kg_ucreti", "Fazla Bagaj Ücreti (kg)", default=str(selected["fazla_kg_ucreti"])),
        ]

        def validate(vals: dict[str, object]) -> str | None:
            try:
                parse_float(str(vals["tutar"]), "Bilet Tutarı", min_value=0)
                parse_float(str(vals["bagaj_hakki_kg"]), "Bagaj Hakkı (kg)", min_value=0)
                parse_float(str(vals["fazla_kg_ucreti"]), "Fazla Bagaj Ücreti", min_value=0)
            except ValueError as err:
                return str(err)
            return None

        dlg = FormDialog(
            self,
            f"Bilet Düzenle (#{selected['bilet_id']})",
            fields,
            submit_text="Güncelle",
            validator=validate,
        )
        if dlg.result is None:
            return

        try:
            self.repo.update_bilet(
                bilet_id=int(selected["bilet_id"]),
                bilet_no=dlg.result["bilet_no"],
                durum=dlg.result["durum"],
                tutar=parse_float(dlg.result["tutar"], "Bilet Tutarı", min_value=0),
                para_birimi=dlg.result["para_birimi"],
                bagaj_hakki_kg=parse_float(dlg.result["bagaj_hakki_kg"], "Bagaj Hakkı", min_value=0),
                fazla_kg_ucreti=parse_float(dlg.result["fazla_kg_ucreti"], "Fazla Bagaj Ücreti", min_value=0),
            )
            self._load_table()
        except DatabaseError as exc:
            messagebox.showerror("Güncelleme Hatası", str(exc), parent=self)

    def _cancel_bilet(self) -> None:
        selected = self.table.get_selected_row()
        if selected is None:
            messagebox.showinfo("Bilgi", "Lütfen iptal veya iade etmek istediğiniz bileti seçiniz.", parent=self)
            return

        fields = [
            FormField(
                "info",
                "Bilet",
                kind="readonly",
                default=f"{selected['pnr_kodu']} | {selected['yolcu_adi']} | {selected['ucus_no']}",
            ),
            FormField("yeni_durum", "İşlem Türü", kind="combobox", default="IPTAL", options=["IPTAL", "IADE"]),
        ]
        dlg = FormDialog(
            self,
            "Bilet İptal / İade (Atanan koltuk otomatik boşa çıkar)",
            fields,
            submit_text="Onayla",
        )
        if dlg.result is None:
            return

        try:
            self.repo.cancel_bilet(int(selected["bilet_id"]), dlg.result["yeni_durum"])
            self._load_table()
        except DatabaseError as exc:
            messagebox.showerror("İşlem Hatası", str(exc), parent=self)

    def _delete_bilet(self) -> None:
        selected = self.table.get_selected_row()
        if selected is None:
            messagebox.showinfo("Bilgi", "Lütfen silmek istediğiniz bileti seçiniz.", parent=self)
            return

        bilet_id = int(selected["bilet_id"])
        confirmed = messagebox.askyesno(
            "Silme Onayı",
            f"#{bilet_id} ({selected['pnr_kodu']} - {selected['yolcu_adi']}) bileti silinecektir. "
            "Devam etmek istiyor musunuz?",
            parent=self,
        )
        if not confirmed:
            return

        try:
            self.repo.delete_bilet(bilet_id, bagimlilari_sil=False)
            self._load_table()
        except DatabaseError:
            cascade = messagebox.askyesno(
                "Bağlı Kayıtlar Mevcut",
                "Bu bilete bağlı koltuk ataması, check-in veya bagaj kayıtları bulunuyor.\n"
                "Bağlı tüm alt kayıtlarla birlikte bileti silmek ister misiniz?",
                parent=self,
            )
            if not cascade:
                return
            try:
                self.repo.delete_bilet(bilet_id, bagimlilari_sil=True)
                self._load_table()
            except DatabaseError as exc:
                messagebox.showerror("Silme Hatası", str(exc), parent=self)
