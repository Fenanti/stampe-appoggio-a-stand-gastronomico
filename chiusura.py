"""Riepilogo chiusura serata: totali incasso e distinta articoli per categoria.

Layout a tre colonne di larghezza fissa (descrizione / quantita' / importo),
pensato per stampanti termiche: 42 colonne su carta 80 mm, 32 su carta 58 mm.
Periodo e incasso sono marcati per la stampa in grassetto a doppia dimensione
e vengono centrati nella larghezza utile.
"""
from dataclasses import dataclass

from database import DB
from logger import log
from stampante import SEGNA_GRANDE, SEGNA_NORMALE

# 42 = carta 80 mm (valore prudente, valido su tutte le termiche 80 mm).
# 32 = carta 58 mm. 48 = 80 mm, solo se la tua stampante non va a capo.
LARGHEZZA_DEFAULT = 42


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
    except Exception as err:  # noqa: BLE001 - la GUI deve restare viva
        log(f"Errore caricamento serate: {err}")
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
    """Articoli venduti aggregati per categoria e descrizione.

    righe_articoli viene ridotta a UN record per riga prima del JOIN: se una
    riga ha piu' articoli (ingredienti, varianti) il JOIN diretto moltiplicherebbe
    quantita' e importi. Il record rappresentativo e' quello con posizione minore,
    cioe' l'articolo principale della riga.
    """
    like_pattern = f"{pattern}%" if pattern else "%"
    try:
        righe = db.query(
            "WITH dettaglio AS ("
            "  SELECT id_riga, desc_tipologia, pos_tipologia, posizione, prezzo, "
            "         ROW_NUMBER() OVER (PARTITION BY id_riga "
            "             ORDER BY COALESCE(posizione, 999999), id) AS rn "
            "  FROM righe_articoli"
            ") "
            "SELECT r.descrizione, "
            "COALESCE(NULLIF(TRIM(d.desc_tipologia), ''), 'Altro') AS categoria, "
            "MIN(COALESCE(d.pos_tipologia, 999999)) AS pos_cat, "
            "MIN(COALESCE(d.posizione, 999999)) AS pos_art, "
            "SUM(r.quantita) AS qta_tot, "
            "SUM(r.quantita * COALESCE(d.prezzo, 0)) AS tot_euro "
            "FROM righe r "
            "JOIN ordini o ON r.id_ordine = o.id "
            "LEFT JOIN dettaglio d ON d.id_riga = r.id AND d.rn = 1 "
            "WHERE CAST(o.serata AS TEXT) LIKE ? "
            "GROUP BY r.descrizione, "
            "COALESCE(NULLIF(TRIM(d.desc_tipologia), ''), 'Altro') "
            "ORDER BY pos_cat ASC, categoria ASC, pos_art ASC, r.descrizione ASC",
            (like_pattern,),
        )
    except Exception as err:  # noqa: BLE001 - la GUI deve restare viva
        log(f"Errore caricamento distinta: {err}")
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
    data: str,
    totale: float,
    articoli: list[ArticoloVenduto],
    larghezza: int = LARGHEZZA_DEFAULT,
) -> str:
    """Testo per termica, tre colonne fisse: DESCRIZIONE | QTA | TOTALE.

    Le larghezze dei campi numerici sono costanti: e' questo che tiene le
    colonne allineate. Un blocco unico 'x10 40EUR' di larghezza variabile,
    invece, sposta il confine a ogni riga.

    PERIODO e INCASSO viaggiano marcati: il renderer li stampa in grassetto a
    doppia larghezza e altezza, quindi occupano due colonne per carattere e
    vengono troncati a meta' della larghezza utile.

    Nessun simbolo euro nel corpo: su cp437/cp850 non e' codificabile e
    uscirebbe un punto interrogativo. L'unita' e' dichiarata in intestazione.
    """
    larghezza = max(24, int(larghezza))
    imp_w = 9 if larghezza >= 40 else 8      # fino a 999999.99 / 99999.99
    qta_w = 5 if larghezza >= 40 else 4      # fino a 99999 / 9999 pezzi
    desc_w = max(8, larghezza - imp_w - qta_w - 2)

    linea_piena = "=" * larghezza
    linea_trattini = "-" * larghezza

    def centra(testo: str) -> str:
        testo = testo[:larghezza]
        spazi = larghezza - len(testo)
        return " " * (spazi // 2) + testo + " " * (spazi - spazi // 2)

    def grande(testo: str) -> str:
        """Riga in grassetto a doppia dimensione, centrata.

        Un carattere doppio occupa due colonne, quindi il testo viene troncato
        a meta' della larghezza. L'imbottitura resta FUORI dai marcatori: ogni
        spazio vale una colonna sola, e la centratura coincide con quella delle
        righe normali sia sul firmware ESC/POS sia sulla griglia del driver.
        """
        testo = testo[:larghezza // 2]
        occupate = len(testo) * 2
        sinistra = max(0, (larghezza - occupate) // 2)
        return f"{' ' * sinistra}{SEGNA_GRANDE}{testo}{SEGNA_NORMALE}"

    def riga(desc: str, qta, importo: float) -> str:
        """qta None = campo quantita' vuoto (righe di subtotale e totale)."""
        campo_qta = "" if qta is None else str(qta)
        return (
            f"{desc[:desc_w]:<{desc_w}} "
            f"{campo_qta:>{qta_w}} "
            f"{importo:>{imp_w}.2f}"
        )

    intestazione = (
        f"{'DESCRIZIONE':<{desc_w}} "
        f"{'QTA':>{qta_w}} "
        f"{'TOTALE':>{imp_w}}"
    )

    out = [
        linea_piena,
        centra("TOTALI SERATA"),
        linea_piena,
        grande("PERIODO"),
        grande(str(data)),
        "",
        grande("INCASSO"),
        grande(f"EUR {totale:.2f}"),
        linea_piena,
        centra("ARTICOLI VENDUTI (EUR)"),
        linea_trattini,
        intestazione,
        linea_trattini,
    ]

    if not articoli:
        out.append(centra("Nessun articolo"))
    else:
        categoria_corrente = None
        subtotale = 0.0
        totale_distinta = 0.0
        pezzi = 0

        for articolo in [*articoli, None]:
            nuova = articolo.categoria if articolo else None
            if nuova != categoria_corrente:
                if categoria_corrente is not None:
                    out.append(riga("  Subtotale", None, subtotale))
                    out.append("")
                categoria_corrente = nuova
                subtotale = 0.0
                if categoria_corrente is not None:
                    out.append(centra(f"[ {categoria_corrente.upper()} ]"))
            if articolo:
                out.append(riga(articolo.descrizione,
                                articolo.quantita_totale, articolo.totale))
                subtotale += articolo.totale
                totale_distinta += articolo.totale
                pezzi += articolo.quantita_totale

        out.append(linea_trattini)
        out.append(riga("TOTALE DISTINTA", pezzi, totale_distinta))
        differenza = totale_distinta - totale
        if abs(differenza) > 0.005:
            out.append(riga("Sconti/rettifiche", None, differenza))

    out += [
        linea_piena,
        centra("Grazie e buona serata!"),
        linea_piena,
        "\n\n\n",
    ]
    return "\n".join(out)