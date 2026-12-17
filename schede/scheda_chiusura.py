"""Scheda Chiusura: giorni/serate, filtro, card, distinta e stampa totali."""
import threading
import traceback
from contextlib import suppress

import customtkinter as ctk

from chiusura import (
    SENZA_METODO,
    costruisci_layout_stampa,
    criteri_disponibili,
    fetch_dati_periodo,
    fetch_riepilogo_serate,
    prezzo_asporto_unitario,
    prezzo_coperto_unitario,
    svuota_cache,
    valori_distinti,
)
from configurazione import GIORNI_CHIUSURA_MAX, GIORNI_CHIUSURA_MIN
from logger import log
from stampante import stampa_testo
from tema import PALETTE

LOTTO_CARD = 8
TUTTI = "(tutte)"


class SchedaChiusura:
    def _tab_chiusura(self, tab):
        ctk.CTkLabel(tab, text="Riepilogo chiusura",
                     font=self._f("h1", size=16, weight="bold"),
                     text_color=PALETTE["paper"]).pack(anchor="w", pady=(4, 2))

        riga_criterio = ctk.CTkFrame(tab, fg_color="transparent")
        riga_criterio.pack(fill="x", pady=(0, 2))

        disponibili = criteri_disponibili(self.db)
        valori = ["Giorno"] if disponibili.get("giorno") else []
        if disponibili.get("serata"):
            valori.append("Serata")
        if not valori:
            valori = ["Giorno"]
        # l'ultima scelta dell'operatore (default: serata); se il database non
        # offre quel criterio si ripiega sul primo disponibile
        preferito = "Serata" if self.cfg.criterio_chiusura == "serata" else "Giorno"
        if preferito not in valori:
            preferito = valori[0]
        self.per_giorno = preferito == "Giorno"

        self.seg_criterio = ctk.CTkSegmentedButton(
            riga_criterio, values=valori, height=28,
            font=self._f("h3", size=11, weight="bold"),
            fg_color=PALETTE["surface2"], selected_color=PALETTE["amber_deep"],
            selected_hover_color=PALETTE["amber_deep_hi"],
            unselected_color=PALETTE["surface2"],
            unselected_hover_color=PALETTE["overlay"],
            text_color=PALETTE["paper"], command=self._cambia_criterio)
        self.seg_criterio.set("Giorno" if self.per_giorno else "Serata")
        self.seg_criterio.pack(side="left", padx=(0, 10))

        ctk.CTkLabel(
            riga_criterio,
            text="Giorno = data reale dell'ordine · Serata = sessione di cassa "
                 "del gestionale (accorpa piu' giorni se non chiusa)",
            font=self._f("hint", size=10), text_color=PALETTE["muted"],
            wraplength=470, justify="left").pack(side="left", fill="x", expand=True)

        riga_ctrl = ctk.CTkFrame(tab, fg_color="transparent")
        riga_ctrl.pack(fill="x", pady=4)
        self.btn_carica_chiusura = ctk.CTkButton(
            riga_ctrl, text="Aggiorna", width=110, height=32,
            font=self._f("btn12", size=12, weight="bold"), command=self._carica_chiusura)
        self.btn_carica_chiusura.pack(side="left", padx=(0, 8))
        ctk.CTkLabel(riga_ctrl, text="Filtra:",
                     font=self._f("sottotitolo", size=11)).pack(side="left", padx=(0, 4))

        self.entry_giorno = ctk.CTkEntry(riga_ctrl, width=40, height=32,
                                         placeholder_text="GG",
                                         font=self._f("chip", size=11))
        self.entry_giorno.pack(side="left", padx=2)
        self.entry_mese = ctk.CTkEntry(riga_ctrl, width=40, height=32,
                                       placeholder_text="MM",
                                       font=self._f("chip", size=11))
        self.entry_mese.insert(0, self.filter_mese)
        self.entry_mese.pack(side="left", padx=2)
        self.entry_anno = ctk.CTkEntry(riga_ctrl, width=60, height=32,
                                       placeholder_text="AAAA",
                                       font=self._f("chip", size=11))
        self.entry_anno.insert(0, self.filter_anno)
        self.entry_anno.pack(side="left", padx=2)

        for entry in (self.entry_giorno, self.entry_mese, self.entry_anno):
            entry.bind("<KeyRelease>", lambda e: self._filtra_chiusura())
            entry.bind("<Down>", lambda e: self._scorri_serata(1))
            entry.bind("<Up>", lambda e: self._scorri_serata(-1))

        for etichetta, colonna, nome_attr in (
                ("Cassa:", "cassa", "combo_filtro_cassa"),
                ("Area:", "area", "combo_filtro_area")):
            ctk.CTkLabel(riga_ctrl, text=etichetta,
                         font=self._f("sottotitolo", size=11)).pack(
                side="left", padx=(10, 4))
            combo = ctk.CTkComboBox(
                riga_ctrl, values=[TUTTI] + valori_distinti(self.db, colonna),
                width=130, height=32, font=self._f("chip", size=11),
                command=lambda _v: self._cambia_filtro_db())
            combo.set(TUTTI)
            combo.pack(side="left")
            setattr(self, nome_attr, combo)

        self.btn_stampa_chiusura = ctk.CTkButton(
            riga_ctrl, text="Stampa Totali", width=120, height=32,
            fg_color=PALETTE["green"], hover_color="#2ecc71",
            text_color=PALETTE["ink"], font=self._f("btn12", size=12, weight="bold"),
            command=self._stampa_chiusura)
        self.btn_stampa_chiusura.pack(side="right")

        riga_mostra = ctk.CTkFrame(tab, fg_color="transparent")
        riga_mostra.pack(fill="x", pady=(0, 2))
        ctk.CTkLabel(riga_mostra, text="Mostra:",
                     font=self._f("sottotitolo", size=11)).pack(side="left",
                                                                padx=(0, 4))
        self.entry_n_giorni = ctk.CTkEntry(riga_mostra, width=40, height=32,
                                           font=self._f("chip", size=11))
        self.entry_n_giorni.insert(0, str(self.cfg.giorni_chiusura))
        self.entry_n_giorni.pack(side="left", padx=2)
        self.lbl_unita_giorni = ctk.CTkLabel(
            riga_mostra, text="giorni" if self.per_giorno else "serate",
            font=self._f("sottotitolo", size=11))
        self.lbl_unita_giorni.pack(side="left", padx=(2, 0))
        self.entry_n_giorni.bind("<Return>", self._applica_n_giorni)
        self.entry_n_giorni.bind("<FocusOut>", self._applica_n_giorni)

        self.lbl_stato_chiusura = ctk.CTkLabel(
            tab, text="Caricamento automatico in corso...",
            font=self._f("hint", size=10), text_color=PALETTE["muted"])
        self.lbl_stato_chiusura.pack(anchor="w", padx=4)

        colonne = ctk.CTkFrame(tab, fg_color="transparent")
        colonne.pack(fill="both", expand=True, pady=4)
        colonne.columnconfigure(0, weight=1)
        colonne.columnconfigure(1, weight=1)
        colonne.rowconfigure(0, weight=1)

        frame_serate = ctk.CTkFrame(colonne)
        frame_serate.grid(row=0, column=0, sticky="nsew", padx=(0, 3))
        testa = ctk.CTkFrame(frame_serate, fg_color="transparent")
        testa.pack(fill="x", padx=8, pady=(6, 3))
        self._chip(testa, PALETTE["blue"]).pack(side="left", padx=(0, 6))
        self.lbl_titolo_serate = ctk.CTkLabel(
            testa, text="Riepilogo Giorni" if self.per_giorno else "Riepilogo Serate",
            font=self._f("h2", size=12, weight="bold"))
        self.lbl_titolo_serate.pack(side="left")
        self.scroll_serate = ctk.CTkScrollableFrame(frame_serate)
        self.scroll_serate.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.container_serate = ctk.CTkFrame(self.scroll_serate, fg_color="transparent")
        self.container_serate.pack(fill="x")

        frame_dist = ctk.CTkFrame(colonne)
        frame_dist.grid(row=0, column=1, sticky="nsew", padx=(3, 0))
        testa2 = ctk.CTkFrame(frame_dist, fg_color="transparent")
        testa2.pack(fill="x", padx=8, pady=(6, 3))
        self._chip(testa2, PALETTE["amber"]).pack(side="left", padx=(0, 6))
        ctk.CTkLabel(testa2, text="Distinta Articoli (EUR)",
                     font=self._f("h2", size=12, weight="bold")).pack(side="left")
        self.lbl_periodo = ctk.CTkLabel(frame_dist, text="Periodo: nessuno",
                                        font=self._f("hint", size=10),
                                        text_color=PALETTE["muted"])
        self.lbl_periodo.pack(anchor="w", padx=8)
        self.scroll_distinta = ctk.CTkScrollableFrame(frame_dist)
        self.scroll_distinta.pack(fill="both", expand=True, padx=6, pady=(3, 6))
        self.container_distinta = ctk.CTkFrame(self.scroll_distinta, fg_color="transparent")
        self.container_distinta.pack(fill="x")

    def _valore_filtro(self, combo) -> str:
        scelta = combo.get().strip()
        return "" if scelta in (TUTTI, "") else scelta

    def _firma_filtri(self) -> tuple:
        return (self._valore_filtro(self.combo_filtro_cassa),
                self._valore_filtro(self.combo_filtro_area))

    def _cambia_filtro_db(self, _valore=None):
        self._carica_chiusura()

    def _cambia_criterio(self, valore):
        self.per_giorno = valore == "Giorno"
        self.lbl_titolo_serate.configure(
            text="Riepilogo Giorni" if self.per_giorno else "Riepilogo Serate")
        self.lbl_unita_giorni.configure(text="giorni" if self.per_giorno else "serate")
        # la scelta resta anche alla prossima apertura del programma
        self.cfg.set_criterio_chiusura("giorno" if self.per_giorno else "serata")
        self.cfg.save()
        self._carica_chiusura(automatico=True)

    def _applica_n_giorni(self, _evento=None):
        """Conferma (Invio o uscita dalla casella) del numero di giorni da mostrare."""
        testo = self.entry_n_giorni.get().strip()
        attuale = self.cfg.giorni_chiusura
        try:
            n = int(testo)
        except ValueError:
            n = None
        if n is None or not GIORNI_CHIUSURA_MIN <= n <= GIORNI_CHIUSURA_MAX:
            # valore non valido: si torna a quello in uso
            self.entry_n_giorni.delete(0, "end")
            self.entry_n_giorni.insert(0, str(attuale))
            if testo:
                self.lbl_stato_chiusura.configure(
                    text=f"Inserisci un numero da {GIORNI_CHIUSURA_MIN} a "
                         f"{GIORNI_CHIUSURA_MAX}",
                    text_color=PALETTE["amber"])
            return
        if n == attuale:
            return
        self.cfg.set_giorni_chiusura(n)
        self.cfg.save()
        self._carica_chiusura()

    def _carica_chiusura(self, automatico=False):
        if not automatico:
            svuota_cache()  # "Aggiorna" a mano: ricalcola davvero, niente cache
        self.btn_carica_chiusura.configure(state="disabled", text="Caricamento...")
        threading.Thread(target=self._carica_chiusura_thread,
                         args=(automatico, self.per_giorno, self._firma_filtri()),
                         daemon=True).start()

    def _carica_chiusura_thread(self, automatico=False, per_giorno=True,
                                 filtri=("", "")):
        try:
            self.riepilogo_serate = fetch_riepilogo_serate(
                self.db_report, per_giorno, limite=self.cfg.giorni_chiusura,
                cassa=filtri[0], area=filtri[1])
            if automatico:
                self.after(0, self._allinea_serata_recente)
            self.after(0, self._render_serate)
            etichetta = "giorni" if per_giorno else "serate"
            messaggio = f"Caricati {len(self.riepilogo_serate)} {etichetta}"
            if automatico and self.riepilogo_serate:
                messaggio += " · filtro sul piu' recente"
            self.after(0, lambda m=messaggio: self.lbl_stato_chiusura.configure(
                text=m, text_color=PALETTE["green"]))
        except Exception:  # noqa: BLE001 - la GUI non deve morire
            log(traceback.format_exc())
            self.after(0, lambda: self.lbl_stato_chiusura.configure(
                text="Errore caricamento: vedi il log", text_color=PALETTE["red"]))
        finally:
            self.after(0, lambda: self.btn_carica_chiusura.configure(
                state="normal", text="Aggiorna"))
        self.after(0, self._filtra_chiusura)

    def _allinea_serata_recente(self):
        if self.riepilogo_serate:
            self._imposta_filtro(self.riepilogo_serate[0].data_serata)

    def _imposta_filtro(self, data) -> bool:
        parti = str(data).split("-")
        if len(parti) != 3 or not all(p.isdigit() for p in parti):
            return False
        anno, mese, giorno = parti
        for entry, valore in ((self.entry_anno, anno), (self.entry_mese, mese),
                              (self.entry_giorno, giorno)):
            entry.delete(0, "end")
            entry.insert(0, valore)
        return True

    def _serata_attiva(self) -> str:
        giorno = self.entry_giorno.get().strip().zfill(2)
        mese = self.entry_mese.get().strip().zfill(2)
        anno = self.entry_anno.get().strip()
        return f"{anno}-{mese}-{giorno}" if anno and mese and giorno else ""

    def _seleziona_serata(self, data):
        if not self._imposta_filtro(data):
            return
        if self._filtro_job is not None:
            self.after_cancel(self._filtro_job)
            self._filtro_job = None
        self._filtra_chiusura_adesso()

    def _scorri_serata(self, delta):
        if not self.riepilogo_serate:
            return "break"
        date = [s.data_serata for s in self.riepilogo_serate]
        attiva = self._serata_attiva()
        pos = date.index(attiva) if attiva in date else (0 if delta > 0 else len(date) - 1)
        pos = max(0, min(len(date) - 1, pos + delta))
        self._seleziona_serata(date[pos])
        return "break"

    def _filtra_chiusura(self):
        if self._filtro_job is not None:
            self.after_cancel(self._filtro_job)
        self._filtro_job = self.after(200, self._filtra_chiusura_adesso)

    def _pattern_filtro(self):
        giorno = self.entry_giorno.get().strip().zfill(2)
        mese = self.entry_mese.get().strip().zfill(2)
        anno = self.entry_anno.get().strip()
        if anno and mese and giorno:
            pattern = f"{anno}-{mese}-{giorno}"
        elif anno and mese:
            pattern = f"{anno}-{mese}"
        elif anno:
            pattern = anno
        else:
            pattern = ""
        return pattern, anno, mese, giorno

    def _filtra_chiusura_adesso(self):
        self._filtro_job = None
        pattern, anno, mese, giorno = self._pattern_filtro()
        self.filter_giorno = giorno if giorno else ""
        self.filter_mese = mese if mese else ""
        self.filter_anno = anno

        self._aggiorna_selezione_card()
        self.lbl_periodo.configure(text=f"Periodo: {pattern or 'Tutti'} · carico...")
        self._filtro_token += 1
        threading.Thread(target=self._carica_dati_thread,
                         args=(pattern, self._filtro_token, self.per_giorno,
                               self._firma_filtri()),
                         daemon=True).start()

    def _carica_dati_thread(self, pattern, token, per_giorno, filtri=("", "")):
        # un caricamento alla volta: se nel frattempo l'operatore ha cambiato
        # filtro, la richiesta rimasta in coda e' superata e non va eseguita
        with self._lock_report:
            if token != self._filtro_token:
                return
            try:
                dati = fetch_dati_periodo(
                    self.db_report, pattern, per_giorno,
                    importo_coperto_cfg=self._importo_coperto_cfg,
                    importo_asporto_cfg=self._importo_asporto_cfg,
                    cassa=filtri[0], area=filtri[1])
            except Exception:  # noqa: BLE001 - la GUI non deve morire
                log(traceback.format_exc())
                return
        self.after(0, self._applica_dati, dati, token, pattern, filtri)

    def _applica_dati(self, dati, token, pattern="", filtri=("", "")):
        if token != self._filtro_token:
            return
        self.dati_periodo = dati
        self._pattern_dati = pattern
        self._firma_dati = filtri
        self.lbl_periodo.configure(
            text=f"Periodo: {pattern or 'Tutti'} · {len(dati.articoli)} articoli")
        self._render_distinta()

    # ------------------------- card giornate -------------------------
    def _render_serate(self):
        firma = tuple((s.data_serata, s.numero_ordini, round(s.totale_incasso, 2))
                      for s in self.riepilogo_serate)
        if firma == self._firma_card:
            self._aggiorna_selezione_card()
            return
        self._firma_card = firma
        self._card_gen += 1
        if self._card_job is not None:
            self.after_cancel(self._card_job)
            self._card_job = None
        for w in self.container_serate.winfo_children():
            w.destroy()
        self._card = {}
        self._card_attiva = None
        if not self.riepilogo_serate:
            ctk.CTkLabel(self.container_serate, text="Nessun movimento nel database.",
                         text_color=PALETTE["muted"],
                         font=self._f("corpo", size=12)).pack(pady=20)
            return
        self._card_coda = list(self.riepilogo_serate)
        self._costruisci_card_lotto(self._card_gen)

    def _costruisci_card_lotto(self, gen):
        if gen != self._card_gen:
            return
        self._card_job = None
        attiva = self._serata_attiva()
        for s in self._card_coda[:LOTTO_CARD]:
            self._costruisci_card(s, s.data_serata == attiva)
        self._card_coda = self._card_coda[LOTTO_CARD:]
        if self._card_coda:
            self._card_job = self.after(1, lambda: self._costruisci_card_lotto(gen))
        else:
            self._card_attiva = attiva

    def _costruisci_card(self, s, sel):
        data = s.data_serata
        card = ctk.CTkFrame(self.container_serate, fg_color=PALETTE["surface2"],
                            corner_radius=8, border_width=1,
                            border_color=PALETTE["line"])
        card.pack(fill="x", padx=5, pady=4)
        interno = ctk.CTkFrame(card, fg_color="transparent")
        interno.pack(fill="x", padx=10, pady=8)
        testa = ctk.CTkFrame(interno, fg_color="transparent")
        testa.pack(fill="x")
        tacca = self._chip(testa, PALETTE["blue"], larghezza=4, altezza=14)
        tacca.pack(side="left", padx=(0, 6))
        lbl_data = ctk.CTkLabel(testa, text=data, font=self._f("card", size=13),
                                text_color=PALETTE["paper"])
        lbl_data.pack(side="left")
        badge = ctk.CTkLabel(testa, text="ATTIVA", corner_radius=6,
                             fg_color=PALETTE["amber"], text_color=PALETTE["ink"],
                             font=self._f("badge", size=9, weight="bold"),
                             width=46, height=16)
        lbl_ordini = ctk.CTkLabel(interno, text=f"Ordini: {s.numero_ordini}",
                                  text_color=PALETTE["muted"],
                                  font=self._f("sottotitolo", size=11))
        lbl_ordini.pack(anchor="w", pady=(2, 0))
        lbl_totale = ctk.CTkLabel(interno, text=f"€ {s.totale_incasso:.2f}",
                                  font=self._f("card_tot", size=16, weight="bold"),
                                  text_color=PALETTE["green"])
        lbl_totale.pack(anchor="w")

        r = {"card": card, "tacca": tacca, "data": lbl_data, "ordini": lbl_ordini,
             "totale": lbl_totale, "badge": badge, "fg": None,
             "base": PALETTE["surface2"], "hover": PALETTE["overlay"]}
        self._card[data] = r

        for w in (card, interno, testa, tacca, lbl_data, badge, lbl_ordini, lbl_totale):
            w.bind("<Button-1>", lambda e, d=data: self._seleziona_serata(d))
            with suppress(Exception):
                w.configure(cursor="hand2")

        def entra(_e=None, d=data):
            rif = self._card.get(d)
            if rif and rif["fg"] != rif["hover"]:
                rif["fg"] = rif["hover"]
                rif["card"].configure(fg_color=rif["hover"])

        def esce(_e=None, d=data):
            rif = self._card.get(d)
            if not rif:
                return
            c = rif["card"]
            x, y = self.winfo_pointerxy()
            cx, cy = c.winfo_rootx(), c.winfo_rooty()
            if cx <= x < cx + c.winfo_width() and cy <= y < cy + c.winfo_height():
                return
            if rif["fg"] != rif["base"]:
                rif["fg"] = rif["base"]
                c.configure(fg_color=rif["base"])

        card.bind("<Enter>", entra)
        card.bind("<Leave>", esce)
        self._stile_card(data, sel)

    def _stile_card(self, data, sel):
        r = self._card.get(data)
        if not r:
            return
        r["base"] = PALETTE["amber_deep"] if sel else PALETTE["surface2"]
        r["hover"] = PALETTE["amber_deep_hi"] if sel else PALETTE["overlay"]
        r["fg"] = r["base"]
        r["card"].configure(fg_color=r["base"], border_width=2 if sel else 1,
                            border_color=PALETTE["amber"] if sel else PALETTE["line"])
        r["tacca"].configure(fg_color=PALETTE["amber"] if sel else PALETTE["blue"])
        r["data"].configure(font=self._f("card_sel" if sel else "card", size=13,
                                         weight="bold" if sel else "normal"))
        r["ordini"].configure(text_color=PALETTE["paper"] if sel else PALETTE["muted"])
        r["totale"].configure(text_color=PALETTE["paper"] if sel else PALETTE["green"])
        if sel:
            if not r["badge"].winfo_manager():
                r["badge"].pack(side="right")
        elif r["badge"].winfo_manager():
            r["badge"].pack_forget()

    def _aggiorna_selezione_card(self):
        nuova = self._serata_attiva()
        if nuova == self._card_attiva:
            return
        vecchia = self._card_attiva
        self._card_attiva = nuova
        if vecchia in self._card:
            self._stile_card(vecchia, False)
        if nuova in self._card:
            self._stile_card(nuova, True)

    # ------------------------- distinta -------------------------
    def _render_distinta(self):
        d = self.dati_periodo
        firma = (tuple((a.descrizione, a.quantita_totale, round(a.totale, 2), a.categoria)
                       for a in d.articoli),
                 d.coperti, round(d.importo_coperti, 2),
                 d.ordini_asporto, round(d.importo_asporto, 2),
                 round(d.cauzioni, 2), round(d.totale, 2),
                 d.ordini_omaggio, tuple(d.pagamenti))
        if firma == self._firma_distinta:
            return
        self._firma_distinta = firma
        for w in self.container_distinta.winfo_children():
            w.destroy()
        try:
            self._disegna_distinta()
        except Exception:  # noqa: BLE001 - un errore di disegno va visto
            log(traceback.format_exc())
            ctk.CTkLabel(self.container_distinta,
                         text="Errore nel disegno della distinta: dettagli nel log.",
                         text_color=PALETTE["red"], font=self._f("chip", size=11),
                         wraplength=250, justify="left").pack(anchor="w", padx=6, pady=10)

    def _disegna_distinta(self):
        mono = self._f("mono12", family="Consolas", size=12)
        mono11 = self._f("mono11", family="Consolas", size=11)
        mono_tot = self._f("mono12b", family="Consolas", size=12, weight="bold")
        d = self.dati_periodo

        if not d.articoli:
            ctk.CTkLabel(self.container_distinta,
                         text="Nessun articolo in questo periodo.",
                         text_color=PALETTE["muted"],
                         font=self._f("corpo", size=12)).pack(anchor="w", padx=6,
                                                              pady=(16, 2))
            ctk.CTkLabel(self.container_distinta,
                         text="Scegli un giorno dall'elenco a sinistra, oppure allarga "
                              "il filtro lasciando vuoto il campo GG.",
                         text_color=PALETTE["muted"], font=self._f("hint", size=10),
                         wraplength=250, justify="left").pack(anchor="w", padx=6)
            return

        ctk.CTkLabel(self.container_distinta,
                     text=f"{'DESCRIZIONE':<20}{'QTA':>4}{'TOT':>9}",
                     font=mono11, text_color=PALETTE["muted"],
                     anchor="w").pack(fill="x", padx=6, pady=(4, 2))

        categoria = None
        subtotale = 0.0
        totale_distinta = 0.0
        pezzi = 0
        righe_cat = []

        def _chiudi_categoria():
            if righe_cat:
                ctk.CTkLabel(
                    self.container_distinta, text="\n".join(righe_cat),
                    font=mono, text_color=PALETTE["paper"],
                    anchor="w", justify="left",
                ).pack(fill="x", padx=6, pady=1)
                righe_cat.clear()
            if categoria is not None:
                ctk.CTkLabel(self.container_distinta,
                             text=f"{'  subtotale':<24}{subtotale:>9.2f}",
                             font=mono11, text_color=PALETTE["muted"],
                             anchor="w").pack(fill="x", padx=6, pady=(0, 4))

        for a in d.articoli:
            if a.categoria != categoria:
                _chiudi_categoria()
                categoria = a.categoria
                subtotale = 0.0
                ctk.CTkLabel(self.container_distinta, text=categoria.upper(),
                             font=self._f("h3", size=11, weight="bold"),
                             text_color=PALETTE["amber"],
                             anchor="w").pack(fill="x", padx=6, pady=(6, 2))
            righe_cat.append(
                f"{a.descrizione[:20]:<20}{a.quantita_totale:>4}{a.totale:>9.2f}")
            subtotale += a.totale
            totale_distinta += a.totale
            pezzi += a.quantita_totale

        _chiudi_categoria()

        ctk.CTkFrame(self.container_distinta, height=2,
                     fg_color=PALETTE["line"]).pack(fill="x", padx=6, pady=(8, 4))
        ctk.CTkLabel(self.container_distinta,
                     text=f"{'TOTALE DISTINTA':<20}{pezzi:>4}{totale_distinta:>9.2f}",
                     font=mono, text_color=PALETTE["paper"],
                     anchor="w").pack(fill="x", padx=6)
        if d.coperti:
            unitario = prezzo_coperto_unitario(d.coperti, d.importo_coperti)
            etichetta = (f"COPERTI {d.coperti} x {unitario:.2f}"
                         if unitario is not None else f"COPERTI {d.coperti}")
            ctk.CTkLabel(
                self.container_distinta,
                text=f"{etichetta:<24}{d.importo_coperti:>9.2f}",
                font=mono, text_color=PALETTE["blue"],
                anchor="w").pack(fill="x", padx=6)
        if d.ordini_asporto or abs(d.importo_asporto) > 0.005:
            unitario = prezzo_asporto_unitario(d.ordini_asporto, d.importo_asporto)
            etichetta = (f"ASPORTO {d.ordini_asporto} x {unitario:.2f}"
                         if unitario is not None else f"ASPORTO {d.ordini_asporto}")
            ctk.CTkLabel(
                self.container_distinta,
                text=f"{etichetta:<24}{d.importo_asporto:>9.2f}",
                font=mono, text_color=PALETTE["blue"],
                anchor="w").pack(fill="x", padx=6)
        if abs(d.cauzioni) > 0.005:
            ctk.CTkLabel(
                self.container_distinta,
                text=f"{'CAUZIONI/DEPOSITI':<24}{d.cauzioni:>9.2f}",
                font=mono, text_color=PALETTE["blue"],
                anchor="w").pack(fill="x", padx=6)
        residuo = d.totale - (totale_distinta + d.importo_coperti
                              + d.importo_asporto + d.cauzioni)
        if abs(residuo) > 0.005:
            ctk.CTkLabel(
                self.container_distinta,
                text=f"{'Sconti/rettifiche':<24}{residuo:>9.2f}",
                font=mono, text_color=PALETTE["amber"],
                anchor="w").pack(fill="x", padx=6)
        ctk.CTkLabel(self.container_distinta,
                     text=f"{'INCASSO':<20}{'':>4}{d.totale:>9.2f}",
                     font=mono_tot, text_color=PALETTE["green"],
                     anchor="w").pack(fill="x", padx=6, pady=(4, 2))

        if d.pagamenti:
            ctk.CTkLabel(self.container_distinta, text="PAGAMENTI",
                         font=self._f("h3", size=11, weight="bold"),
                         text_color=PALETTE["blue"],
                         anchor="w").pack(fill="x", padx=6, pady=(6, 2))
            for nome, importo in d.pagamenti:
                ctk.CTkLabel(
                    self.container_distinta,
                    text=f"{nome[:24]:<24}{importo:>9.2f}",
                    font=mono11,
                    text_color=PALETTE["amber"] if nome == SENZA_METODO
                    else PALETTE["paper"],
                    anchor="w").pack(fill="x", padx=6)

        if d.ordini_omaggio:
            extra = []
            if d.ordini_asporto_omaggi:
                extra.append(f"{d.ordini_asporto_omaggi} da asporto")
            if d.coperti_omaggio:
                extra.append(f"{d.coperti_omaggio} coperti")
            
            testo = f"Ordini omaggio esclusi: {d.ordini_omaggio}\n"
            if extra:
                testo += "(" + ", ".join(extra) + ", gratuiti)"
            
            ctk.CTkLabel(
                self.container_distinta,
                text=testo,
                font=mono11, text_color=PALETTE["muted"],
                anchor="w").pack(fill="x", padx=6, pady=(6, 8))

    def _stampa_chiusura(self):
        if not self.cfg.stampante:
            self.lbl_stato_chiusura.configure(
                text="Configura prima la stampante nella scheda Configurazione",
                text_color=PALETTE["red"])
            return
        pattern, _, _, _ = self._pattern_filtro()
        if not pattern:
            self.lbl_stato_chiusura.configure(text="Inserisci almeno anno e mese",
                                              text_color=PALETTE["red"])
            return
        if (pattern != self._pattern_dati
                or self._firma_filtri() != getattr(self, "_firma_dati", None)):
            # i dati a schermo sono di un altro periodo (o ancora in arrivo):
            # stamparli sotto la data nuova sarebbe un totale sbagliato
            self.lbl_stato_chiusura.configure(
                text="Attendi: i dati di questo periodo sono ancora in caricamento",
                text_color=PALETTE["amber"])
            return
        self.btn_stampa_chiusura.configure(state="disabled", text="Stampa...")
        threading.Thread(
            target=self._stampa_chiusura_thread,
            args=(pattern, self.per_giorno, self.dati_periodo),
            daemon=True).start()

    def _stampa_chiusura_thread(self, pattern, per_giorno, dati):
        try:
            titolo = "TOTALI GIORNO" if per_giorno else "TOTALI SERATA"
            layout = costruisci_layout_stampa(
                pattern, dati.totale, dati.articoli, titolo=titolo,
                coperti=dati.coperti, importo_coperti=dati.importo_coperti,
                coperti_omaggio=dati.coperti_omaggio,
                importo_coperti_omaggio=dati.importo_coperti_omaggio,
                ordini_asporto=dati.ordini_asporto,
                importo_asporto=dati.importo_asporto,
                ordini_asporto_omaggi=dati.ordini_asporto_omaggi,
                importo_asporto_omaggi=dati.importo_asporto_omaggi,
                prezzo_coperto=dati.prezzo_coperto,
                prezzo_asporto=dati.prezzo_asporto,
                cauzioni=dati.cauzioni,
                omaggi=dati.omaggi, ordini_omaggio=dati.ordini_omaggio,
                pagamenti=dati.pagamenti,
                note_personalizzate=self.cfg.note_stampa,
                nome_sagra=getattr(self.cfg, "nome_sagra", ""))
            stampa_testo(self.cfg.modalita_stampa, self.cfg.stampante, layout)
            self.after(0, lambda: self.lbl_stato_chiusura.configure(
                text=f"Stampa inviata · incasso EUR {dati.totale:.2f}",
                text_color=PALETTE["green"]))
        except Exception:  # noqa: BLE001 - la GUI non deve morire
            log(traceback.format_exc())
            self.after(0, lambda: self.lbl_stato_chiusura.configure(
                text="Errore stampa: vedi il log", text_color=PALETTE["red"]))
        finally:
            self.after(0, lambda: self.btn_stampa_chiusura.configure(
                state="normal", text="Stampa Totali"))