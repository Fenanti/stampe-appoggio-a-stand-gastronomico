"""Scheda Articoli: selezione degli articoli da spacchettare in talloncini."""
import customtkinter as ctk

from logger import log
from tema import PALETTE, REPARTO_LABEL

LOTTO_CHECK = 25


class SchedaArticoli:
    def _tab_articoli(self, tab):
        ctk.CTkLabel(tab, text="Articoli che generano talloncini multipli",
                     font=self._f("h1", size=16, weight="bold")).pack(anchor="w",
                                                                      pady=(6, 4))
        riga = ctk.CTkFrame(tab, fg_color="transparent")
        riga.pack(fill="x", pady=4)
        ctk.CTkLabel(riga, text="Reparto di appoggio:",
                     font=self._f("sottotitolo", size=11)).pack(side="left", padx=(0, 6))

        self.reparti = self.db.reparti_disponibili() or ["reparto3"]
        labels = [REPARTO_LABEL.get(r, r) for r in self.reparti]
        self.combo_reparto = ctk.CTkComboBox(riga, values=labels, width=140, height=30,
                                             font=self._f("chip", size=11),
                                             command=self._cambia_reparto)
        attuale = self.cfg.reparto_appoggio
        if attuale in self.reparti:
            self.combo_reparto.set(REPARTO_LABEL.get(attuale, attuale))
        self.combo_reparto.pack(side="left")

        self.lbl_conteggio = ctk.CTkLabel(riga, text="",
                                          font=self._f("h3", size=11, weight="bold"),
                                          text_color=PALETTE["green"])
        self.lbl_conteggio.pack(side="right")

        self.entry_filtro = ctk.CTkEntry(tab, placeholder_text="Filtra articoli...",
                                         height=30, font=self._f("chip", size=11))
        self.entry_filtro.pack(fill="x", pady=4)
        self.entry_filtro.bind("<KeyRelease>", lambda e: self._render_lista_articoli())

        self.scroll = ctk.CTkScrollableFrame(tab, fg_color=PALETTE["surface2"])
        self.scroll.pack(fill="both", expand=True, pady=2)

        self.btn_flag = ctk.CTkButton(tab, text="", height=30,
                                      fg_color=PALETTE["overlay"],
                                      hover_color=PALETTE["amber_deep"],
                                      text_color=PALETTE["paper"],
                                      font=self._f("chip", size=11),
                                      command=self.flagga_reparto)
        self.btn_flag.pack(fill="x", pady=2)
        ctk.CTkButton(tab, text="Salva articoli selezionati", height=32,
                      font=self._f("chip", size=11),
                      command=self.salva_cfg).pack(fill="x", pady=2)

        self._carica_articoli()
        self._aggiorna_testo_flag()
        self._aggiorna_conteggio()

    def _carica_articoli(self):
        self.articoli = []
        self.checks = {}
        self._sospendi_conteggio = True
        try:
            for a in self.db.query(
                    "SELECT id, descrizione FROM articoli ORDER BY descrizione"):
                var = ctk.BooleanVar(value=a["id"] in self.cfg.articoli_ids)
                var.trace_add("write", self._on_check_cambiato)
                self.checks[a["id"]] = (var, a["descrizione"])
                self.articoli.append((a["id"], a["descrizione"]))
        finally:
            self._sospendi_conteggio = False

    def _assicura_checkbox(self):
        if self._check_pronti or self._check_job is not None:
            return
        if self._check_widgets:
            self._check_pronti = True
            return
        self._check_coda = list(self.articoli)
        self._costruisci_check_lotto()

    def _costruisci_check_lotto(self):
        self._check_job = None
        for aid, desc in self._check_coda[:LOTTO_CHECK]:
            var, _ = self.checks[aid]
            self._check_widgets[aid] = ctk.CTkCheckBox(self.scroll, text=desc, variable=var)
        self._check_coda = self._check_coda[LOTTO_CHECK:]
        if self._check_coda:
            self._check_job = self.after(1, self._costruisci_check_lotto)
        else:
            self._check_pronti = True
            self._filtro_lista_precedente = None
            self._render_lista_articoli()

    def _render_lista_articoli(self):
        if not self._check_pronti:
            self._assicura_checkbox()
            return
        filtro = self.entry_filtro.get().strip().lower()
        if filtro == self._filtro_lista_precedente:
            return
        self._filtro_lista_precedente = filtro
        precedente = None
        for aid, desc in self.articoli:
            w = self._check_widgets.get(aid)
            if w is None:
                continue
            if filtro and filtro not in desc.lower():
                if w.winfo_manager():
                    w.pack_forget()
                continue
            if precedente is None:
                w.pack(anchor="w", pady=2)
            else:
                w.pack(anchor="w", pady=2, after=precedente)
            precedente = w

    def _on_check_cambiato(self, *_):
        if not self._sospendi_conteggio:
            self._aggiorna_conteggio()

    def _aggiorna_conteggio(self):
        n = sum(1 for v, _ in self.checks.values() if v.get())
        self.lbl_conteggio.configure(text=f"{n} selezionati")

    def _cambia_reparto(self, *_):
        self._aggiorna_testo_flag()
        self.cfg.set_reparto_appoggio(self.reparto_selezionato())
        self.cfg.save()

    def reparto_selezionato(self):
        lbl = self.combo_reparto.get()
        for rep in self.reparti:
            if REPARTO_LABEL.get(rep, rep) == lbl:
                return rep
        return self.cfg.reparto_appoggio

    def _aggiorna_testo_flag(self):
        lbl = self.combo_reparto.get()
        self.btn_flag.configure(text=f"Flagga tutti gli articoli con COPIA {lbl.upper()}")

    def flagga_reparto(self):
        rep = self.reparto_selezionato()
        try:
            # il suffisso del reparto puo' arrivare dall'INI: la colonna viene
            # validata sullo schema prima di finire nel SQL (colonna_copia)
            colonna = self.db.colonna_copia(rep)
            ids = {r["id"] for r in
                   self.db.query(f"SELECT id FROM articoli WHERE {colonna}")}
        except LookupError as err:
            log(f"Pre-selezione annullata: {err}")
            ids = set()
        except Exception as err:  # noqa: BLE001 - la GUI deve restare responsiva
            log(f"Errore query flagga_reparto: {err}")
            ids = set()
        self._sospendi_conteggio = True
        try:
            for aid, (var, _) in self.checks.items():
                var.set(aid in ids)
        finally:
            self._sospendi_conteggio = False
        self._aggiorna_conteggio()
        log(f"Pre-selezione applicata su copia_{rep}: {len(ids)} articoli")