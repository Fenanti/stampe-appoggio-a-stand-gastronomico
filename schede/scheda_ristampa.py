"""Scheda Ristampa: ristampa per numero ordine e ultimi ordini cliccabili."""
import threading
import time
import traceback

import customtkinter as ctk

from logger import log
from ristampa import ristampa_ordine
from tema import COLORI_ESITO, PALETTE

ORDINI_RECENTI = 12


class SchedaRistampa:
    def _tab_ristampa(self, tab):
        ctk.CTkLabel(tab, text="Ristampa i talloncini di un ordine",
                     font=self._f("h1", size=16, weight="bold"),
                     text_color=PALETTE["paper"]).pack(anchor="w", pady=(6, 2))
        ctk.CTkLabel(
            tab,
            text='Il numero e\' quello stampato sul talloncino ("Scontrino n. ..."). '
                 "La ristampa non altera il flusso automatico degli ordini nuovi.",
            font=self._f("sottotitolo", size=11), text_color=PALETTE["muted"],
            wraplength=640, justify="left").pack(anchor="w", pady=(0, 6))

        riga = ctk.CTkFrame(tab, fg_color="transparent")
        riga.pack(fill="x", pady=4)
        self.entry_ristampa = ctk.CTkEntry(riga, width=140, height=36,
                                           placeholder_text="es. 12",
                                           font=self._f("ingresso", size=16, weight="bold"))
        self.entry_ristampa.pack(side="left", padx=(0, 8))
        self.entry_ristampa.bind("<Return>", lambda e: self.avvia_ristampa())
        self.btn_ristampa = ctk.CTkButton(riga, text="Ristampa talloncini", height=36,
                                          width=180,
                                          font=self._f("btn", size=13, weight="bold"),
                                          command=self.avvia_ristampa)
        self.btn_ristampa.pack(side="left")

        self.lbl_esito_ristampa = ctk.CTkLabel(
            tab, text="In attesa di un numero ordine.",
            font=self._f("esito", size=12, weight="bold"),
            text_color=PALETTE["muted"], wraplength=640, justify="left")
        self.lbl_esito_ristampa.pack(anchor="w", pady=4)

        riga_sagra = ctk.CTkFrame(tab, fg_color="transparent")
        riga_sagra.pack(fill="x", pady=(0, 6))
        ctk.CTkLabel(riga_sagra, text="Nome Sagra:",
                     font=self._f("sottotitolo", size=11)).pack(side="left", padx=(0, 6))
        self.entry_nome_sagra = ctk.CTkEntry(
            riga_sagra, width=260, height=30,
            placeholder_text="es. Sagra di San Martino",
            font=self._f("chip", size=11))
        self.entry_nome_sagra.insert(0, self.cfg.nome_sagra)
        self.entry_nome_sagra.pack(side="left", padx=(0, 6))
        self.entry_nome_sagra.bind("<Return>", self._salva_nome_sagra)
        self.entry_nome_sagra.bind("<FocusOut>", self._salva_nome_sagra)
        ctk.CTkLabel(riga_sagra,
                     text="Compare in testa a ogni talloncino; se resta vuoto "
                          "il talloncino non cambia.",
                     font=self._f("hint", size=10), text_color=PALETTE["muted"],
                     wraplength=300, justify="left").pack(side="left", padx=8)

        testa_ordini = ctk.CTkFrame(tab, fg_color="transparent")
        testa_ordini.pack(fill="x", pady=(2, 2))
        self._chip(testa_ordini, PALETTE["blue"], altezza=12).pack(side="left", padx=(0, 6))
        ctk.CTkLabel(testa_ordini, text="Ultimi ordini",
                     font=self._f("h3", size=11, weight="bold"),
                     text_color=PALETTE["blue"]).pack(side="left")
        self.lbl_ordini_conteggio = ctk.CTkLabel(
            testa_ordini, text="lettura in corso...",
            font=self._f("hint", size=10), text_color=PALETTE["muted"])
        self.lbl_ordini_conteggio.pack(side="left", padx=8)
        ctk.CTkButton(testa_ordini, text="Aggiorna", width=80, height=22,
                      corner_radius=6, fg_color=PALETTE["overlay"],
                      hover_color=PALETTE["amber_deep"], text_color=PALETTE["paper"],
                      font=self._f("mini", size=10),
                      command=self._carica_ordini_recenti).pack(side="right")

        self.chips = ctk.CTkScrollableFrame(tab, orientation="horizontal", height=52,
                                            fg_color=PALETTE["surface2"])
        self.chips.pack(fill="x", pady=(0, 4))

        ctk.CTkLabel(tab, text="Ultime ristampe:",
                     font=self._f("h3", size=11, weight="bold"),
                     text_color=PALETTE["amber"]).pack(anchor="w", pady=(2, 2))
        self.txt_storico = ctk.CTkTextbox(
            tab, font=self._f("mono11", family="Consolas", size=11))
        self.txt_storico.pack(fill="both", expand=True, pady=(0, 6))
        self.txt_storico.configure(state="disabled")

        self._carica_ordini_recenti()

    def _carica_ordini_recenti(self, *_):
        if self._ordini_in_corso:
            return
        self._ordini_in_corso = True
        threading.Thread(target=self._leggi_ordini_recenti, daemon=True).start()

    def _leggi_ordini_recenti(self):
        errore = None
        righe = []
        try:
            reali = self.db.colonne_reali("ordini")
            giorno = self._espressione_giorno("o")
            campi = [f"o.{self.db.col('ordini', 'progressivo')} AS progressivo",
                     f"{giorno} AS giorno"]
            if "totalepagato" in reali:
                campi.append(f"o.{self.db.col('ordini', 'totalePagato')} AS totale")
            ordine_id = self.db.col("ordini", "id")
            righe = self.db.query(
                f"SELECT {', '.join(campi)} FROM ordini o "
                f"ORDER BY o.{ordine_id} DESC LIMIT {ORDINI_RECENTI}")
        except Exception as err:  # noqa: BLE001 - l'errore va mostrato, non taciuto
            errore = str(err).strip().splitlines()[0] if str(err).strip() else repr(err)
            log("Lettura ultimi ordini non riuscita:")
            log(traceback.format_exc())
        self.after(0, self._mostra_ordini_recenti, righe, errore)

    def _mostra_ordini_recenti(self, righe, errore):
        self._ordini_in_corso = False
        origine = f"{self.db.backend.upper()} · {getattr(self.db, 'percorso', self.db.url)}"

        if errore:
            self.lbl_ordini_conteggio.configure(text="lettura non riuscita",
                                                text_color=PALETTE["red"])
            if self._ordini_firma == ("errore", errore):
                return
            self._ordini_firma = ("errore", errore)
            for w in self.chips.winfo_children():
                w.destroy()
            ctk.CTkLabel(self.chips, text=f"Errore: {errore[:110]}",
                         text_color=PALETTE["red"], font=self._f("chip", size=11),
                         wraplength=620, justify="left").pack(side="left", padx=8)
            return

        # sqlite3.Row itera sui valori, non sulle chiavi: il set delle chiavi
        # va estratto esplicitamente, altrimenti il test riesce solo su PostgreSQL.
        chiavi = set(righe[0].keys()) if righe else set()
        ha_totale = "totale" in chiavi

        firma = tuple((r["progressivo"], r["giorno"],
                       round(float(r["totale"] or 0), 2) if ha_totale else 0)
                      for r in righe)
        if firma == self._ordini_firma:
            return
        self._ordini_firma = firma

        for w in self.chips.winfo_children():
            w.destroy()

        if not righe:
            self.lbl_ordini_conteggio.configure(text=f"0 ordini · {origine}",
                                                text_color=PALETTE["amber"])
            ctk.CTkLabel(
                self.chips,
                text=f"Nessun ordine in questo database ({origine}). "
                     r"Se la cassa sta scrivendo altrove, correggi database_url "
                     r"in C:\sagra\sagra.ini e riavvia.",
                text_color=PALETTE["muted"], font=self._f("chip", size=11),
                wraplength=620, justify="left").pack(side="left", padx=8, pady=4)
            return

        self.lbl_ordini_conteggio.configure(
            text=f"{len(righe)} piu' recenti · {origine}",
            text_color=PALETTE["muted"])

        for r in righe:
            giorno = str(r["giorno"] or "")
            breve = f"{giorno[8:10]}/{giorno[5:7]}" if len(giorno) == 10 else giorno
            testo = f"n. {r['progressivo']} · {breve}"
            if ha_totale:
                testo += f" · €{float(r['totale'] or 0):.2f}"
            ctk.CTkButton(
                self.chips, text=testo, width=150, height=32,
                fg_color=PALETTE["overlay"], hover_color=PALETTE["amber_deep"],
                text_color=PALETTE["paper"], font=self._f("chip", size=11),
                command=lambda p=r["progressivo"]: self._scegli_ordine(p),
            ).pack(side="left", padx=3, pady=4)

    def _scegli_ordine(self, numero):
        self.entry_ristampa.delete(0, "end")
        self.entry_ristampa.insert(0, str(numero))
        self.entry_ristampa.focus_set()

    def _salva_nome_sagra(self, _evento=None):
        testo = self.entry_nome_sagra.get().strip()
        if testo == self.cfg.nome_sagra:
            return
        self.cfg.set_nome_sagra(testo)
        self.cfg.save()
        log(f"Nome sagra salvato: {testo or '(vuoto)'}")

    def avvia_ristampa(self):
        testo = self.entry_ristampa.get().strip()
        if not testo.isdigit():
            self._esito_ristampa("Inserisci un numero di ordine valido (solo cifre).", "errore")
            return
        numero = int(testo)
        self.btn_ristampa.configure(state="disabled", text="Ristampa in corso...")
        threading.Thread(target=self._ristampa_in_background, args=(numero,),
                         daemon=True).start()

    def _ristampa_in_background(self, numero):
        try:
            count, msg, livello = ristampa_ordine(self.cfg, numero)
        except Exception as err:  # noqa: BLE001 - la GUI non deve morire
            log(traceback.format_exc())
            count, msg, livello = 0, f"Errore in ristampa: {err}", "errore"
        self.after(0, self._esito_ristampa, msg, livello, count)

    def _esito_ristampa(self, msg, livello, count=0):
        self.lbl_esito_ristampa.configure(
            text=msg, text_color=COLORI_ESITO.get(livello, PALETTE["muted"]))
        self.btn_ristampa.configure(state="normal", text="Ristampa talloncini")
        if count:
            self.stats["talloncini"] += count
        self.txt_storico.configure(state="normal")
        self.txt_storico.insert("1.0", f"[{time.strftime('%H:%M:%S')}] {msg}\n")
        self.txt_storico.configure(state="disabled")