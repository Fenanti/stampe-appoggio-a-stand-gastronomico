"""Log con timestamp su file e, se disponibile, su console.

La scrittura su file e' governata dal flag log_attivo in talloncini_daemon.ini
(attivo di default). La console, quando esiste, resta sempre informativa.
"""
import sys
import time

from percorsi import LOG_FILE

_ATTIVO = True


def is_attivo() -> bool:
    return _ATTIVO


def _riga(messaggio: str) -> str:
    return f"[{time.strftime('%d/%m %H:%M:%S')}] {messaggio}"


def _scrivi(riga: str) -> None:
    """Scrittura protetta: un disco pieno non deve mai uccidere il demone."""
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(riga + "\n")
    except OSError as err:
        if sys.stdout is not None:
            print(f"LOG NON SCRIVIBILE ({err}): {riga}")


def set_attivo(attivo: bool) -> None:
    """Abilita/disabilita il file lasciando una traccia del cambio di stato."""
    global _ATTIVO
    if attivo == _ATTIVO:
        return
    if not attivo:
        _scrivi(_riga("=== Log disattivato da configurazione ==="))
    _ATTIVO = attivo
    if attivo:
        _scrivi(_riga("=== Log riattivato da configurazione ==="))


def log(messaggio: str) -> None:
    riga = _riga(messaggio)
    if _ATTIVO:
        _scrivi(riga)
    # Con --noconsole sys.stdout puo' essere None: il file resta la fonte di verita'.
    if sys.stdout is not None:
        print(riga)