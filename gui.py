"""
Interfaccia grafica del Talloncini Daemon (CustomTkinter).

Schede: Ristampa · Chiusura · Articoli · Configurazione · Personalizzazione ·
Manutenzione. Il riferimento temporale e' sempre il giorno reale dell'ordine.

La chiusura usa fetch_dati_periodo: incasso al netto del resto, coperti,
asporto (quantita' x prezzo), cauzioni, omaggi e pagamenti arrivano in una
chiamata sola; a schermo compare la stessa riconciliazione dello scontrino.
I prezzi unitari di coperto e asporto vengono letti dalla tabella
'configurazione' del gestionale; i campi locali sono solo un fallback.

Fluidita': card costruite a lotti e ricolorate solo quando cambia la
selezione; checkbox create all'apertura della scheda, a lotti; distinta
disegnata con una label per categoria invece di una per riga; font
condivisi; hover e barra di stato ridisegnano solo se il valore cambia.
"""
import threading
import time
import traceback
from contextlib import suppress
from tkinter import messagebox

import customtkinter as ctk

from chiusura import (
    LARGHEZZA_DEFAULT,
    RIGHE_NOTE_MAX,
    SENZA_METODO,
    DatiPeriodo,
    costruisci_layout_stampa,
    criteri_disponibili,
    fetch_dati_periodo,
    fetch_riepilogo_serate,
    prezzo_asporto_unitario,
    prezzo_coperto_unitario,
)
from configurazione import Config
from database import DB
from logger import log, set_attivo
from percorsi import SAGRA_DIR
from ristampa import ristampa_ordine
from stampante import elenco_stampanti, stampa_talloncino, stampa_testo
from tema import COLORI_ESITO, PALETTE, REPARTO_LABEL, applica_tema
from wiki import WikiWindow
from worker import Worker

LOTTO_CARD = 8
LOTTO_CHECK = 25
ORDINI_RECENTI = 12
TICK_ORDINI = 10


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        applica_tema()

        self.title("Talloncini Daemon · Sagra")
        self.geometry("800x600")
        self.minsize(720, 580)
        self.configure(fg_color=PALETTE["bg"])

        self.cfg = Config()
        self.stats = {"talloncini": 0, "ultimo_ordine": "-"}
        self.db = DB(self.cfg.url)
        self._wiki = None
        self._fonts = {}

        self.riepilogo_serate = []
        self.dati_periodo = DatiPeriodo()
        self.filter_giorno = ""
        self.filter_mese = time.strftime("%m")
        self.filter_anno = time.strftime("%Y")
        self.per_giorno = True

        self.checks = {}
        self.articoli = []
        self._check_widgets = {}
        self._check_coda = []
        self._check_job = None
        self._check_pronti = False
        self._filtro_lista_precedente = None
        self._sospendi_conteggio = False

        self._card = {}
        self._card_attiva = None
        self._card_coda = []
        self._card_job = None
        self._card_gen = 0
        self._firma_card = None
        self._firma_distinta = None
        self._ultimo_stato = None

        self._ordini_firma = None
        self._ordini_in_corso = False
        self._tick = 0
        self._ultimo_ordine_visto = None

        self._filtro_job = None
        self._filtro_token = 0

        self._build_header()
        self._build_tabs()
        self._build_footer()

        self.bind("<F1>", lambda e: self.apri_wiki())

        Worker(self.db, self.cfg, self.stats).start()
        self._aggiorna_pillole()
        self.aggiorna_stato()

        self.after(300, lambda: self._carica_chiusura(automatico=True))

    # ============================== util ==============================
    def _f(self, chiave, **kw):
        """Font condivisi: crearne uno per widget costa piu' del disegno."""
        if chiave not in self._fonts:
            self._fonts[chiave] = ctk.CTkFont(**kw)
        return self._fonts[chiave]

    def _chip(self, parent, colore, larghezza=4, altezza=16):
        """Tacca colorata: sostituisce le emoji, che molti font non hanno."""
        return ctk.CTkFrame(parent, fg_color=colore, corner_radius=2,
                            width=larghezza, height=altezza)

    @property
    def _importo_coperto_cfg(self) -> float:
        return float(getattr(self.cfg, "importo_coperto", 0.0) or 0.0)

    @property
    def _importo_asporto_cfg(self) -> float:
        return float(getattr(self.cfg, "importo_asporto", 0.0) or 0.0)

    def apri_wiki(self, *_):
        if self._wiki is not None and self._wiki.winfo_exists():
            self._wiki.lift()
            self._wiki.focus_force()
            return
        self._wiki = WikiWindow(self)

    def _espressione_giorno(self, alias="o"):
        return self.db.giorno_sql("ordini", alias=alias)

    # ============================== HEADER ==============================
    def _build_header(self):
        head = ctk.CTkFrame(self, fg_color=PALETTE["surface"], corner_radius=10)
        head.pack(fill="x", padx=10, pady=(8, 4))

        sinistra = ctk.CTkFrame(head, fg_color="transparent")
        sinistra.pack(side="left", padx=12, pady=6)
        ctk.CTkLabel(sinistra, text="TALLONCINI DAEMON",
                     font=self._f("titolo", size=18, weight="bold"),
                     text_color=PALETTE["amber"]).pack(anchor="w")
        ctk.CTkLabel(sinistra,
                     text="Un pezzo, uno scontrino · stampa singola per la sagra",
                     font=self._f("sottotitolo", size=11),
                     text_color=PALETTE["muted"]).pack(anchor="w")

        destra = ctk.CTkFrame(head, fg_color="transparent")
        destra.pack(side="right", padx=12, pady=6)

        ctk.CTkButton(destra, text="?", width=30, height=24, corner_radius=8,
                      fg_color=PALETTE["amber_deep"], hover_color=PALETTE["amber"],
                      text_color=PALETTE["paper"],
                      font=self._f("help", size=14, weight="bold"),
                      command=self.apri_wiki).pack(side="right", padx=(6, 0))

        pill = self._f("pill", size=10, weight="bold")
        self.pill_log = ctk.CTkLabel(destra, text="", corner_radius=8,
                                     fg_color=PALETTE["overlay"], font=pill,
                                     width=70, height=22)
        self.pill_log.pack(side="right", padx=2)
        self.pill_printer = ctk.CTkLabel(destra, text="", corner_radius=8,
                                         fg_color=PALETTE["overlay"],
                                         text_color=PALETTE["green"], font=pill,
                                         width=140, height=22)
        self.pill_printer.pack(side="right", padx=2)
        self.pill_mode = ctk.CTkLabel(destra, text="", corner_radius=8,
                                      fg_color=PALETTE["overlay"],
                                      text_color=PALETTE["magenta"], font=pill,
                                      width=70, height=22)
        self.pill_mode.pack(side="right", padx=2)
        self.pill_db = ctk.CTkLabel(destra, text="", corner_radius=8,
                                    fg_color=PALETTE["overlay"],
                                    text_color=PALETTE["blue"], font=pill,
                                    width=70, height=22)
        self.pill_db.pack(side="right", padx=2)

    def _aggiorna_pillole(self):
        self.pill_db.configure(text=f"DB {self.db.backend.upper()}")
        self.pill_mode.configure(text=f"MODE {self.cfg.modalita_stampa.upper()}")
        self.pill_printer.configure(text=(self.cfg.stampante or "nessuna stampante")[:24])
        attivo = self.cfg.log_attivo
        self.pill_log.configure(text="LOG ON" if attivo else "LOG OFF",
                                text_color=PALETTE["green"] if attivo else PALETTE["muted"])

    # ============================== TABS ==============================
    def _build_tabs(self):
        self.tabs = ctk.CTkTabview(self, corner_radius=10, border_width=1,
                                   command=self._scheda_cambiata)
        self.tabs.pack(fill="both", expand=True, padx=10, pady=2)
        self.tabs.add("Ristampa")
        self.tabs.add("Chiusura")
        self.tabs.add("Articoli")
        self.tabs.add("Configurazione")
        self.tabs.add("Personalizzazione")
        self.tabs.add("Manutenzione")
        self._tab_ristampa(self.tabs.tab("Ristampa"))
        self._tab_chiusura(self.tabs.tab("Chiusura"))
        self._tab_articoli(self.tabs.tab("Articoli"))
        self._tab_configurazione(self.tabs.tab("Configurazione"))
        self._tab_personalizzazione(self.tabs.tab("Personalizzazione"))
        self._tab_manutenzione(self.tabs.tab("Manutenzione"))
        self.tabs.set("Ristampa")

    def _scheda_cambiata(self):
        nome = self.tabs.get()
        if nome == "Articoli":
            self._assicura_checkbox()
        elif nome == "Ristampa":
            self._carica_ordini_recenti()
        elif nome == "Manutenzione":
            self._aggiorna_conteggio_sospesi()

    # ------------------------------ RISTAMPA ------------------------------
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
        """Legge gli ultimi ordini in un thread: la scheda non si blocca mai."""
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

    # ------------------------------ CHIUSURA ------------------------------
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
        self.per_giorno = "Giorno" in valori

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

        self.btn_stampa_chiusura = ctk.CTkButton(
            riga_ctrl, text="Stampa Totali", width=120, height=32,
            fg_color=PALETTE["green"], hover_color="#2ecc71",
            text_color=PALETTE["ink"], font=self._f("btn12", size=12, weight="bold"),
            command=self._stampa_chiusura)
        self.btn_stampa_chiusura.pack(side="right")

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
            testa, text="Riepilogo Giorni", font=self._f("h2", size=12, weight="bold"))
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

    def _cambia_criterio(self, valore):
        self.per_giorno = valore == "Giorno"
        self.lbl_titolo_serate.configure(
            text="Riepilogo Giorni" if self.per_giorno else "Riepilogo Serate")
        self._carica_chiusura(automatico=True)

    def _carica_chiusura(self, automatico=False):
        self.btn_carica_chiusura.configure(state="disabled", text="Caricamento...")
        threading.Thread(target=self._carica_chiusura_thread,
                         args=(automatico, self.per_giorno), daemon=True).start()

    def _carica_chiusura_thread(self, automatico=False, per_giorno=True):
        try:
            self.riepilogo_serate = fetch_riepilogo_serate(self.db, per_giorno)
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
                         args=(pattern, self._filtro_token, self.per_giorno),
                         daemon=True).start()

    def _carica_dati_thread(self, pattern, token, per_giorno):
        try:
            dati = fetch_dati_periodo(
                self.db, pattern, per_giorno,
                importo_coperto_cfg=self._importo_coperto_cfg,
                importo_asporto_cfg=self._importo_asporto_cfg)
        except Exception:  # noqa: BLE001 - la GUI non deve morire
            log(traceback.format_exc())
            return
        self.after(0, self._applica_dati, dati, token, pattern)

    def _applica_dati(self, dati, token, pattern=""):
        if token != self._filtro_token:
            return
        self.dati_periodo = dati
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
        """Un lotto per giro di event loop: la finestra resta reattiva."""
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
        """Ridisegna solo la card che si accende e quella che si spegne."""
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
        """Una label per categoria, non una per riga: meno widget, stessa resa."""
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
        # La riga asporto compare anche se l'importo e' zero: conta la bandiera
        # del gestionale, altrimenti gli asporti omaggio resterebbero invisibili.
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
            testo = f"Ordini omaggio esclusi: {d.ordini_omaggio}"
            if extra:
                testo += " (" + ", ".join(extra) + ", gratuiti)"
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
                ordini_asporto=dati.ordini_asporto,
                importo_asporto=dati.importo_asporto,
                ordini_asporto_omaggi=dati.ordini_asporto_omaggi,
                importo_asporto_omaggi=dati.importo_asporto_omaggi,
                cauzioni=dati.cauzioni,
                omaggi=dati.omaggi, ordini_omaggio=dati.ordini_omaggio,
                pagamenti=dati.pagamenti,
                note_personalizzate=self.cfg.note_stampa)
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

    # ------------------------------ ARTICOLI ------------------------------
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
        """Carica solo i dati: i widget nascono quando la scheda viene aperta."""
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
            ids = {r["id"] for r in
                   self.db.query(f"SELECT id FROM articoli WHERE copia_{rep}")}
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

    # ------------------------------ CONFIGURAZIONE ------------------------------
    def _tab_configurazione(self, tab):
        ctk.CTkLabel(tab, text="Configurazione · stampante e servizio",
                     font=self._f("h1", size=16, weight="bold")).pack(anchor="w",
                                                                      pady=(6, 4))

        # Unica riga di comando, sempre visibile anche ad altezza minima.
        riga = ctk.CTkFrame(tab, fg_color="transparent")
        riga.pack(fill="x", pady=(0, 6))
        self.combo = ctk.CTkComboBox(riga, values=elenco_stampanti() or ["-"],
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

        self.var_talloncini = ctk.BooleanVar(value=self.cfg.talloncini_attivi)
        ctk.CTkCheckBox(tab, text="Abilita stampa talloncini (uno per pezzo)",
                        variable=self.var_talloncini,
                        command=self._salva_talloncini_live).pack(anchor="w", pady=4)
        ctk.CTkLabel(tab, text="Disattivando, il demone intercetta gli ordini ma non "
                               "stampa. Utile per pause o malfunzionamenti stampante.",
                     font=self._f("hint", size=10), text_color=PALETTE["muted"],
                     wraplength=600, justify="left").pack(anchor="w", padx=(26, 0))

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
        valori = elenco_stampanti() or ["-"]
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
            stampa_talloncino(modalita, stampante, "TEST STAMPANTE", 0)
            log(f"Stampa di test inviata a {stampante} [{modalita}]")
        except Exception:  # noqa: BLE001 - la GUI non deve morire
            log("Errore durante la stampa di test:")
            log(traceback.format_exc())

    # --------------------------- PERSONALIZZAZIONE ---------------------------
    def _tab_personalizzazione(self, tab):
        ctk.CTkLabel(tab, text="Personalizzazione stampe",
                     font=self._f("h1", size=16, weight="bold")).pack(anchor="w",
                                                                      pady=(6, 2))
        ctk.CTkLabel(
            tab,
            text=f"Testo libero in coda allo scontrino di chiusura: al massimo "
                 f"{RIGHE_NOTE_MAX} righe da {LARGHEZZA_DEFAULT} colonne, "
                 "centrate automaticamente. Compare dopo la riga di saluto.",
            font=self._f("sottotitolo", size=11), text_color=PALETTE["muted"],
            wraplength=640, justify="left").pack(anchor="w", pady=(0, 6))

        self.txt_note = ctk.CTkTextbox(
            tab, height=120, wrap="none",
            font=self._f("mono12", family="Consolas", size=12))
        self.txt_note.pack(fill="x", pady=(0, 4))
        nota = self.cfg.note_stampa
        if nota:
            self.txt_note.insert("1.0", nota)
        self.txt_note.bind("<KeyRelease>", lambda e: self._limita_note())

        riga_stato = ctk.CTkFrame(tab, fg_color="transparent")
        riga_stato.pack(fill="x", pady=(0, 6))
        self.lbl_note_contatore = ctk.CTkLabel(
            riga_stato, text="", font=self._f("hint", size=10),
            text_color=PALETTE["muted"])
        self.lbl_note_contatore.pack(side="left")
        ctk.CTkButton(riga_stato, text="Salva testo", width=110, height=30,
                      fg_color=PALETTE["amber"], hover_color=PALETTE["amber_hi"],
                      text_color=PALETTE["ink"], font=self._f("chip", size=11),
                      command=self._salva_note).pack(side="right")

        ctk.CTkLabel(tab, text="Anteprima come verra' stampata:",
                     font=self._f("h3", size=11, weight="bold"),
                     text_color=PALETTE["amber"]).pack(anchor="w", pady=(2, 2))
        self.frame_anteprima_note = ctk.CTkFrame(tab, fg_color=PALETTE["bg"],
                                                 corner_radius=6)
        self.frame_anteprima_note.pack(fill="both", expand=True, pady=(0, 6))

        self._limita_note()
        self._aggiorna_anteprima_note()

    def _limita_note(self, _evento=None):
        """Vincolo duro: RIGHE_NOTE_MAX righe da LARGHEZZA_DEFAULT colonne."""
        testo = self.txt_note.get("1.0", "end-1c")
        righe = testo.split("\n")
        cambiata = False
        if len(righe) > RIGHE_NOTE_MAX:
            righe = righe[:RIGHE_NOTE_MAX]
            cambiata = True
        nuove = []
        for r in righe:
            if len(r) > LARGHEZZA_DEFAULT:
                nuove.append(r[:LARGHEZZA_DEFAULT])
                cambiata = True
            else:
                nuove.append(r)
        if cambiata:
            posizione = self.txt_note.index("insert")
            self.txt_note.delete("1.0", "end")
            self.txt_note.insert("1.0", "\n".join(nuove))
            with suppress(Exception):
                self.txt_note.mark_set("insert", posizione)
            righe = nuove
        self._aggiorna_contatore_note(righe)
        self._aggiorna_anteprima_note()

    def _aggiorna_contatore_note(self, righe):
        occupate = [r for r in righe if r.strip()]
        self.lbl_note_contatore.configure(
            text=f"{len(occupate)}/{RIGHE_NOTE_MAX} righe · "
                 f"{LARGHEZZA_DEFAULT} colonne per riga",
            text_color=PALETTE["green"] if occupate else PALETTE["muted"])

    def _aggiorna_anteprima_note(self):
        for w in self.frame_anteprima_note.winfo_children():
            w.destroy()
        testo = self.txt_note.get("1.0", "end-1c")
        righe = [r for r in testo.split("\n") if r.strip()][:RIGHE_NOTE_MAX]
        if not righe:
            ctk.CTkLabel(
                self.frame_anteprima_note,
                text="(nessun testo: lo scontrino chiudera' con la sola riga di saluto)",
                font=self._f("hint", size=10), text_color=PALETTE["muted"],
                wraplength=600, justify="left").pack(padx=10, pady=10)
            return
        mono = self._f("mono12", family="Consolas", size=12)
        ctk.CTkLabel(self.frame_anteprima_note, text="=" * LARGHEZZA_DEFAULT,
                     font=mono, text_color=PALETTE["muted"],
                     anchor="w").pack(fill="x", padx=10, pady=(8, 0))
        for r in righe:
            ctk.CTkLabel(self.frame_anteprima_note, text=r.center(LARGHEZZA_DEFAULT),
                         font=mono, text_color=PALETTE["paper"],
                         anchor="w", justify="left").pack(fill="x", padx=10)
        ctk.CTkLabel(self.frame_anteprima_note, text="=" * LARGHEZZA_DEFAULT,
                     font=mono, text_color=PALETTE["muted"],
                     anchor="w").pack(fill="x", padx=10, pady=(0, 8))

    def _salva_note(self):
        self._limita_note()
        testo = self.txt_note.get("1.0", "end-1c")
        self.cfg.set_note_stampa(testo)
        self.cfg.save()
        log(f"Note di fine scontrino salvate ({len(testo.splitlines())} righe).")

    # ------------------------------ MANUTENZIONE ------------------------------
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
            command=self._pulisci_sospesi)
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
                 "viene prima creato un backup automatico in C:\\sagra.",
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

    # ------------------------- ordini sospesi -------------------------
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

    # ------------------------- pulizia completa -------------------------
    def _pulisci_database(self):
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
            percorso_backup = str(
                SAGRA_DIR / f"backup_movimenti_{time.strftime('%Y%m%d_%H%M%S')}.db")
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
        self.btn_pulisci_db.configure(state="normal", text="Pulisci database")
        colore = PALETTE["green"] if livello == "ok" else PALETTE["red"]
        self.lbl_pulizia.configure(text=msg, text_color=colore)
        log(f"Pulizia database: {msg}")
        self._aggiorna_conteggio_sospesi()

    # ============================== FOOTER ==============================
    def _build_footer(self):
        foot = ctk.CTkFrame(self, fg_color=PALETTE["surface"], corner_radius=10)
        foot.pack(fill="x", padx=10, pady=(4, 8))
        self.lbl_stato = ctk.CTkLabel(foot, text="",
                                      font=self._f("sottotitolo", size=11),
                                      text_color=PALETTE["paper"])
        self.lbl_stato.pack(side="left", padx=12, pady=6)
        ctk.CTkLabel(foot, text="worker attivo · F1 per il manuale",
                     font=self._f("pill", size=10, weight="bold"),
                     text_color=PALETTE["green"]).pack(side="right", padx=(4, 12))

    def salva_cfg(self):
        self._salva_importo_coperto()
        self._salva_importo_asporto()
        self.cfg.set_stampante(self.combo.get())
        self.cfg.set_ignora_cassa_veloce(self.var_cassa_veloce.get())
        self.cfg.set_talloncini_attivi(self.var_talloncini.get())
        self.cfg.set_log_attivo(self.var_log.get())
        set_attivo(self.var_log.get())
        self.cfg.set_reparto_appoggio(self.reparto_selezionato())
        selezionati = [(i, d) for i, (v, d) in self.checks.items() if v.get()]
        self.cfg.set_articoli([i for i, _ in selezionati], [d for _, d in selezionati])
        self.cfg.save()
        self._aggiorna_pillole()
        log(f"Config salvata: {self.cfg.stampante} / "
            f"appoggio={self.cfg.reparto_appoggio} / "
            f"{len(self.cfg.articoli_ids)} articoli / "
            f"fallback coperto={self._importo_coperto_cfg:.2f} / "
            f"fallback asporto={self._importo_asporto_cfg:.2f}")

    def aggiorna_stato(self):
        testo = (f"Ultimo ordine letto: {self.stats['ultimo_ordine']}   ·   "
                 f"Talloncini stampati: {self.stats['talloncini']}")
        if testo != self._ultimo_stato:
            self.lbl_stato.configure(text=testo)
            self._ultimo_stato = testo

        self._tick += 1
        ordine = self.stats["ultimo_ordine"]
        if ordine != self._ultimo_ordine_visto:
            self._ultimo_ordine_visto = ordine
            if self.tabs.get() == "Ristampa":
                self._carica_ordini_recenti()
        elif self._tick % TICK_ORDINI == 0 and self.tabs.get() == "Ristampa":
            self._carica_ordini_recenti()

        self.after(1000, self.aggiorna_stato)