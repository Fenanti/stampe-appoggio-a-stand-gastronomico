"""Scheda Personalizzazione: note di fine scontrino con anteprima live."""
from contextlib import suppress

import customtkinter as ctk

from chiusura import LARGHEZZA_DEFAULT, RIGHE_NOTE_MAX
from logger import log
from tema import PALETTE


class SchedaPersonalizzazione:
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