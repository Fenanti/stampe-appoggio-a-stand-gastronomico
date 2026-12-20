"""Thread in background: intercetta i nuovi ordini e stampa i talloncini.

Filtro cassa: se cfg.cassa_filtro e' valorizzato, si stampano solo gli ordini
la cui colonna 'cassa' coincide; vuoto = tutte le casse. Il filtro vale per la
stampa automatica; la ristampa manuale resta esplicita e non filtrata.
L'ID avanza solo a ordine stampato per intero (o saltato legittimamente).
Polling adattivo a cassa muta. Identificatori SQL solo dallo schema.
"""
import threading
import time
import traceback

from logger import log
from stampante import stampa_talloncino

SOGLIA_IDLE = 5
# Tetto del polling a cassa muta. Il controllo costa una SELECT MAX(id) su
# chiave primaria (frazioni di millisecondo): con 15 s il primo ordine dopo una
# pausa poteva aspettare 15 s il talloncino. Con 4 s il ritardo massimo e'
# quattro secondi e il carico sul database resta trascurabile.
INTERVALLO_MAX = 4


class Worker(threading.Thread):
    def __init__(self, db, cfg, stats):
        super().__init__(daemon=True)
        self.db = db
        self.cfg = cfg
        self.stats = stats
        # lo schema si legge in run(), nel thread del worker: all'avvio non
        # trattiene la comparsa della finestra (con PostgreSQL sono giri di rete)
        self.tab, self.map = None, None
        self.config_precedente = None
        self.primo_giro = True
        self._ripresa = None
        self._ha_cassa = True
        self._cassa_avvisata = False

    def run(self):
        log("Worker avviato.")
        try:
            self.tab, self.map = self.db.trova_tabella_righe()
        except Exception:  # noqa: BLE001 - senza schema il worker resta inerte
            log(traceback.format_exc())
        idle = 0
        while True:
            try:
                lavoro = self._ciclo()
            except Exception:  # noqa: BLE001 - il demone non deve mai morire
                log(traceback.format_exc())
                lavoro = True
            idle = 0 if lavoro else idle + 1
            time.sleep(self._intervallo_adattivo(idle))

    def _intervallo_adattivo(self, idle):
        base = max(1, int(self.cfg.intervallo))
        if idle <= SOGLIA_IDLE:
            return base
        return min(base + (idle - SOGLIA_IDLE), INTERVALLO_MAX)

    def _config_firma(self):
        return (
            self.cfg.stampante,
            self.cfg.modalita_stampa,
            tuple(sorted(self.cfg.articoli_ids)),
            self.cfg.ignora_cassa_veloce,
            self.cfg.cassa_filtro,
        )

    def _max_ordine(self):
        return self.db.query("SELECT COALESCE(MAX(id),0) m FROM ordini")[0]["m"]

    def _descrizioni_selezionate(self):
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
            return False

        reali = self.db.colonne_reali("ordini")
        self._ha_cassa = "cassa" in reali
        cassa_sel = self.db.quot(reali["cassa"]) if self._ha_cassa else "NULL"
        if self.cfg.cassa_filtro and not self._ha_cassa and not self._cassa_avvisata:
            log("Filtro cassa impostato ma colonna 'cassa' assente: filtro ignorato.")
            self._cassa_avvisata = True

        max_id = self._max_ordine()
        ultimo = self.cfg.get_ultimo_id()
        firma_attuale = self._config_firma()

        if max_id < ultimo:
            log("Rilevato azzeramento DB: reset stato.")
            self.cfg.set_ultimo_id(max_id)
            self.config_precedente = firma_attuale
            self.primo_giro = False
            self._ripresa = None
            return True

        if self.primo_giro:
            if ultimo < max_id:
                log(f"Primo avvio/configurazione: salto storico ordini "
                    f"{ultimo + 1}-{max_id}. Da ora stampo solo i nuovi.")
                self.cfg.set_ultimo_id(max_id)
            self.config_precedente = firma_attuale
            self.primo_giro = False
            self._ripresa = None
            return True

        if firma_attuale != self.config_precedente:
            if ultimo < max_id:
                log(f"Configurazione modificata: salto ordini gia' presenti "
                    f"{ultimo + 1}-{max_id}. Nessuna stampa da salvataggio.")
                self.cfg.set_ultimo_id(max_id)
            self.config_precedente = firma_attuale
            self._ripresa = None
            return True

        if max_id == ultimo:
            return False

        ids_set = set(articoli_ids)
        descrizioni = set() if self.map["art"] else self._descrizioni_selezionate()

        for ordine in self.db.query(
            f"SELECT id, progressivo, stampa_veloce, {cassa_sel} AS cassa "
            f"FROM ordini WHERE id > ? ORDER BY id",
            (ultimo,),
        ):
            if not self.processa(ordine, descrizioni, ids_set):
                log(f"Ordine {ordine['progressivo']} non avanzato: stampa non "
                    f"riuscita, riprovo al prossimo giro.")
                return True
            self.cfg.set_ultimo_id(ordine["id"])
            self.stats["ultimo_ordine"] = ordine["progressivo"]

        return True

    def processa(self, ordine, descrizioni, ids_set=None):
        if not self.cfg.talloncini_attivi:
            return True
        if ordine["stampa_veloce"] and self.cfg.ignora_cassa_veloce:
            return True
        # Filtro cassa: vuoto = tutte; se la colonna manca non si filtra.
        filtro = (getattr(self.cfg, "cassa_filtro", "") or "").strip()
        if filtro and self._ha_cassa:
            grezzo = ordine["cassa"]
            valore = str(grezzo).strip() if grezzo is not None else ""
            if valore != filtro:
                return True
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
                    continue
                try:
                    stampa_talloncino(
                        self.cfg.modalita_stampa,
                        self.cfg.stampante,
                        r["d"],
                        ordine["progressivo"],
                        nome_sagra=getattr(self.cfg, "nome_sagra", ""),
                        data=ordine.get("giorno", "") if hasattr(ordine, "get") else "",
                    )
                except Exception:  # noqa: BLE001 - il pezzo fallito si riprende
                    log(traceback.format_exc())
                    log(f"Stampa fallita: {r['d']} (scontrino "
                        f"{ordine['progressivo']}), pezzo {indice}. Ordine non avanzato.")
                    self._ripresa = (ordine["id"], indice - 1)
                    return False
                self.stats["talloncini"] += 1
                log(f"Stampato talloncino: {r['d']} (scontrino {ordine['progressivo']})")

        self._ripresa = None
        return True