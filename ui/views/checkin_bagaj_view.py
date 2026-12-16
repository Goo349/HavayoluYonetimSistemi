"""Check-in, Koltuk Atama ve Bagaj Operasyonları ekranı."""

from __future__ import annotations

import random
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any

from db.connection import DatabaseError
from db.repository import BILET_DURUMLARI, KABIN_SINIFLARI, AirlineRepository
from ui.styles import COLORS, FONTS
from ui.widgets import (
    ColumnDef,
    DataTable,
    FormDialog,
    FormField,
    create_card_panel,
    parse_float,
)


class CheckinBagajView(tk.Frame):
    """KOLTUK_ATAMA, CHECK_IN ve BAGAJ operasyonlarını tek ekranda yöneten görünüm."""

    def __init__(self, parent: tk.Misc, repo: AirlineRepository) -> None:
        super().__init__(parent, bg=COLORS["bg_app"])
        self.repo = repo

        self._search_var = tk.StringVar()
        self._ucus_var = tk.StringVar(value="Tümü")
        self._kabin_var = tk.StringVar(value="Tümü")
        self._durum_var = tk.StringVar(value="Tümü")
        self._asim_var = tk.StringVar(value="Tümü")
        self._bagaj_ozet_var = tk.StringVar(value="Bagaj detaylarını görmek için yukarıdan bir bilet seçiniz.")

        self._build_ui()

    def _build_ui(self) -> None:
        # Başlık ve Operasyon Butonları
        header = tk.Frame(self, bg=COLORS["bg_app"])
        header.pack(fill="x", pady=(0, 10))

        left = tk.Frame(header, bg=COLORS["bg_app"])
        left.pack(side="left")
        ttk.Label(left, text="Check-in, Koltuk ve Bagaj", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            left,
            text="Koltuk atama, biniş kartı oluşturma ve bagaj aşım ücreti hesaplama",
            style="Subtitle.TLabel",
        ).pack(anchor="w")

        actions = tk.Frame(header, bg=COLORS["bg_app"])
        actions.pack(side="right", anchor="center")

        ttk.Button(
            actions,
            text="Koltuk Ata / Değiştir",
            style="Primary.TButton",
            command=self._assign_seat,
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            actions,
            text="Koltuk Kaldır",
            style="Secondary.TButton",
            command=self._remove_seat,
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            actions,
            text="Check-in Yap",
            style="Primary.TButton",
            command=self._do_checkin,
        ).pack(side="left", padx=(0, 6))
        ttk.Button(
            actions,
            text="Check-in İptal",
            style="Danger.TButton",
            command=self._cancel_checkin,
        ).pack(side="left")

        # Filtre Paneli - tablo sütun adları ve değerleriyle birebir uyumlu
        filter_card = create_card_panel(self, padx=12, pady=10)
        filter_card.pack(fill="x", pady=(0, 10))

        row = tk.Frame(filter_card, bg=COLORS["bg_surface"])
        row.pack(fill="x")

        tk.Label(
            row,
            text="PNR / Yolcu / Koltuk / Biniş Kodu:",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
        ).pack(side="left", padx=(0, 4))
        e_search = ttk.Entry(row, textvariable=self._search_var, width=20)
        e_search.pack(side="left", padx=(0, 10))
        e_search.bind("<Return>", lambda _e: self._load_ops_table())

        tk.Label(row, text="Uçuş No:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        self._ucus_cb = ttk.Combobox(row, textvariable=self._ucus_var, state="readonly", width=10)
        self._ucus_cb.pack(side="left", padx=(0, 10))
        self._ucus_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_ops_table())

        tk.Label(row, text="Kabin Sınıfı:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        kabin_cb = ttk.Combobox(
            row,
            textvariable=self._kabin_var,
            values=("Tümü", *KABIN_SINIFLARI),
            state="readonly",
            width=11,
        )
        kabin_cb.pack(side="left", padx=(0, 10))
        kabin_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_ops_table())

        tk.Label(row, text="Durum:", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        durum_cb = ttk.Combobox(
            row,
            textvariable=self._durum_var,
            values=("Tümü", *BILET_DURUMLARI),
            state="readonly",
            width=11,
        )
        durum_cb.pack(side="left", padx=(0, 10))
        durum_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_ops_table())

        tk.Label(row, text="Aşım (kg):", bg=COLORS["bg_surface"], fg=COLORS["text_secondary"]).pack(
            side="left", padx=(0, 4)
        )
        asim_cb = ttk.Combobox(
            row,
            textvariable=self._asim_var,
            values=("Tümü", "Aşım Var", "Aşım Yok"),
            state="readonly",
            width=10,
        )
        asim_cb.pack(side="left", padx=(0, 10))
        asim_cb.bind("<<ComboboxSelected>>", lambda _e: self._load_ops_table())

        ttk.Button(row, text="Filtrele", style="Primary.TButton", command=self._load_ops_table).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(row, text="Temizle", style="Secondary.TButton", command=self._clear_filters).pack(
            side="left"
        )

        # Üst Operasyon Tablosu
        ops_cols = [
            ColumnDef("bilet_id", "ID", width=48, anchor="center", stretch=False),
            ColumnDef("pnr_kodu", "PNR", width=72, anchor="center"),
            ColumnDef("bilet_no", "Bilet No", width=92, anchor="center"),
            ColumnDef("yolcu_adi", "Yolcu", width=145, anchor="w"),
            ColumnDef("ucus_no", "Uçuş No", width=76, anchor="center"),
            ColumnDef("guzergah", "Güzergah", width=95, anchor="center"),
            ColumnDef("planli_kalkis", "Planlı Kalkış", width=125, anchor="center"),
            ColumnDef("koltuk_no", "Koltuk No", width=72, anchor="center"),
            ColumnDef("kabin_sinifi", "Kabin Sınıfı", width=90, anchor="center"),
            ColumnDef("bilet_durumu", "Durum", width=85, anchor="center"),
            ColumnDef("binis_kodu", "Biniş Kodu", width=115, anchor="center"),
            ColumnDef("toplam_bagaj_kg", "Bagaj (kg)", width=78, anchor="e"),
            ColumnDef("asim_kg", "Aşım (kg)", width=74, anchor="e"),
            ColumnDef("bagaj_asim_ucreti", "Aşım Ücreti", width=88, anchor="e"),
        ]
        self.ops_table = DataTable(
            self,
            ops_cols,
            height=11,
            on_select=self._on_ticket_selected,
        )
        self.ops_table.pack(fill="both", expand=True, pady=(0, 10))

        # Alt Bagaj Paneli
        bagaj_panel = create_card_panel(self, padx=12, pady=10)
        bagaj_panel.pack(fill="x")

        b_header = tk.Frame(bagaj_panel, bg=COLORS["bg_surface"])
        b_header.pack(fill="x", pady=(0, 8))

        left_b = tk.Frame(b_header, bg=COLORS["bg_surface"])
        left_b.pack(side="left")
        tk.Label(
            left_b,
            text="Seçili Biletin Bagaj Kayıtları",
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
        ).pack(anchor="w")
        tk.Label(
            left_b,
            textvariable=self._bagaj_ozet_var,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["subtitle"],
        ).pack(anchor="w")

        b_actions = tk.Frame(b_header, bg=COLORS["bg_surface"])
        b_actions.pack(side="right", anchor="center")

        ttk.Button(b_actions, text="Bagaj Ekle", style="Primary.TButton", command=self._add_bagaj).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(b_actions, text="Seçili Bagajı Sil", style="Danger.TButton", command=self._delete_bagaj).pack(
            side="left"
        )

        bagaj_cols = [
            ColumnDef("bagaj_id", "Bagaj ID", width=75, anchor="center", stretch=False),
            ColumnDef("etiket_no", "Etiket No", width=140, anchor="center"),
            ColumnDef("agirlik_kg", "Ağırlık (kg)", width=110, anchor="e"),
            ColumnDef("pnr_kodu", "PNR", width=90, anchor="center"),
            ColumnDef("bilet_no", "Bilet No", width=110, anchor="center"),
            ColumnDef("yolcu_adi", "Yolcu", width=180, anchor="w"),
        ]
        self.bagaj_table = DataTable(bagaj_panel, bagaj_cols, height=5)
        self.bagaj_table.pack(fill="x")

    def _clear_filters(self) -> None:
        self._search_var.set("")
        self._ucus_var.set("Tümü")
        self._kabin_var.set("Tümü")
        self._durum_var.set("Tümü")
        self._asim_var.set("Tümü")
        self._load_ops_table()

    def _load_ops_table(self) -> None:
        try:
            rows = self.repo.list_operasyon_ozeti(
                search=self._search_var.get(),
                ucus_no=self._ucus_var.get(),
                kabin_sinifi=self._kabin_var.get(),
                bilet_durumu=self._durum_var.get(),
                bagaj_asimi=self._asim_var.get(),
            )
            self.ops_table.set_rows(rows)
            self.bagaj_table.set_rows([])
            self._bagaj_ozet_var.set("Bagaj detaylarını görmek için yukarıdan bir bilet seçiniz.")
        except DatabaseError as exc:
            messagebox.showerror("Sorgu Hatası", str(exc), parent=self)

    def _on_ticket_selected(self, row: dict[str, Any] | None) -> None:
        if row is None:
            self.bagaj_table.set_rows([])
            self._bagaj_ozet_var.set("Bagaj detaylarını görmek için yukarıdan bir bilet seçiniz.")
            return
        self._load_bagaj_for_ticket(int(row["bilet_id"]))

    def _load_bagaj_for_ticket(self, bilet_id: int) -> None:
        try:
            items = self.repo.list_bagajlar(bilet_id=bilet_id)
            self.bagaj_table.set_rows(items)
            ozet = self.repo.get_bilet_bagaj_ozeti(bilet_id)
            if ozet:
                self._bagaj_ozet_var.set(
                    f"Hak: {ozet['bagaj_hakki_kg']} kg | Toplam: {ozet['toplam_bagaj_kg']} kg | "
                    f"Aşım: {ozet['asim_kg']} kg | Aşım Ücreti: {ozet['bagaj_asim_ucreti']} {ozet['para_birimi']} "
                    f"({ozet['bagaj_adedi']} parça)"
                )
        except DatabaseError as exc:
            messagebox.showerror("Bagaj Sorgu Hatası", str(exc), parent=self)

    def refresh(self) -> None:
        try:
            ucuslar = ["Tümü"] + [u["ucus_no"] for u in self.repo.list_tarifeli_ucuslar()]
            self._ucus_cb.configure(values=ucuslar)
            if self._ucus_var.get() not in ucuslar:
                self._ucus_var.set("Tümü")
            self._load_ops_table()
        except DatabaseError as exc:
            messagebox.showerror("Veritabanı Hatası", str(exc), parent=self)

    def _assign_seat(self) -> None:
        selected = self.ops_table.get_selected_row()
        if selected is None:
            messagebox.showinfo("Bilgi", "Koltuk atamak için bir bilet seçiniz.", parent=self)
            return

        bilet_id = int(selected["bilet_id"])
        sefer_id = int(selected["sefer_id"])

        try:
            musait = self.repo.list_musait_koltuklar(sefer_id)
        except DatabaseError as exc:
            messagebox.showerror("Hata", str(exc), parent=self)
            return

        if not musait:
            messagebox.showwarning(
                "Müsait Koltuk Yok",
                "Bu sefer için atanabilecek boş koltuk bulunmuyor "
                "(veya sefer aktif check-in/planlama durumunda değil).",
                parent=self,
            )
            return

        seat_map = {
            f"{k['koltuk_no']} - {k['kabin_sinifi']} [ID:{k['koltuk_id']}]": int(k["koltuk_id"])
            for k in musait
        }
        fields = [
            FormField(
                "info",
                "Yolcu / Uçuş",
                kind="readonly",
                default=f"{selected['yolcu_adi']} ({selected['ucus_no']})",
            ),
            FormField("mevcut", "Mevcut Koltuk", kind="readonly", default=selected["koltuk_no"]),
            FormField("koltuk", "Müsait Koltuk Seç", kind="combobox", options=list(seat_map.keys())),
        ]
        dlg = FormDialog(self, "Koltuk Ata / Değiştir", fields, submit_text="Koltuk Ata")
        if dlg.result is None:
            return

        try:
            self.repo.assign_or_update_koltuk(bilet_id, sefer_id, seat_map[dlg.result["koltuk"]])
            self._load_ops_table()
            self.ops_table.select_by_key("bilet_id", bilet_id)
            self._load_bagaj_for_ticket(bilet_id)
        except DatabaseError as exc:
            messagebox.showerror("Koltuk Atama Hatası", str(exc), parent=self)

    def _remove_seat(self) -> None:
        selected = self.ops_table.get_selected_row()
        if selected is None:
            messagebox.showinfo("Bilgi", "Koltuk atamasını kaldırmak için bir bilet seçiniz.", parent=self)
            return

        if selected["koltuk_no"] == "-":
            messagebox.showinfo("Bilgi", "Bu bilette atanmış koltuk bulunmuyor.", parent=self)
            return

        if not messagebox.askyesno(
            "Onay",
            f"{selected['yolcu_adi']} yolcusunun {selected['koltuk_no']} koltuk ataması kaldırılsın mı?",
            parent=self,
        ):
            return

        try:
            self.repo.remove_koltuk_atama(int(selected["bilet_id"]))
            self._load_ops_table()
        except DatabaseError as exc:
            messagebox.showerror("İşlem Hatası", str(exc), parent=self)

    def _do_checkin(self) -> None:
        selected = self.ops_table.get_selected_row()
        if selected is None:
            messagebox.showinfo("Bilgi", "Check-in yapmak için bir bilet seçiniz.", parent=self)
            return

        bilet_id = int(selected["bilet_id"])
        try:
            bilet = self.repo.get_bilet_by_id(bilet_id)
        except DatabaseError as exc:
            messagebox.showerror("Hata", str(exc), parent=self)
            return

        if bilet is None:
            return

        # Varsayılan işlem zamanını seferin check-in penceresi içinden öner
        suggested_time = str(bilet["checkin_acilis"])
        koltuk_part = selected["koltuk_no"] if selected["koltuk_no"] != "-" else "XX"
        suggested_bp = f"BP-{selected['ucus_no']}-{koltuk_part}"

        fields = [
            FormField("yolcu", "Yolcu", kind="readonly", default=selected["yolcu_adi"]),
            FormField("pencere", "Check-in Penceresi", kind="readonly", default=f"{bilet['checkin_acilis']}  /  {bilet['checkin_kapanis']}"),
            FormField("islem_zamani", "İşlem Zamanı", default=suggested_time, placeholder_hint="YYYY-AA-GG SS:DD"),
            FormField("binis_kodu", "Biniş Kodu", default=suggested_bp, placeholder_hint="Örn: BP-TK1985-4A"),
        ]
        dlg = FormDialog(self, "Check-in İşlemi", fields, submit_text="Check-in Tamamla")
        if dlg.result is None:
            return

        try:
            self.repo.perform_checkin(
                bilet_id=bilet_id,
                islem_zamani=dlg.result["islem_zamani"],
                binis_kodu=dlg.result["binis_kodu"],
            )
            self._load_ops_table()
        except DatabaseError as exc:
            messagebox.showerror("Check-in Hatası", str(exc), parent=self)

    def _cancel_checkin(self) -> None:
        selected = self.ops_table.get_selected_row()
        if selected is None:
            messagebox.showinfo("Bilgi", "Check-in iptali için bir bilet seçiniz.", parent=self)
            return

        if selected["binis_kodu"] == "-":
            messagebox.showinfo("Bilgi", "Bu bilet için check-in kaydı bulunmuyor.", parent=self)
            return

        if not messagebox.askyesno(
            "Onay",
            f"{selected['yolcu_adi']} ({selected['binis_kodu']}) check-in kaydı silinsin ve bilet 'KESILDI' durumuna alınsın mı?",
            parent=self,
        ):
            return

        try:
            self.repo.cancel_checkin(int(selected["bilet_id"]))
            self._load_ops_table()
        except DatabaseError as exc:
            messagebox.showerror("Check-in İptal Hatası", str(exc), parent=self)

    def _add_bagaj(self) -> None:
        selected = self.ops_table.get_selected_row()
        if selected is None:
            messagebox.showinfo("Bilgi", "Bagaj eklemek için üst tablodan bir bilet seçiniz.", parent=self)
            return

        bilet_id = int(selected["bilet_id"])
        suggested_tag = f"BG-{random.randint(200000, 999999)}"
        fields = [
            FormField("yolcu", "Bilet / Yolcu", kind="readonly", default=f"{selected['pnr_kodu']} - {selected['yolcu_adi']}"),
            FormField("etiket_no", "Bagaj Etiket No", default=suggested_tag, placeholder_hint="Örn: BG-100004"),
            FormField("agirlik_kg", "Ağırlık (kg)", default="18.5", placeholder_hint="0'dan büyük"),
        ]

        def validate(vals: dict[str, object]) -> str | None:
            try:
                val = parse_float(str(vals["agirlik_kg"]), "Ağırlık (kg)")
                if val <= 0:
                    return "Bagaj ağırlığı 0'dan büyük olmalıdır."
            except ValueError as err:
                return str(err)
            return None

        dlg = FormDialog(self, "Yeni Bagaj Ekle", fields, submit_text="Bagaj Ekle", validator=validate)
        if dlg.result is None:
            return

        try:
            self.repo.add_bagaj(
                bilet_id=bilet_id,
                etiket_no=dlg.result["etiket_no"],
                agirlik_kg=parse_float(dlg.result["agirlik_kg"], "Ağırlık (kg)"),
            )
            self._load_ops_table()
            self.ops_table.select_by_key("bilet_id", bilet_id)
            self._load_bagaj_for_ticket(bilet_id)
        except DatabaseError as exc:
            messagebox.showerror("Bagaj Eklenemedi", str(exc), parent=self)

    def _delete_bagaj(self) -> None:
        selected_bagaj = self.bagaj_table.get_selected_row()
        if selected_bagaj is None:
            messagebox.showinfo("Bilgi", "Lütfen silmek istediğiniz bagaj kaydını seçiniz.", parent=self)
            return

        bilet_id = int(selected_bagaj["bilet_id"])
        if not messagebox.askyesno(
            "Silme Onayı",
            f"{selected_bagaj['etiket_no']} ({selected_bagaj['agirlik_kg']} kg) bagaj kaydı silinsin mi?",
            parent=self,
        ):
            return

        try:
            self.repo.delete_bagaj(int(selected_bagaj["bagaj_id"]))
            self._load_ops_table()
            self.ops_table.select_by_key("bilet_id", bilet_id)
            self._load_bagaj_for_ticket(bilet_id)
        except DatabaseError as exc:
            messagebox.showerror("Silme Hatası", str(exc), parent=self)
