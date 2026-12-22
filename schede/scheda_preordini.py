"""Scheda Preordini: sync listino, server web, import in cassa, diario di servizio.

Layout compatto: il flag dell'import automatico e il suo intervallo vivono
nella stessa riga del pulsante "Importa in cassa"; nessun percorso su disco a
schermo. Il Diario si prende tutto lo spazio verticale che resta.
"""
import importlib
import pathlib
import threading
import traceback
import webbrowser
from tkinter import messagebox

import customtkinter as ctk

import importa_preordini
from logger import log
from preordini import (
    PORTA_DEFAULT,
    ServerWeb,
    menu,
    preordini_pendenti,
    prepara_cartella,
    sincronizza_articoli,
)
from tema import PALETTE


def _attributo(modulo: str, nome: str):
    """Valore di un attributo di modulo, o None se il modulo non esiste.

    Il sondaggio dei nomi alternativi e' previsto che fallisca: non e' un
    errore da segnalare, per questo non si logga nulla.
    """
    try:
        return getattr(importlib.import_module(modulo), nome, None)
    except ImportError:
        return None


def _percorso_log() -> pathlib.Path:
    for modulo, attr in (("logger", "FILE_LOG"), ("logger", "PERCORSO_LOG"),
                         ("percorsi", "FILE_LOG"), ("percorsi", "LOG_FILE")):
        valore = _attributo(modulo, attr)
        if valore:
            return pathlib.Path(valore)
    from percorsi import SAGRA_DIR
    return SAGRA_DIR / "talloncini_daemon.log"


_PAROLE_DIARIO = ("reordin", "mport", "incronizz", "erver web", "ampione")


def _coda_diario(n: int = 16) -> str:
    try:
        testo = _percorso_log().read_text(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001 - il diario non deve rompere la scheda
        return "Log non ancora disponibile."
    righe = [r for r in testo.splitlines() if r.strip()]
    filtrate = [r for r in righe if any(p in r for p in _PAROLE_DIARIO)]
    return "\n".join((filtrate or righe)[-n:]) or "Nessuna riga di log."


class SchedaPreordini:
    def _riga(self, tab, pesi):
        """Riga piena con griglia: sfondo solido, niente sovrapposizioni."""
        frame = ctk.CTkFrame(tab, fg_color=PALETTE["surface2"], corner_radius=8)
        frame.pack(fill="x", pady=2)
        for colonna, peso in pesi.items():
            frame.columnconfigure(colonna, weight=peso)
        return frame

    def _tab_preordini(self, tab):
        self._pre_server = ServerWeb(PORTA_DEFAULT)

        ctk.CTkLabel(tab, text="Preordini dal telefono",
                     font=self._f("h1", size=15, weight="bold"),
                     text_color=PALETTE["paper"]).pack(anchor="w", pady=(2, 0))
        ctk.CTkLabel(
            tab,
            text="Listino copiato in un database separato: la pagina web legge e scrive "
                 "solo li'. I preordini salvati restano in attesa di import in cassa.",
            font=self._f("hint", size=10), text_color=PALETTE["muted"],
            wraplength=680, justify="left").pack(anchor="w", pady=(0, 3))

        r1 = self._riga(tab, {1: 1})
        self.btn_sync_pre = ctk.CTkButton(
            r1, text="Sincronizzazione", width=150, height=28,
            font=self._f("btn12", size=12, weight="bold"), command=self._sincronizza)
        self.btn_sync_pre.grid(row=0, column=0, padx=(8, 8), pady=5, sticky="w")
        self.lbl_sync_pre = ctk.CTkLabel(
            r1, text="Copia articoli e prezzi dal database ufficiale.",
            font=self._f("hint", size=10), text_color=PALETTE["muted"],
            wraplength=450, justify="left", anchor="w")
        self.lbl_sync_pre.grid(row=0, column=1, padx=(0, 8), pady=5, sticky="ew")

        r2 = self._riga(tab, {2: 1})
        self.btn_web_pre = ctk.CTkButton(
            r2, text="Avvia pagina web", width=150, height=28,
            fg_color=PALETTE["green"], hover_color="#2ecc71",
            text_color=PALETTE["ink"], font=self._f("btn12", size=12, weight="bold"),
            command=self._toggle_web)
        self.btn_web_pre.grid(row=0, column=0, padx=(8, 8), pady=5, sticky="w")
        self.btn_apri_pre = ctk.CTkButton(
            r2, text="Apri nel browser", width=126, height=28,
            fg_color=PALETTE["overlay"], text_color=PALETTE["paper"],
            font=self._f("chip", size=11), command=self._apri_browser)
        self.btn_apri_pre.grid(row=0, column=1, padx=(0, 8), pady=5, sticky="w")
        self.lbl_web_pre = ctk.CTkLabel(
            r2, text="Server fermo.", font=self._f("hint", size=10),
            text_color=PALETTE["muted"], wraplength=340, justify="left", anchor="w")
        self.lbl_web_pre.grid(row=0, column=2, padx=(0, 8), pady=5, sticky="ew")

        # pulsante di import + automatismo, tutto su una riga sola
        r3 = self._riga(tab, {5: 1})
        self.btn_import_pre = ctk.CTkButton(
            r3, text="Importa in cassa", width=150, height=28,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_deep"],
            text_color=PALETTE["ink"], font=self._f("btn12", size=12, weight="bold"),
            command=self._importa_in_cassa)
        self.btn_import_pre.grid(row=0, column=0, padx=(8, 10), pady=5, sticky="w")
        self.var_import_auto = ctk.BooleanVar(value=self.cfg.preordini_import_auto)
        self.chk_auto = ctk.CTkCheckBox(
            r3, text="Import automatico", variable=self.var_import_auto,
            font=self._f("sottotitolo", size=11), height=24, checkbox_width=18,
            checkbox_height=18, border_width=2,
            fg_color=PALETTE["amber"], hover_color=PALETTE["amber_deep"],
            text_color=PALETTE["paper"], command=self._toggle_import_auto)
        self.chk_auto.grid(row=0, column=1, padx=(0, 8), pady=5, sticky="w")
        ctk.CTkLabel(r3, text="ogni", font=self._f("hint", size=10),
                     text_color=PALETTE["muted"]).grid(row=0, column=2, sticky="w")
        self.entry_intervallo = ctk.CTkEntry(r3, width=46, height=24,
                                             font=self._f("chip", size=11),
                                             justify="center")
        self.entry_intervallo.insert(0, str(self.cfg.preordini_import_intervallo))
        self.entry_intervallo.grid(row=0, column=3, padx=4, pady=5, sticky="w")
        ctk.CTkLabel(r3, text="s", font=self._f("hint", size=10),
                     text_color=PALETTE["muted"]).grid(row=0, column=4, sticky="w")
        self.lbl_import_auto = ctk.CTkLabel(r3, text="", font=self._f("hint", size=10),
                                            text_color=PALETTE["muted"], anchor="e")
        self.lbl_import_auto.grid(row=0, column=5, padx=(6, 8), pady=5, sticky="ew")
        self.entry_intervallo.bind("<Return>", self._applica_intervallo)
        self.entry_intervallo.bind("<FocusOut>", self._applica_intervallo)

        r4 = self._riga(tab, {1: 1})
        sinistra = ctk.CTkFrame(r4, fg_color="transparent")
        sinistra.grid(row=0, column=0, padx=(8, 8), pady=4, sticky="w")
        self._chip(sinistra, PALETTE["amber"]).pack(side="left", padx=(0, 6))
        ctk.CTkLabel(sinistra, text="Preordini in attesa",
                     font=self._f("h3", size=11, weight="bold"),
                     text_color=PALETTE["paper"]).pack(side="left")
        self.lbl_import_pre = ctk.CTkLabel(
            r4, text="Crea gli ordini sospesi in GSG dai preordini in attesa.",
            font=self._f("hint", size=10), text_color=PALETTE["muted"],
            wraplength=380, justify="left", anchor="w")
        self.lbl_import_pre.grid(row=0, column=1, padx=(0, 8), pady=4, sticky="ew")
        self.btn_agg_pendenti = ctk.CTkButton(
            r4, text="Aggiorna", width=76, height=22, corner_radius=6,
            fg_color=PALETTE["overlay"], text_color=PALETTE["paper"],
            font=self._f("mini", size=10), command=self._carica_pendenti)
        self.btn_agg_pendenti.grid(row=0, column=2, padx=(0, 8), pady=4, sticky="e")

        self.box_pendenti = ctk.CTkTextbox(
            tab, height=74, font=self._f("mono11", family="Consolas", size=11),
            fg_color=PALETTE["surface2"], text_color=PALETTE["paper"])
        self.box_pendenti.pack(fill="x", pady=(2, 3))
        self.box_pendenti.configure(state="disabled")

        ctk.CTkLabel(tab, text="Log import automatico",
                     font=self._f("h3", size=11, weight="bold"),
                     text_color=PALETTE["blue"]).pack(anchor="w", pady=(1, 1))
        self.box_diario = ctk.CTkTextbox(
            tab, font=self._f("mono11", family="Consolas", size=11),
            fg_color=PALETTE["surface2"], text_color=PALETTE["paper"])
        self.box_diario.pack(fill="both", expand=True, pady=(0, 4))
        self.box_diario.configure(state="disabled")

        prepara_cartella()
        try:
            importa_preordini.assicura_esempio(self.db)
        except Exception as err:  # noqa: BLE001 - il txt e' un comfort, non un requisito
            log(f"Esempio sospeso non creato: {err}")
        self._carica_pendenti()
        self.importatore_preordini = importa_preordini.ImportatoreAutomatico(
            self.db, self.cfg, on_esito=self._notifica_import)
        self.importatore_preordini.avvia()
        self._aggiorna_stato_auto()
        self._poll_diario()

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
                self.lbl_web_pre.configure(text="Server fermo.", text_color=PALETTE["muted"])
            else:
                self._pre_server.avvia()
                url = f"http://localhost:{self._pre_server.porta}"
                self.btn_web_pre.configure(text="Ferma pagina web")
                self.lbl_web_pre.configure(
                    text=f"Attivo su {url} — dal telefono usa l'IP di questo PC.",
                    text_color=PALETTE["green"])
        except OSError as err:
            self.lbl_web_pre.configure(text=f"Porta non disponibile: {err}",
                                       text_color=PALETTE["red"])

    def _apri_browser(self):
        webbrowser.open(f"http://localhost:{self._pre_server.porta}")

    def _importa_in_cassa(self):
        if not messagebox.askyesno(
                "Importa in cassa",
                "I preordini in attesa diventano ordini sospesi di GSG, da riprendere "
                "e completare in cassa.\n\nContinuare?"):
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
        self.after(0, lambda: (self.btn_import_pre.configure(
            state="normal", text="Importa in cassa"),
            self.lbl_import_pre.configure(text=msg, text_color=colore),
            self._carica_pendenti()))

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
            self.lbl_import_auto.configure(text="Intervallo 10-3600 s.",
                                           text_color=PALETTE["red"])
            return
        self.cfg.set_preordini_import_intervallo(n)
        self.cfg.save()
        self._aggiorna_stato_auto()

    def _aggiorna_stato_auto(self):
        if self.var_import_auto.get():
            testo = (f"Attivo: ogni {self.cfg.preordini_import_intervallo} s."
                     if self.importatore_preordini.attivo else "Previsto dall'ini.")
            colore = PALETTE["green"]
        else:
            testo, colore = "Automatico spento.", PALETTE["muted"]
        self.lbl_import_auto.configure(text=testo, text_color=colore)

    def _carica_pendenti(self):
        try:
            righe = preordini_pendenti()
            aggiornato = menu().get("aggiornato") or "mai"
        except Exception:  # noqa: BLE001 - db non ancora pronto
            righe, aggiornato = [], "mai"
        testo = f"Listino: {aggiornato} · in attesa: {len(righe)}\n"
        testo += "\n".join(
            f"{r['codice']}  {r['creato_il']}  {r['cliente'][:20]:<20} "
            f"EUR {r['totale']:>7.2f}" for r in righe) or "Nessun preordine salvato."
        self.box_pendenti.configure(state="normal")
        self.box_pendenti.delete("1.0", "end")
        self.box_pendenti.insert("1.0", testo)
        self.box_pendenti.configure(state="disabled")

    def _poll_diario(self):
        if not self.winfo_exists():
            return
        testo = _coda_diario(16)
        self.box_diario.configure(state="normal")
        self.box_diario.delete("1.0", "end")
        self.box_diario.insert("1.0", testo)
        self.box_diario.configure(state="disabled")
        self.after(2000, self._poll_diario)