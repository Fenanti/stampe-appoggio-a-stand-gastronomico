"""Misura dei tempi della scheda Chiusura: il risultato va nel diario (log).

Usata dal pulsante "Misura tempi" della scheda Manutenzione e da misura_tempi.py
(riga di comando). Fa soltanto letture: non scrive nulla nel database.

Cosa misura, per il periodo scelto:
  - le dimensioni delle tabelle (servono a capire se il database e' "pesante");
  - l'elenco dei giorni che la scheda carica all'avvio;
  - il caricamento completo del periodo a freddo, query per query;
  - lo stesso caricamento ripetuto, che dovrebbe uscire dalla cache.

Va chiamata su una connessione dedicata ai riepiloghi (db_report), cosi' la
misura non tiene occupato il lock del worker di stampa.
"""
import time

import chiusura
from logger import log

PREFISSO = "[misura tempi]"
TABELLE = ("ordini", "righe", "righe_articoli", "articoli")
LARGHEZZA_SQL = 100

# Soglie del verdetto finale, in secondi, per il caricamento a freddo.
SOGLIA_OK_S = 1.0
SOGLIA_ALTO_S = 5.0


def _etichetta_sql(testo: str) -> str:
    """Riassunto leggibile di una query: i primi caratteri bastano a riconoscerla."""
    testo = testo.replace('"', "")
    return testo if len(testo) <= LARGHEZZA_SQL else testo[:LARGHEZZA_SQL - 3] + "..."


def misura_chiusura(db, pattern: str = "", per_giorno: bool = True,
                    importo_coperto: float = 0.0, importo_asporto: float = 0.0,
                    scrivi=log) -> dict:
    """Misura il caricamento della scheda Chiusura e scrive ogni riga con scrivi().

    Ritorna {"periodo", "freddo_s", "cache_s", "verdetto"} per il messaggio a
    schermo. Se il pattern e' vuoto si misura il giorno piu' recente.
    """
    def riga(testo: str = "") -> None:
        scrivi(f"{PREFISSO} {testo}".rstrip())

    riga(f"===== inizio: {db.backend.upper()} · {db.percorso} =====")

    dimensioni = []
    for tabella in TABELLE:
        if not db.colonne_reali(tabella):
            continue
        n = db.query(f'SELECT COUNT(*) AS n FROM "{tabella}"')[0]["n"]
        dimensioni.append(f"{tabella}={int(n)}")
    riga("Righe nelle tabelle: " + ", ".join(dimensioni))

    t0 = time.perf_counter()
    serate = chiusura.fetch_riepilogo_serate(db, per_giorno)
    riga(f"Elenco giorni all'avvio: {time.perf_counter() - t0:.2f} s "
         f"({len(serate)} giorni)")

    if not pattern and serate:
        pattern = serate[0].data_serata
    criterio = "giorno" if per_giorno else "serata"
    riga(f"Periodo misurato: {pattern or 'tutto'} (criterio: {criterio})")

    chiusura.svuota_cache()
    db.avvia_registro()
    try:
        t0 = time.perf_counter()
        dati = chiusura.fetch_dati_periodo(
            db, pattern, per_giorno, importo_coperto, importo_asporto)
        freddo = time.perf_counter() - t0
    finally:
        query = db.ferma_registro()

    riga(f"Caricamento a freddo: {freddo:.2f} s "
         f"({len(dati.articoli)} articoli, {len(query)} query)")
    piu_lenta = max((q[0] for q in query), default=0.0)
    for durata, attesa, testo in query:
        segno = "  <-- la piu' lenta" if durata == piu_lenta and durata >= 50 else ""
        coda = f" (in coda {attesa:.0f} ms)" if attesa >= 100 else ""
        riga(f"  {durata:7.0f} ms{coda}  {_etichetta_sql(testo)}{segno}")
    somma = sum(q[0] for q in query) / 1000
    if freddo - somma > 0.3:
        riga(f"  Fuori dalle query (elaborazione in Python): {freddo - somma:.2f} s")

    t0 = time.perf_counter()
    chiusura.fetch_dati_periodo(
        db, pattern, per_giorno, importo_coperto, importo_asporto)
    cache = time.perf_counter() - t0
    riga(f"Stesso periodo, ripetuto (cache): {cache:.2f} s")

    if freddo < SOGLIA_OK_S:
        verdetto = "tempi nella norma"
    elif freddo < SOGLIA_ALTO_S:
        verdetto = "tempi medi"
    else:
        verdetto = "tempi ALTI"
    riga(f"Verdetto: {verdetto}")
    riga("===== fine =====")
    return {"periodo": pattern, "freddo_s": freddo, "cache_s": cache,
            "verdetto": verdetto}
