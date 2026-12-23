"""
Interfaccia grafica del Talloncini Daemon (CustomTkinter).

gui.py e' l'orchestratore: header, contenitore schede, footer, stato condiviso
e polling. Ogni scheda vive in un mixin dentro il package schede/; i metodi
sono traslocati identici, quindi il comportamento non cambia.

La scheda Chiusura e' la prima e quella visibile all'avvio: il responsabile
apre il programma e vede subito il riepilogo della serata, gia' caricato.
"""
import threading
import time
import traceback

import customtkinter as ctk

import stampante
from chiusura import DatiPeriodo
from configurazione import Config
from database import DB
from logger import log, set_attivo
from schede import (
    SchedaArticoli,
    SchedaChiusura,
    SchedaConfigurazione,
    SchedaManutenzione,
    SchedaPersonalizzazione,
    SchedaRistampa,
)
from schede.scheda_preordini import SchedaPreordini
from tema import PALETTE, applica_tema
from versione import NOME_PRODOTTO, VERSIONE
from wiki import WikiWindow
from worker import Worker

TICK_ORDINI = 5

# Schede costruite DOPO la comparsa della finestra, nell'ordine originale.
# All'avvio serve solo Chiusura: le altre si costruiscono una per volta mentre
# l'operatore guarda gia' il riepilogo (o subito, se clicca una scheda ancora
# da costruire). Chiusura resta fuori: e' quella visibile all'avvio.
SCHEDE_DIFFERITE = (
    ("Ristampa", "_tab_ristampa"),
    ("Articoli", "_tab_articoli"),
    ("Configurazione", "_tab_configurazione"),
    ("Personalizzazione", "_tab_personalizzazione"),
    ("Preordini", "_tab_preordini"),
    ("Manutenzione", "_tab_manutenzione"),
)

# Schede "extra": compaiono solo con [Extra] funzioni = on nel file ini
# (valore letto all'avvio: per cambiarlo si modifica il file e si riapre il
# programma). Per nascondere un'altra funzione basta aggiungere il suo nome.
SCHEDE_EXTRA = set()


class App(SchedaRistampa, SchedaChiusura, SchedaArticoli, SchedaConfigurazione,
          SchedaPersonalizzazione, SchedaPreordini, SchedaManutenzione, ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        applica_tema()

        self.title(f"{NOME_PRODOTTO} V. {VERSIONE} · GSG by Giampo")
        self.geometry("800x600")
        self.minsize(720, 580)
        self.configure(fg_color=PALETTE["bg"])

        self.cfg = Config()
        self.stats = {"talloncini": 0, "ultimo_ordine": "-"}
        self.db = DB(self.cfg.url)
        # connessione dedicata ai riepiloghi (vedi la proprieta' db_report): una
        # query lenta di chiusura non deve tenere occupato il lock del worker
        self._db_report = None
        self._db_report_lock = threading.Lock()
        self._lock_report = threading.Lock()
        self._pattern_dati = None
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
        self._schede_da_costruire = []

        self._build_header()
        self._build_tabs()
        self._build_footer()

        self.bind("<F1>", lambda e: self.apri_wiki())

        Worker(self.db, self.cfg, self.stats).start()
        self._aggiorna_pillole()
        self.aggiorna_stato()

        self.after(300, lambda: self._carica_chiusura(automatico=True))
        # pywin32 serve solo alla prima stampa: lo si scalda mentre la finestra
        # e' gia' visibile invece di farlo pagare all'avvio
        threading.Thread(target=stampante.precarica, daemon=True).start()

    # ============================== util ==============================
    def _f(self, chiave, **kw):
        if chiave not in self._fonts:
            self._fonts[chiave] = ctk.CTkFont(**kw)
        return self._fonts[chiave]

    def _chip(self, parent, colore, larghezza=4, altezza=16):
        return ctk.CTkFrame(parent, fg_color=colore, corner_radius=2,
                            width=larghezza, height=altezza)

    @property
    def db_report(self):
        """Connessione di SOLA LETTURA per riepiloghi e misure, aperta al primo uso.

        Si apre dal thread che la chiede (mai da quello dell'interfaccia): con
        PostgreSQL l'apertura costa un giro di rete, con SQLite e' immediata.
        """
        if self._db_report is None:
            with self._db_report_lock:
                if self._db_report is None:
                    self._db_report = DB(self.cfg.url, log_connessione=False,
                                         sola_lettura=True)
        return self._db_report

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
        ctk.CTkLabel(sinistra, text=f"{NOME_PRODOTTO.upper()}",
                     font=self._f("titolo", size=18, weight="bold"),
                     text_color=PALETTE["amber"]).pack(anchor="w")
        ctk.CTkLabel(sinistra,
                     text="CHIUSURA & Stampa Talloncini singoli",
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
        extra_attive = self.cfg.funzioni_extra
        preordini_on = getattr(self.cfg, "preordini_attivi", False)
        schede = [(n, m) for n, m in SCHEDE_DIFFERITE
                  if (extra_attive or n not in SCHEDE_EXTRA)
                  and (n != "Preordini" or preordini_on)]
        self.tabs.add("Chiusura")
        for nome, _ in schede:
            self.tabs.add(nome)
        self._tab_chiusura(self.tabs.tab("Chiusura"))
        self._schede_da_costruire = schede
        self.tabs.set("Chiusura")
        self.after(20, self._costruisci_scheda_successiva)

    def _costruisci_prossima_scheda(self):
        """Costruisce la prima scheda in attesa. Si toglie dall'elenco PRIMA di
        costruirla: un secondo ingresso (clic dell'operatore) non la rifa'."""
        nome, metodo = self._schede_da_costruire.pop(0)
        try:
            getattr(self, metodo)(self.tabs.tab(nome))
        except Exception:  # noqa: BLE001 - una scheda rotta non ferma le altre
            log(f"Scheda {nome} non costruita:\n{traceback.format_exc()}")

    def _costruisci_scheda_successiva(self):
        """Una scheda per volta: fra l'una e l'altra l'interfaccia resta viva."""
        if self._schede_da_costruire:
            self._costruisci_prossima_scheda()
        if self._schede_da_costruire:
            self.after(15, self._costruisci_scheda_successiva)

    def _assicura_scheda(self, nome):
        """Costruisce subito la scheda 'nome' (e quelle che la precedono)."""
        while any(n == nome for n, _ in self._schede_da_costruire):
            self._costruisci_prossima_scheda()

    def _assicura_tutte_le_schede(self):
        while self._schede_da_costruire:
            self._costruisci_prossima_scheda()

    def _scheda_cambiata(self):
        nome = self.tabs.get()
        self._assicura_scheda(nome)
        if nome == "Articoli":
            self._assicura_checkbox()
        elif nome == "Ristampa":
            self._carica_ordini_recenti()
        elif nome == "Preordini":
            self._carica_pendenti()
        elif nome == "Manutenzione":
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
        self._assicura_tutte_le_schede()  # legge widget di Configurazione e Articoli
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