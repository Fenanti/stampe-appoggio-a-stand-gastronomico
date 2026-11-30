"""Palette e tema condivisi fra l'interfaccia principale e la wiki.

Tenere qui la palette evita che gui.py e wiki.py si importino a vicenda.
"""
import customtkinter as ctk

PALETTE = {
    "bg": "#14100c",
    "surface": "#1f1812",
    "surface2": "#2a211a",
    "overlay": "#3a2e22",
    "line": "#43362a",
    "paper": "#f6ead6",
    "muted": "#a08c74",
    "amber": "#f2a33c",
    "amber_hi": "#ffc069",
    "amber_deep": "#8a5416",
    "amber_deep_hi": "#a3661d",
    "ink": "#1b1409",
    "red": "#e5484d",
    "green": "#3ddc84",
    "blue": "#4cc3ff",
    "magenta": "#ff5d8f",
}

COLORI_ESITO = {
    "ok": PALETTE["green"],
    "info": PALETTE["amber"],
    "errore": PALETTE["red"],
}

REPARTO_LABEL = {
    "cliente": "Cliente",
    "cucina": "Cucina",
    "bar": "Bar",
    "pizzeria": "Pizzeria",
    "rosticceria": "Rosticceria",
    "reparto1": "Reparto 1",
    "reparto2": "Reparto 2",
    "reparto3": "Reparto 3",
}


def applica_tema():
    """Riveste tutti i widget (scrollbar incluse) con la palette del progetto."""
    t = ctk.ThemeManager.theme
    t.setdefault("CTkFrame", {}).update({
        "fg_color": PALETTE["surface"],
        "top_fg_color": PALETTE["surface2"],
        "border_color": PALETTE["line"],
    })
    t.setdefault("CTkLabel", {}).update({"text_color": PALETTE["paper"]})
    t.setdefault("CTkButton", {}).update({
        "fg_color": PALETTE["amber"],
        "hover_color": PALETTE["amber_hi"],
        "text_color": PALETTE["ink"],
        "border_color": PALETTE["line"],
    })
    t.setdefault("CTkEntry", {}).update({
        "fg_color": PALETTE["surface2"],
        "border_color": PALETTE["line"],
        "text_color": PALETTE["paper"],
        "placeholder_text_color": PALETTE["muted"],
    })
    t.setdefault("CTkComboBox", {}).update({
        "fg_color": PALETTE["surface2"],
        "border_color": PALETTE["line"],
        "button_color": PALETTE["overlay"],
        "button_hover_color": PALETTE["amber_deep"],
        "text_color": PALETTE["paper"],
    })
    t.setdefault("CTkCheckBox", {}).update({
        "fg_color": PALETTE["amber"],
        "hover_color": PALETTE["amber_hi"],
        "border_color": PALETTE["muted"],
        "checkmark_color": PALETTE["ink"],
        "text_color": PALETTE["paper"],
    })
    t.setdefault("CTkTabview", {}).update({
        "fg_color": PALETTE["surface"],
        "border_color": PALETTE["line"],
        "segmented_button_fg_color": PALETTE["surface2"],
        "segmented_button_selected_color": PALETTE["amber_deep"],
        "segmented_button_selected_hover_color": PALETTE["amber_deep_hi"],
        "segmented_button_unselected_color": PALETTE["surface2"],
        "segmented_button_unselected_hover_color": PALETTE["overlay"],
        "text_color": PALETTE["paper"],
    })
    t.setdefault("CTkTextbox", {}).update({
        "fg_color": PALETTE["surface2"],
        "border_color": PALETTE["line"],
        "text_color": PALETTE["paper"],
        "scrollbar_button_color": PALETTE["overlay"],
        "scrollbar_button_hover_color": PALETTE["amber"],
    })
    t.setdefault("CTkScrollbar", {}).update({
        "fg_color": PALETTE["surface2"],
        "button_color": PALETTE["overlay"],
        "button_hover_color": PALETTE["amber"],
    })
    t.setdefault("CTkScrollableFrame", {}).update({
        "label_fg_color": PALETTE["surface2"],
    })