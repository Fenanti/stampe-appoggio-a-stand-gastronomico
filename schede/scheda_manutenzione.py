"""Scheda Manutenzione: sospesi e pulizia movimenti, con backup e doppi avvisi."""
import threading
import time
import traceback
from tkinter import messagebox

import customtkinter as ctk

from logger import is_attivo, log
from percorsi import SAGRA_DIR
from prestazioni import misura_chiusura
from tema import PALETTE
from sospesi_pickle import carica, scarica


class SchedaManutenzione:
    def _tab_manutenzione(self, tab):
        ctk.CTkLabel(tab, text="Manutenzione database",
                     font=self._f("h1", size=16, weight="bold")).pack(anchor="w",
                                                                      pady=(6, 2))
        ctk.CTkLabel(
            tab,
            text="Operazioni straordinarie sulla cassa. Leggere bene prima di "
                 "premere: sono azioni non reversibili.",
            font=self._f("sottotitolo", size=11), text_color=PALETTE["muted"],
            wraplength=640, justify="left").pack(anchor="w", pady=(0, 8))

        ctk.CTkLabel(tab, text="Ordini sospesi",
                     font=self._f("h3", size=11, weight="bold"),
                     text_color=PALETTE["amber"]).pack(anchor="w")
        riga_sospesi = ctk.CTkFrame(tab, fg_color="transparent")
        riga_sospesi.pack(fill="x", pady=(2, 2))
        self.btn_pulisci_sospesi = ctk.CTkButton(
            riga_sospesi, text="Svuota ordini sospesi", width=170, height=32,
            fg_color=PALETTE["red"], hover_color="#c0392b",
            text_color=PALETTE["paper"], font=self._f("btn12", size=12, weight="bold"),
            command=self._pulisci_sospesi_conferma)
        self.btn_pulisci_sospesi.pack(side="left", padx=(0, 8))
        self.lbl_sospesi = ctk.CTkLabel(
            riga_sospesi, text="conto in corso...",
            font=self._f("hint", size=10), text_color=PALETTE["muted"],
            wraplength=430, justify="left")
        self.lbl_sospesi.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(
            tab,
            text="Elimina gli ordini lasciati in sospeso dalla cassa e riporta il "
                 "loro progressivo a zero. Non tocca gli ordini gia' battuti.",
            font=self._f("hint", size=10), text_color=PALETTE["muted"],
            wraplength=600, justify="left").pack(anchor="w", padx=(2, 0))

        if self.cfg.funzioni_extra:
            ctk.CTkFrame(tab, height=2, fg_color=PALETTE["line"]).pack(fill="x", pady=(12, 8))

            ctk.CTkLabel(tab, text="Pulizia completa movimenti",
                         font=self._f("h3", size=11, weight="bold"),
                         text_color=PALETTE["red"]).pack(anchor="w")
            riga_pulizia = ctk.CTkFrame(tab, fg_color="transparent")
            riga_pulizia.pack(fill="x", pady=(2, 2))
            self.btn_pulisci_db = ctk.CTkButton(
                riga_pulizia, text="Pulisci database", width=170, height=32,
                fg_color=PALETTE["red"], hover_color="#c0392b",
                text_color=PALETTE["paper"], font=self._f("btn12", size=12, weight="bold"),
                command=self._pulisci_database)
            self.btn_pulisci_db.pack(side="left", padx=(0, 8))
            self.lbl_pulizia = ctk.CTkLabel(
                riga_pulizia, text="",
                font=self._f("hint", size=10), text_color=PALETTE["muted"],
                wraplength=430, justify="left")
            self.lbl_pulizia.pack(side="left", fill="x", expand=True)
            ctk.CTkLabel(
                tab,
                text="Cancella TUTTI i movimenti: ordini, righe, articoli venduti, "
                     "sospesi e totali per serata, azzerando i progressivi. Su SQLite "
                     "viene prima creato un backup automatico in C:\\sagra\\backups.",
                font=self._f("hint", size=10), text_color=PALETTE["muted"],
                wraplength=600, justify="left").pack(anchor="w", padx=(2, 0))

            self.var_anagrafiche = ctk.BooleanVar(value=False)
            ctk.CTkCheckBox(
                tab,
                text="Cancella anche le anagrafiche: articoli, tipologie e metodi "
                     "di pagamento",
                variable=self.var_anagrafiche,
                command=self._aggiorna_avviso_pulizia).pack(anchor="w", pady=(8, 2))
            self.lbl_avviso_pulizia = ctk.CTkLabel(
                tab, text="", font=self._f("hint", size=10),
                text_color=PALETTE["muted"], wraplength=600, justify="left")
            self.lbl_avviso_pulizia.pack(anchor="w", padx=(26, 0))
            self._aggiorna_avviso_pulizia()

            ctk.CTkFrame(tab, height=2, fg_color=PALETTE["line"]).pack(fill="x", pady=(10, 6))
            ctk.CTkLabel(tab, text="Diagnostica prestazioni",
                         font=self._f("h3", size=11, weight="bold"),
                         text_color=PALETTE["blue"]).pack(anchor="w")
            riga_misura = ctk.CTkFrame(tab, fg_color="transparent")
            riga_misura.pack(fill="x", pady=(2, 0))
            self.btn_misura_tempi = ctk.CTkButton(
                riga_misura, text="Misura tempi", width=170, height=32,
                font=self._f("btn12", size=12, weight="bold"),
                command=self._misura_tempi)
            self.btn_misura_tempi.pack(side="left", padx=(0, 8))
            self.btn_esporta_campione = ctk.CTkButton(
                riga_misura, text="Aggiorna campione", width=150, height=32,
                font=self._f("btn12", size=12, weight="bold"),
                command=self._esporta_campione_sospesi)
            self.btn_esporta_campione.pack(side="left", padx=(0, 8))
            self.btn_verifica_sospesi = ctk.CTkButton(
                riga_misura, text="Verifica sospesi", width=150, height=32,
                fg_color=PALETTE["overlay"], text_color=PALETTE["paper"],
                font=self._f("btn12", size=12, weight="bold"),
                command=self._verifica_sospesi)
            self.btn_verifica_sospesi.pack(side="left", padx=(0, 8))
            self.lbl_campione = ctk.CTkLabel(
                riga_misura, text="Campione e verifica del formato sospesi di GSG.",
                font=self._f("hint", size=10), text_color=PALETTE["muted"],
                wraplength=380, justify="left")
            self.lbl_campione.pack(side="left", fill="x", expand=True)
            self.lbl_misura = ctk.CTkLabel(
                riga_misura,
                text="Misura la scheda Chiusura sul periodo del filtro e scrive il "
                     "risultato nel log. Non modifica il database.",
                font=self._f("hint", size=10), text_color=PALETTE["muted"],
                wraplength=430, justify="left")
            self.lbl_misura.pack(side="left", fill="x", expand=True)
        else:
            self.var_anagrafiche = None
            self.lbl_avviso_pulizia = None
            self.btn_pulisci_db = None
            self.lbl_pulizia = None
            self.btn_misura_tempi = None
            self.lbl_misura = None

    def _aggiorna_avviso_pulizia(self):
        if self.var_anagrafiche.get():
            self.lbl_avviso_pulizia.configure(
                text="ATTENZIONE: senza anagrafiche la cassa resta senza listino "
                     "e senza metodi di pagamento, e vanno reimportati dal "
                     "gestionale prima di riaprire. Usa questa opzione solo su un "
                     "database di prova.",
                text_color=PALETTE["red"])
        else:
            self.lbl_avviso_pulizia.configure(
                text="Senza questa casella articoli, tipologie e metodi di "
                     "pagamento restano intatti: e' l'opzione consigliata per "
                     "iniziare una nuova stagione sullo stesso listino.",
                text_color=PALETTE["muted"])

    def _aggiorna_conteggio_sospesi(self):
        threading.Thread(target=self._conteggio_sospesi_thread, daemon=True).start()

    def _conteggio_sospesi_thread(self):
        try:
            n = self.db.conteggio_sospesi()
        except Exception:  # noqa: BLE001 - si mostra il messaggio, non il crash
            log(traceback.format_exc())
            n = None
        self.after(0, self._mostra_conteggio_sospesi, n)

    def _mostra_conteggio_sospesi(self, n):
        if n is None:
            self.lbl_sospesi.configure(
                text="Tabella sospesi non presente o non leggibile in questo database.",
                text_color=PALETTE["muted"])
            self.btn_pulisci_sospesi.configure(state="disabled")
            return
        self.btn_pulisci_sospesi.configure(state="normal")
        self.lbl_sospesi.configure(
            text=(f"Ordini sospesi presenti: {n}." if n
                  else "Nessun ordine sospeso: la tabella e' gia' pulita."),
            text_color=PALETTE["amber"] if n else PALETTE["muted"])

    def _pulisci_sospesi_conferma(self):
        """Richiede la password amministratore prima di svuotare i sospesi."""
        if not self._verifica_password_pulizia():
            return
        self._pulisci_sospesi()

    def _pulisci_sospesi_conferma(self):
        """Richiede la password amministratore prima di svuotare i sospesi."""
        if not self._verifica_password_pulizia():
            return
        self._pulisci_sospesi()

    def _pulisci_sospesi(self):
        if not messagebox.askyesno(
                "Svuota ordini sospesi",
                "Vuoi eliminare TUTTI gli ordini sospesi e riportare il loro "
                "progressivo a zero?\n\nL'operazione non e' reversibile."):
            return
        self.btn_pulisci_sospesi.configure(state="disabled", text="Pulizia...")
        threading.Thread(target=self._pulisci_sospesi_thread, daemon=True).start()

    def _pulisci_sospesi_thread(self):
        try:
            rimossi, azzerato = self.db.pulisci_sospesi()
            msg = (f"Eliminati {rimossi} ordini sospesi; progressivo azzerato."
                   if azzerato else
                   f"Eliminati {rimossi} ordini sospesi; progressivo gia' a zero.")
            livello = "ok"
        except LookupError:
            msg = "Tabella sospesi non presente in questo database."
            livello = "info"
        except Exception:  # noqa: BLE001 - la GUI non deve morire
            log(traceback.format_exc())
            msg = "Pulizia non riuscita: vedi il log."
            livello = "errore"
        self.after(0, self._esito_sospesi, msg, livello)

    def _esito_sospesi(self, msg, livello):
        self.btn_pulisci_sospesi.configure(state="normal",
                                           text="Svuota ordini sospesi")
        colore = {"ok": PALETTE["green"],
                  "errore": PALETTE["red"]}.get(livello, PALETTE["muted"])
        self.lbl_sospesi.configure(text=msg, text_color=colore)
        log(f"Sospesi: {msg}")

    def _verifica_password_pulizia(self) -> bool:
        """Gate prima della pulizia: True se si puo' procedere.

        Salta (True) se GSG non ha una password da verificare; altrimenti
        chiede l'input e confronta case-sensitive, come fa il gestionale.
        """
        attesa = self.db.pwd_amministratore()
        if not attesa:  # None (non recuperabile) o "" (non impostata): salta
            return True
        return self._chiedi_password(attesa)

    def _chiedi_password(self, attesa: str) -> bool:
        """Finestra modale con input mascherato; True se la password coincide."""
        esito = {"ok": False}
        win = ctk.CTkToplevel(self)
        win.title("Conferma password amministratore")
        win.resizable(False, False)
        win.transient(self)
        win.configure(fg_color=PALETTE["bg"])

        corpo = ctk.CTkFrame(win, fg_color="transparent")
        corpo.pack(fill="both", expand=True, padx=18, pady=14)
        ctk.CTkLabel(
            corpo, text="Pulizia database protetta da password",
            font=self._f("h1", size=14, weight="bold"),
            text_color=PALETTE["amber"]).pack(anchor="w", pady=(0, 6))
        ctk.CTkLabel(
            corpo, text="Inserisci la password amministratore di Gestione Stand "
                        "Gastronomico per procedere. L'operazione e' irreversibile.",
            font=self._f("sottotitolo", size=11), text_color=PALETTE["paper"],
            wraplength=360, justify="left").pack(anchor="w", pady=(0, 10))

        entry = ctk.CTkEntry(corpo, width=320, height=34, show="*",
                             placeholder_text="password",
                             font=self._f("chip", size=12))
        entry.pack(anchor="w", pady=(0, 6))
        lbl_errore = ctk.CTkLabel(corpo, text="", font=self._f("hint", size=10),
                                  text_color=PALETTE["red"], anchor="w")
        lbl_errore.pack(anchor="w")

        bottoni = ctk.CTkFrame(corpo, fg_color="transparent")
        bottoni.pack(fill="x", pady=(12, 0))

        def conferma(_e=None):
            if entry.get() == attesa:
                esito["ok"] = True
                log("Pulizia autorizzata con password amministratore.")
                win.destroy()
            else:
                log("Tentativo pulizia con password errata: bloccato.")
                lbl_errore.configure(text="Password non corretta.")
                entry.delete(0, "end")

        def annulla():
            log("Pulizia annullata alla richiesta password.")
            win.destroy()

        ctk.CTkButton(bottoni, text="Conferma", width=120, height=32,
                      fg_color=PALETTE["green"], text_color=PALETTE["ink"],
                      font=self._f("btn12", size=12, weight="bold"),
                      command=conferma).pack(side="right", padx=(8, 0))
        ctk.CTkButton(bottoni, text="Annulla", width=100, height=32,
                      fg_color=PALETTE["overlay"], text_color=PALETTE["paper"],
                      font=self._f("chip", size=11),
                      command=annulla).pack(side="right")

        entry.bind("<Return>", conferma)
        win.bind("<Escape>", lambda e: annulla())
        win.protocol("WM_DELETE_WINDOW", annulla)
        win.update_idletasks()
        x = self.winfo_rootx() + max(0, (self.winfo_width() - 420) // 2)
        y = self.winfo_rooty() + max(0, (self.winfo_height() - 200) // 2)
        win.geometry(f"420x220+{x}+{y}")
        entry.focus_set()
        win.after(80, win.grab_set)
        win.wait_window()
        return esito["ok"]

    def _pulisci_database(self):
        if not self._verifica_password_pulizia():
            return
        anagrafiche = self.var_anagrafiche.get()
        testo = ("Stai per cancellare TUTTI i movimenti del database:\n"
                 "ordini, righe, articoli venduti, sospesi e totali per serata.\n")
        if anagrafiche:
            testo += ("\nVerranno cancellate ANCHE le anagrafiche:\n"
                      "articoli, tipologie e metodi di pagamento.\n"
                      "La cassa restera' senza listino fino al prossimo import.\n")
        else:
            testo += ("\nRestano intatti: articoli, tipologie, metodi di "
                      "pagamento,\nconfigurazione del gestionale.\n")
        testo += "\nL'operazione NON e' reversibile. Continuare?"
        if not messagebox.askyesno("Pulisci database - avviso 1 di 2", testo):
            return

        backup_ok = False
        percorso_backup = ""
        if self.db.backend == "sqlite":
            cartella_backup = SAGRA_DIR / "backups"
            try:
                cartella_backup.mkdir(parents=True, exist_ok=True)
            except OSError as err:
                log(f"Cartella backup non creabile ({cartella_backup}): {err}")
            percorso_backup = str(
                cartella_backup / f"backup_movimenti_{time.strftime('%Y%m%d_%H%M%S')}.db")
            backup_ok = self.db.backup_sqlite_su(percorso_backup)

        if self.db.backend == "sqlite":
            testo2 = ("Ultimo avviso: conferma per procedere con la cancellazione.\n\n"
                      + (f"Backup automatico creato in:\n{percorso_backup}"
                         if backup_ok else
                         "ATTENZIONE: il backup automatico NON e' riuscito.\n"
                         "Procedere comunque senza copia di sicurezza?"))
        else:
            testo2 = ("Database PostgreSQL: nessun backup automatico disponibile.\n"
                      "Assicurati di avere un dump recente prima di procedere.\n\n"
                      "Confermi la cancellazione di tutti i movimenti?")
        if anagrafiche:
            testo2 += ("\n\nConfermi ANCHE la cancellazione di articoli, tipologie "
                       "e metodi di pagamento?")
        if not messagebox.askyesno("Pulisci database - avviso 2 di 2", testo2):
            return

        self.btn_pulisci_db.configure(state="disabled", text="Pulizia...")
        self.btn_pulisci_sospesi.configure(state="disabled")
        threading.Thread(target=self._pulisci_database_thread,
                         args=(anagrafiche, backup_ok, percorso_backup),
                         daemon=True).start()

    def _pulisci_database_thread(self, anagrafiche, backup_ok, percorso_backup):
        try:
            esiti = self.db.pulisci_movimenti(anagrafiche)
            self.cfg.set_ultimo_id(0)
            totale = sum(n for _, n in esiti)
            dettaglio = ", ".join(f"{t}: {n}" for t, n in esiti if n) or "nessuna riga"
            msg = f"Cancellati {totale} record ({dettaglio}). Progressivi azzerati."
            if anagrafiche:
                msg += " Anagrafiche azzerate: reimporta il listino dal gestionale."
            if backup_ok:
                msg += f" Backup: {percorso_backup}"
            livello = "ok"
        except Exception:  # noqa: BLE001 - la GUI non deve morire
            log(traceback.format_exc())
            msg = "Pulizia non riuscita: vedi il log."
            livello = "errore"
        self.after(0, self._esito_pulizia, msg, livello)

    def _esito_pulizia(self, msg, livello):
        if self.btn_pulisci_db is not None:
            self.btn_pulisci_db.configure(state="normal", text="Pulisci database")
        colore = PALETTE["green"] if livello == "ok" else PALETTE["red"]
        if self.lbl_pulizia is not None:
            self.lbl_pulizia.configure(text=msg, text_color=colore)
        log(f"Pulizia database: {msg}")
        self._aggiorna_conteggio_sospesi()

    def _esito_misura(self, msg, livello):
        if self.btn_misura_tempi is not None:
            self.btn_misura_tempi.configure(state="normal", text="Misura tempi")
        colore = {"ok": PALETTE["green"], "attenzione": PALETTE["amber"],
                  "errore": PALETTE["red"]}[livello]
        if self.lbl_misura is not None:
            self.lbl_misura.configure(text=msg, text_color=colore)
        log(f"Pulizia database: {msg}")
        self._aggiorna_conteggio_sospesi()

    def _misura_tempi(self):
        if not is_attivo():
            self.lbl_misura.configure(
                text="Il log e' disattivato: attivalo in Configurazione, altrimenti "
                     "i risultati non vengono salvati.",
                text_color=PALETTE["red"])
            return
        pattern, _, _, _ = self._pattern_filtro()
        self.btn_misura_tempi.configure(state="disabled", text="Misuro...")
        self.lbl_misura.configure(
            text="Misura in corso: con un database lento puo' richiedere qualche "
                 "minuto. Intanto la scheda Chiusura resta in attesa.",
            text_color=PALETTE["amber"])
        threading.Thread(target=self._misura_tempi_thread,
                         args=(pattern, self.per_giorno), daemon=True).start()

    def _misura_tempi_thread(self, pattern, per_giorno):
        try:
            # connessione dedicata ai riepiloghi e un caricamento alla volta:
            # il worker di stampa non viene toccato e i tempi non si sporcano
            with self._lock_report:
                esito = misura_chiusura(
                    self.db_report, pattern, per_giorno,
                    self._importo_coperto_cfg, self._importo_asporto_cfg)
            msg = (f"{esito['periodo']}: a freddo {esito['freddo_s']:.2f} s, "
                   f"in cache {esito['cache_s']:.2f} s ({esito['verdetto']}). "
                   "Dettagli nel log, righe [misura tempi].")
            livello = "ok" if esito["freddo_s"] < 5 else "attenzione"
        except Exception:  # noqa: BLE001 - la GUI non deve morire
            log(traceback.format_exc())
            msg = "Misura non riuscita: vedi il log."
            livello = "errore"
        self.after(0, self._esito_misura, msg, livello)

    def _esito_misura(self, msg, livello):
        if self.btn_misura_tempi is not None:
            self.btn_misura_tempi.configure(state="normal", text="Misura tempi")
        colore = {"ok": PALETTE["green"], "attenzione": PALETTE["amber"],
                  "errore": PALETTE["red"]}[livello]
        if self.lbl_misura is not None:
            self.lbl_misura.configure(text=msg, text_color=colore)

    def _esporta_campione_sospesi(self):
        self.btn_esporta_campione.configure(state="disabled", text="Esporto...")
        threading.Thread(target=self._esporta_campione_thread, daemon=True).start()

    def _esporta_campione_thread(self):
        try:
            righe = self.db.query("SELECT id, ordine FROM sospesi ORDER BY id LIMIT 1")
            if not righe:
                msg = ("Nessun ordine sospeso: creane uno in GSG con almeno "
                       "una riga, poi riprova.")
                colore = PALETTE["red"]
            else:
                blob = righe[0]["ordine"]
                testo = (blob.decode("ascii")
                         if isinstance(blob, (bytes, bytearray)) else str(blob)).strip()
                destino = SAGRA_DIR / "esempiosospeso.txt"
                destino.write_text(testo + "\n", encoding="utf-8")
                msg = f"Campione aggiornato in {destino} (sospeso id={righe[0]['id']})."
                colore = PALETTE["green"]
                log(f"Campione sospesi esportato: {destino}")
        except Exception:  # noqa: BLE001 - la GUI non deve morire
            log(traceback.format_exc())
            msg, colore = "Esportazione campione non riuscita: vedi il log.", PALETTE["red"]
        self.after(0, lambda: (
            self.btn_esporta_campione.configure(state="normal", text="Aggiorna campione"),
            self.lbl_campione.configure(text=msg, text_color=colore)))

    def _verifica_sospesi(self):
        self.btn_verifica_sospesi.configure(state="disabled", text="Verifico...")
        threading.Thread(target=self._verifica_sospesi_thread, daemon=True).start()

    def _verifica_sospesi_thread(self):
        try:
            righe = self.db.query("SELECT id, ordine FROM sospesi ORDER BY id")
            if not righe:
                msg, colore = "Nessun ordine sospeso da verificare.", PALETTE["muted"]
            else:
                quante = min(len(righe), 20)
                ok = 0
                for r in righe[:quante]:
                    obj = carica(r["ordine"])
                    riletti = carica(scarica(obj))
                    buono = (str(getattr(riletti, "cliente", ""))
                             == str(getattr(obj, "cliente", "")))
                    ok += buono
                    log(f"Verifica sospeso id={r['id']}: "
                        f"cliente={getattr(obj, 'cliente', '')!r}, "
                        f"righe={len(getattr(riletti, 'righe', []) or [])}, "
                        f"round-trip={'OK' if buono else 'FALLITO'}")
                msg = f"Verificati {quante} sospesi: {ok} round-trip OK. Dettagli nel log."
                colore = PALETTE["green"] if ok == quante else PALETTE["amber"]
        except Exception:  # noqa: BLE001 - la GUI non deve morire
            log(traceback.format_exc())
            msg, colore = "Verifica non riuscita: vedi il log.", PALETTE["red"]
        self.after(0, lambda: (
            self.btn_verifica_sospesi.configure(state="normal", text="Verifica sospesi"),
            self.lbl_campione.configure(text=msg, text_color=colore)))
