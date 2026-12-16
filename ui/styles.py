"""Sade, kurumsal ve göz yormayan Tkinter/ttk tema ve renk tanımları."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

# Sade kurumsal renk paleti (parlak veya animasyonlu efektler içermez)
COLORS = {
    "bg_app": "#F3F5F7",
    "bg_surface": "#FFFFFF",
    "bg_subtle": "#F8FAFC",
    "bg_header": "#EBF0F5",
    "bg_sidebar": "#1F2937",
    "bg_sidebar_active": "#334155",
    "bg_sidebar_hover": "#283546",
    "primary": "#1E4B7A",
    "primary_hover": "#163A5F",
    "danger": "#9B2C2C",
    "danger_hover": "#7B2020",
    "border": "#D5DCE4",
    "text_primary": "#1E293B",
    "text_secondary": "#475569",
    "text_muted": "#64748B",
    "text_on_dark": "#E2E8F0",
    "text_on_dark_muted": "#94A3B8",
    "select_bg": "#DCE7F3",
    "select_fg": "#0F172A",
}

FONTS = {
    "title": ("Segoe UI", 14, "bold"),
    "subtitle": ("Segoe UI", 9),
    "section": ("Segoe UI", 10, "bold"),
    "body": ("Segoe UI", 9),
    "body_bold": ("Segoe UI", 9, "bold"),
    "metric_value": ("Segoe UI", 16, "bold"),
    "metric_label": ("Segoe UI", 8, "bold"),
    "nav": ("Segoe UI", 10),
    "nav_active": ("Segoe UI", 10, "bold"),
    "mono": ("Consolas", 9),
}


def apply_corporate_theme(root: tk.Tk) -> ttk.Style:
    """Uygulama genelinde sade kurumsal ttk stillerini yapılandırır."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    root.configure(bg=COLORS["bg_app"])

    # Genel bileşen varsayılanları
    style.configure(
        ".",
        background=COLORS["bg_app"],
        foreground=COLORS["text_primary"],
        font=FONTS["body"],
        bordercolor=COLORS["border"],
        lightcolor=COLORS["border"],
        darkcolor=COLORS["border"],
        focuscolor=COLORS["primary"],
    )

    style.configure("App.TFrame", background=COLORS["bg_app"])
    style.configure("Card.TFrame", background=COLORS["bg_surface"])
    style.configure("Subtle.TFrame", background=COLORS["bg_subtle"])

    style.configure(
        "Title.TLabel",
        background=COLORS["bg_app"],
        foreground=COLORS["text_primary"],
        font=FONTS["title"],
    )
    style.configure(
        "Subtitle.TLabel",
        background=COLORS["bg_app"],
        foreground=COLORS["text_secondary"],
        font=FONTS["subtitle"],
    )
    style.configure(
        "CardLabel.TLabel",
        background=COLORS["bg_surface"],
        foreground=COLORS["text_primary"],
        font=FONTS["body"],
    )
    style.configure(
        "CardSection.TLabel",
        background=COLORS["bg_surface"],
        foreground=COLORS["text_primary"],
        font=FONTS["section"],
    )
    style.configure(
        "Muted.TLabel",
        background=COLORS["bg_surface"],
        foreground=COLORS["text_muted"],
        font=FONTS["subtitle"],
    )

    # Birincil (Kurumsal Lacivert) Buton
    style.configure(
        "Primary.TButton",
        background=COLORS["primary"],
        foreground="#FFFFFF",
        font=FONTS["body_bold"],
        padding=(12, 6),
        borderwidth=0,
        relief="flat",
    )
    style.map(
        "Primary.TButton",
        background=[("active", COLORS["primary_hover"]), ("disabled", "#94A3B8")],
        foreground=[("disabled", "#F1F5F9")],
    )

    # İkincil (Nötr Beyaz/Gri) Buton
    style.configure(
        "Secondary.TButton",
        background=COLORS["bg_surface"],
        foreground=COLORS["text_primary"],
        font=FONTS["body"],
        padding=(11, 5),
        borderwidth=1,
        relief="solid",
    )
    style.map(
        "Secondary.TButton",
        background=[("active", COLORS["bg_header"])],
    )

    # Sil / İptal (Sade Bordo) Buton
    style.configure(
        "Danger.TButton",
        background=COLORS["danger"],
        foreground="#FFFFFF",
        font=FONTS["body_bold"],
        padding=(12, 6),
        borderwidth=0,
        relief="flat",
    )
    style.map(
        "Danger.TButton",
        background=[("active", COLORS["danger_hover"]), ("disabled", "#CBD5E1")],
    )

    # Girdi alanları
    style.configure(
        "TEntry",
        fieldbackground="#FFFFFF",
        foreground=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        padding=(6, 4),
    )
    style.configure(
        "TCombobox",
        fieldbackground="#FFFFFF",
        background="#FFFFFF",
        foreground=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        padding=(6, 4),
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", "#FFFFFF")],
        selectbackground=[("readonly", "#FFFFFF")],
        selectforeground=[("readonly", COLORS["text_primary"])],
    )

    # Onay kutuları
    style.configure(
        "Card.TCheckbutton",
        background=COLORS["bg_surface"],
        foreground=COLORS["text_primary"],
        font=FONTS["body"],
    )

    # Sekmeler (Notebook)
    style.configure(
        "TNotebook",
        background=COLORS["bg_app"],
        borderwidth=0,
        tabmargins=(0, 0, 0, 0),
    )
    style.configure(
        "TNotebook.Tab",
        background=COLORS["bg_header"],
        foreground=COLORS["text_secondary"],
        font=FONTS["body_bold"],
        padding=(14, 7),
        borderwidth=1,
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", COLORS["bg_surface"])],
        foreground=[("selected", COLORS["primary"])],
    )

    # Veri Tablosu (Treeview)
    style.configure(
        "Corporate.Treeview",
        background=COLORS["bg_surface"],
        fieldbackground=COLORS["bg_surface"],
        foreground=COLORS["text_primary"],
        rowheight=27,
        font=FONTS["body"],
        borderwidth=0,
    )
    style.configure(
        "Corporate.Treeview.Heading",
        background=COLORS["bg_header"],
        foreground=COLORS["text_primary"],
        font=FONTS["body_bold"],
        padding=(8, 6),
        relief="flat",
        borderwidth=1,
    )
    style.map(
        "Corporate.Treeview",
        background=[("selected", COLORS["select_bg"])],
        foreground=[("selected", COLORS["select_fg"])],
    )
    style.map(
        "Corporate.Treeview.Heading",
        background=[("active", "#DDE5EE")],
    )

    return style
