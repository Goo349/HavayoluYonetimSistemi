"""Tekrar kullanılabilir kurumsal arayüz bileşenleri (Tablo, KPI Kartı, Form Diyaloğu)."""

from __future__ import annotations

from dataclasses import dataclass, field
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Any, Callable, Sequence

from ui.styles import COLORS, FONTS


@dataclass(frozen=True)
class ColumnDef:
    """DataTable sütun tanımı."""

    key: str
    heading: str
    width: int = 110
    anchor: str = "w"
    stretch: bool = True


class DataTable(tk.Frame):
    """
    Sıralanabilir, kaydırma çubuklu ve kurumsal görünümlü veri tablosu bileşeni.

    Her satırın orijinal sözlük (dict) verisini tutar; seçim yapıldığında ham veriye
    doğrudan erişim sağlar.
    """

    def __init__(
        self,
        parent: tk.Misc,
        columns: Sequence[ColumnDef],
        height: int = 12,
        on_select: Callable[[dict[str, Any] | None], None] | None = None,
        on_double_click: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        super().__init__(
            parent,
            bg=COLORS["bg_surface"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
        )
        self._columns = list(columns)
        self._rows_by_iid: dict[str, dict[str, Any]] = {}
        self._sort_state: dict[str, bool] = {}
        self._on_select = on_select
        self._on_double_click = on_double_click

        col_keys = [c.key for c in self._columns]
        self.tree = ttk.Treeview(
            self,
            columns=col_keys,
            show="headings",
            height=height,
            style="Corporate.Treeview",
            selectmode="browse",
        )

        for col in self._columns:
            self.tree.heading(
                col.key,
                text=col.heading,
                anchor=col.anchor,
                command=lambda k=col.key: self._sort_by_column(k),
            )
            self.tree.column(
                col.key,
                width=col.width,
                minwidth=max(50, min(col.width, 80)),
                anchor=col.anchor,
                stretch=col.stretch,
            )

        self.tree.tag_configure("even", background=COLORS["bg_surface"])
        self.tree.tag_configure("odd", background=COLORS["bg_subtle"])

        y_scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        x_scroll = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.tree.bind("<<TreeviewSelect>>", self._handle_select)
        self.tree.bind("<Double-1>", self._handle_double_click)

    def set_rows(self, rows: Sequence[dict[str, Any]]) -> None:
        """Tablo içeriğini yeni veri satırlarıyla günceller."""
        self.tree.delete(*self.tree.get_children())
        self._rows_by_iid.clear()

        for idx, row in enumerate(rows):
            values = [self._format_value(row.get(col.key)) for col in self._columns]
            tag = "even" if idx % 2 == 0 else "odd"
            iid = self.tree.insert("", "end", values=values, tags=(tag,))
            self._rows_by_iid[iid] = row

    def get_selected_row(self) -> dict[str, Any] | None:
        """Seçili satırın orijinal sözlüğünü döndürür; seçim yoksa None."""
        selection = self.tree.selection()
        if not selection:
            return None
        return self._rows_by_iid.get(selection[0])

    def row_count(self) -> int:
        return len(self._rows_by_iid)

    def select_by_key(self, key: str, value: Any) -> bool:
        """Belirli alan değerine sahip satırı seçer ve görünür hale getirir."""
        for iid, row in self._rows_by_iid.items():
            if row.get(key) == value:
                self.tree.selection_set(iid)
                self.tree.focus(iid)
                self.tree.see(iid)
                return True
        return False

    def _handle_select(self, _event: tk.Event[Any]) -> None:
        if self._on_select is not None:
            self._on_select(self.get_selected_row())

    def _handle_double_click(self, _event: tk.Event[Any]) -> None:
        if self._on_double_click is not None:
            row = self.get_selected_row()
            if row is not None:
                self._on_double_click(row)

    def _sort_by_column(self, col_key: str) -> None:
        descending = not self._sort_state.get(col_key, False)
        self._sort_state[col_key] = descending

        items = list(self._rows_by_iid.items())

        def sort_key(pair: tuple[str, dict[str, Any]]) -> tuple[int, Any]:
            val = pair[1].get(col_key)
            if val is None or val == "" or val == "-":
                return (1, "")
            try:
                return (0, float(val))
            except (TypeError, ValueError):
                return (0, str(val).lower())

        items.sort(key=sort_key, reverse=descending)
        for idx, (iid, _row) in enumerate(items):
            self.tree.move(iid, "", idx)
            self.tree.item(iid, tags=("even" if idx % 2 == 0 else "odd",))

    @staticmethod
    def _format_value(val: Any) -> str:
        if val is None:
            return ""
        if isinstance(val, float):
            if val.is_integer():
                return f"{val:.0f}"
            return f"{val:.2f}"
        return str(val)


class MetricCard(tk.Frame):
    """Dashboard ekranı için sade kurumsal özet metrik (KPI) kartı."""

    def __init__(
        self,
        parent: tk.Misc,
        label: str,
        value: str = "0",
        subtext: str = "",
    ) -> None:
        super().__init__(
            parent,
            bg=COLORS["bg_surface"],
            highlightthickness=1,
            highlightbackground=COLORS["border"],
            padx=14,
            pady=12,
        )
        self._label_widget = tk.Label(
            self,
            text=label.upper(),
            bg=COLORS["bg_surface"],
            fg=COLORS["text_muted"],
            font=FONTS["metric_label"],
            anchor="w",
        )
        self._label_widget.pack(fill="x")

        self._value_widget = tk.Label(
            self,
            text=value,
            bg=COLORS["bg_surface"],
            fg=COLORS["primary"],
            font=FONTS["metric_value"],
            anchor="w",
        )
        self._value_widget.pack(fill="x", pady=(4, 2))

        self._subtext_widget = tk.Label(
            self,
            text=subtext,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_secondary"],
            font=FONTS["subtitle"],
            anchor="w",
        )
        self._subtext_widget.pack(fill="x")

    def set_metric(self, value: str, subtext: str = "") -> None:
        self._value_widget.configure(text=value)
        self._subtext_widget.configure(text=subtext)


def create_card_panel(parent: tk.Misc, padx: int = 12, pady: int = 10) -> tk.Frame:
    """Kenarlıklı, beyaz zeminli standart kurumsal konteyner çerçevesi oluşturur."""
    return tk.Frame(
        parent,
        bg=COLORS["bg_surface"],
        highlightthickness=1,
        highlightbackground=COLORS["border"],
        padx=padx,
        pady=pady,
    )


@dataclass
class FormField:
    """FormDialog alanı tanımı."""

    name: str
    label: str
    kind: str = "entry"  # "entry" | "combobox" | "readonly" | "checkbox"
    default: Any = ""
    options: list[str] = field(default_factory=list)
    required: bool = True
    placeholder_hint: str = ""


class FormDialog(tk.Toplevel):
    """
    Ekleme ve düzenleme işlemleri için tutarlı kurumsal modal form penceresi.

    Kullanım:
        dlg = FormDialog(parent, "Yeni Yolcu", fields)
        if dlg.result is not None:
            ...
    """

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        fields: Sequence[FormField],
        submit_text: str = "Kaydet",
        validator: Callable[[dict[str, Any]], str | None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.title(title)
        self.configure(bg=COLORS["bg_surface"])
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self.result: dict[str, Any] | None = None
        self._fields = list(fields)
        self._validator = validator
        self._vars: dict[str, tk.Variable] = {}

        container = tk.Frame(self, bg=COLORS["bg_surface"], padx=20, pady=16)
        container.pack(fill="both", expand=True)

        header = tk.Label(
            container,
            text=title,
            bg=COLORS["bg_surface"],
            fg=COLORS["text_primary"],
            font=FONTS["section"],
            anchor="w",
        )
        header.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 12))

        first_widget: tk.Widget | None = None

        for idx, fld in enumerate(self._fields, start=1):
            label_text = f"{fld.label} *" if fld.required and fld.kind != "readonly" else fld.label
            lbl = tk.Label(
                container,
                text=label_text,
                bg=COLORS["bg_surface"],
                fg=COLORS["text_secondary"],
                font=FONTS["body_bold"],
                anchor="w",
            )
            lbl.grid(row=idx, column=0, sticky="w", padx=(0, 14), pady=5)

            if fld.kind == "checkbox":
                var = tk.BooleanVar(value=bool(fld.default))
                widget: tk.Widget = ttk.Checkbutton(
                    container,
                    variable=var,
                    text=fld.placeholder_hint or "",
                    style="Card.TCheckbutton",
                )
            elif fld.kind == "combobox":
                default_val = str(fld.default) if fld.default != "" else (fld.options[0] if fld.options else "")
                var = tk.StringVar(value=default_val)
                widget = ttk.Combobox(
                    container,
                    textvariable=var,
                    values=fld.options,
                    state="readonly",
                    width=36,
                )
            elif fld.kind == "readonly":
                var = tk.StringVar(value=str(fld.default))
                widget = ttk.Entry(container, textvariable=var, width=38, state="readonly")
            else:
                var = tk.StringVar(value=str(fld.default))
                widget = ttk.Entry(container, textvariable=var, width=38)

            self._vars[fld.name] = var
            widget.grid(row=idx, column=1, sticky="ew", pady=5)
            if first_widget is None and fld.kind != "readonly":
                first_widget = widget

            if fld.placeholder_hint and fld.kind != "checkbox":
                hint = tk.Label(
                    container,
                    text=fld.placeholder_hint,
                    bg=COLORS["bg_surface"],
                    fg=COLORS["text_muted"],
                    font=("Segoe UI", 8),
                    anchor="w",
                )
                hint.grid(row=idx, column=2, sticky="w", padx=(8, 0))

        # Alt buton çubuğu
        btn_row = len(self._fields) + 2
        sep = tk.Frame(container, bg=COLORS["border"], height=1)
        sep.grid(row=btn_row - 1, column=0, columnspan=3, sticky="ew", pady=(12, 10))

        btn_bar = tk.Frame(container, bg=COLORS["bg_surface"])
        btn_bar.grid(row=btn_row, column=0, columnspan=3, sticky="e")

        ttk.Button(
            btn_bar,
            text="Vazgeç",
            style="Secondary.TButton",
            command=self._on_cancel,
        ).pack(side="right", padx=(8, 0))

        ttk.Button(
            btn_bar,
            text=submit_text,
            style="Primary.TButton",
            command=self._on_submit,
        ).pack(side="right")

        self.bind("<Return>", lambda _e: self._on_submit())
        self.bind("<Escape>", lambda _e: self._on_cancel())
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)

        self._center_over_parent(parent)
        if first_widget is not None:
            first_widget.focus_set()

        self.wait_window(self)

    def _center_over_parent(self, parent: tk.Misc) -> None:
        self.update_idletasks()
        top = parent.winfo_toplevel()
        px, py = top.winfo_rootx(), top.winfo_rooty()
        pw, ph = top.winfo_width(), top.winfo_height()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        x = max(20, px + (pw - w) // 2)
        y = max(20, py + (ph - h) // 2)
        self.geometry(f"+{x}+{y}")

    def _on_submit(self) -> None:
        values: dict[str, Any] = {}
        for fld in self._fields:
            raw = self._vars[fld.name].get()
            if isinstance(raw, str):
                raw = raw.strip()
            if fld.required and fld.kind not in ("checkbox", "readonly") and raw == "":
                messagebox.showwarning(
                    "Eksik Bilgi",
                    f"'{fld.label}' alanı boş bırakılamaz.",
                    parent=self,
                )
                return
            values[fld.name] = raw

        if self._validator is not None:
            err = self._validator(values)
            if err:
                messagebox.showwarning("Doğrulama Hatası", err, parent=self)
                return

        self.result = values
        self.destroy()

    def _on_cancel(self) -> None:
        self.result = None
        self.destroy()


def parse_float(value: str, field_label: str, min_value: float | None = None) -> float:
    """Virgül veya nokta ondalıklı sayı metnini float'a çevirir; geçersizse ValueError fırlatır."""
    cleaned = value.strip().replace(",", ".")
    try:
        num = float(cleaned)
    except ValueError as exc:
        raise ValueError(f"'{field_label}' sayısal bir değer olmalıdır.") from exc
    if min_value is not None and num < min_value:
        raise ValueError(f"'{field_label}' en az {min_value} olmalıdır.")
    return num


def parse_int(value: str, field_label: str, min_value: int | None = None) -> int:
    """Tam sayı metnini int'e çevirir."""
    try:
        num = int(value.strip())
    except ValueError as exc:
        raise ValueError(f"'{field_label}' tam sayı olmalıdır.") from exc
    if min_value is not None and num < min_value:
        raise ValueError(f"'{field_label}' en az {min_value} olmalıdır.")
    return num
