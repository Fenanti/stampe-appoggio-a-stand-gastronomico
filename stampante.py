"""Stampa dei talloncini e dei documenti di testo con due modalita'.

- "driver": job Windows renderizzato dal driver installato (GDI).
- "raw": byte ESC/POS puri al firmware (taglierina garantita).

Il testo multi-riga viene disegnato su una griglia a passo fisso: se il driver
sostituisce il font monospazio con uno proporzionale, le colonne restano
allineate comunque. I marcatori SEGNA_GRANDE / SEGNA_NORMALE producono grassetto
a doppia dimensione in entrambe le modalita', occupando due colonne per carattere
esattamente come fa il firmware della stampante.
"""
import threading

from logger import log

# pywin32 si importa alla prima necessita' (o dal precaricamento in background,
# vedi precarica()): win32ui porta con se' le librerie MFC, e importarle prima
# della comparsa della finestra costa qualche centinaio di millisecondi che
# l'operatore aspetta a vuoto. Fino ad allora i nomi sono None.
win32con = win32print = win32ui = None
_W32_LOCK = threading.Lock()


def _carica_win32() -> None:
    """Importa pywin32 una volta sola, anche se la chiamano due thread insieme."""
    global win32con, win32print, win32ui
    if win32ui is not None:
        return
    with _W32_LOCK:
        if win32ui is None:
            import win32con as _con
            import win32print as _print
            import win32ui as _ui
            win32con, win32print = _con, _print
            win32ui = _ui  # per ultimo: e' il segnale "tutto pronto"


def precarica() -> None:
    """Scalda pywin32 in background mentre la finestra e' gia' visibile."""
    try:
        _carica_win32()
    except Exception as err:  # noqa: BLE001 - si ritentera' alla prima stampa
        log(f"Precaricamento pywin32 non riuscito (ignorabile): {err}")


ESC = b"\x1b"
GS = b"\x1d"

# Marcatori di stile nel testo del layout: non compaiono mai nei dati del
# listino e vengono rimossi prima di misurare le larghezze.
SEGNA_GRANDE = "\x01"
SEGNA_NORMALE = "\x02"

# Inizializzazione ESC/POS: reset, tabella CP858 (euro), allineamento a sinistra,
# Font A. Senza questi tre comandi il firmware puo' restare centrato o in Font B
# e le colonne del riepilogo non tornano.
_INIT_RAW = ESC + b"@" + ESC + b"t\x13" + ESC + b"a\x00" + ESC + b"M\x00"

_GRASSETO_ON = ESC + b"E\x01"
_GRASSETO_OFF = ESC + b"E\x00"
_DOPPIO_ON = GS + b"!\x11"      # doppia larghezza + doppia altezza
_DOPPIO_OFF = GS + b"!\x00"


def _segmenti(riga: str) -> list:
    """Spezza la riga in (testo, grande) interpretando i marcatori di stile."""
    segmenti = []
    buf = []
    grande = False
    for carattere in riga:
        if carattere in (SEGNA_GRANDE, SEGNA_NORMALE):
            if buf:
                segmenti.append(("".join(buf), grande))
                buf = []
            grande = carattere == SEGNA_GRANDE
        else:
            buf.append(carattere)
    if buf:
        segmenti.append(("".join(buf), grande))
    return segmenti


def _colonne_riga(riga: str) -> int:
    """Larghezza reale in colonne: un carattere doppio occupa due celle."""
    return sum(len(testo) * (2 if grande else 1)
               for testo, grande in _segmenti(riga))


# ----------------------------- MODALITA' RAW -----------------------------
def _enc(testo: str) -> bytes:
    """Code page tipica delle termiche: gestisce gli accenti italiani."""
    return testo.encode("cp858", errors="replace")


def _enc_riga(riga: str) -> bytes:
    """Codifica una riga traducendo i marcatori in comandi ESC/POS."""
    pezzi = []
    for testo, grande in _segmenti(riga):
        if grande:
            pezzi.append(_GRASSETO_ON + _DOPPIO_ON)
        pezzi.append(_enc(testo))
        if grande:
            pezzi.append(_DOPPIO_OFF + _GRASSETO_OFF)
    return b"".join(pezzi)


def _data_gg_mm_aaaa(data: str) -> str:
    """YYYY-MM-DD (come esce dal database) -> GG/MM/AAAA; vuoto se non combacia.

    'Sconosciuta' o un testo qualunque non producono una data inventata:
    la riga resta 'Scontrino n. X' come prima.
    """
    parti = str(data or "").split("-")
    if len(parti) == 3 and all(p.isdigit() for p in parti):
        anno, mese, giorno = parti
        return f"{giorno}/{mese}/{anno}"
    return ""


def _riga_scontrino(num_scontrino, data: str) -> str:
    """'Scontrino n. 13' oppure 'Scontrino n. 13 del 02/12/2026'."""
    giorno = _data_gg_mm_aaaa(data)
    return f"Scontrino n. {num_scontrino}" + (f" del {giorno}" if giorno else "")


def costruisci_talloncino(descrizione: str, num_scontrino: int,
                          nome_sagra: str = "", data: str = "") -> bytes:
    out = ESC + b"@"
    out += ESC + b"t\x13"
    out += ESC + b"a\x01"
    if nome_sagra:
        out += _enc(nome_sagra) + b"\n"
    out += GS + b"!\x11"
    out += _enc(descrizione.upper()) + b"\n"
    out += GS + b"!\x00"
    out += _enc("1 PZ") + b"\n"
    out += _enc(_riga_scontrino(num_scontrino, data)) + b"\n\n\n\n"
    out += GS + b"V\x42\x00"
    return out


def stampa_raw(nome_stampante: str, dati: bytes) -> None:
    _carica_win32()
    handle = win32print.OpenPrinter(nome_stampante)
    try:
        win32print.StartDocPrinter(handle, 1, ("Talloncino", None, "RAW"))
        win32print.StartPagePrinter(handle)
        win32print.WritePrinter(handle, dati)
        win32print.EndPagePrinter(handle)
        win32print.EndDocPrinter(handle)
    finally:
        win32print.ClosePrinter(handle)


# ----------------------------- MODALITA' DRIVER -----------------------------
def stampa_via_driver(nome_stampante: str, descrizione: str, num_scontrino: int,
                      nome_sagra: str = "", data: str = "") -> None:
    _carica_win32()
    dc = win32ui.CreateDC()
    dc.CreatePrinterDC(nome_stampante)
    try:
        dc.StartDoc(f"Talloncino {descrizione} n. {num_scontrino}")
        dc.StartPage()
        dpi = dc.GetDeviceCaps(win32con.LOGPIXELSY)
        centro = dc.GetDeviceCaps(win32con.HORZRES) // 2
        font_grande = win32ui.CreateFont({
            "name": "Arial", "height": dpi // 3, "weight": win32con.FW_BOLD})
        font_normale = win32ui.CreateFont({"name": "Arial", "height": dpi // 6})
        dc.SetBkMode(win32con.TRANSPARENT)
        dc.SetTextAlign(win32con.TA_CENTER)
        y = dpi // 4
        if nome_sagra:
            dc.SelectObject(font_normale)
            dc.TextOut(centro, y, nome_sagra)
            y += dpi // 6
        dc.SelectObject(font_grande)
        dc.TextOut(centro, y, descrizione.upper())
        y += dpi // 2
        dc.SelectObject(font_normale)
        dc.TextOut(centro, y, "1 PZ")
        y += dpi // 3
        dc.TextOut(centro, y, _riga_scontrino(num_scontrino, data))
        dc.EndPage()
        dc.EndDoc()
    except Exception:
        try:
            dc.AbortDoc()
        except Exception as err:  # noqa: BLE001
            log(f"AbortDoc non riuscito (ignorabile): {err}")
        raise
    finally:
        dc.DeleteDC()


def _passo_griglia(dc, colonne: int, utile: int, altezza_partenza: int, fixed: int):
    """Sceglie l'altezza font per cui 'colonne' caratteri entrano nella larghezza.

    Ritorna (passo, interlinea, altezza). Il passo e' la larghezza misurata di un
    carattere: disegnando ogni carattere a margine + i * passo si ottiene una
    griglia monospazio anche se il font scelto dal driver non lo e'.
    """
    altezza = max(6, altezza_partenza)
    passo, interlinea = 1, altezza + 2
    for _ in range(6):
        font = win32ui.CreateFont({
            "name": "Courier New",
            "height": altezza,
            "pitch and family": fixed,
        })
        dc.SelectObject(font)
        larghezza_cella, altezza_cella = dc.GetTextExtent("M")
        passo = max(1, larghezza_cella)
        interlinea = max(altezza + 2, altezza_cella + 2)
        if passo * colonne <= utile or altezza <= 6:
            break
        altezza = max(6, int(altezza * utile / (passo * colonne)))
    return passo, interlinea, altezza


def stampa_testo_via_driver(nome_stampante: str, testo: str) -> None:
    """Documento multi-riga incolonnato, con paginazione sull'area stampabile."""
    _carica_win32()
    righe_seg = [_segmenti(r) for r in testo.splitlines()]
    colonne = max(
        (sum(len(t) * (2 if g else 1) for t, g in segs) for segs in righe_seg),
        default=32,
    )
    colonne = max(1, colonne)
    fixed = getattr(win32con, "FIXED_PITCH", 1) | getattr(win32con, "FF_MODERN", 48)

    dc = win32ui.CreateDC()
    dc.CreatePrinterDC(nome_stampante)
    try:
        dc.StartDoc("Riepilogo Chiusura")
        dc.StartPage()

        dpi_y = dc.GetDeviceCaps(win32con.LOGPIXELSY)
        margine = max(1, dc.GetDeviceCaps(win32con.LOGPIXELSX) // 8)
        utile = max(1, dc.GetDeviceCaps(win32con.HORZRES) - 2 * margine)
        altezza_pagina = dc.GetDeviceCaps(win32con.VERTRES)

        dc.SetBkMode(win32con.TRANSPARENT)
        dc.SetTextAlign(win32con.TA_LEFT | win32con.TA_TOP)
        passo, interlinea, altezza = _passo_griglia(
            dc, colonne, utile, dpi_y // 7, fixed)

        font_normale = win32ui.CreateFont({
            "name": "Courier New",
            "height": altezza,
            "pitch and family": fixed,
        })
        font_grande = win32ui.CreateFont({
            "name": "Courier New",
            "height": altezza * 2,
            "weight": win32con.FW_BOLD,
            "pitch and family": fixed,
        })

        y = margine
        for segmenti in righe_seg:
            alta = any(grande for _, grande in segmenti)
            passo_riga = interlinea * 2 if alta else interlinea
            if y + passo_riga > altezza_pagina - margine:
                dc.EndPage()
                dc.StartPage()
                y = margine

            colonna = 0
            for testo_seg, grande in segmenti:
                dc.SelectObject(font_grande if grande else font_normale)
                avanzamento = 2 if grande else 1
                for carattere in testo_seg:
                    if carattere != " ":
                        dc.TextOut(margine + colonna * passo, y, carattere)
                    colonna += avanzamento
            y += passo_riga

        dc.EndPage()
        dc.EndDoc()
    except Exception:
        try:
            dc.AbortDoc()
        except Exception as err:  # noqa: BLE001 - abort su doc gia' chiuso: ignorabile
            log(f"AbortDoc non riuscito (ignorabile): {err}")
        raise
    finally:
        dc.DeleteDC()


# ----------------------------- DISPATCHER -----------------------------
def stampa_talloncino(modalita: str, nome_stampante: str,
                      descrizione: str, num_scontrino: int,
                      nome_sagra: str = "", data: str = "") -> None:
    if modalita == "raw":
        stampa_raw(nome_stampante,
                   costruisci_talloncino(descrizione, num_scontrino,
                                         nome_sagra, data))
    else:
        stampa_via_driver(nome_stampante, descrizione, num_scontrino,
                          nome_sagra, data)


def stampa_testo(modalita: str, nome_stampante: str, testo: str) -> None:
    """Stampa un documento di testo (es. chiusura serata) secondo la modalita'."""
    if modalita == "raw":
        corpo = b"\n".join(_enc_riga(r) for r in testo.splitlines())
        dati = _INIT_RAW + corpo + b"\n\n" + _DOPPIO_OFF + _GRASSETO_OFF
        dati += GS + b"V\x42\x00"
        stampa_raw(nome_stampante, dati)
    else:
        stampa_testo_via_driver(nome_stampante, testo)


def elenco_stampanti() -> list:
    try:
        _carica_win32()
        return [p[2] for p in win32print.EnumPrinters(
            win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS, None, 1)]
    except Exception:  # noqa: BLE001 - win32print solleva errori COM non tipizzati
        return []