"""Thread in background: intercetta i nuovi ordini e stampa i talloncini.

Due garanzie di robustezza rispetto alla versione precedente:

1. L'ID dell'ultimo ordine avanza SOLO quando l'ordine e' stato stampato per
   intero (o saltato legittimamente: interruttore spento, cassa veloce).
   Se un talloncino fallisce, l'ordine non viene avanzato e al giro dopo si
   riprende dal pezzo successivo a quelli gia' usciti: niente duplicati.

2. Polling adattivo: a cassa attiva si interroga ogni intervallo_sec; dopo
   SOGLIA_IDLE giri a vuoto l'intervallo cresce di un secondo per giro fino
   a INTERVALLO_MAX, e torna base appena arriva lavoro o un errore da
   ritentare. A cassa muta per ore il database viene interrogato molto meno.

Sicurezza delle query: i nomi di tabella/colonna inseriti nelle stringhe SQL
arrivano esclusivamente dall'introspezione dello schema (trova_tabella_righe,
colonne_reali), mai da input dell'operatore; i VALORI viaggiano sempre come
segnaposto '?' parametrizzati. Nessun dato esterno viene concatenato nel SQL.
"""
import threading
import time
import traceback

from logger import log
from stampante import stampa_talloncino

# Giri a vuoto consecutivi prima di iniziare ad allungare il polling.
SOGLIA_IDLE = 5
# Tetto massimo del polling adattivo, in secondi.
INTERVALLO_MAX = 15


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

        # Ripresa dopo un fallimento di stampa: (id_ordine, pezzi_gia_usciti).
        # None quando non c'e' nessun ordine a meta'.
        self._ripresa = None

    def run(self):
        log("Worker avviato.")
        idle = 0
        while True:
            try:
                lavoro = self._ciclo()
            except Exception:  # noqa: BLE001 - il demone non deve mai morire
                log(traceback.format_exc())
                lavoro = True  # errore inatteso: ritenta presto, non andare in idle
            idle = 0 if lavoro else idle + 1
            time.sleep(self._intervallo_adattivo(idle))

    def _intervallo_adattivo(self, idle):
        """Base a cassa attiva, cresce a cassa muta, tetto a INTERVALLO_MAX."""
        base = max(1, int(self.cfg.intervallo))
        if idle <= SOGLIA_IDLE:
            return base
        return min(base + (idle - SOGLIA_IDLE), INTERVALLO_MAX)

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
        """Descrizioni degli articoli flaggati, risolte dal listino.

        Gli id viaggiano come segnaposto: la lista dei '?' e' costruita dalla
        loro quantita', mai dal loro valore.
        """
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
        """Ritorna True se c'e' stato lavoro (o un errore da ritentare presto)."""
        articoli_ids = self.cfg.articoli_ids
        if not self.tab or not self.cfg.stampante or not articoli_ids:
            return False

        max_id = self._max_ordine()
        ultimo = self.cfg.get_ultimo_id()
        firma_attuale = self._config_firma()

        # DB azzerato o nuova sagra.
        if max_id < ultimo:
            log("Rilevato azzeramento DB: reset stato.")
            self.cfg.set_ultimo_id(max_id)
            self.config_precedente = firma_attuale
            self.primo_giro = False
            self._ripresa = None
            return True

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
            self._ripresa = None
            return True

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
            self._ripresa = None
            return True

        # Nessun ordine nuovo: evitiamo query inutili su articoli e ordini.
        if max_id == ultimo:
            return False

        # Qui siamo in condizioni normali:
        # configurazione stabile, quindi processiamo solo ordini nuovi.
        ids_set = set(articoli_ids)
        descrizioni = set() if self.map["art"] else self._descrizioni_selezionate()

        for ordine in self.db.query(
            "SELECT id, progressivo, stampa_veloce FROM ordini WHERE id > ? ORDER BY id",
            (ultimo,),
        ):
            if not self.processa(ordine, descrizioni, ids_set):
                # Stampa fallita a meta': NON avanziamo l'ID e non passiamo
                # agli ordini successivi. Al prossimo giro si riprende dal
                # pezzo giusto grazie a self._ripresa.
                log(
                    f"Ordine {ordine['progressivo']} non avanzato: stampa non "
                    f"riuscita, riprovo al prossimo giro."
                )
                return True
            self.cfg.set_ultimo_id(ordine["id"])
            self.stats["ultimo_ordine"] = ordine["progressivo"]

        return True

    def processa(self, ordine, descrizioni, ids_set=None):
        """Stampa i talloncini dell'ordine; True se completato o saltato.

        Ritorna False se una stampa fallisce: il chiamante non deve avanzare
        ultimo_id. I pezzi gia' usciti prima del fallimento sono ricordati in
        self._ripresa, cosi' al ritento non escono due volte.
        """
        if not self.cfg.talloncini_attivi:
            return True
        if ordine["stampa_veloce"] and self.cfg.ignora_cassa_veloce:
            return True

        if ids_set is None:
            ids_set = set(self.cfg.articoli_ids)

        base = self.map.get("base")

        # Identificatori (tabella/colonne) dall'introspezione dello schema,
        # valore dell'ordine come segnaposto: nessuna concatenazione di dati
        # esterni nel SQL.
        sql = (
            f"SELECT {self.map['desc']} AS d, "
            f"{self.map['qta']} AS q, "
            f"{base if base else 'NULL'} AS b, "
            f"{self.map['art'] if self.map['art'] else 'NULL'} AS a "
            f"FROM {self.tab} WHERE {self.map['ord']} = ?"
        )

        ripresa_id, gia_usciti = self._ripresa or (None, 0)
        if ripresa_id != ordine["id"]:
            gia_usciti = 0
        indice = 0

        for r in self.db.query(sql, (ordine["id"],)):
            if self.map["art"]:
                colpito = r["a"] in ids_set
            else:
                colpito = r["d"] in descrizioni or bool(r["b"] and r["b"] in descrizioni)

            if not colpito:
                continue

            for _ in range(int(r["q"] or 0)):
                indice += 1
                if indice <= gia_usciti:
                    continue  # pezzo gia' uscito prima del fallimento
                try:
                    stampa_talloncino(
                        self.cfg.modalita_stampa,
                        self.cfg.stampante,
                        r["d"],
                        ordine["progressivo"],
                    )
                except Exception:  # noqa: BLE001 - il pezzo fallito si riprende
                    log(traceback.format_exc())
                    log(
                        f"Stampa fallita: {r['d']} (scontrino "
                        f"{ordine['progressivo']}), pezzo {indice}. "
                        f"Ordine non avanzato."
                    )
                    self._ripresa = (ordine["id"], indice - 1)
                    return False
                self.stats["talloncini"] += 1
                log(f"Stampato talloncino: {r['d']} (scontrino {ordine['progressivo']})")

        self._ripresa = None
        return True