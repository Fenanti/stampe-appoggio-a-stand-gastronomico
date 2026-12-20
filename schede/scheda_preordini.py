"""Scheda Preordini: sync del listino e server della pagina web locale."""
import threading
from tkinter import messagebox
import traceback
import webbrowser

import customtkinter as ctk

from logger import log
from preordini import (CARTELLA, DB_WEB, PORTA_DEFAULT, ServerWeb, menu,
                       preordini_pendenti, prepara_cartella, sincronizza_articoli)
from tema import PALETTE
import importa_preordini


class SchedaPreordini:
    def _tab_preordini(self, tab):
        self._pre_server = ServerWeb(PORTA_DEFAULT)

        ctk.CTkLabel(tab, text="Preordini dal telefono",
                     font=self._f("h1", size=16, weight="bold")).pack(anchor="w", pady=(6, 2))
        ctk.CTkLabel(
            tab,
            text="Il listino viene copiato in un database separato: la pagina web "
                 "legge e scrive solo li', il gestionale non viene toccato. I "
                 "preordini salvati restano in attesa di essere importati in cassa.",
            font=self._f("hint", size=10), text_color=PALETTE["muted"],
            wraplength=640, justify="left").pack(anchor="w", pady=(0, 8))

        riga_sync = ctk.CTkFrame(tab, fg_color="transparent")
        riga_sync.pack(fill="x", pady=2)
        self.btn_sync_pre = ctk.CTkButton(
            riga_sync, text="Sincronizzazione", width=170, height=32,
            font=self._f("btn12", size=12, weight="bold"), command=self._sincronizza)
        self.btn_sync_pre.pack(side="left", padx=(0, 8))
        self.lbl_sync_pre = ctk.CTkLabel(
            riga_sync, text="Copia articoli e prezzi dal database ufficiale.",
            font=self._f("hint", size=10), text_color=PALETTE["muted"],
            wraplength=430, justify="left")
        self.lbl_sync_pre.pack(side="left", fill="x", expand=True)

        riga_web = ctk.CTkFrame(tab, fg_color="transparent")
        riga_web.pack(fill="x", pady=(8, 2))
        self.btn_web_pre = ctk.CTkButton(
            riga_web, text="Avvia pagina web", width=170, height=32,
            fg_color=PALETTE["green"], hover_color="#2ecc71",
            text_color=PALETTE["ink"], font=self._f("btn12", size=12, weight="bold"),
            command=self._toggle_web)
        self.btn_web_pre.pack(side="left", padx=(0, 8))
        self.btn_apri_pre = ctk.CTkButton(
            riga_web, text="Apri nel browser", width=140, height=32,
            fg_color=PALETTE["overlay"], text_color=PALETTE["paper"],
            font=self._f("chip", size=11), command=self._apri_browser)
        self.btn_apri_pre.pack(side="left", padx=(0, 8))
        self.lbl_web_pre = ctk.CTkLabel(
            riga_web, text="Server fermo.",
            font=self._f("hint", size=10), text_color=PALETTE["muted"],
            wraplength=380, justify="left")
        self.lbl_web_pre.pack(side="left", fill="x", expand=True)

        riga_imp = ctk.CTkFrame(tab, fg_color="transparent")
        riga_imp.pack(fill="x", pady=(8, 2))
        self.btn_import_pre = ctk.CTkButton(
            riga_imp, text="Importa in cassa", width=170, height=32,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_deep"],
            text_color=PALETTE["ink"], font=self._f("btn12", size=12, weight="bold"),
            command=self._importa_in_cassa)
        self.btn_import_pre.pack(side="left", padx=(0, 8))
        self.lbl_import_pre = ctk.CTkLabel(
            riga_imp, text="Crea gli ordini sospesi in GSG dai preordini in attesa.",
            font=self._f("hint", size=10), text_color=PALETTE["muted"],
            wraplength=430, justify="left")
        self.lbl_import_pre.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            tab, text=f"Cartella: {CARTELLA}   ·   Database: {DB_WEB.name}",
            font=self._f("hint", size=10), text_color=PALETTE["muted"],
            wraplength=640, justify="left").pack(anchor="w", pady=(2, 8))

        riga_auto = ctk.CTkFrame(tab, fg_color="transparent")
        riga_auto.pack(fill="x", pady=(8, 2))
        self.var_import_auto = ctk.BooleanVar(value=self.cfg.preordini_import_auto)
        ctk.CTkCheckBox(
            riga_auto, text="Import automatico in cassa",
            variable=self.var_import_auto,
            font=self._f("sottotitolo", size=11),
            command=self._toggle_import_auto).pack(side="left", padx=(0, 10))
        ctk.CTkLabel(riga_auto, text="ogni", font=self._f("hint", size=10),
                     text_color=PALETTE["muted"]).pack(side="left", padx=(0, 4))
        self.entry_intervallo = ctk.CTkEntry(riga_auto, width=50, height=28,
                                             font=self._f("chip", size=11))
        self.entry_intervallo.insert(0, str(self.cfg.preordini_import_intervallo))
        self.entry_intervallo.pack(side="left", padx=(0, 4))
        ctk.CTkLabel(riga_auto, text="secondi", font=self._f("hint", size=10),
                     text_color=PALETTE["muted"]).pack(side="left")
        self.entry_intervallo.bind("<Return>", self._applica_intervallo)
        self.entry_intervallo.bind("<FocusOut>", self._applica_intervallo)
        self.lbl_import_auto = ctk.CTkLabel(riga_auto, text="",
                                            font=self._f("hint", size=10),
                                            text_color=PALETTE["muted"])
        self.lbl_import_auto.pack(side="right")

        testa = ctk.CTkFrame(tab, fg_color="transparent")
        testa.pack(fill="x")
        self._chip(testa, PALETTE["amber"]).pack(side="left", padx=(0, 6))
        ctk.CTkLabel(testa, text="Preordini in attesa",
                     font=self._f("h3", size=11, weight="bold")).pack(side="left")
        ctk.CTkButton(testa, text="Aggiorna", width=80, height=22, corner_radius=6,
                      fg_color=PALETTE["overlay"], text_color=PALETTE["paper"],
                      font=self._f("mini", size=10),
                      command=self._carica_pendenti).pack(side="right")
        self.box_pendenti = ctk.CTkTextbox(
            tab, font=self._f("mono11", family="Consolas", size=11))
        self.box_pendenti.pack(fill="both", expand=True, pady=(4, 6))
        self.box_pendenti.configure(state="disabled")

        prepara_cartella()
        self._carica_pendenti()
        self.importatore_preordini = importa_preordini.ImportatoreAutomatico(
            self.db, self.cfg, on_esito=self._notifica_import)
        self.importatore_preordini.avvia()
        self._aggiorna_stato_auto()


    def _sincronizza(self):
        self.btn_sync_pre.configure(state="disabled", text="Sincronizzo...")
        threading.Thread(target=self._sincronizza_thread, daemon=True).start()

    def _sincronizza_thread(self):
        try:
            n, coperto, asporto = sincronizza_articoli(self.db)
            msg = (f"Sincronizzati {n} articoli · coperto EUR {coperto:.2f} · "
                   f"asporto EUR {asporto:.2f}")
            colore = PALETTE["green"]
        except Exception as err:  # noqa: BLE001 - la GUI non deve morire
            log(traceback.format_exc())
            msg, colore = f"Sincronizzazione non riuscita: {err}", PALETTE["red"]
        self.after(0, lambda: (self.btn_sync_pre.configure(
            state="normal", text="Sincronizzazione"),
            self.lbl_sync_pre.configure(text=msg, text_color=colore)))

    def _toggle_web(self):
        try:
            if self._pre_server.attivo:
                self._pre_server.ferma()
                self.btn_web_pre.configure(text="Avvia pagina web")
                self.lbl_web_pre.configure(text="Server fermo.",
                                           text_color=PALETTE["muted"])
            else:
                self._pre_server.avvia()
                url = f"http://localhost:{self._pre_server.porta}"
                self.btn_web_pre.configure(text="Ferma pagina web")
                self.lbl_web_pre.configure(
                    text=f"Attivo su {url} — dal telefono usa l'IP di questo PC "
                         f"({url.replace('localhost', 'IP-DEL-PC')}). Prima volta: "
                         "consenti Python nella rete privata quando Windows lo chiede.",
                    text_color=PALETTE["green"])
        except OSError as err:
            self.lbl_web_pre.configure(
                text=f"Porta occupata o non disponibile: {err}", text_color=PALETTE["red"])

    def _apri_browser(self):
        webbrowser.open(f"http://localhost:{self._pre_server.porta}")

    def _importa_in_cassa(self):
        if not messagebox.askyesno(
                "Importa in cassa",
                "I preordini in attesa diventano ordini sospesi di GSG, da "
                "riprendere e completare in cassa.\n\nContinuare?"):
            return
        self.btn_import_pre.configure(state="disabled", text="Importo...")
        threading.Thread(target=self._importa_thread, daemon=True).start()

    def _importa_thread(self):
        try:
            risultati, errori = importa_preordini.importa(self.db)
            ok = ", ".join(f"{c} -> sospeso {i}" for c, i in risultati) or "nessuno"
            msg = f"Importati: {ok}."
            if errori:
                msg += " Non riusciti: " + "; ".join(f"{c} ({e})" for c, e in errori)
            colore = PALETTE["green"] if not errori else PALETTE["amber"]
        except LookupError as err:
            msg, colore = str(err), PALETTE["red"]
        except Exception as err:  # noqa: BLE001 - la GUI non deve morire
            log(f"Import in cassa non riuscito: {err}")
            msg, colore = "Import non riuscito: vedi il log.", PALETTE["red"]
        self.after(0, lambda: (
            self.btn_import_pre.configure(state="normal", text="Importa in cassa"),
            self.lbl_import_pre.configure(text=msg, text_color=colore),
            self._carica_pendenti()))

    def _toggle_import_auto(self):
        attivo = self.var_import_auto.get()
        self.cfg.set_preordini_import_auto(attivo)
        self.cfg.save()
        if attivo:
            self._applica_intervallo()
            self.importatore_preordini.avvia()
        else:
            self.importatore_preordini.ferma()
        self._aggiorna_stato_auto()
        log(f"Import automatico preordini: {'attivo' if attivo else 'spento'}.")

    def _applica_intervallo(self, _evento=None):
        try:
            n = int(self.entry_intervallo.get().strip())
        except ValueError:
            n = None
        if n is None or not 10 <= n <= 3600:
            self.entry_intervallo.delete(0, "end")
            self.entry_intervallo.insert(0, str(self.cfg.preordini_import_intervallo))
            self.lbl_import_auto.configure(
                text="Intervallo non valido: usa 10-3600 secondi.",
                text_color=PALETTE["red"])
            return
        self.cfg.set_preordini_import_intervallo(n)
        self.cfg.save()
        self._aggiorna_stato_auto()

    def _aggiorna_stato_auto(self):
        if self.var_import_auto.get():
            testo = (f"Attivo: import ogni {self.cfg.preordini_import_intervallo} s."
                     if self.importatore_preordini.attivo else
                     "Previsto dall'ini: parte con la scheda.")
            colore = PALETTE["green"]
        else:
            testo, colore = "Import automatico spento.", PALETTE["muted"]
        self.lbl_import_auto.configure(text=testo, text_color=colore)

    def _notifica_import(self, risultati, errori):
        parti = []
        if risultati:
            parti.append("importati " + ", ".join(c for c, _ in risultati))
        if errori:
            parti.append("non riusciti " + ", ".join(c for c, _ in errori))
        messaggio = "Import automatico: " + "; ".join(parti)
        colore = PALETTE["green"] if not errori else PALETTE["amber"]
        self.after(0, lambda: (self._carica_pendenti(),
                               self.lbl_import_pre.configure(text=messaggio,
                                                             text_color=colore)))

    def _carica_pendenti(self):
        try:
            righe = preordini_pendenti()
            aggiornato = menu().get("aggiornato") or "mai"
        except Exception:  # noqa: BLE001 - db non ancora pronto
            righe, aggiornato = [], "mai"
        testo = (f"Listino sincronizzato: {aggiornato}\n"
                 f"Preordini in attesa: {len(righe)}\n\n")
        testo += "\n".join(
            f"{r['codice']}  {r['creato_il']}  {r['cliente'][:24]:<24} "
            f"EUR {r['totale']:>8.2f}" for r in righe) or "Nessun preordine salvato."
        self.box_pendenti.configure(state="normal")
        self.box_pendenti.delete("1.0", "end")
        self.box_pendenti.insert("1.0", testo)
        self.box_pendenti.configure(state="disabled")