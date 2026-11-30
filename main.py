"""Punto di ingresso del Talloncini Daemon."""
import ctypes
import sys
import tkinter as tk
import traceback
from tkinter import messagebox

from gui import App
from logger import log
from percorsi import ICON_FILE, LOG_FILE

APP_ID = "TallonciniDaemon.Sagra.1"


def _identita_windows() -> None:
    """Senza AppUserModelID la taskbar mostra l'icona generica di Python."""
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except (AttributeError, OSError) as err:
        log(f"AppUserModelID non impostato (ignorabile): {err}")


def _icona_finestra(app) -> None:
    """Icona della finestra: un'ico malformata non deve impedire l'avvio."""
    if not ICON_FILE.exists():
        log(f"Icona non trovata: {ICON_FILE}")
        return
    try:
        app.iconbitmap(str(ICON_FILE))
    except tk.TclError as err:
        log(f"Icona non applicabile (ignorabile): {err}")


def _mostra_errore_fatale(dettaglio: str) -> None:
    """Senza console l'unico modo per parlare all'operatore e' una finestra."""
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror(
        "Talloncini Daemon - errore fatale",
        f"{dettaglio}\n\nLog completo: {LOG_FILE}",
    )
    root.destroy()


def main():
    log("=== Avvio Talloncini Daemon ===")
    _identita_windows()
    try:
        app = App()
        _icona_finestra(app)
        app.mainloop()
    except Exception: # noqa: BLE001 - gestore fatale: in --noconsole è l'unico modo di comunicare l'errore all'operatore
        dettaglio = traceback.format_exc()
        log("ERRORE FATALE in avvio:")
        log(dettaglio)
        _mostra_errore_fatale(dettaglio)
        sys.exit(1)


if __name__ == "__main__":
    main()