"""Palette e tema condivisi fra l'interfaccia principale e la wiki.

Tenere qui la palette evita che gui.py e wiki.py si importino a vicenda.

Ottimizzazioni:
- il patch del tema e' costruito UNA volta a import (_PATCH_TEMA):
  applica_tema() lo applica in modo idempotente, quindi richiamarla (per
  esempio a ogni finestra) non ricostruisce dizioneri ne' rilegge la palette;
- hex_rgb() memoizza la conversione esadecimale -> RGB e la cache viene
  scaldata a import per tutta la palette: qualunque disegno custom o debug
  che chiede i componenti di un colore non rifà il parsing a ogni chiamata.

Nota: le conversioni per-widget dentro CustomTkinter avvengono nel suo draw
engine e costano microsecondi per disegno; monkeypatcharle dall'esterno
sarebbe fragile fra versioni della libreria, quindi non lo facciamo.
"""
from functools import lru_cache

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


@lru_cache(maxsize=64)
def hex_rgb(colore: str) -> tuple:
    """Componenti (r, g, b) di un colore esadecimale, memoizzate."""
    c = colore.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def rgb(nome: str) -> tuple:
    """Componenti RGB di un colore della palette, dalla cache scaldata."""
    return _RGB[nome]


# Cache scaldata a import: nessuna conversione a runtime per la palette.
_RGB = {nome: hex_rgb(valore) for nome, valore in PALETTE.items()}

# Patch del tema costruito una volta sola: applica_tema() lo applica e basta.
_PATCH_TEMA = {
    "CTkFrame": {
        "fg_color": PALETTE["surface"],
        "top_fg_color": PALETTE["surface2"],
        "border_color": PALETTE["line"],
    },
    "CTkLabel": {"text_color": PALETTE["paper"]},
    "CTkButton": {
        "fg_color": PALETTE["amber"],
        "hover_color": PALETTE["amber_hi"],
        "text_color": PALETTE["ink"],
        "border_color": PALETTE["line"],
    },
    "CTkEntry": {
        "fg_color": PALETTE["surface2"],
        "border_color": PALETTE["line"],
        "text_color": PALETTE["paper"],
        "placeholder_text_color": PALETTE["muted"],
    },
    "CTkComboBox": {
        "fg_color": PALETTE["surface2"],
        "border_color": PALETTE["line"],
        "button_color": PALETTE["overlay"],
        "button_hover_color": PALETTE["amber_deep"],
        "text_color": PALETTE["paper"],
    },
    "CTkCheckBox": {
        "fg_color": PALETTE["amber"],
        "hover_color": PALETTE["amber_hi"],
        "border_color": PALETTE["muted"],
        "checkmark_color": PALETTE["ink"],
        "text_color": PALETTE["paper"],
    },
    "CTkTabview": {
        "fg_color": PALETTE["surface"],
        "border_color": PALETTE["line"],
        "segmented_button_fg_color": PALETTE["surface2"],
        "segmented_button_selected_color": PALETTE["amber_deep"],
        "segmented_button_selected_hover_color": PALETTE["amber_deep_hi"],
        "segmented_button_unselected_color": PALETTE["surface2"],
        "segmented_button_unselected_hover_color": PALETTE["overlay"],
        "text_color": PALETTE["paper"],
    },
    "CTkTextbox": {
        "fg_color": PALETTE["surface2"],
        "border_color": PALETTE["line"],
        "text_color": PALETTE["paper"],
        "scrollbar_button_color": PALETTE["overlay"],
        "scrollbar_button_hover_color": PALETTE["amber"],
    },
    "CTkScrollbar": {
        "fg_color": PALETTE["surface2"],
        "button_color": PALETTE["overlay"],
        "button_hover_color": PALETTE["amber"],
    },
    "CTkScrollableFrame": {
        "label_fg_color": PALETTE["surface2"],
    },
}

_tema_applicato = False


def applica_tema():
    """Riveste tutti i widget (scrollbar incluse) con la palette del progetto.

    Idempotente: la prima chiamata applica il patch precalcolato, le successive
    non fanno nulla. Costruire i dizioneri a ogni chiamata era lavoro inutile.
    """
    global _tema_applicato
    if _tema_applicato:
        return
    tema = ctk.ThemeManager.theme
    for widget, valori in _PATCH_TEMA.items():
        tema.setdefault(widget, {}).update(valori)
    _tema_applicato = True