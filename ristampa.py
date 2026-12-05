"""Ristampa manuale dei talloncini di un ordine gia' emesso.

Indipendente dal worker: non legge ne' modifica ultimo_id, quindi una
ristampa non altera il flusso automatico degli ordini nuovi. Usa una
connessione DB propria, cosi' non condivide mai quella del worker.

Il riferimento temporale e' il GIORNO reale dell'ordine (colonna data),
non la sessione di cassa, che puo' accorpare piu' giornate. Gli
identificatori passano da DB.col(): su PostgreSQL una colonna mixed-case
non si trova se scritta senza virgolette.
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
        f"SELECT {db.col('articoli', 'descrizione')} AS descrizione "
        f"FROM articoli WHERE {db.col('articoli', 'id')} IN ({segnaposto})",
        tuple(ids))
    return {r["descrizione"] for r in righe}


def _cerca_ordine(db, numero):
    """Ordine piu' recente con quel progressivo, con il suo giorno reale.

    Se l'espressione del giorno non e' disponibile si ripiega sul solo
    progressivo: la ristampa non deve fallire per un dettaglio di contorno.
    """
    prog = db.col("ordini", "progressivo")
    oid = db.col("ordini", "id")
    try:
        giorno = db.giorno_sql("ordini", alias="o")
        return db.query(
            f"SELECT o.{oid} AS id, o.{prog} AS progressivo, {giorno} AS giorno "
            f"FROM ordini o WHERE o.{prog} = ? ORDER BY o.{oid} DESC", (numero,))
    except Exception as err:  # noqa: BLE001 - ripiego senza giorno
        log(f"Lettura giorno ordine non riuscita, uso il solo progressivo: {err}")
        righe = db.query(
            f"SELECT o.{oid} AS id, o.{prog} AS progressivo "
            f"FROM ordini o WHERE o.{prog} = ? ORDER BY o.{oid} DESC", (numero,))
        return [{"id": r["id"], "progressivo": r["progressivo"], "giorno": ""}
                for r in righe]


def ristampa_ordine(cfg, numero: int):
    """Ristampa i talloncini dell'ordine con quel progressivo.

    Ritorna (talloncini_stampati, messaggio, livello) con livello in
    {"ok", "info", "errore"}. Il numero e' il progressivo stampato sul
    talloncino ("Scontrino n. ..."); a parita' di progressivo su giorni
    diversi vince l'ordine piu' recente.
    """
    if not cfg.stampante:
        return 0, "Configura prima la stampante nella scheda Configurazione.", "errore"
    if not cfg.articoli_ids:
        return 0, "Seleziona prima gli articoli nella scheda Articoli.", "errore"

    db = DB(cfg.url, log_connessione=False)
    try:
        tab, mappa = db.trova_tabella_righe(logga=False)
        if not tab or not mappa.get("desc") or not mappa.get("qta"):
            return 0, "Tabella righe non rilevata: impossibile ristampare.", "errore"

        ordini = _cerca_ordine(db, numero)
        if not ordini:
            return 0, f"Nessun ordine con numero {numero}.", "errore"

        ordine = ordini[0]
        giorno = ordine["giorno"] or "giorno non disponibile"
        if len(ordini) > 1:
            log(f"Ristampa: {len(ordini)} ordini con progressivo {numero}; "
                f"uso il piu' recente (id {ordine['id']}, giorno {giorno}).")

        ids_set = set(cfg.articoli_ids)
        descrizioni = set() if mappa["art"] else _descrizioni_selezionate(db, ids_set)

        q = {chiave: db.quot(nome) for chiave, nome in mappa.items() if nome}
        base = q.get("base", "NULL")
        art = q.get("art", "NULL")
        sql = (f"SELECT {q['desc']} AS d, {q['qta']} AS q, "
               f"{base} AS b, {art} AS a "
               f"FROM {db.quot(tab)} WHERE {q['ord']} = ?")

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
                log(f"Ristampato talloncino: {r['d']} "
                    f"(scontrino {ordine['progressivo']}, giorno {giorno})")

        if not stampati:
            return 0, (f"Ordine n. {numero} del {giorno}: nessun articolo "
                       "selezionato al suo interno."), "info"
        return stampati, (f"Ristampati {stampati} talloncini dell'ordine n. {numero} "
                          f"del {giorno}."), "ok"
    finally:
        db.close()