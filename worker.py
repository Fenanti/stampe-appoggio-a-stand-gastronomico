"""Thread in background: intercetta i nuovi ordini e stampa i talloncini."""
import threading
import time
import traceback

from logger import log
from stampante import stampa_talloncino


class Worker(threading.Thread):
    def __init__(self, db, cfg, stats):
        super().__init__(daemon=True)
        self.db = db
        self.cfg = cfg
        self.stats = stats
        self.tab, self.map = db.trova_tabella_righe()

        # Serve per evitare stampe al semplice salvataggio config.
        self.config_precedente = None
        self.primo_giro = True

    def run(self):
        log("Worker avviato.")
        while True:
            try:
                self._ciclo()
            except Exception:  # noqa: BLE001 - il demone non deve mai morire
                log(traceback.format_exc())
            time.sleep(self.cfg.intervallo)

    def _config_firma(self):
        """Fotografia della configurazione che influenza le stampe."""
        return (
            self.cfg.stampante,
            self.cfg.modalita_stampa,
            tuple(sorted(self.cfg.articoli_ids)),
            self.cfg.ignora_cassa_veloce,
        )

    def _max_ordine(self):
        return self.db.query("SELECT COALESCE(MAX(id),0) m FROM ordini")[0]["m"]

    def _descrizioni_selezionate(self):
        """Descrizioni degli articoli flaggati, risolte dal listino."""
        ids = self.cfg.articoli_ids
        if not ids:
            return set()

        segnaposto = ",".join("?" for _ in ids)
        righe = self.db.query(
            f"SELECT descrizione FROM articoli WHERE id IN ({segnaposto})",
            tuple(ids),
        )
        return {r["descrizione"] for r in righe}

    def _ciclo(self):
        articoli_ids = self.cfg.articoli_ids
        if not self.tab or not self.cfg.stampante or not articoli_ids:
            return

        max_id = self._max_ordine()
        ultimo = self.cfg.get_ultimo_id()
        firma_attuale = self._config_firma()

        # DB azzerato o nuova sagra.
        if max_id < ultimo:
            log("Rilevato azzeramento DB: reset stato.")
            self.cfg.set_ultimo_id(max_id)
            self.config_precedente = firma_attuale
            self.primo_giro = False
            return

        # Primo giro con configurazione valida:
        # se ultimo_id è indietro, NON stampiamo lo storico.
        # Ci posizioniamo sull'ultimo ordine presente.
        if self.primo_giro:
            if ultimo < max_id:
                log(
                    f"Primo avvio/configurazione: salto storico ordini "
                    f"{ultimo + 1}-{max_id}. Da ora stampo solo i nuovi."
                )
                self.cfg.set_ultimo_id(max_id)

            self.config_precedente = firma_attuale
            self.primo_giro = False
            return

        # Se hai appena salvato una configurazione diversa,
        # non ristampare ordini già presenti.
        if firma_attuale != self.config_precedente:
            if ultimo < max_id:
                log(
                    f"Configurazione modificata: salto ordini già presenti "
                    f"{ultimo + 1}-{max_id}. Nessuna stampa da salvataggio."
                )
                self.cfg.set_ultimo_id(max_id)

            self.config_precedente = firma_attuale
            return

        # Nessun ordine nuovo: evitiamo query inutili su articoli e ordini.
        if max_id == ultimo:
            return

        # Qui siamo in condizioni normali:
        # configurazione stabile, quindi processiamo solo ordini nuovi.
        ids_set = set(articoli_ids)
        descrizioni = set() if self.map["art"] else self._descrizioni_selezionate()

        for ordine in self.db.query(
            "SELECT id, progressivo, stampa_veloce FROM ordini WHERE id > ? ORDER BY id",
            (ultimo,),
        ):
            self.processa(ordine, descrizioni, ids_set)
            self.cfg.set_ultimo_id(ordine["id"])
            self.stats["ultimo_ordine"] = ordine["progressivo"]

    def processa(self, ordine, descrizioni, ids_set=None):
        if not self.cfg.talloncini_attivi:
            return
        if ordine["stampa_veloce"] and self.cfg.ignora_cassa_veloce:
            return

        if ids_set is None:
            ids_set = set(self.cfg.articoli_ids)

        base = self.map.get("base")

        sql = (
            f"SELECT {self.map['desc']} AS d, "
            f"{self.map['qta']} AS q, "
            f"{base if base else 'NULL'} AS b, "
            f"{self.map['art'] if self.map['art'] else 'NULL'} AS a "
            f"FROM {self.tab} WHERE {self.map['ord']} = ?"
        )

        for r in self.db.query(sql, (ordine["id"],)):
            if self.map["art"]:
                colpito = r["a"] in ids_set
            else:
                colpito = r["d"] in descrizioni or bool(r["b"] and r["b"] in descrizioni)

            if colpito:
                for _ in range(int(r["q"] or 0)):
                    stampa_talloncino(
                        self.cfg.modalita_stampa,
                        self.cfg.stampante,
                        r["d"],
                        ordine["progressivo"],
                    )
                    self.stats["talloncini"] += 1
                    log(f"Stampato talloncino: {r['d']} (scontrino {ordine['progressivo']})") 