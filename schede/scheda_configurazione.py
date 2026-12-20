"""Scheda Configurazione: stampante, modalita', interruttori, filtro cassa, fallback."""
import threading
import traceback

import customtkinter as ctk

from logger import log, set_attivo
from stampante import elenco_stampanti, stampa_talloncino
from tema import PALETTE

CASSE_TUTTE = "(tutte le casse)"


class SchedaConfigurazione:
    def _tab_configurazione(self, tab):
        ctk.CTkLabel(tab, text="Configurazione · stampante e servizio",
                     font=self._f("h1", size=16, weight="bold")).pack(anchor="w",
                                                                      pady=(6, 4))

        riga = ctk.CTkFrame(tab, fg_color="transparent")
        riga.pack(fill="x", pady=(0, 6))
        # L'elenco delle stampanti si legge in background (vedi _aggiorna_stampanti):
        # EnumPrinters con le stampanti di rete puo' bloccare per secondi.
        self._stampanti_in_corso = False
        self._casse_in_corso = False
        self.combo = ctk.CTkComboBox(riga, values=[self.cfg.stampante or "-"],
                                     width=200, height=32,
                                     font=self._f("chip", size=11),
                                     command=self._salva_stampante_live)
        if self.cfg.stampante:
            self.combo.set(self.cfg.stampante)
        self.combo.pack(side="left", padx=(0, 6))
        ctk.CTkButton(riga, text="Aggiorna elenco", width=96, height=32,
                      fg_color=PALETTE["overlay"], hover_color=PALETTE["amber_deep"],
                      text_color=PALETTE["paper"], font=self._f("chip", size=11),
                      command=self._aggiorna_stampanti).pack(side="left", padx=(0, 6))
        ctk.CTkButton(riga, text="Salva configurazione", width=140, height=32,
                      font=self._f("chip", size=11, weight="bold"),
                      command=self.salva_cfg).pack(side="left", padx=(0, 6))
        ctk.CTkButton(riga, text="Stampa talloncino di TEST", width=170, height=32,
                      fg_color=PALETTE["blue"], hover_color="#7ad4ff",
                      text_color=PALETTE["ink"],
                      font=self._f("chip", size=11, weight="bold"),
                      command=self.test_stampa).pack(side="left")

        riga2 = ctk.CTkFrame(tab, fg_color="transparent")
        riga2.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(riga2, text="Modalita':",
                     font=self._f("sottotitolo", size=11)).pack(side="left", padx=(0, 6))
        self.combo_mode = ctk.CTkComboBox(riga2, values=["driver", "raw"], width=110,
                                          height=30, font=self._f("chip", size=11),
                                          command=self._salva_mode_live)
        self.combo_mode.set(self.cfg.modalita_stampa)
        self.combo_mode.pack(side="left")
        ctk.CTkLabel(riga2,
                     text="driver = spooler Windows (taglio dal driver) · "
                          "raw = byte ESC/POS (taglio garantito)",
                     font=self._f("hint", size=10), text_color=PALETTE["muted"],
                     wraplength=380, justify="left").pack(side="left", padx=8)

        self.var_cassa_veloce = ctk.BooleanVar(value=self.cfg.ignora_cassa_veloce)
        ctk.CTkCheckBox(tab, text="Ignora ordini in CASSA VELOCE",
                        variable=self.var_cassa_veloce,
                        command=self._salva_cassa_live).pack(anchor="w", pady=4)

        # Interruttore talloncini + filtro cassa sulla stessa riga.
        riga_tall = ctk.CTkFrame(tab, fg_color="transparent")
        riga_tall.pack(fill="x", pady=4)
        self.var_talloncini = ctk.BooleanVar(value=self.cfg.talloncini_attivi)
        ctk.CTkCheckBox(riga_tall, text="Abilita stampa talloncini (uno per pezzo)",
                        variable=self.var_talloncini,
                        command=self._salva_talloncini_live).pack(side="left")
        ctk.CTkLabel(riga_tall, text="Cassa:",
                     font=self._f("sottotitolo", size=11)).pack(side="left", padx=(16, 6))
        self.combo_cassa = ctk.CTkComboBox(
            riga_tall,
            values=[CASSE_TUTTE] + ([self.cfg.cassa_filtro] if self.cfg.cassa_filtro else []),
                                           width=180, height=30,
                                           font=self._f("chip", size=11),
                                           command=self._salva_cassa_filtro_live)
        self.combo_cassa.set(self.cfg.cassa_filtro or CASSE_TUTTE)
        self.combo_cassa.pack(side="left")
        ctk.CTkButton(riga_tall, text="Aggiorna casse", width=110, height=30,
                      fg_color=PALETTE["overlay"], hover_color=PALETTE["amber_deep"],
                      text_color=PALETTE["paper"], font=self._f("chip", size=11),
                      command=self._aggiorna_casse).pack(side="left", padx=(6, 0))
        ctk.CTkLabel(tab, text="Disattivando, il demone intercetta gli ordini ma non "
                               "stampa. Il filtro cassa limita la stampa automatica agli "
                               "ordini di quella cassa; '(tutte le casse)' non filtra. "
                               "Default letto da sagra.ini (chiave cassa).",
                     font=self._f("hint", size=10), text_color=PALETTE["muted"],
                     wraplength=640, justify="left").pack(anchor="w", padx=(26, 0))

        self.var_log = ctk.BooleanVar(value=self.cfg.log_attivo)
        ctk.CTkCheckBox(tab, text="Produci il file di log (talloncini_daemon.log)",
                        variable=self.var_log,
                        command=self._salva_log_live).pack(anchor="w", pady=4)
        ctk.CTkLabel(tab, text="Disattivandolo si interrompe la scrittura su file: in "
                               "caso di problemi riattivalo prima di chiedere assistenza.",
                     font=self._f("hint", size=10), text_color=PALETTE["muted"],
                     wraplength=600, justify="left").pack(anchor="w", padx=(26, 0))

        riga_prezzi = ctk.CTkFrame(tab, fg_color="transparent")
        riga_prezzi.pack(fill="x", pady=6)
        ctk.CTkLabel(riga_prezzi, text="Fallback coperto (EUR):",
                     font=self._f("sottotitolo", size=11)).pack(side="left", padx=(0, 6))
        self.entry_importo_coperto = ctk.CTkEntry(riga_prezzi, width=70, height=30,
                                                  font=self._f("chip", size=11))
        self.entry_importo_coperto.insert(0, f"{self._importo_coperto_cfg:.2f}")
        self.entry_importo_coperto.pack(side="left", padx=(0, 10))
        ctk.CTkLabel(riga_prezzi, text="Fallback asporto (EUR):",
                     font=self._f("sottotitolo", size=11)).pack(side="left", padx=(0, 6))
        self.entry_importo_asporto = ctk.CTkEntry(riga_prezzi, width=70, height=30,
                                                  font=self._f("chip", size=11))
        self.entry_importo_asporto.insert(0, f"{self._importo_asporto_cfg:.2f}")
        self.entry_importo_asporto.pack(side="left", padx=(0, 6))
        ctk.CTkLabel(riga_prezzi,
                     text="Usati solo se la tabella 'configurazione' del gestionale "
                          "non riporta coperto e asporto.",
                     font=self._f("hint", size=10), text_color=PALETTE["muted"],
                     wraplength=300, justify="left").pack(side="left", padx=8)

        self._aggiorna_stampanti()
        self._aggiorna_casse()

    # ------------------------- filtro cassa -------------------------
    def _casse_disponibili(self):
        # SELECT DISTINCT su tutta la tabella ordini: connessione dei riepiloghi,
        # cosi' il worker di stampa non resta in coda dietro la scansione
        db = self.db_report
        reali = db.colonne_reali("ordini")
        if "cassa" not in reali:
            return []
        col = db.quot(reali["cassa"])
        try:
            righe = db.query(
                f"SELECT DISTINCT TRIM({col}) AS cassa FROM ordini "
                f"WHERE {col} IS NOT NULL AND TRIM({col}) <> '' ORDER BY 1")
            return [str(r["cassa"]) for r in righe]
        except Exception:  # noqa: BLE001 - l'elenco e' cosmetico
            log(traceback.format_exc())
            return []

    def _valori_cassa(self):
        casse = self._casse_disponibili()
        attuale = self.cfg.cassa_filtro
        if attuale and attuale not in casse:
            casse = [attuale] + casse
        return [CASSE_TUTTE] + casse

    def _aggiorna_casse(self):
        """Elenco casse in background: e' una scansione di tutti gli ordini."""
        if self._casse_in_corso:
            return
        self._casse_in_corso = True
        threading.Thread(target=self._casse_thread, daemon=True).start()

    def _casse_thread(self):
        try:
            valori = self._valori_cassa()
        except Exception:  # noqa: BLE001 - l'elenco e' cosmetico
            log(traceback.format_exc())
            valori = [CASSE_TUTTE]
        self.after(0, self._applica_casse, valori)

    def _applica_casse(self, valori):
        self._casse_in_corso = False
        self.combo_cassa.configure(values=valori)
        self.combo_cassa.set(self.cfg.cassa_filtro or CASSE_TUTTE)

    def _salva_cassa_filtro_live(self, scelta):
        valore = "" if scelta == CASSE_TUTTE else scelta.strip()
        self.cfg.set_cassa_filtro(valore)
        self.cfg.save()
        log(f"Filtro cassa: {valore or '(tutte le casse)'}")

    # ------------------------- resto invariato -------------------------
    def _salva_importo_coperto(self):
        try:
            valore = float(self.entry_importo_coperto.get().strip().replace(",", "."))
        except ValueError:
            self.entry_importo_coperto.delete(0, "end")
            self.entry_importo_coperto.insert(0, f"{self._importo_coperto_cfg:.2f}")
            return False
        if hasattr(self.cfg, "set_importo_coperto"):
            self.cfg.set_importo_coperto(valore)
        log(f"Fallback importo coperto salvato: EUR {valore:.2f}")
        return True

    def _salva_importo_asporto(self):
        try:
            valore = float(self.entry_importo_asporto.get().strip().replace(",", "."))
        except ValueError:
            self.entry_importo_asporto.delete(0, "end")
            self.entry_importo_asporto.insert(0, f"{self._importo_asporto_cfg:.2f}")
            return False
        if hasattr(self.cfg, "set_importo_asporto"):
            self.cfg.set_importo_asporto(valore)
        log(f"Fallback importo asporto salvato: EUR {valore:.2f}")
        return True

    def _aggiorna_stampanti(self):
        """Elenco stampanti in background: EnumPrinters puo' metterci secondi."""
        if self._stampanti_in_corso:
            return
        self._stampanti_in_corso = True
        threading.Thread(target=self._stampanti_thread, daemon=True).start()

    def _stampanti_thread(self):
        try:
            valori = elenco_stampanti() or ["-"]
        except Exception:  # noqa: BLE001 - l'elenco e' cosmetico
            log(traceback.format_exc())
            valori = ["-"]
        self.after(0, self._applica_stampanti, valori)

    def _applica_stampanti(self, valori):
        self._stampanti_in_corso = False
        self.combo.configure(values=valori)
        if self.cfg.stampante in valori:
            self.combo.set(self.cfg.stampante)

    def _salva_stampante_live(self, scelta):
        self.cfg.set_stampante(scelta)
        self.cfg.save()
        self._aggiorna_pillole()
        log(f"Stampante selezionata: {scelta}")

    def _salva_mode_live(self, scelta):
        self.cfg.set_modalita_stampa(scelta)
        self.cfg.save()
        self._aggiorna_pillole()
        log(f"Modalita' di stampa: {scelta}")

    def _salva_cassa_live(self):
        self.cfg.set_ignora_cassa_veloce(self.var_cassa_veloce.get())
        self.cfg.save()

    def _salva_talloncini_live(self):
        attivi = self.var_talloncini.get()
        self.cfg.set_talloncini_attivi(attivi)
        self.cfg.save()
        log(f"Stampa talloncini: {'abilitata' if attivi else 'disabilitata'}")

    def _salva_log_live(self):
        attivo = self.var_log.get()
        self.cfg.set_log_attivo(attivo)
        self.cfg.save()
        set_attivo(attivo)
        self._aggiorna_pillole()
        log(f"Produzione file di log: {'attiva' if attivo else 'disattiva'}")

    def test_stampa(self):
        stampante = self.combo.get()
        if not stampante or stampante == "-":
            log("Test stampa annullato: nessuna stampante selezionata.")
            return
        threading.Thread(target=self._test_stampa_thread,
                         args=(self.cfg.modalita_stampa, stampante), daemon=True).start()

    def _test_stampa_thread(self, modalita, stampante):
        try:
            stampa_talloncino(modalita, stampante, "TEST STAMPANTE", 0,
                              nome_sagra=getattr(self.cfg, "nome_sagra", ""))
            log(f"Stampa di test inviata a {stampante} [{modalita}]")
        except Exception:  # noqa: BLE001 - la GUI non deve morire
            log("Errore durante la stampa di test:")
            log(traceback.format_exc())