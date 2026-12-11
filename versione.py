"""Metadati del prodotto: nome commerciale e versione, con fallback.

La versione vive in versione.txt (root del progetto in sviluppo, dentro
l'eseguibile congelato via --add-data) e viene letta una volta all'import.
Il nome commerciale e' una costante qui, cosi' la barra del titolo e l'header
dell'interfaccia lo leggono dallo stesso punto senza ridefinirlo.
Se versione.txt manca o e' vuoto si ritorna un default leggibile: i metadati
sono cosmetici, non devono rompere l'avvio.
"""
import sys
from pathlib import Path

NOME_FILE_VERSIONE = "versione.txt"
VERSIONE_DEFAULT = "0.0"

# Nome commerciale mostrato in barra del titolo e nell'header.
NOME_PRODOTTO = "Talloncini & Chiusura"


def leggi_versione() -> str:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    percorso = base / NOME_FILE_VERSIONE
    try:
        testo = percorso.read_text(encoding="utf-8").strip()
        return testo or VERSIONE_DEFAULT
    except OSError:
        return VERSIONE_DEFAULT


VERSIONE = leggi_versione()