"""Misura quanto impiegano le query della scheda Chiusura sul TUO database.

Uso (dalla cartella del programma, con il venv attivo):
    python misura_tempi.py                    # ultimo giorno, URL da talloncini_daemon.ini
    python misura_tempi.py 2026-09            # un mese intero
    python misura_tempi.py 2026-09-20 "postgresql://sagra:sagra@192.168.1.10:5432/sagra"

Scrive anche misura_tempi.txt: incollalo in chat se i tempi restano alti.
Non scrive nulla nel database e non stampa la password.
"""
import sys
import time

import database
from database import DB
import chiusura

righe_out: list[str] = []


def out(testo: str = "") -> None:
    print(testo)
    righe_out.append(testo)


def cronometra(etichetta, funzione):
    t0 = time.perf_counter()
    risultato = funzione()
    secondi = time.perf_counter() - t0
    out(f"  {etichetta:<46} {secondi:8.2f} s")
    return risultato


def main() -> None:
    pattern = sys.argv[1] if len(sys.argv) > 1 else ""
    if len(sys.argv) > 2:
        url = sys.argv[2]
    else:
        from configurazione import Config
        url = Config().url

    db = DB(url, log_connessione=False)
    out(f"Backend: {db.backend} | {db.percorso}")

    out("Dimensione delle tabelle:")
    for tabella in ("ordini", "righe", "righe_articoli", "articoli"):
        if db.colonne_reali(tabella):
            n = db.query(f'SELECT COUNT(*) AS n FROM "{tabella}"')[0]["n"]
            out(f"  {tabella:<18} {n:>10} righe")

    # ogni query, anche veloce, finisce in questa lista con il suo tempo
    per_query: list[str] = []
    database.SOGLIA_LENTA_MS = 0
    database.log = per_query.append

    out()
    out("Tempi:")
    serate = cronometra("elenco giorni (all'avvio)",
                        lambda: chiusura.fetch_riepilogo_serate(db, True))
    if not pattern and serate:
        pattern = serate[0].data_serata
    out(f"Periodo misurato: {pattern or 'tutto'}")
    chiusura.svuota_cache()
    per_query.clear()
    cronometra("periodo, a freddo (distinta + totali)",
               lambda: chiusura.fetch_dati_periodo(db, pattern, True, 0.0, 0.0))
    dettaglio = list(per_query)
    cronometra("stesso periodo, ripetuto (cache)",
               lambda: chiusura.fetch_dati_periodo(db, pattern, True, 0.0, 0.0))

    out()
    out("Dettaglio query del caricamento a freddo:")
    for riga in dettaglio:
        out("  " + riga.replace("[prestazioni] query ", ""))

    with open("misura_tempi.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(righe_out))
    out()
    out("Salvato in misura_tempi.txt")


if __name__ == "__main__":
    main()
