"""Riepilogo chiusura serata: totali incasso e distinta articoli venduti.

Adattato da RUTH (https://github.com/Fenanti/RUTH) per il database di
Gestione Stand Gastronomico. Supporta SQLite e PostgreSQL.
"""
from dataclasses import dataclass

from database import DB
from logger import log


@dataclass
class SerataRiepilogo:
    data_serata: str
    totale_incasso: float
    numero_ordini: int


@dataclass
class ArticoloVenduto:
    descrizione: str
    quantita_totale: int
    totale: float = 0.0
    categoria: str = "Altro"


def fetch_riepilogo_serate(db: DB) -> list[SerataRiepilogo]:
    """Recupera tutte le serate con totale incasso e numero ordini."""
    try:
        righe = db.query(
            "SELECT CAST(serata AS TEXT) AS serata, "
            "SUM(totalePagato) AS totale, COUNT(*) AS ordini "
            "FROM ordini WHERE serata IS NOT NULL "
            "GROUP BY CAST(serata AS TEXT) ORDER BY serata DESC"
        )
    except Exception as err:  # noqa: BLE001
        log(f"Errore caricamento: {err}")
        return []

    return [
        SerataRiepilogo(
            data_serata=r["serata"] or "Sconosciuta",
            totale_incasso=float(r["totale"] or 0),
            numero_ordini=int(r["ordini"] or 0),
        )
        for r in righe
    ]


def fetch_articoli_venduti(db: DB, pattern: str = "") -> list[ArticoloVenduto]:
    """Articoli venduti aggregati per categoria e descrizione, filtrati per pattern data.

    Pattern: "2026", "2026-11", "2026-11-24", "" per tutto.
    """
    like_pattern = f"{pattern}%" if pattern else "%"
    try:
        righe = db.query(
            "SELECT r.descrizione, "
            "COALESCE(NULLIF(TRIM(ra.desc_tipologia), ''), 'Altro') AS categoria, "
            "MIN(COALESCE(ra.pos_tipologia, 999999)) AS pos_cat, "
            "MIN(COALESCE(ra.posizione, 999999)) AS pos_art, "
            "SUM(r.quantita) AS qta_tot, "
            "SUM(r.quantita * COALESCE(ra.prezzo, 0)) AS tot_euro "
            "FROM righe r "
            "JOIN ordini o ON r.id_ordine = o.id "
            "LEFT JOIN righe_articoli ra ON ra.id_riga = r.id "
            "WHERE CAST(o.serata AS TEXT) LIKE ? "
            "GROUP BY r.descrizione, COALESCE(NULLIF(TRIM(ra.desc_tipologia), ''), 'Altro') "
            "ORDER BY pos_cat ASC, categoria ASC, pos_art ASC, r.descrizione ASC",
            (like_pattern,),
        )
    except Exception as err:  # noqa: BLE001
        log(f"Errore caricamento: {err}")
        return []

    return [
        ArticoloVenduto(
            descrizione=r["descrizione"] or "Articolo",
            quantita_totale=int(r["qta_tot"] or 0),
            totale=float(r["tot_euro"] or 0),
            categoria=r["categoria"] or "Altro",
        )
        for r in righe
    ]


def costruisci_layout_stampa(
    data: str, totale: float, articoli: list[ArticoloVenduto]
) -> str:
    """Costruisce il testo formattato per stampante termica 80mm (32 caratteri)."""
    larghezza = 32
    output = []
    linea_piena = "=" * larghezza
    linea_trattini = "-" * larghezza

    def centra(testo: str) -> str:
        if len(testo) >= larghezza:
            return testo
        spazi = larghezza - len(testo)
        return " " * (spazi // 2) + testo + " " * (spazi - spazi // 2)

    def formatta_riga(desc: str, qta: int, tot_art: float) -> str:
        tot_str = f"{int(tot_art)}€" if tot_art == int(tot_art) else f"{tot_art:.2f}€"
        destra = f"x{qta} {tot_str}"
        spazio_desc = max(0, larghezza - len(destra) - 1)
        desc_troncata = desc[:spazio_desc] if len(desc) > spazio_desc else desc
        return f"{desc_troncata:<{spazio_desc}} {destra}"

    output.append(linea_piena)
    output.append(centra("TOTALI SERATA"))
    output.append(linea_piena)
    output.append("")
    output.append(f"Periodo: {data}")
    output.append(f"Totale: EUR {totale:.2f}")
    output.append("")
    output.append(linea_piena)
    output.append(centra("ARTICOLI VENDUTI"))
    output.append(linea_trattini)

    if not articoli:
        output.append(centra("Nessun articolo"))
    else:
        categoria_corrente = None
        for articolo in articoli:
            if articolo.categoria != categoria_corrente:
                if categoria_corrente is not None:
                    output.append("")
                categoria_corrente = articolo.categoria
                output.append(centra(f"[ {categoria_corrente.upper()} ]"))
            output.append(
                formatta_riga(articolo.descrizione, articolo.quantita_totale, articolo.totale)
            )

    output.append(linea_trattini)
    output.append("")
    output.append(linea_piena)
    output.append(centra("Grazie e buona serata!"))
    output.append(linea_piena)
    output.append("\n\n\n")

    return "\n".join(output)