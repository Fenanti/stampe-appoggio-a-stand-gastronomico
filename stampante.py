"""Stampa dei talloncini con due modalita' selezionabili da INI.

- "driver": job Windows renderizzato dal driver installato (GDI).
  Il taglio a fine talloncino lo esegue il driver, se supportato.
- "raw": byte ESC/POS puri al firmware (taglierina garantita),
  richiede stampante termica ESC/POS installata.
"""
import win32con
import win32print
import win32ui

from logger import log

ESC = b"\x1b"
GS = b"\x1d"


# ----------------------------- MODALITA' RAW -----------------------------
def _enc(testo: str) -> bytes:
    """Code page tipica delle termiche: gestisce gli accenti italiani."""
    return testo.encode("cp858", errors="replace")


def costruisci_talloncino(descrizione: str, num_scontrino: int) -> bytes:
    out = ESC + b"@"           # reset stampante
    out += ESC + b"a\x01"      # allineamento centro
    out += GS + b"!\x11"       # carattere doppio
    out += _enc(descrizione.upper()) + b"\n"
    out += GS + b"!\x00"
    out += _enc("1 PZ") + b"\n"
    out += _enc(f"Scontrino n. {num_scontrino}") + b"\n\n\n\n"
    out += GS + b"V\x42\x00"   # TAGLIO TAGLIERINA
    return out


def stampa_raw(nome_stampante: str, dati: bytes) -> None:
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
def stampa_via_driver(nome_stampante: str, descrizione: str, num_scontrino: int) -> None:
    """Un job Windows per talloncino: pensa a tutto il driver."""
    dc = win32ui.CreateDC()
    dc.CreatePrinterDC(nome_stampante)
    try:
        dc.StartDoc(f"Talloncino {descrizione} n. {num_scontrino}")
        dc.StartPage()

        dpi = dc.GetDeviceCaps(win32con.LOGPIXELSY)
        centro = dc.GetDeviceCaps(win32con.HORZRES) // 2

        font_grande = win32ui.CreateFont({
            "name": "Arial",
            "height": dpi // 3,
            "weight": win32con.FW_BOLD,
        })
        font_normale = win32ui.CreateFont({
            "name": "Arial",
            "height": dpi // 6,
        })

        dc.SetBkMode(win32con.TRANSPARENT)
        dc.SetTextAlign(win32con.TA_CENTER)

        y = dpi // 4
        dc.SelectObject(font_grande)
        dc.TextOut(centro, y, descrizione.upper())
        y += dpi // 2
        dc.SelectObject(font_normale)
        dc.TextOut(centro, y, "1 PZ")
        y += dpi // 3
        dc.TextOut(centro, y, f"Scontrino n. {num_scontrino}")

        dc.EndPage()
        dc.EndDoc()
    except Exception:
        # job fallito: abortiamo, altrimenti lo spooler resta inceppato
        try:
            dc.AbortDoc()
        except Exception as err:  # noqa: BLE001 - abort su doc gia' chiuso: ignorabile
            log(f"AbortDoc non riuscito (ignorabile): {err}")
        raise
    finally:
        dc.DeleteDC()


# ----------------------------- DISPATCHER -----------------------------
def stampa_talloncino(modalita: str, nome_stampante: str,
                      descrizione: str, num_scontrino: int) -> None:
    if modalita == "raw":
        stampa_raw(nome_stampante, costruisci_talloncino(descrizione, num_scontrino))
    else:
        stampa_via_driver(nome_stampante, descrizione, num_scontrino)


def stampa_testo_via_driver(nome_stampante: str, testo: str) -> None:
    """Stampa testo multi-riga via driver Windows (GDI) con font monospazio."""
    dc = win32ui.CreateDC()
    dc.CreatePrinterDC(nome_stampante)
    try:
        dc.StartDoc("Riepilogo Chiusura")
        dc.StartPage()

        dpi_y = dc.GetDeviceCaps(win32con.LOGPIXELSY)
        margine_x = dc.GetDeviceCaps(win32con.LOGPIXELSX) // 8
        altezza_riga = max(1, dpi_y // 7)
        altezza_pagina = dc.GetDeviceCaps(win32con.VERTRES)

        font = win32ui.CreateFont({
            "name": "Consolas",
            "height": altezza_riga,
        })
        dc.SetBkMode(win32con.TRANSPARENT)
        dc.SelectObject(font)

        y = dpi_y // 4
        for riga in testo.splitlines():
            if y + altezza_riga > altezza_pagina - dpi_y // 4:
                dc.EndPage()
                dc.StartPage()
                y = dpi_y // 4
            dc.TextOut(margine_x, y, riga)
            y += altezza_riga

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


def stampa_testo(modalita: str, nome_stampante: str, testo: str) -> None:
    """Stampa un documento di testo (es. chiusura serata) secondo la modalita'."""
    if modalita == "raw":
        dati = ESC + b"@" + _enc(testo) + b"\n" + GS + b"V\x42\x00"
        stampa_raw(nome_stampante, dati)
    else:
        stampa_testo_via_driver(nome_stampante, testo)


def elenco_stampanti() -> list:
    try:
        return [p[2] for p in win32print.EnumPrinters(
            win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS, None, 1)]
    except Exception:  # noqa: BLE001 - win32print solleva errori COM non tipizzati
        return []