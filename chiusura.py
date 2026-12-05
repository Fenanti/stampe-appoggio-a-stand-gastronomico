"""Riepilogo chiusura: totali incasso e distinta articoli per categoria.

Due criteri di raggruppamento, selezionabili dall'interfaccia:
  - Giorno: la data reale dell'ordine (colonna data). Separa 30/11, 01/12, 02/12.
  - Serata: la sessione di cassa del gestionale (colonna serata), che puo'
    accorpare piu' giorni se non e' stata eseguita la fine giornata.
Distinta e riepilogo usano sempre lo stesso criterio, cosi' i numeri tornano.

L'elenco mostra solo i giorni piu' recenti (LIMITE_GIORNI): in sagra servono
quelli, e una lista corta si disegna in un lampo. Il totale di un periodo
qualsiasi si chiede invece al database, cosi' stampare una data storica non
dipende da quanto e' lungo l'elenco a schermo.

Layout di stampa a tre colonne fisse: 42 su carta 80 mm, 32 su carta 58 mm.
"""
from dataclasses import dataclass

from database import DB
from logger import log
from stampante import SEGNA_GRANDE, SEGNA_NORMALE

LARGHEZZA_DEFAULT = 42
LIMITE_GIORNI = 10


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


def _chiave_data(db: DB, per_giorno: bool):
    """Espressione SQL del giorno, normalizzata a AAAA-MM-GG."""
    preferiti = ("data", "serata") if per_giorno else ("serata", "data")
    reali = db.colonne_reali("ordini")
    sorgente = next((n for n in preferiti if n in reali), None)
    return db.giorno_sql("ordini", alias="o", preferenza=preferiti), sorgente


def criteri_disponibili(db: DB) -> dict:
    """Quali colonne data il gestionale mette a disposizione."""
    reali = db.colonne_reali("ordini")
    return {"giorno": "data" in reali, "serata": "serata" in reali}


def fetch_riepilogo_serate(db: DB, per_giorno: bool = True,
                           limite: int = LIMITE_GIORNI) -> list[SerataRiepilogo]:
    """Totali incasso e numero ordini dei giorni/serate piu' recenti."""
    chiave, sorgente = _chiave_data(db, per_giorno)
    pagato = db.col("ordini", "totalePagato")
    limite = max(1, int(limite))
    try:
        righe = db.query(
            f"SELECT {chiave} AS giornata, "
            f"SUM(o.{pagato}) AS totale, COUNT(*) AS ordini "
            f"FROM ordini o WHERE {chiave} IS NOT NULL "
            f"GROUP BY {chiave} ORDER BY giornata DESC LIMIT {limite}"
        )
    except Exception as err:  # noqa: BLE001 - la GUI deve restare viva
        log(f"Errore caricamento giornate ({sorgente}): {err}")
        return []

    return [
        SerataRiepilogo(
            data_serata=r["giornata"] or "Sconosciuta",
            totale_incasso=float(r["totale"] or 0),
            numero_ordini=int(r["ordini"] or 0),
        )
        for r in righe
    ]


def fetch_totale_periodo(db: DB, pattern: str = "",
                         per_giorno: bool = True) -> float:
    """Incasso del periodo richiesto, indipendente dal limite dell'elenco.

    Serve alla stampa: se l'operatore filtra una data piu' vecchia dei giorni
    mostrati a schermo, il totale deve comunque essere quello vero.
    """
    chiave, sorgente = _chiave_data(db, per_giorno)
    pagato = db.col("ordini", "totalePagato")
    like_pattern = f"{pattern}%" if pattern else "%"
    try:
        righe = db.query(
            f"SELECT SUM(o.{pagato}) AS totale FROM ordini o "
            f"WHERE {chiave} LIKE ?", (like_pattern,))
        return float(righe[0]["totale"] or 0) if righe else 0.0
    except Exception as err:  # noqa: BLE001 - la GUI deve restare viva
        log(f"Errore totale periodo ({sorgente}, {pattern}): {err}")
        return 0.0


def _righe_to_articoli(righe) -> list[ArticoloVenduto]:
    return [
        ArticoloVenduto(
            descrizione=r["descrizione"] or "Articolo",
            quantita_totale=int(r["qta_tot"] or 0),
            totale=float(r["tot_euro"] or 0),
            categoria=r["categoria"] or "Altro",
        )
        for r in righe
    ]


def _distinta_con_categorie(db: DB, chiave: str, like_pattern: str):
    """Distinta da righe_articoli: categoria e prezzo del dettaglio riga.

    Il dettaglio viene ridotto a UN record per riga prima del JOIN: con piu'
    articoli sulla stessa riga (ingredienti, varianti) il JOIN diretto
    moltiplicherebbe quantita' e importi.
    """
    r_id = db.col("righe", "id")
    r_ord = db.col("righe", "id_ordine")
    r_desc = db.col("righe", "descrizione")
    r_qta = db.col("righe", "quantita")
    o_id = db.col("ordini", "id")
    a_id = db.col("righe_articoli", "id")
    a_riga = db.col("righe_articoli", "id_riga")
    a_cat = db.col("righe_articoli", "desc_tipologia")
    a_pcat = db.col("righe_articoli", "pos_tipologia")
    a_pos = db.col("righe_articoli", "posizione")
    a_prezzo = db.col("righe_articoli", "prezzo")

    return db.query(
        "WITH dettaglio AS ("
        f"  SELECT {a_riga} AS id_riga, {a_cat} AS desc_tipologia, "
        f"         {a_pcat} AS pos_tipologia, {a_pos} AS posizione, "
        f"         {a_prezzo} AS prezzo, "
        f"         ROW_NUMBER() OVER (PARTITION BY {a_riga} "
        f"             ORDER BY COALESCE({a_pos}, 999999), {a_id}) AS rn "
        "  FROM righe_articoli"
        ") "
        f"SELECT {r_desc} AS descrizione, "
        "COALESCE(NULLIF(TRIM(d.desc_tipologia), ''), 'Altro') AS categoria, "
        "MIN(COALESCE(d.pos_tipologia, 999999)) AS pos_cat, "
        "MIN(COALESCE(d.posizione, 999999)) AS pos_art, "
        f"SUM(r.{r_qta}) AS qta_tot, "
        f"SUM(r.{r_qta} * COALESCE(d.prezzo, 0)) AS tot_euro "
        "FROM righe r "
        f"JOIN ordini o ON r.{r_ord} = o.{o_id} "
        f"LEFT JOIN dettaglio d ON d.id_riga = r.{r_id} AND d.rn = 1 "
        f"WHERE {chiave} LIKE ? "
        "GROUP BY descrizione, categoria "
        "ORDER BY pos_cat ASC, categoria ASC, pos_art ASC, descrizione ASC",
        (like_pattern,),
    )


def _distinta_base(db: DB, chiave: str, like_pattern: str):
    """Ripiego sul listino articoli, pre-aggregato per descrizione."""
    r_ord = db.col("righe", "id_ordine")
    r_desc = db.col("righe", "descrizione")
    r_qta = db.col("righe", "quantita")
    o_id = db.col("ordini", "id")

    listino = db.colonne_reali("articoli")
    a_desc = db.col("articoli", "descrizione")
    prezzo = db.col("articoli", "prezzo") if "prezzo" in listino else "0"
    cat_reale = next((nome for chiave_c, nome in listino.items()
                      if chiave_c in ("desc_tipologia", "tipologia",
                                      "desc_categoria", "categoria")), None)
    categoria = db.quot(cat_reale) if cat_reale else "'Altro'"

    return db.query(
        "WITH listino AS ("
        f"  SELECT {a_desc} AS descrizione, MIN({prezzo}) AS prezzo, "
        f"         MIN({categoria}) AS categoria "
        f"  FROM articoli GROUP BY {a_desc}"
        ") "
        f"SELECT {r_desc} AS descrizione, "
        "COALESCE(NULLIF(TRIM(l.categoria), ''), 'Altro') AS categoria, "
        f"SUM(r.{r_qta}) AS qta_tot, "
        f"SUM(r.{r_qta} * COALESCE(l.prezzo, 0)) AS tot_euro "
        "FROM righe r "
        f"JOIN ordini o ON r.{r_ord} = o.{o_id} "
        f"LEFT JOIN listino l ON l.descrizione = r.{r_desc} "
        f"WHERE {chiave} LIKE ? "
        "GROUP BY descrizione, categoria "
        "ORDER BY categoria ASC, descrizione ASC",
        (like_pattern,),
    )


def fetch_articoli_venduti(db: DB, pattern: str = "",
                           per_giorno: bool = True) -> list[ArticoloVenduto]:
    """Articoli venduti nel periodo, con lo stesso criterio del riepilogo."""
    like_pattern = f"{pattern}%" if pattern else "%"
    chiave, _ = _chiave_data(db, per_giorno)

    if db.colonne_reali("righe_articoli"):
        try:
            return _righe_to_articoli(_distinta_con_categorie(db, chiave, like_pattern))
        except Exception as err:  # noqa: BLE001 - si prova il ripiego sul listino
            log(f"Distinta da righe_articoli non riuscita, uso il listino: {err}")

    try:
        return _righe_to_articoli(_distinta_base(db, chiave, like_pattern))
    except Exception as err:  # noqa: BLE001 - la GUI deve restare viva
        log(f"Errore caricamento distinta: {err}")
        return []


def costruisci_layout_stampa(
    data: str,
    totale: float,
    articoli: list[ArticoloVenduto],
    larghezza: int = LARGHEZZA_DEFAULT,
    titolo: str = "TOTALI SERATA",
) -> str:
    """Testo per termica, tre colonne fisse: DESCRIZIONE | QTA | TOTALE."""
    larghezza = max(24, int(larghezza))
    imp_w = 9 if larghezza >= 40 else 8
    qta_w = 5 if larghezza >= 40 else 4
    desc_w = max(8, larghezza - imp_w - qta_w - 2)

    linea_piena = "=" * larghezza
    linea_trattini = "-" * larghezza

    def centra(testo: str) -> str:
        testo = testo[:larghezza]
        spazi = larghezza - len(testo)
        return " " * (spazi // 2) + testo + " " * (spazi - spazi // 2)

    def grande(testo: str) -> str:
        """Grassetto a doppia dimensione, centrato: due colonne per carattere."""
        testo = testo[:larghezza // 2]
        sinistra = max(0, (larghezza - len(testo) * 2) // 2)
        return f"{' ' * sinistra}{SEGNA_GRANDE}{testo}{SEGNA_NORMALE}"

    def riga(desc: str, qta, importo: float) -> str:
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
        centra(titolo),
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

        for articolo in articoli:
            if articolo.categoria != categoria_corrente:
                if categoria_corrente is not None:
                    out.append(riga("  Subtotale", None, subtotale))
                    out.append("")
                categoria_corrente = articolo.categoria
                subtotale = 0.0
                out.append(centra(f"[ {categoria_corrente.upper()} ]"))
            out.append(riga(articolo.descrizione,
                            articolo.quantita_totale, articolo.totale))
            subtotale += articolo.totale
            totale_distinta += articolo.totale
            pezzi += articolo.quantita_totale

        if categoria_corrente is not None:
            out.append(riga("  Subtotale", None, subtotale))
            out.append("")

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