"""
Interfaccia grafica del Talloncini Daemon (CustomTkinter).

Tab predefinito all'avvio: RISTAMPA. Manuale richiamabile con "?" o F1.
La scheda Chiusura carica i dati da sola all'avvio, posiziona il filtro sulla
serata più recente e aggiorna la distinta con debounce e scarto delle risposte
superate, così digitando una data non si vedono risultati incoerenti.
"""
import threading
import time
import traceback

import customtkinter as ctk

from chiusura import (
    costruisci_layout_stampa,
    fetch_articoli_venduti,
    fetch_riepilogo_serate,
)
from configurazione import Config
from database import DB
from logger import log, set_attivo
from ristampa import ristampa_ordine
from stampante import elenco_stampanti, stampa_talloncino
from tema import COLORI_ESITO, PALETTE, REPARTO_LABEL, applica_tema
from wiki import WikiWindow
from worker import Worker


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

        self.riepilogo_serate = []
        self.articoli_venduti = []
        self.filter_giorno = ""
        self.filter_mese = time.strftime("%m")
        self.filter_anno = time.strftime("%Y")

        self.checks = {}
        self.articoli = []

        # Debounce del filtro chiusura e token per scartare le risposte vecchie.
        self._filtro_job = None
        self._filtro_token = 0

        self._build_header()
        self._build_tabs()
        self._build_footer()

        self.bind("<F1>", lambda e: self.apri_wiki())

        Worker(self.db, self.cfg, self.stats).start()
        self._aggiorna_pillole()
        self._aggiorna_conteggio()
        self.aggiorna_stato()

        # Caricamento automatico della chiusura: differito per non rallentare
        # l'apertura della finestra e per avere i widget già pronti.
        self.after(400, lambda: self._carica_chiusura(automatico=True))

    # ============================== MANUALE ==============================
    def apri_wiki(self, *_):
        """Apre il manuale, oppure lo riporta in primo piano se già aperto."""
        if self._wiki is not None and self._wiki.winfo_exists():
            self._wiki.lift()
            self._wiki.focus_force()
            return
        self._wiki = WikiWindow(self)

    # ============================== HEADER ==============================
    def _build_header(self):
        head = ctk.CTkFrame(self, fg_color=PALETTE["surface"], corner_radius=10)
        head.pack(fill="x", padx=10, pady=(8, 4))

        sinistra = ctk.CTkFrame(head, fg_color="transparent")
        sinistra.pack(side="left", padx=12, pady=6)
        ctk.CTkLabel(
            sinistra,
            text="TALLONCINI DAEMON",
            font=ctk.CTkFont(size=18, weight="bold"),
            text_color=PALETTE["amber"],
        ).pack(anchor="w")
        ctk.CTkLabel(
            sinistra,
            text="Un pezzo, uno scontrino · stampa singola per la sagra",
            font=ctk.CTkFont(size=11),
            text_color=PALETTE["muted"],
        ).pack(anchor="w")

        destra = ctk.CTkFrame(head, fg_color="transparent")
        destra.pack(side="right", padx=12, pady=6)

        ctk.CTkButton(
            destra, text="?", width=30, height=24, corner_radius=8,
            fg_color=PALETTE["amber_deep"], hover_color=PALETTE["amber"],
            text_color=PALETTE["paper"], font=ctk.CTkFont(size=14, weight="bold"),
            command=self.apri_wiki,
        ).pack(side="right", padx=(6, 0))

        self.pill_log = ctk.CTkLabel(
            destra, text="", corner_radius=8,
            fg_color=PALETTE["overlay"],
            font=ctk.CTkFont(size=10, weight="bold"), width=70, height=22,
        )
        self.pill_log.pack(side="right", padx=2)

        self.pill_printer = ctk.CTkLabel(
            destra, text="", corner_radius=8,
            fg_color=PALETTE["overlay"], text_color=PALETTE["green"],
            font=ctk.CTkFont(size=10, weight="bold"), width=140, height=22,
        )
        self.pill_printer.pack(side="right", padx=2)

        self.pill_mode = ctk.CTkLabel(
            destra, text="", corner_radius=8,
            fg_color=PALETTE["overlay"], text_color=PALETTE["magenta"],
            font=ctk.CTkFont(size=10, weight="bold"), width=70, height=22,
        )
        self.pill_mode.pack(side="right", padx=2)

        self.pill_db = ctk.CTkLabel(
            destra, text="", corner_radius=8,
            fg_color=PALETTE["overlay"], text_color=PALETTE["blue"],
            font=ctk.CTkFont(size=10, weight="bold"), width=70, height=22,
        )
        self.pill_db.pack(side="right", padx=2)

    def _aggiorna_pillole(self):
        self.pill_db.configure(text=f"DB {self.db.backend.upper()}")
        self.pill_mode.configure(text=f"MODE {self.cfg.modalita_stampa.upper()}")
        self.pill_printer.configure(text=(self.cfg.stampante or "nessuna stampante")[:24])
        attivo = self.cfg.log_attivo
        self.pill_log.configure(
            text="LOG ON" if attivo else "LOG OFF",
            text_color=PALETTE["green"] if attivo else PALETTE["muted"],
        )

    # ============================== TABS ==============================
    def _build_tabs(self):
        self.tabs = ctk.CTkTabview(self, corner_radius=10, border_width=1)
        self.tabs.pack(fill="both", expand=True, padx=10, pady=2)

        self.tabs.add("Ristampa")
        self.tabs.add("Chiusura")
        self.tabs.add("Stampante")
        self.tabs.add("Articoli")

        self._tab_ristampa(self.tabs.tab("Ristampa"))
        self._tab_chiusura(self.tabs.tab("Chiusura"))
        self._tab_stampante(self.tabs.tab("Stampante"))
        self._tab_articoli(self.tabs.tab("Articoli"))

        self.tabs.set("Ristampa")

    # ------------------------------ RISTAMPA ------------------------------
    def _tab_ristampa(self, tab):
        ctk.CTkLabel(
            tab, text="Ristampa i talloncini di un ordine",
            font=ctk.CTkFont(size=16, weight="bold"), text_color=PALETTE["paper"],
        ).pack(anchor="w", pady=(6, 2))

        ctk.CTkLabel(
            tab,
            text='Il numero e\' quello stampato sul talloncino ("Scontrino n. ..."). '
                 "La ristampa non altera il flusso automatico degli ordini nuovi.",
            font=ctk.CTkFont(size=11), text_color=PALETTE["muted"],
            wraplength=640, justify="left",
        ).pack(anchor="w", pady=(0, 6))

        riga = ctk.CTkFrame(tab, fg_color="transparent")
        riga.pack(fill="x", pady=4)

        self.entry_ristampa = ctk.CTkEntry(
            riga, width=140, height=36, placeholder_text="es. 12",
            font=ctk.CTkFont(size=16, weight="bold"),
        )
        self.entry_ristampa.pack(side="left", padx=(0, 8))
        self.entry_ristampa.bind("<Return>", lambda e: self.avvia_ristampa())

        self.btn_ristampa = ctk.CTkButton(
            riga, text="Ristampa talloncini", height=36, width=180,
            font=ctk.CTkFont(size=13, weight="bold"),
            command=self.avvia_ristampa,
        )
        self.btn_ristampa.pack(side="left")

        self.lbl_esito_ristampa = ctk.CTkLabel(
            tab, text="In attesa di un numero ordine.",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=PALETTE["muted"], wraplength=640, justify="left",
        )
        self.lbl_esito_ristampa.pack(anchor="w", pady=4)

        ctk.CTkLabel(
            tab, text="Ordini recenti (clicca per compilare):",
            font=ctk.CTkFont(size=11, weight="bold"), text_color=PALETTE["blue"],
        ).pack(anchor="w", pady=(2, 2))

        self.chips = ctk.CTkScrollableFrame(
            tab, orientation="horizontal", height=44, fg_color=PALETTE["surface2"],
        )
        self.chips.pack(fill="x", pady=(0, 4))
        self._carica_ordini_recenti()

        ctk.CTkLabel(
            tab, text="Ultime ristampe:",
            font=ctk.CTkFont(size=11, weight="bold"), text_color=PALETTE["amber"],
        ).pack(anchor="w", pady=(2, 2))

        self.txt_storico = ctk.CTkTextbox(tab, font=ctk.CTkFont(size=11))
        self.txt_storico.pack(fill="both", expand=True, pady=(0, 6))
        self.txt_storico.configure(state="disabled")

    def _carica_ordini_recenti(self):
        try:
            ordini = self.db.query(
                "SELECT progressivo, serata FROM ordini ORDER BY id DESC LIMIT 8"
            )
        except Exception:  # noqa: BLE001 - la GUI deve aprirsi comunque
            ordini = []

        for w in self.chips.winfo_children():
            w.destroy()

        if not ordini:
            ctk.CTkLabel(
                self.chips, text="Nessun ordine presente nel database.",
                text_color=PALETTE["muted"], font=ctk.CTkFont(size=12),
            ).pack(side="left", padx=8)
            return

        for o in ordini:
            etichetta = f"n. {o['progressivo']} · {o['serata']}"
            ctk.CTkButton(
                self.chips, text=etichetta, width=110, height=28,
                fg_color=PALETTE["overlay"], hover_color=PALETTE["amber_deep"],
                text_color=PALETTE["paper"], font=ctk.CTkFont(size=11),
                command=lambda p=o["progressivo"]: self._scegli_ordine(p),
            ).pack(side="left", padx=3, pady=3)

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
        threading.Thread(target=self._ristampa_in_background, args=(numero,), daemon=True).start()

    def _ristampa_in_background(self, numero):
        try:
            count, msg, livello = ristampa_ordine(self.cfg, numero)
        except Exception as err:  # noqa: BLE001 - la GUI non deve morire
            log(traceback.format_exc())
            count, msg, livello = 0, f"Errore in ristampa: {err}", "errore"
        self.after(0, self._esito_ristampa, msg, livello, count)

    def _esito_ristampa(self, msg, livello, count=0):
        self.lbl_esito_ristampa.configure(
            text=msg, text_color=COLORI_ESITO.get(livello, PALETTE["muted"]),
        )
        self.btn_ristampa.configure(state="normal", text="Ristampa talloncini")

        if count:
            self.stats["talloncini"] += count

        self.txt_storico.configure(state="normal")
        self.txt_storico.insert("1.0", f"[{time.strftime('%H:%M:%S')}] {msg}\n")
        self.txt_storico.configure(state="disabled")

    # ------------------------------ CHIUSURA ------------------------------
    def _tab_chiusura(self, tab):
        ctk.CTkLabel(
            tab, text="Riepilogo chiusura serata",
            font=ctk.CTkFont(size=16, weight="bold"), text_color=PALETTE["paper"],
        ).pack(anchor="w", pady=(4, 2))

        ctk.CTkLabel(
            tab, text="Totali incasso e distinta articoli venduti · caricamento "
                      "automatico all'avvio",
            font=ctk.CTkFont(size=11), text_color=PALETTE["muted"],
        ).pack(anchor="w")

        riga_ctrl = ctk.CTkFrame(tab, fg_color="transparent")
        riga_ctrl.pack(fill="x", pady=4)

        self.btn_carica_chiusura = ctk.CTkButton(
            riga_ctrl, text="🔄 Aggiorna", width=120, height=32,
            font=ctk.CTkFont(size=12), command=self._carica_chiusura,
        )
        self.btn_carica_chiusura.pack(side="left", padx=(0, 8))

        ctk.CTkLabel(riga_ctrl, text="Filtra:", font=ctk.CTkFont(size=11)).pack(
            side="left", padx=(0, 4),
        )

        self.entry_giorno = ctk.CTkEntry(
            riga_ctrl, width=40, height=32, placeholder_text="GG",
            font=ctk.CTkFont(size=11),
        )
        self.entry_giorno.pack(side="left", padx=2)

        self.entry_mese = ctk.CTkEntry(
            riga_ctrl, width=40, height=32, placeholder_text="MM",
            font=ctk.CTkFont(size=11),
        )
        self.entry_mese.insert(0, self.filter_mese)
        self.entry_mese.pack(side="left", padx=2)

        self.entry_anno = ctk.CTkEntry(
            riga_ctrl, width=60, height=32, placeholder_text="AAAA",
            font=ctk.CTkFont(size=11),
        )
        self.entry_anno.insert(0, self.filter_anno)
        self.entry_anno.pack(side="left", padx=2)

        self.entry_giorno.bind("<KeyRelease>", lambda e: self._filtra_chiusura())
        self.entry_mese.bind("<KeyRelease>", lambda e: self._filtra_chiusura())
        self.entry_anno.bind("<KeyRelease>", lambda e: self._filtra_chiusura())

        self.btn_stampa_chiusura = ctk.CTkButton(
            riga_ctrl, text="🖨️ Stampa Totali", width=120, height=32,
            fg_color=PALETTE["green"], hover_color="#2ecc71",
            text_color=PALETTE["ink"], font=ctk.CTkFont(size=12, weight="bold"),
            command=self._stampa_chiusura,
        )
        self.btn_stampa_chiusura.pack(side="right")

        self.lbl_stato_chiusura = ctk.CTkLabel(
            tab, text="Caricamento automatico in corso...",
            font=ctk.CTkFont(size=10), text_color=PALETTE["muted"],
        )
        self.lbl_stato_chiusura.pack(anchor="w", padx=4)

        colonne = ctk.CTkFrame(tab, fg_color="transparent")
        colonne.pack(fill="both", expand=True, pady=4)
        colonne.columnconfigure(0, weight=1)
        colonne.columnconfigure(1, weight=1)
        colonne.rowconfigure(0, weight=1)

        frame_serate = ctk.CTkFrame(colonne)
        frame_serate.grid(row=0, column=0, sticky="nsew", padx=(0, 3))
        ctk.CTkLabel(
            frame_serate, text="📊 Riepilogo Serate",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(anchor="w", padx=8, pady=(6, 3))

        self.scroll_serate = ctk.CTkScrollableFrame(frame_serate)
        self.scroll_serate.pack(fill="both", expand=True, padx=6, pady=(0, 6))

        self.container_serate = ctk.CTkFrame(self.scroll_serate, fg_color="transparent")
        self.container_serate.pack(fill="x")

        frame_articoli = ctk.CTkFrame(colonne)
        frame_articoli.grid(row=0, column=1, sticky="nsew", padx=(3, 0))
        ctk.CTkLabel(
            frame_articoli, text="🍝 Distinta Articoli (EUR)",
            font=ctk.CTkFont(size=12, weight="bold"),
        ).pack(anchor="w", padx=8, pady=(6, 3))

        self.lbl_periodo = ctk.CTkLabel(
            frame_articoli, text="Periodo: nessuno",
            font=ctk.CTkFont(size=10), text_color=PALETTE["muted"],
        )
        self.lbl_periodo.pack(anchor="w", padx=8)

        self.scroll_articoli = ctk.CTkScrollableFrame(frame_articoli)
        self.scroll_articoli.pack(fill="both", expand=True, padx=6, pady=(3, 6))

        self.container_articoli = ctk.CTkFrame(self.scroll_articoli, fg_color="transparent")
        self.container_articoli.pack(fill="x")

    def _carica_chiusura(self, automatico=False):
        """Carica il riepilogo serate. Il pulsante la chiama senza argomenti."""
        self.btn_carica_chiusura.configure(state="disabled", text="Caricamento...")
        threading.Thread(
            target=self._carica_chiusura_thread, args=(automatico,), daemon=True,
        ).start()

    def _carica_chiusura_thread(self, automatico=False):
        try:
            self.riepilogo_serate = fetch_riepilogo_serate(self.db)
            if automatico:
                # Il filtro si posiziona sulla serata più recente: aprendo il
                # programma a sagra finita si vede subito l'ultima serata, non
                # un mese vuoto.
                self.after(0, self._allinea_serata_recente)
            self.after(0, self._render_serate)
            messaggio = f"Caricate {len(self.riepilogo_serate)} serate"
            if automatico and self.riepilogo_serate:
                messaggio += " · filtro sulla serata più recente"
            self.after(0, lambda m=messaggio: self.lbl_stato_chiusura.configure(
                text=m, text_color=PALETTE["green"],
            ))
        except Exception:  # noqa: BLE001 - la GUI non deve morire
            log(traceback.format_exc())
            self.after(0, lambda: self.lbl_stato_chiusura.configure(
                text="Errore caricamento serate", text_color=PALETTE["red"],
            ))
        finally:
            self.after(0, lambda: self.btn_carica_chiusura.configure(
                state="normal", text="🔄 Aggiorna",
            ))
        self.after(0, self._filtra_chiusura)

    def _allinea_serata_recente(self):
        """Porta le caselle del filtro sulla data della serata più recente."""
        if not self.riepilogo_serate:
            return
        data = str(self.riepilogo_serate[0].data_serata)
        parti = data.split("-")
        if len(parti) != 3 or not all(p.isdigit() for p in parti):
            return
        anno, mese, giorno = parti
        self.entry_anno.delete(0, "end")
        self.entry_anno.insert(0, anno)
        self.entry_mese.delete(0, "end")
        self.entry_mese.insert(0, mese)
        self.entry_giorno.delete(0, "end")
        self.entry_giorno.insert(0, giorno)

    def _filtra_chiusura(self):
        """Debounce: una sola interrogazione dopo che l'operatore ha finito di digitare."""
        if self._filtro_job is not None:
            self.after_cancel(self._filtro_job)
        self._filtro_job = self.after(220, self._filtra_chiusura_adesso)

    def _filtra_chiusura_adesso(self):
        self._filtro_job = None
        giorno = self.entry_giorno.get().strip().zfill(2)
        mese = self.entry_mese.get().strip().zfill(2)
        anno = self.entry_anno.get().strip()

        self.filter_giorno = giorno if giorno else ""
        self.filter_mese = mese if mese else ""
        self.filter_anno = anno

        if anno and mese and giorno:
            pattern = f"{anno}-{mese}-{giorno}"
        elif anno and mese:
            pattern = f"{anno}-{mese}"
        elif anno:
            pattern = anno
        else:
            pattern = ""

        self.lbl_periodo.configure(text=f"Periodo: {pattern or 'Tutti'}")
        self._filtro_token += 1
        threading.Thread(
            target=self._carica_articoli_thread,
            args=(pattern, self._filtro_token), daemon=True,
        ).start()
        self._render_serate()

    def _carica_articoli_thread(self, pattern, token):
        try:
            dati = fetch_articoli_venduti(self.db, pattern)
        except Exception:  # noqa: BLE001 - la GUI non deve morire
            log(traceback.format_exc())
            return
        self.after(0, self._applica_articoli, dati, token)

    def _applica_articoli(self, dati, token):
        """Scarta le risposte superate: vince sempre l'ultimo filtro digitato."""
        if token != self._filtro_token:
            return
        self.articoli_venduti = dati
        self._render_articoli()

    def _render_serate(self):
        for w in self.container_serate.winfo_children():
            w.destroy()

        if not self.riepilogo_serate:
            ctk.CTkLabel(
                self.container_serate, text="Nessuna serata",
                text_color=PALETTE["muted"],
            ).pack(pady=20)
            return

        attiva = f"{self.filter_anno}-{self.filter_mese}-{self.filter_giorno}"
        for s in self.riepilogo_serate:
            selezionata = s.data_serata == attiva
            card = ctk.CTkFrame(
                self.container_serate,
                fg_color=PALETTE["amber_deep"] if selezionata else PALETTE["surface2"],
                corner_radius=6,
            )
            card.pack(fill="x", padx=5, pady=4)

            ctk.CTkLabel(
                card, text=f"📅 {s.data_serata}", font=ctk.CTkFont(size=13),
                text_color=PALETTE["paper"],
            ).pack(anchor="w", padx=10, pady=(8, 2))
            ctk.CTkLabel(
                card, text=f"Ordini: {s.numero_ordini}",
                text_color=PALETTE["paper"] if selezionata else PALETTE["muted"],
                font=ctk.CTkFont(size=11),
            ).pack(anchor="w", padx=10)
            ctk.CTkLabel(
                card, text=f"€ {s.totale_incasso:.2f}",
                font=ctk.CTkFont(size=16, weight="bold"),
                text_color=PALETTE["paper"] if selezionata else PALETTE["green"],
            ).pack(anchor="w", padx=10, pady=(0, 8))

    def _render_articoli(self):
        """Distinta per categoria con subtotali, coerente con il layout di stampa."""
        for w in self.container_articoli.winfo_children():
            w.destroy()

        if not self.articoli_venduti:
            ctk.CTkLabel(
                self.container_articoli, text="Nessun articolo",
                text_color=PALETTE["muted"],
            ).pack(pady=20)
            return

        categoria_corrente = None
        subtotale = 0.0
        totale_distinta = 0.0
        pezzi = 0

        for a in [*self.articoli_venduti, None]:
            nuova = a.categoria if a else None
            if nuova != categoria_corrente:
                if categoria_corrente is not None:
                    ctk.CTkLabel(
                        self.container_articoli,
                        text=f"Subtotale  {subtotale:.2f}",
                        anchor="e", font=ctk.CTkFont(size=11, weight="bold"),
                        text_color=PALETTE["muted"],
                    ).pack(fill="x", padx=12, pady=(0, 2))
                categoria_corrente = nuova
                subtotale = 0.0
                if categoria_corrente is not None:
                    ctk.CTkLabel(
                        self.container_articoli,
                        text=categoria_corrente.upper(),
                        anchor="w",
                        font=ctk.CTkFont(size=11, weight="bold"),
                        text_color=PALETTE["amber"],
                    ).pack(anchor="w", padx=5, pady=(8, 2))
            if a:
                ctk.CTkLabel(
                    self.container_articoli,
                    text=f"• {a.descrizione}  [x{a.quantita_totale}]  {a.totale:.2f}",
                    anchor="w", font=ctk.CTkFont(size=12),
                ).pack(anchor="w", padx=12, pady=2)
                subtotale += a.totale
                totale_distinta += a.totale
                pezzi += a.quantita_totale

        ctk.CTkFrame(
            self.container_articoli, height=2, fg_color=PALETTE["line"],
        ).pack(fill="x", padx=8, pady=(8, 4))
        ctk.CTkLabel(
            self.container_articoli,
            text=f"Pezzi {pezzi}   ·   TOTALE DISTINTA  {totale_distinta:.2f}",
            anchor="w", font=ctk.CTkFont(size=12, weight="bold"),
            text_color=PALETTE["green"],
        ).pack(anchor="w", padx=8, pady=(0, 8))

    def _stampa_chiusura(self):
        if not self.cfg.stampante:
            self.lbl_stato_chiusura.configure(
                text="⚠️ Configura prima la stampante", text_color=PALETTE["red"],
            )
            return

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
            self.lbl_stato_chiusura.configure(
                text="⚠️ Inserisci almeno anno e mese", text_color=PALETTE["red"],
            )
            return

        serate_nel_periodo = [
            s for s in self.riepilogo_serate if s.data_serata.startswith(pattern)
        ]
        totale = sum(s.totale_incasso for s in serate_nel_periodo)

        layout = costruisci_layout_stampa(pattern, totale, self.articoli_venduti)
        self.btn_stampa_chiusura.configure(state="disabled", text="Stampa...")
        threading.Thread(target=self._stampa_chiusura_thread, args=(layout,), daemon=True).start()

    def _stampa_chiusura_thread(self, layout):
        try:
            from stampante import stampa_testo
            stampa_testo(self.cfg.modalita_stampa, self.cfg.stampante, layout)
            self.after(0, lambda: self.lbl_stato_chiusura.configure(
                text="✅ Stampa inviata", text_color=PALETTE["green"],
            ))
        except Exception:  # noqa: BLE001 - la GUI non deve morire
            log(traceback.format_exc())
            self.after(0, lambda: self.lbl_stato_chiusura.configure(
                text="❌ Errore stampa", text_color=PALETTE["red"],
            ))
        finally:
            self.after(0, lambda: self.btn_stampa_chiusura.configure(
                state="normal", text="🖨️ Stampa Totali",
            ))

    # ------------------------------ STAMPANTE ------------------------------
    def _tab_stampante(self, tab):
        ctk.CTkLabel(
            tab, text="Stampante e modalita' di stampa",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(anchor="w", pady=(6, 4))

        riga = ctk.CTkFrame(tab, fg_color="transparent")
        riga.pack(fill="x", pady=4)

        self.combo = ctk.CTkComboBox(
            riga, values=elenco_stampanti() or ["-"], width=320, height=32,
            font=ctk.CTkFont(size=11), command=self._salva_stampante_live,
        )
        if self.cfg.stampante:
            self.combo.set(self.cfg.stampante)
        self.combo.pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            riga, text="Aggiorna elenco", width=120, height=32,
            fg_color=PALETTE["overlay"], hover_color=PALETTE["amber_deep"],
            text_color=PALETTE["paper"], font=ctk.CTkFont(size=11),
            command=self._aggiorna_stampanti,
        ).pack(side="left")

        riga2 = ctk.CTkFrame(tab, fg_color="transparent")
        riga2.pack(fill="x", pady=8)

        ctk.CTkLabel(riga2, text="Modalita':", font=ctk.CTkFont(size=11)).pack(
            side="left", padx=(0, 6),
        )

        self.combo_mode = ctk.CTkComboBox(
            riga2, values=["driver", "raw"], width=120, height=30,
            font=ctk.CTkFont(size=11), command=self._salva_mode_live,
        )
        self.combo_mode.set(self.cfg.modalita_stampa)
        self.combo_mode.pack(side="left")

        ctk.CTkLabel(
            riga2,
            text="driver = spooler Windows (taglio dal driver) · "
                 "raw = byte ESC/POS (taglio garantito)",
            font=ctk.CTkFont(size=10), text_color=PALETTE["muted"],
            wraplength=320, justify="left",
        ).pack(side="left", padx=8)

        self.var_cassa_veloce = ctk.BooleanVar(value=self.cfg.ignora_cassa_veloce)
        ctk.CTkCheckBox(
            tab, text="Ignora ordini in CASSA VELOCE",
            variable=self.var_cassa_veloce, command=self._salva_cassa_live,
        ).pack(anchor="w", pady=4)

        self.var_talloncini = ctk.BooleanVar(value=self.cfg.talloncini_attivi)
        ctk.CTkCheckBox(
            tab, text="Abilita stampa talloncini (uno per pezzo)",
            variable=self.var_talloncini, command=self._salva_talloncini_live,
        ).pack(anchor="w", pady=4)

        ctk.CTkLabel(
            tab,
            text="Disattivando, il demone intercetta gli ordini ma non stampa. "
                 "Utile per pause o malfunzionamenti stampante.",
            font=ctk.CTkFont(size=10), text_color=PALETTE["muted"],
            wraplength=600, justify="left",
        ).pack(anchor="w", padx=(26, 0))

        self.var_log = ctk.BooleanVar(value=self.cfg.log_attivo)
        ctk.CTkCheckBox(
            tab, text="Produci il file di log (talloncini_daemon.log)",
            variable=self.var_log, command=self._salva_log_live,
        ).pack(anchor="w", pady=4)

        ctk.CTkLabel(
            tab,
            text="Disattivandolo si interrompe la scrittura su file: "
                 "in caso di problemi riattivalo prima di chiedere assistenza.",
            font=ctk.CTkFont(size=10), text_color=PALETTE["muted"],
            wraplength=600, justify="left",
        ).pack(anchor="w", padx=(26, 0))

        ctk.CTkButton(
            tab, text="Stampa talloncino di TEST", height=34,
            fg_color=PALETTE["blue"], hover_color="#7ad4ff",
            text_color=PALETTE["ink"], font=ctk.CTkFont(size=12, weight="bold"),
            command=self.test_stampa,
        ).pack(anchor="w", pady=6)

        ctk.CTkButton(
            tab, text="Salva configurazione", height=32,
            font=ctk.CTkFont(size=12), command=self.salva_cfg,
        ).pack(anchor="w", pady=2)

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
        modalita = self.cfg.modalita_stampa
        threading.Thread(
            target=self._test_stampa_thread, args=(modalita, stampante), daemon=True,
        ).start()

    def _test_stampa_thread(self, modalita, stampante):
        try:
            stampa_talloncino(modalita, stampante, "TEST STAMPANTE", 0)
            log(f"Stampa di test inviata a {stampante} [{modalita}]")
        except Exception:  # noqa: BLE001 - la GUI non deve morire
            log("Errore durante la stampa di test:")
            log(traceback.format_exc())

    # ------------------------------ ARTICOLI ------------------------------
    def _tab_articoli(self, tab):
        ctk.CTkLabel(
            tab, text="Articoli che generano talloncini multipli",
            font=ctk.CTkFont(size=16, weight="bold"),
        ).pack(anchor="w", pady=(6, 4))

        riga = ctk.CTkFrame(tab, fg_color="transparent")
        riga.pack(fill="x", pady=4)

        ctk.CTkLabel(riga, text="Reparto di appoggio:", font=ctk.CTkFont(size=11)).pack(
            side="left", padx=(0, 6),
        )

        self.reparti = self.db.reparti_disponibili() or ["reparto3"]
        labels = [REPARTO_LABEL.get(r, r) for r in self.reparti]

        self.combo_reparto = ctk.CTkComboBox(
            riga, values=labels, width=140, height=30,
            font=ctk.CTkFont(size=11), command=self._cambia_reparto,
        )
        attuale = self.cfg.reparto_appoggio
        if attuale in self.reparti:
            self.combo_reparto.set(REPARTO_LABEL.get(attuale, attuale))
        self.combo_reparto.pack(side="left")

        self.lbl_conteggio = ctk.CTkLabel(
            riga, text="", font=ctk.CTkFont(size=11, weight="bold"),
            text_color=PALETTE["green"],
        )
        self.lbl_conteggio.pack(side="right")

        self.entry_filtro = ctk.CTkEntry(
            tab, placeholder_text="Filtra articoli...", height=30,
            font=ctk.CTkFont(size=11),
        )
        self.entry_filtro.pack(fill="x", pady=4)
        self.entry_filtro.bind("<KeyRelease>", lambda e: self._render_articoli())

        self.scroll = ctk.CTkScrollableFrame(tab, fg_color=PALETTE["surface2"])
        self.scroll.pack(fill="both", expand=True, pady=2)
        self._carica_articoli()
        self._render_articoli()

        self.btn_flag = ctk.CTkButton(
            tab, text="", height=30,
            fg_color=PALETTE["overlay"], hover_color=PALETTE["amber_deep"],
            text_color=PALETTE["paper"], font=ctk.CTkFont(size=11),
            command=self.flagga_reparto,
        )
        self.btn_flag.pack(fill="x", pady=2)
        self._aggiorna_testo_flag()

        ctk.CTkButton(
            tab, text="Salva articoli selezionati", height=32,
            font=ctk.CTkFont(size=11), command=self.salva_cfg,
        ).pack(fill="x", pady=2)

    def _carica_articoli(self):
        self.articoli = []
        self.checks = {}

        for a in self.db.query("SELECT id, descrizione FROM articoli ORDER BY descrizione"):
            var = ctk.BooleanVar(value=a["id"] in self.cfg.articoli_ids)
            var.trace_add("write", lambda *args: self._aggiorna_conteggio())
            self.checks[a["id"]] = (var, a["descrizione"])
            self.articoli.append((a["id"], a["descrizione"]))

    def _render_articoli(self):
        filtro = self.entry_filtro.get().strip().lower() if hasattr(self, "entry_filtro") else ""

        for w in self.scroll.winfo_children():
            w.destroy()

        for aid, desc in self.articoli:
            if filtro and filtro not in desc.lower():
                continue
            var, _ = self.checks[aid]
            ctk.CTkCheckBox(self.scroll, text=desc, variable=var).pack(anchor="w", pady=2)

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

    def _aggiorna_testo_flag(self, *_):
        lbl = self.combo_reparto.get() if hasattr(self, "combo_reparto") else "Reparto 3"
        self.btn_flag.configure(text=f"Flagga tutti gli articoli con COPIA {lbl.upper()}")

    def flagga_reparto(self):
        """Flagga tutti gli articoli del reparto selezionato."""
        rep = self.reparto_selezionato()
        try:
            ids = {
                r["id"]
                for r in self.db.query(f"SELECT id FROM articoli WHERE copia_{rep}")
            }
        except Exception as err:  # noqa: BLE001 - la GUI deve restare responsiva
            log(f"Errore query flagga_reparto: {err}")
            ids = set()

        for aid, (var, _) in self.checks.items():
            var.set(aid in ids)
        log(f"Pre-selezione applicata su copia_{rep}: {len(ids)} articoli")

    # ============================== FOOTER ==============================
    def _build_footer(self):
        foot = ctk.CTkFrame(self, fg_color=PALETTE["surface"], corner_radius=10)
        foot.pack(fill="x", padx=10, pady=(4, 8))

        self.lbl_stato = ctk.CTkLabel(
            foot, text="", font=ctk.CTkFont(size=11), text_color=PALETTE["paper"],
        )
        self.lbl_stato.pack(side="left", padx=12, pady=6)

        ctk.CTkLabel(
            foot, text="worker attivo · F1 per il manuale",
            font=ctk.CTkFont(size=10, weight="bold"), text_color=PALETTE["green"],
        ).pack(side="right", padx=(4, 12))

    def salva_cfg(self):
        self.cfg.set_stampante(self.combo.get())
        self.cfg.set_ignora_cassa_veloce(self.var_cassa_veloce.get())
        self.cfg.set_talloncini_attivi(self.var_talloncini.get())
        self.cfg.set_log_attivo(self.var_log.get())
        set_attivo(self.var_log.get())
        self.cfg.set_reparto_appoggio(self.reparto_selezionato())
        self.cfg.set_articoli(
            [i for i, (v, _) in self.checks.items() if v.get()],
            [d for _, (v, d) in self.checks.items() if v.get()],
        )
        self.cfg.save()
        self._aggiorna_pillole()
        log(
            f"Config salvata: {self.cfg.stampante} / "
            f"appoggio={self.cfg.reparto_appoggio} / "
            f"{len(self.cfg.articoli_ids)} articoli"
        )

    def aggiorna_stato(self):
        self.lbl_stato.configure(
            text=f"Ultimo ordine letto: {self.stats['ultimo_ordine']}   ·   "
                 f"Talloncini stampati: {self.stats['talloncini']}"
        )
        self.after(600, self.aggiorna_stato)