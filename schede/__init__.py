"""Mixin per scheda: ogni modulo contiene i metodi di una scheda della GUI.

gui.py resta l'orchestratore e inizializza tutto lo stato condiviso; i mixin
lo usano via self. Nessuna logica cambia: cambia solo dove sta scritta.
"""
from .scheda_articoli import SchedaArticoli
from .scheda_chiusura import SchedaChiusura
from .scheda_configurazione import SchedaConfigurazione
from .scheda_manutenzione import SchedaManutenzione
from .scheda_personalizzazione import SchedaPersonalizzazione
from .scheda_ristampa import SchedaRistampa

__all__ = [
    "SchedaArticoli",
    "SchedaChiusura",
    "SchedaConfigurazione",
    "SchedaManutenzione",
    "SchedaPersonalizzazione",
    "SchedaRistampa",
]