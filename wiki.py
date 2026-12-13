"""Manuale d'uso del Talloncini Daemon: lettore del testo + finestra operativa.

Il testo NON vive piu' nel codice: sta in manuale.json, impacchettato
dall'eseguibile con --add-data e risolto a runtime (sys._MEIPASS quando
congelato, cartella del modulo in sviluppo). Modificare il manuale significa
modificare il JSON e ricompilare, senza toccare la logica della finestra.

Se il file manca o e' corrotto, la finestra mostra un capitolo di servizio e
scrive nel diario: il manuale non deve mai far crashare l'app.
"""
import json
import sys
from contextlib import suppress
from pathlib import Path

import customtkinter as ctk

from logger import log
from tema import PALETTE
from versione import NOME_PRODOTTO

NOME_FILE_MANUALE = "manuale.json"


def percorso_manuale() -> Path:
    """Percorso del manuale: dentro l'exe congelato o accanto al modulo."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / NOME_FILE_MANUALE


def carica_manuale() -> list:
    """Carica le sezioni dal JSON; in caso di problemi ritorna il fallback."""
    percorso = percorso_manuale()
    try:
        with open(percorso, encoding="utf-8") as f:
            dati = json.load(f)
        sezioni = dati["sezioni"] if isinstance(dati, dict) else dati
        if not isinstance(sezioni, list) or not sezioni:
            raise ValueError("struttura del manuale non valida")
        return sezioni
    except Exception as err:  # noqa: BLE001 - il manuale non deve rompere l'app
        log(f"Manuale non caricato da {percorso}: {err}")
        return _FALLBACK


_FALLBACK = [
    {
        "titolo": "Manuale non disponibile",
        "breve": "Il testo del manuale non e' stato caricato",
        "blocchi": [
            ["p", (
                "Il file manuale.json non e' stato trovato o non e' leggibile. "
                "Se stai usando l'eseguibile, ricompilalo con build.ps1: il "
                "pacchetto deve includere manuale.json fra i dati."
            )],
            ["warn", (
                "Nel frattempo le funzioni del programma restano disponibili: "
                "il manuale e' solo documentazione, non logica di stampa."
            )],
        ],
    },
]

SEZIONI = carica_manuale()


def _testo_sezione(sezione):
    """Testo piatto di una sezione, usato dalla ricerca."""
    parti = [sezione["titolo"], sezione["breve"]]
    for _, corpo in sezione["blocchi"]:
        if isinstance(corpo, str):
            parti.append(corpo)
        elif isinstance(corpo, dict):
            parti.append(str(corpo.get("caption", "")))
            parti.extend(str(x) for x in corpo.get("righe", []))
        elif isinstance(corpo, list):
            for voce in corpo:
                if isinstance(voce, (tuple, list)):
                    parti.extend(str(x) for x in voce)
                else:
                    parti.append(str(voce))
    return " ".join(parti).lower()


class WikiWindow(ctk.CTkToplevel):
    """Manuale operativo: indice a sinistra, contenuto a destra, ricerca in alto."""

    LARGHEZZA = 800
    ALTEZZA = 600
    LARGHEZZA_TESTO = 496

    def __init__(self, master):
        super().__init__(master)
        self.title(f"Manuale d'uso · {NOME_PRODOTTO}")
        self.configure(fg_color=PALETTE["bg"])
        self.resizable(False, False)
        self.transient(master)

        self._master = master
        self._indice = list(range(len(SEZIONI)))
        self._corrente = 0
        self._bottoni = {}

        self._build_header()
        self._build_body()
        self._build_footer()

        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<F1>", lambda e: self.entry_cerca.focus_set())
        self.bind("<Control-f>", lambda e: self.entry_cerca.focus_set())
        self.bind("<Prior>", lambda e: self._passo(-1))
        self.bind("<Next>", lambda e: self._passo(1))

        self._popola_sidebar()
        self._mostra(0)
        self._centra()
        # CustomTkinter applica lo scaling in ritardo: riapplichiamo la geometria.
        self.after(220, self._centra)
        self.after(250, self.lift)
        self.after(280, self.focus_force)

    # ------------------------------ geometria ------------------------------
    def _centra(self):
        self.update_idletasks()
        x, y = 120, 80
        with suppress(AttributeError, RuntimeError, ValueError):
            x = self._master.winfo_rootx() + max(
                0, (self._master.winfo_width() - self.LARGHEZZA) // 2)
            y = self._master.winfo_rooty() + max(
                0, (self._master.winfo_height() - self.ALTEZZA) // 2)
        self.geometry(f"{self.LARGHEZZA}x{self.ALTEZZA}+{x}+{y}")

    # ------------------------------ header ------------------------------
    def _build_header(self):
        head = ctk.CTkFrame(self, fg_color=PALETTE["surface"], corner_radius=10)
        head.pack(fill="x", padx=10, pady=(8, 4))

        testi = ctk.CTkFrame(head, fg_color="transparent")
        testi.pack(side="left", padx=12, pady=6)
        ctk.CTkLabel(
            testi, text="MANUALE D'USO",
            font=ctk.CTkFont(size=17, weight="bold"), text_color=PALETTE["amber"],
        ).pack(anchor="w")
        ctk.CTkLabel(
            testi, text="Guida operativa per il servizio di sagra",
            font=ctk.CTkFont(size=11), text_color=PALETTE["muted"],
        ).pack(anchor="w")

        ctk.CTkButton(
            head, text="✕", width=30, height=28, corner_radius=8,
            fg_color=PALETTE["overlay"], hover_color=PALETTE["red"],
            text_color=PALETTE["paper"], font=ctk.CTkFont(size=13, weight="bold"),
            command=self.destroy,
        ).pack(side="right", padx=(6, 12), pady=6)

        self.entry_cerca = ctk.CTkEntry(
            head, width=196, height=28, placeholder_text="Cerca nel manuale...",
            font=ctk.CTkFont(size=11),
        )
        self.entry_cerca.pack(side="right", padx=6, pady=6)
        self.entry_cerca.bind("<KeyRelease>", lambda e: self._cerca())

        self.lbl_risultati = ctk.CTkLabel(
            head, text=f"{len(SEZIONI)} capitoli",
            font=ctk.CTkFont(size=10, weight="bold"), text_color=PALETTE["blue"],
        )
        self.lbl_risultati.pack(side="right", padx=6)

    # ------------------------------ corpo ------------------------------
    def _build_body(self):
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=10, pady=2)

        lato = ctk.CTkFrame(
            body, fg_color=PALETTE["surface"], corner_radius=10, width=190)
        lato.pack(side="left", fill="y", padx=(0, 6))
        lato.pack_propagate(False)
        ctk.CTkLabel(
            lato, text="INDICE", font=ctk.CTkFont(size=10, weight="bold"),
            text_color=PALETTE["muted"],
        ).pack(anchor="w", padx=12, pady=(10, 4))

        self.nav = ctk.CTkScrollableFrame(lato, fg_color=PALETTE["surface"])
        self.nav.pack(fill="both", expand=True, padx=6, pady=(0, 8))

        destra = ctk.CTkFrame(body, fg_color=PALETTE["surface"], corner_radius=10)
        destra.pack(side="left", fill="both", expand=True)

        self.area = ctk.CTkScrollableFrame(destra, fg_color=PALETTE["surface"])
        self.area.pack(fill="both", expand=True, padx=8, pady=8)
        self.contenuto = ctk.CTkFrame(self.area, fg_color="transparent")
        self.contenuto.pack(fill="x")

    # ------------------------------ footer ------------------------------
    def _build_footer(self):
        foot = ctk.CTkFrame(self, fg_color=PALETTE["surface"], corner_radius=10)
        foot.pack(fill="x", padx=10, pady=(4, 8))

        ctk.CTkLabel(
            foot, text="Ctrl+F cerca · PagSu/PagGiu' cambia capitolo · Esc chiude",
            font=ctk.CTkFont(size=10), text_color=PALETTE["muted"],
        ).pack(side="left", padx=12, pady=7)

        ctk.CTkButton(
            foot, text="Chiudi", width=78, height=28,
            font=ctk.CTkFont(size=11), command=self.destroy,
        ).pack(side="right", padx=(6, 12), pady=6)

        self.btn_next = ctk.CTkButton(
            foot, text="Successivo ▸", width=106, height=28,
            fg_color=PALETTE["overlay"], hover_color=PALETTE["amber_deep"],
            text_color=PALETTE["paper"], font=ctk.CTkFont(size=11),
            command=lambda: self._passo(1),
        )
        self.btn_next.pack(side="right", padx=3, pady=6)

        self.btn_prev = ctk.CTkButton(
            foot, text="◂ Precedente", width=106, height=28,
            fg_color=PALETTE["overlay"], hover_color=PALETTE["amber_deep"],
            text_color=PALETTE["paper"], font=ctk.CTkFont(size=11),
            command=lambda: self._passo(-1),
        )
        self.btn_prev.pack(side="right", padx=3, pady=6)

        self.lbl_posizione = ctk.CTkLabel(
            foot, text="", font=ctk.CTkFont(size=10, weight="bold"),
            text_color=PALETTE["amber"],
        )
        self.lbl_posizione.pack(side="right", padx=8)

    # ------------------------------ navigazione ------------------------------
    def _popola_sidebar(self):
        for w in self.nav.winfo_children():
            w.destroy()
        self._bottoni = {}

        if not self._indice:
            ctk.CTkLabel(
                self.nav, text="Nessun capitolo\ncorrisponde alla ricerca.",
                font=ctk.CTkFont(size=11), text_color=PALETTE["muted"], justify="left",
            ).pack(anchor="w", padx=8, pady=10)
            return

        for numero, idx in enumerate(self._indice, start=1):
            btn = ctk.CTkButton(
                self.nav, text=f"{numero:02d}  {SEZIONI[idx]['titolo']}",
                anchor="w", height=30, corner_radius=6,
                fg_color="transparent", hover_color=PALETTE["overlay"],
                text_color=PALETTE["muted"], font=ctk.CTkFont(size=11),
                command=lambda i=idx: self._mostra(i),
            )
            btn.pack(fill="x", padx=2, pady=2)
            self._bottoni[idx] = btn

    def _stile_sidebar(self):
        for idx, btn in self._bottoni.items():
            attivo = idx == self._corrente
            btn.configure(
                fg_color=PALETTE["amber_deep"] if attivo else "transparent",
                text_color=PALETTE["paper"] if attivo else PALETTE["muted"],
                font=ctk.CTkFont(size=11, weight="bold" if attivo else "normal"),
            )

    def _cerca(self):
        query = self.entry_cerca.get().strip().lower()
        if query:
            self._indice = [
                i for i, s in enumerate(SEZIONI) if query in _testo_sezione(s)
            ]
        else:
            self._indice = list(range(len(SEZIONI)))

        self.lbl_risultati.configure(
            text=(f"{len(self._indice)} risultati" if query
                  else f"{len(SEZIONI)} capitoli"),
            text_color=PALETTE["blue"] if self._indice else PALETTE["red"],
        )
        self._popola_sidebar()

        if self._indice:
            self._mostra(
                self._corrente if self._corrente in self._indice else self._indice[0])
            return

        self._svuota()
        ctk.CTkLabel(
            self.contenuto, text="Nessun risultato",
            font=ctk.CTkFont(size=16, weight="bold"), text_color=PALETTE["amber"],
        ).pack(anchor="w", pady=(6, 4))
        ctk.CTkLabel(
            self.contenuto,
            text=(
                f"Nessun capitolo contiene \"{self.entry_cerca.get().strip()}\". "
                "Prova con una parola piu' corta: taglio, stampante, ristampa, "
                "coperti, asporto, omaggi, pagamenti, resto, sospesi, backup, note."
            ),
            font=ctk.CTkFont(size=12), text_color=PALETTE["muted"],
            wraplength=self.LARGHEZZA_TESTO, justify="left",
        ).pack(anchor="w")
        self.lbl_posizione.configure(text="0 / 0")
        self.btn_prev.configure(state="disabled")
        self.btn_next.configure(state="disabled")

    def _passo(self, delta):
        if not self._indice:
            return
        pos = (self._indice.index(self._corrente)
               if self._corrente in self._indice else 0)
        pos = max(0, min(len(self._indice) - 1, pos + delta))
        self._mostra(self._indice[pos])

    def _svuota(self):
        for w in self.contenuto.winfo_children():
            w.destroy()

    def _mostra(self, idx):
        self._corrente = idx
        sezione = SEZIONI[idx]
        self._svuota()

        ctk.CTkLabel(
            self.contenuto, text=sezione["titolo"],
            font=ctk.CTkFont(size=19, weight="bold"), text_color=PALETTE["amber"],
            wraplength=self.LARGHEZZA_TESTO, justify="left",
        ).pack(anchor="w", pady=(2, 0))
        ctk.CTkLabel(
            self.contenuto, text=sezione["breve"],
            font=ctk.CTkFont(size=11), text_color=PALETTE["muted"],
            wraplength=self.LARGHEZZA_TESTO, justify="left",
        ).pack(anchor="w", pady=(0, 8))
        ctk.CTkFrame(
            self.contenuto, height=2, fg_color=PALETTE["amber_deep"],
        ).pack(fill="x", pady=(0, 10))

        for tipo, corpo in sezione["blocchi"]:
            self._blocco(tipo, corpo)

        self._stile_sidebar()
        if self._indice:
            pos = self._indice.index(idx) + 1 if idx in self._indice else 1
            self.lbl_posizione.configure(text=f"{pos} / {len(self._indice)}")
            self.btn_prev.configure(state="normal" if pos > 1 else "disabled")
            self.btn_next.configure(
                state="normal" if pos < len(self._indice) else "disabled")
        self._scroll_su()

    def _scroll_su(self):
        with suppress(AttributeError, RuntimeError, ValueError):
            self.area.update_idletasks()
            self.area._parent_canvas.yview_moveto(0.0)

    # ------------------------------ blocchi ------------------------------
    def _blocco(self, tipo, corpo):
        if tipo == "p":
            ctk.CTkLabel(
                self.contenuto, text=corpo, font=ctk.CTkFont(size=12),
                text_color=PALETTE["paper"],
                wraplength=self.LARGHEZZA_TESTO, justify="left",
            ).pack(anchor="w", pady=(0, 8))

        elif tipo == "h":
            ctk.CTkLabel(
                self.contenuto, text=corpo,
                font=ctk.CTkFont(size=13, weight="bold"), text_color=PALETTE["blue"],
                wraplength=self.LARGHEZZA_TESTO, justify="left",
            ).pack(anchor="w", pady=(6, 4))

        elif tipo == "ul":
            for voce in corpo:
                riga = ctk.CTkFrame(self.contenuto, fg_color="transparent")
                riga.pack(fill="x", pady=1)
                ctk.CTkLabel(
                    riga, text="▸", font=ctk.CTkFont(size=12, weight="bold"),
                    text_color=PALETTE["amber"], width=16,
                ).pack(side="left", anchor="n")
                ctk.CTkLabel(
                    riga, text=voce, font=ctk.CTkFont(size=12),
                    text_color=PALETTE["paper"],
                    wraplength=self.LARGHEZZA_TESTO - 22, justify="left",
                ).pack(side="left", fill="x", expand=True)

        elif tipo == "steps":
            for numero, voce in enumerate(corpo, start=1):
                riga = ctk.CTkFrame(self.contenuto, fg_color="transparent")
                riga.pack(fill="x", pady=2)
                ctk.CTkLabel(
                    riga, text=str(numero), width=22, height=22, corner_radius=11,
                    fg_color=PALETTE["amber_deep"], text_color=PALETTE["paper"],
                    font=ctk.CTkFont(size=11, weight="bold"),
                ).pack(side="left", anchor="n", padx=(0, 6))
                ctk.CTkLabel(
                    riga, text=voce, font=ctk.CTkFont(size=12),
                    text_color=PALETTE["paper"],
                    wraplength=self.LARGHEZZA_TESTO - 30, justify="left",
                ).pack(side="left", fill="x", expand=True)

        elif tipo == "kv":
            for chiave, valore in corpo:
                card = ctk.CTkFrame(
                    self.contenuto, fg_color=PALETTE["surface2"], corner_radius=6)
                card.pack(fill="x", pady=2)
                ctk.CTkLabel(
                    card, text=chiave, font=ctk.CTkFont(size=12, weight="bold"),
                    text_color=PALETTE["amber"],
                    wraplength=self.LARGHEZZA_TESTO - 24, justify="left",
                ).pack(anchor="w", padx=10, pady=(6, 0))
                ctk.CTkLabel(
                    card, text=valore, font=ctk.CTkFont(size=11),
                    text_color=PALETTE["paper"],
                    wraplength=self.LARGHEZZA_TESTO - 24, justify="left",
                ).pack(anchor="w", padx=10, pady=(0, 6))

        elif tipo == "code":
            box = ctk.CTkFrame(
                self.contenuto, fg_color=PALETTE["bg"], corner_radius=6,
                border_width=1, border_color=PALETTE["line"],
            )
            box.pack(fill="x", pady=(2, 8))
            barra = ctk.CTkFrame(box, fg_color="transparent")
            barra.pack(fill="x", padx=8, pady=(6, 0))
            ctk.CTkLabel(
                barra, text="ESEMPIO", font=ctk.CTkFont(size=9, weight="bold"),
                text_color=PALETTE["muted"],
            ).pack(side="left")
            btn = ctk.CTkButton(
                barra, text="Copia", width=58, height=22, corner_radius=6,
                fg_color=PALETTE["overlay"], hover_color=PALETTE["amber_deep"],
                text_color=PALETTE["paper"], font=ctk.CTkFont(size=10),
            )
            btn.configure(command=lambda t=corpo, b=btn: self._copia(t, b))
            btn.pack(side="right")
            ctk.CTkLabel(
                box, text=corpo, font=ctk.CTkFont(family="Consolas", size=11),
                text_color=PALETTE["green"], justify="left", anchor="w",
                wraplength=self.LARGHEZZA_TESTO - 24,
            ).pack(fill="x", padx=10, pady=(2, 8))

        elif tipo == "ticket":
            self._blocco_ticket(corpo)

        elif tipo == "warn":
            self._box_avviso(corpo, PALETTE["amber"], "ATTENZIONE")

        elif tipo == "ok":
            self._box_avviso(corpo, PALETTE["green"], "NOTA UTILE")

    def _blocco_ticket(self, dati):
        """Anteprima dei talloncini su carta termica: il soggetto del programma."""
        ctk.CTkLabel(
            self.contenuto, text=dati["caption"], font=ctk.CTkFont(size=11),
            text_color=PALETTE["muted"],
            wraplength=self.LARGHEZZA_TESTO, justify="left",
        ).pack(anchor="w", pady=(2, 6))

        fila = ctk.CTkFrame(self.contenuto, fg_color="transparent")
        fila.pack(fill="x", pady=(0, 10))
        righe = dati["righe"]
        for _ in range(max(1, int(dati.get("copie", 1)))):
            scontrino = ctk.CTkFrame(
                fila, fg_color=PALETTE["paper"], corner_radius=3,
                border_width=1, border_color=PALETTE["muted"], width=150,
            )
            scontrino.pack(side="left", padx=(0, 8))
            ctk.CTkLabel(
                scontrino, text="- - - - - - - - - - - -",
                font=ctk.CTkFont(family="Consolas", size=9),
                text_color=PALETTE["muted"],
            ).pack(padx=8, pady=(6, 2))
            ctk.CTkLabel(
                scontrino, text=righe[0],
                font=ctk.CTkFont(family="Consolas", size=13, weight="bold"),
                text_color=PALETTE["ink"],
            ).pack(padx=8)
            for riga in righe[1:]:
                ctk.CTkLabel(
                    scontrino, text=riga,
                    font=ctk.CTkFont(family="Consolas", size=11),
                    text_color=PALETTE["ink"],
                ).pack(padx=8)
            ctk.CTkLabel(
                scontrino, text="- - - - - - - - - - - -",
                font=ctk.CTkFont(family="Consolas", size=9),
                text_color=PALETTE["muted"],
            ).pack(padx=8, pady=(2, 6))

    def _box_avviso(self, testo, colore, etichetta):
        box = ctk.CTkFrame(
            self.contenuto, fg_color=PALETTE["surface2"], corner_radius=6,
            border_width=1, border_color=colore,
        )
        box.pack(fill="x", pady=(2, 8))
        ctk.CTkLabel(
            box, text=etichetta, font=ctk.CTkFont(size=9, weight="bold"),
            text_color=colore,
        ).pack(anchor="w", padx=10, pady=(6, 0))
        ctk.CTkLabel(
            box, text=testo, font=ctk.CTkFont(size=11),
            text_color=PALETTE["paper"],
            wraplength=self.LARGHEZZA_TESTO - 24, justify="left",
        ).pack(anchor="w", padx=10, pady=(0, 8))

    def _copia(self, testo, bottone):
        self.clipboard_clear()
        self.clipboard_append(testo)
        bottone.configure(
            text="Copiato ✓", fg_color=PALETTE["green"], text_color=PALETTE["ink"])
        self.after(1200, lambda b=bottone: b.configure(
            text="Copia", fg_color=PALETTE["overlay"], text_color=PALETTE["paper"]))