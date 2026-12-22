"""Registro circolare degli eventi preordini: le ultime righe per il diario."""
import threading
import time
from collections import deque

_LOCK = threading.Lock()
_EVENTI = deque(maxlen=200)


def registra(testo: str):
    with _LOCK:
        _EVENTI.append(f"[{time.strftime('%d/%m %H:%M:%S')}] {testo}")


def ultime(n: int = 10):
    with _LOCK:
        return list(_EVENTI)[-n:]