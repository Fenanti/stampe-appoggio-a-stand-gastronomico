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


_splash_chiuso = False


def _chiudi_splash() -> None:
    """Chiude lo splash screen dell'eseguibile (build.ps1 con splash_screen.jpg).

    Il modulo pyi_splash esiste solo nell'exe costruito con --splash: da
    sorgente (python main.py) l'import fallisce e non si fa nulla. Lo splash
    non deve mai fermare l'avvio, e chiuderlo due volte e' innocuo.
    """
    global _splash_chiuso
    if _splash_chiuso:
        return
    _splash_chiuso = True
    try:
        import pyi_splash  # type: ignore[import-not-found]
    except ImportError:
        return
    try:
        pyi_splash.close()
    except Exception as err:  # noqa: BLE001 - lo splash e' solo estetica
        log(f"Splash non chiuso (ignorabile): {err}")


def _chiudi_splash_a_finestra_pronta(app) -> None:
    """Lo splash resta finche' la finestra principale non e' comparsa.

    Parte dal primo <Map> della finestra e aspetta un attimo il primo disegno,
    cosi' non resta un buco fra lo splash e il programma. Il timer di riserva
    chiude comunque lo splash se la finestra non dovesse mai comparire.
    """
    def al_primo_map(evento) -> None:
        if evento.widget is app:
            app.after(300, _chiudi_splash)

    app.bind("<Map>", al_primo_map, add="+")
    app.after(5000, _chiudi_splash)


def _mostra_errore_fatale(dettaglio: str) -> None:
    """Senza console l'unico modo per parlare all'operatore e' una finestra."""
    _chiudi_splash()  # lo splash resta in primo piano e coprirebbe l'errore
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
        _chiudi_splash_a_finestra_pronta(app)
        app.mainloop()
    except Exception: # noqa: BLE001 - gestore fatale: in --noconsole è l'unico modo di comunicare l'errore all'operatore
        dettaglio = traceback.format_exc()
        log("ERRORE FATALE in avvio:")
        log(dettaglio)
        _mostra_errore_fatale(dettaglio)
        sys.exit(1)


if __name__ == "__main__":
    main()