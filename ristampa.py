"""Ristampa manuale dei talloncini di un ordine gia' emesso.

Indipendente dal worker: non legge ne' modifica ultimo_id, quindi una
ristampa non altera il flusso automatico degli ordini nuovi.
Usa una connessione DB propria, cosi' non condivide mai la connessione
del worker (sicuro sia su SQLite sia su PostgreSQL).
"""
from database import DB
from logger import log
from stampante import stampa_talloncino


def _descrizioni_selezionate(db, ids):
    """Descrizioni degli articoli flaggati, risolte dal listino."""
    if not ids:
        return set()
    segnaposto = ",".join("?" for _ in ids)
    righe = db.query(
        f"SELECT descrizione FROM articoli WHERE id IN ({segnaposto})", tuple(ids))
    return {r["descrizione"] for r in righe}


def ristampa_ordine(cfg, numero: int):
    """Ristampa i talloncini dell'ordine con quel progressivo.

    Ritorna (talloncini_stampati, messaggio, livello) con livello in
    {"ok", "info", "errore"}. Il numero e' il progressivo stampato sul
    talloncino ("Scontrino n. ..."); a parita' di progressivo su serate
    diverse vince l'ordine piu' recente.
    """
    if not cfg.stampante:
        return 0, "Configura prima la stampante nel Tab Stampante.", "errore"
    if not cfg.articoli_ids:
        return 0, "Seleziona prima gli articoli nel Tab Articoli.", "errore"

    db = DB(cfg.url, log_connessione=False)
    try:
        tab, mappa = db.trova_tabella_righe(logga=False)
        if not tab or not mappa.get("desc") or not mappa.get("qta"):
            return 0, "Tabella righe non rilevata: impossibile ristampare.", "errore"

        ordini = db.query(
            "SELECT id, progressivo, serata FROM ordini "
            "WHERE progressivo = ? ORDER BY id DESC", (numero,))
        if not ordini:
            return 0, f"Nessun ordine con numero {numero}.", "errore"

        ordine = ordini[0]
        if len(ordini) > 1:
            log(f"Ristampa: {len(ordini)} ordini con progressivo {numero}; "
                f"uso il piu' recente (id {ordine['id']}, serata {ordine['serata']}).")

        ids_set = set(cfg.articoli_ids)
        descrizioni = set() if mappa["art"] else _descrizioni_selezionate(db, ids_set)
        base = mappa.get("base")
        sql = (f"SELECT {mappa['desc']} AS d, {mappa['qta']} AS q, "
               f"{base if base else 'NULL'} AS b, "
               f"{mappa['art'] if mappa['art'] else 'NULL'} AS a "
               f"FROM {tab} WHERE {mappa['ord']} = ?")

        stampati = 0
        for r in db.query(sql, (ordine["id"],)):
            if mappa["art"]:
                colpito = r["a"] in ids_set
            else:
                colpito = r["d"] in descrizioni or bool(r["b"] and r["b"] in descrizioni)
            if not colpito:
                continue
            # ristampa esplicita: il filtro cassa veloce non si applica,
            # l'operatore ha chiesto volontariamente questo ordine
            for _ in range(int(r["q"] or 0)):
                stampa_talloncino(cfg.modalita_stampa, cfg.stampante,
                                  r["d"], ordine["progressivo"])
                stampati += 1
                log(f"Ristampato talloncino: {r['d']} (scontrino {ordine['progressivo']})")

        if not stampati:
            return 0, (f"Ordine n. {numero} trovato (serata {ordine['serata']}): "
                       "nessun articolo selezionato al suo interno."), "info"
        return stampati, (f"Ristampati {stampati} talloncini dell'ordine n. {numero} "
                          f"(serata {ordine['serata']})."), "ok"
    finally:
        db.close()