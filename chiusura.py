"""Riepilogo chiusura: incasso, coperti, asporto, cauzioni, pagamenti, omaggi.

Due criteri di raggruppamento, selezionabili dall'interfaccia:
  - Giorno: la data reale dell'ordine (colonna data).
  - Serata: la sessione di cassa del gestionale (colonna serata).

Incasso: in questo gestionale 'totalePagato' contiene la banconota consegnata,
non il conto: il vero incassato e' totalePagato MENO il resto (colonna 'resto').
Tutte le somme monetarie usano l'espressione netta, cosi' i totali coincidono
con quelli del gestionale al centesimo.

Prezzi unitari: coperto e asporto vengono letti dalla tabella 'configurazione'
del gestionale; se assenti si usano i valori di fallback della configurazione
locale. Il prezzo unitario viene mostrato solo se coerente al centesimo.

Coperti: importo dalla colonna totale_coperto sugli ordini con coperti > 0
(gli ordini con coperti = 0 ma totale_coperto > 0 sono anomalie e non entrano).

Asporto: i CONTEGGI si leggono dalla bandiera del gestionale (colonna
'esportazione', o equivalente), gli IMPORTI dalla colonna totale_asporto.
Gli asporti in omaggio hanno importo azzerato ma restano segnati: contarli
sull'importo li farebbe sparire, come succedeva prima.

Riconciliazione: distinta + coperti + asporto + cauzioni = incasso; lo scarto
residuo, se resta, e' quello vero (sconti/rettifiche/arrotondamenti).

Menu omaggio: esclusi da incasso, distinta, coperti e asporto paganti; in stampa
compaiono in una sezione a parte con il totale del singolo articolo e la
propria riga asporto (importo 0.00 se gratuito).

Layout di stampa a tre colonne fisse: 42 su carta 80 mm, 32 su carta 58 mm.
"""
import threading
from collections import OrderedDict
from dataclasses import dataclass, field

from database import DB
from logger import log
from stampante import SEGNA_GRANDE, SEGNA_NORMALE

LARGHEZZA_DEFAULT = 42
LIMITE_GIORNI = 8  # valore di ripiego: l'operatore lo sceglie in Chiusura (ini)
RIGHE_NOTE_MAX = 5

COLONNE_OMAGGIO = ("menu_omaggio", "omaggio", "menuomaggio", "persona_menu_omaggio")
COLONNE_COPERTI_NUM = ("coperti",)
COLONNE_COPERTI_IMP = ("totale_coperto", "totalecoperto", "importo_coperto",
                       "totale_coperti")
COLONNE_ASPORTO_IMP = ("totale_asporto", "totaleasporto", "importo_asporto",
                       "asporto")
COLONNE_FLAG_ASPORTO = ("esportazione", "asporto", "da_asporto",
                        "flag_asporto", "is_asporto")
COLONNE_CAUZIONI = ("cauzione", "cauzioni", "totale_cauzione", "totali_cauzioni",
                    "totale_cauzione_euro", "deposito", "depositi",
                    "totale_deposito", "cauzioni_totale")
COLONNE_PREZZO_RIGA = ("prezzo", "prezzounitario", "prezzo_unitario",
                       "prezzovendita", "importo", "totale", "totale_riga", "valore")
COLONNE_PAGAMENTO_ORDINE = ("tipo_pagamento", "pagamento", "metodo_pagamento")
TABELLE_PAGAMENTI = ("tipo_pagamenti", "tipi_pagamento", "pagamenti",
                     "metodi_pagamento")
COLONNE_NOME_PAGAMENTO = ("tipo_pagamento", "descrizione", "nome")

SENZA_METODO = "(senza metodo)"
_GIA_SEGNALATI: set = set()

# Distinte gia' calcolate: chiave (database, periodo, criterio) -> (impronta,
# articoli, omaggi). Si riusano solo se l'impronta dell'ordine del periodo non
# e' cambiata (vedi _impronta_periodo): scorrere i giorni o ristampare non
# rifa' il lavoro pesante.
CACHE_MAX = 32
_CACHE: "OrderedDict" = OrderedDict()
_CACHE_LOCK = threading.Lock()


def svuota_cache() -> None:
    """Dimentica le distinte in memoria (pulsante Aggiorna, ripristini)."""
    with _CACHE_LOCK:
        _CACHE.clear()


def _segnala_una_volta(chiave: str, messaggio: str) -> None:
    if chiave not in _GIA_SEGNALATI:
        _GIA_SEGNALATI.add(chiave)
        log(messaggio)


@dataclass
class SerataRiepilogo:
    data_serata: str
    totale_incasso: float
    numero_ordini: int
    ordini_omaggio: int = 0


@dataclass
class ArticoloVenduto:
    descrizione: str
    quantita_totale: int
    totale: float = 0.0
    categoria: str = "Altro"


@dataclass
class DatiPeriodo:
    """Tutto cio' che serve per mostrare e stampare un periodo."""
    totale: float = 0.0
    articoli: list = field(default_factory=list)
    omaggi: list = field(default_factory=list)
    coperti: int = 0
    importo_coperti: float = 0.0
    coperti_omaggio: int = 0
    importo_coperti_omaggio: float = 0.0
    ordini_asporto: int = 0
    importo_asporto: float = 0.0
    ordini_asporto_omaggi: int = 0
    importo_asporto_omaggi: float = 0.0
    prezzo_coperto: float = 0.0
    prezzo_asporto: float = 0.0
    cauzioni: float = 0.0
    ordini_omaggio: int = 0
    pagamenti: list = field(default_factory=list)


def prezzo_coperto_unitario(coperti: int, importo: float):
    """Prezzo unitario del coperto, solo se coerente al centesimo."""
    if not coperti:
        return None
    unitario = round(importo / coperti, 2)
    return unitario if abs(unitario * coperti - importo) < 0.005 else None


def prezzo_asporto_unitario(ordini: int, importo: float):
    """Prezzo unitario dell'asporto, solo se coerente al centesimo."""
    if not ordini:
        return None
    unitario = round(importo / ordini, 2)
    return unitario if abs(unitario * ordini - importo) < 0.005 else None


def _chiave_data(db: DB, per_giorno: bool):
    preferiti = ("data", "serata") if per_giorno else ("serata", "data")
    reali = db.colonne_reali("ordini")
    sorgente = next((n for n in preferiti if n in reali), None)
    return db.giorno_sql("ordini", alias="o", preferenza=preferiti), sorgente


def _colonna_ordini(db: DB, candidati):
    reali = db.colonne_reali("ordini")
    for nome in candidati:
        if nome in reali:
            return db.quot(reali[nome])
    return None


def _expr_flag_asporto(db: DB, alias: str = "o"):
    """Bandiera 'ordine da asporto' del gestionale, se esiste.

    Gli asporti in omaggio hanno importo azzerato ma restano segnati come
    asporto: contarli sull'importo li farebbe sparire dai totali.
    """
    col = _colonna_ordini(db, COLONNE_FLAG_ASPORTO)
    if col is None:
        return None
    return f"(COALESCE(CAST({alias}.{col} AS INTEGER), 0) <> 0)"


def _expr_pagato(db: DB, alias: str = "o") -> str:
    """Importo realmente incassato: totalePagato al netto del resto."""
    reali = db.colonne_reali("ordini")
    pagato = db.quot(reali.get("totalepagato", "totalePagato"))
    if "resto" not in reali:
        return f"COALESCE({alias}.{pagato}, 0)"
    _segnala_una_volta(
        "resto_netto",
        "Colonna 'resto' rilevata in 'ordini': incasso, riepilogo giorni e "
        "pagamenti sono calcolati al netto del resto, come nei totali del "
        "gestionale",
    )
    resto = db.quot(reali["resto"])
    return f"COALESCE({alias}.{pagato}, 0) - COALESCE({alias}.{resto}, 0)"


def cond_omaggio(db: DB, alias: str = "o") -> str:
    col = _colonna_ordini(db, COLONNE_OMAGGIO)
    if col is None:
        _segnala_una_volta(
            "no_omaggio",
            f"ATTENZIONE: nessuna colonna omaggio in 'ordini' "
            f"(cercate {COLONNE_OMAGGIO}): gli omaggi NON vengono esclusi",
        )
        return "(1 = 0)"
    return f"(COALESCE(CAST({alias}.{col} AS INTEGER), 0) <> 0)"


def criteri_disponibili(db: DB) -> dict:
    reali = db.colonne_reali("ordini")
    return {"giorno": "data" in reali, "serata": "serata" in reali}


def _prezzo_unitario_riga(db: DB):
    reali = db.colonne_reali("righe")
    for nome in COLONNE_PREZZO_RIGA:
        if nome in reali:
            return f"r.{db.quot(reali[nome])}"
    return None


def fetch_prezzi_unitari(db: DB) -> tuple:
    """(prezzo coperto, prezzo asporto) dalla tabella configurazione del gestionale."""
    try:
        reali = db.colonne_reali("configurazione")
        if not reali:
            return 0.0, 0.0
        col_coperto = next((db.quot(reali[n]) for n in
                            ("coperto", "importo_coperto", "prezzo_coperto")
                            if n in reali), None)
        col_asporto = next((db.quot(reali[n]) for n in
                            ("asporto", "importo_asporto", "prezzo_asporto")
                            if n in reali), None)
        parti = [f"COALESCE({col_coperto}, 0) AS coperto" if col_coperto
                 else "0 AS coperto",
                 f"COALESCE({col_asporto}, 0) AS asporto" if col_asporto
                 else "0 AS asporto"]
        righe = db.query(f"SELECT {', '.join(parti)} FROM configurazione LIMIT 1")
        if not righe:
            return 0.0, 0.0
        return (float(righe[0]["coperto"] or 0), float(righe[0]["asporto"] or 0))
    except Exception as err:  # noqa: BLE001 - si usa il fallback locale
        log(f"Lettura prezzi unitari da configurazione non riuscita: {err}")
        return 0.0, 0.0


def _tabella_pagamenti(db: DB):
    for tab in TABELLE_PAGAMENTI:
        reali = db.colonne_reali(tab)
        if not reali:
            continue
        nome_col = next((reali[c] for c in COLONNE_NOME_PAGAMENTO if c in reali), None)
        if nome_col is None:
            continue
        ord_col = reali.get("priorita") or reali.get("id")
        return tab, nome_col, ord_col
    return None, None, None


def _metodi_pagamento(db: DB) -> list:
    tab, nome_col, ord_col = _tabella_pagamenti(db)
    if tab is None:
        return []
    ordine = f" ORDER BY {db.quot(ord_col)}" if ord_col else ""
    try:
        return [str(r["n"]) for r in db.query(
            f"SELECT {db.quot(nome_col)} AS n FROM {db.quot(tab)}{ordine}")]
    except Exception as err:  # noqa: BLE001 - elenco cosmetico
        log(f"Lettura metodi di pagamento non riuscita: {err}")
        return []


def valori_distinti(db: DB, colonna: str) -> list:
    # Valori distinti non vuoti di una colonna di 'ordini', per le tendine.
    reali = db.colonne_reali("ordini")
    if colonna not in reali:
        return []
    col = db.quot(reali[colonna])
    try:
        righe = db.query(
            f"SELECT DISTINCT TRIM({col}) AS v FROM ordini "
            f"WHERE {col} IS NOT NULL AND TRIM({col}) <> '' ORDER BY 1")
        return [str(r["v"]) for r in righe]
    except Exception as err:  # noqa: BLE001 - elenco cosmetico
        log(f"Lettura valori distinti di '{colonna}' non riuscita: {err}")
        return []


def _cond_cassa_area(db: DB, cassa: str = "", area: str = "") -> tuple:
    # (frammento SQL, parametri): vuoto = nessun filtro su quella colonna.
    pezzi, params = [], []
    reali = db.colonne_reali("ordini")
    for valore, nome in ((cassa, "cassa"), (area, "area")):
        if valore and nome in reali:
            pezzi.append(f"o.{db.quot(reali[nome])} = ?")
            params.append(valore)
    return (" AND " + " AND ".join(pezzi) if pezzi else ""), tuple(params)


def fetch_riepilogo_serate(db: DB, per_giorno: bool = True,
                           limite: int = LIMITE_GIORNI,
                           cassa: str = "", area: str = "") -> list[SerataRiepilogo]:
    chiave, sorgente = _chiave_data(db, per_giorno)
    netto = _expr_pagato(db)
    omaggio = cond_omaggio(db)
    limite = max(1, int(limite))
    extra, extra_params = _cond_cassa_area(db, cassa, area)
    try:
        righe = db.query(
            f"SELECT {chiave} AS giornata, "
            f"SUM(CASE WHEN {omaggio} THEN 0 ELSE {netto} END) AS totale, "
            f"COUNT(*) AS ordini, "
            f"SUM(CASE WHEN {omaggio} THEN 1 ELSE 0 END) AS omaggi "
            f"FROM ordini o WHERE {chiave} IS NOT NULL{extra} "
            f"GROUP BY {chiave} ORDER BY giornata DESC LIMIT {limite}",
            extra_params,
        )
    except Exception as err:  # noqa: BLE001 - la GUI deve restare viva
        log(f"Errore caricamento giornate ({sorgente}): {err}")
        return []
    return [
        SerataRiepilogo(
            data_serata=r["giornata"] or "Sconosciuta",
            totale_incasso=float(r["totale"] or 0),
            numero_ordini=int(r["ordini"] or 0),
            ordini_omaggio=int(r["omaggi"] or 0),
        )
        for r in righe
    ]


def fetch_totale_periodo(db: DB, pattern: str = "",
                         per_giorno: bool = True,
                         cassa: str = "", area: str = "") -> float:
    chiave, sorgente = _chiave_data(db, per_giorno)
    netto = _expr_pagato(db)
    omaggio = cond_omaggio(db)
    like_pattern = f"{pattern}%" if pattern else "%"
    extra, ep = _cond_cassa_area(db, cassa, area)
    try:
        righe = db.query(
            f"SELECT SUM(CASE WHEN {omaggio} THEN 0 ELSE {netto} END) AS totale "
            f"FROM ordini o WHERE {chiave} LIKE ?{extra}", (like_pattern, *ep))
        return float(righe[0]["totale"] or 0) if righe else 0.0
    except Exception as err:  # noqa: BLE001 - la GUI deve restare viva
        log(f"Errore totale periodo ({sorgente}, {pattern}): {err}")
        return 0.0


def fetch_coperti_periodo(db: DB, pattern: str = "", per_giorno: bool = True,
                          cassa: str = "", area: str = ""):
    """(coperti paganti, importo coperti paganti o None, ordini omaggio,
    coperti omaggio, importo coperti omaggio).

    L'importo paganti e' sommato solo sugli ordini con coperti > 0: un ordine
    con coperti = 0 ma totale_coperto > 0 e' un'anomalia e non entra.
    Per gli omaggi contiamo i coperti e leggiamo il loro importo reale
    (totale_coperto), cosi' la sezione omaggi mostra i costi veri.
    """
    chiave, sorgente = _chiave_data(db, per_giorno)
    omaggio = cond_omaggio(db)
    like_pattern = f"{pattern}%" if pattern else "%"
    extra, ep = _cond_cassa_area(db, cassa, area)

    col_num = _colonna_ordini(db, COLONNE_COPERTI_NUM)
    col_imp = _colonna_ordini(db, COLONNE_COPERTI_IMP)
    if col_num is None:
        _segnala_una_volta("no_coperti",
                           f"ATTENZIONE: nessuna colonna coperti in 'ordini' "
                           f"(cercate {COLONNE_COPERTI_NUM})")
        expr_num = "0"
    else:
        expr_num = f"COALESCE(o.{col_num}, 0)"
    if col_imp:
        expr_imp = (f"CASE WHEN {expr_num} > 0 THEN COALESCE(o.{col_imp}, 0) "
                    f"ELSE 0 END")
        expr_imp_om = f"COALESCE(o.{col_imp}, 0)"
    else:
        expr_imp = "NULL"
        expr_imp_om = "0"

    try:
        righe = db.query(
            f"SELECT SUM(CASE WHEN {omaggio} THEN 0 ELSE {expr_num} END) AS coperti, "
            f"SUM(CASE WHEN {omaggio} THEN 0 ELSE {expr_imp} END) AS importo, "
            f"SUM(CASE WHEN {omaggio} THEN 1 ELSE 0 END) AS omaggi, "
            f"SUM(CASE WHEN {omaggio} THEN {expr_num} ELSE 0 END) AS coperti_omaggio, "
            f"SUM(CASE WHEN {omaggio} THEN {expr_imp_om} ELSE 0 END) "
            f"AS importo_coperti_omaggio "
            f"FROM ordini o WHERE {chiave} LIKE ?{extra}", (like_pattern, *ep))
        if not righe:
            return 0, None, 0, 0, 0.0
        importo = righe[0]["importo"]
        return (int(righe[0]["coperti"] or 0),
                float(importo) if importo is not None else None,
                int(righe[0]["omaggi"] or 0),
                int(righe[0]["coperti_omaggio"] or 0),
                float(righe[0]["importo_coperti_omaggio"] or 0))
    except Exception as err:  # noqa: BLE001 - la GUI deve restare viva
        log(f"Errore coperti periodo ({sorgente}, {pattern}): {err}")
        return 0, None, 0, 0, 0.0


def fetch_asporto_periodo(db: DB, pattern: str = "",
                          per_giorno: bool = True,
                          cassa: str = "", area: str = "") -> tuple:
    """(ordini asporto paganti, importo asporto); (0, 0.0) se non rilevabile.

    Il conteggio usa la bandiera del gestionale quando esiste, cosi' un
    asporto con importo azzerato non sparisce; l'importo viene sempre dalla
    colonna totale_asporto sugli ordini non omaggio.
    """
    col_imp = _colonna_ordini(db, COLONNE_ASPORTO_IMP)
    flag = _expr_flag_asporto(db)
    if col_imp is None and flag is None:
        return 0, 0.0
    chiave, sorgente = _chiave_data(db, per_giorno)
    omaggio = cond_omaggio(db)
    like_pattern = f"{pattern}%" if pattern else "%"
    expr_importo = f"COALESCE(o.{col_imp}, 0)" if col_imp else "0"
    extra, ep = _cond_cassa_area(db, cassa, area)
    if flag is not None:
        expr_conteggio = f"CASE WHEN {flag} AND NOT {omaggio} THEN 1 ELSE 0 END"
    else:
        expr_conteggio = (f"CASE WHEN {omaggio} THEN 0 ELSE CASE WHEN "
                          f"{expr_importo} > 0 THEN 1 ELSE 0 END END")
    try:
        righe = db.query(
            f"SELECT SUM({expr_conteggio}) AS ordini, "
            f"SUM(CASE WHEN {omaggio} THEN 0 ELSE {expr_importo} END) AS asporto "
            f"FROM ordini o WHERE {chiave} LIKE ?{extra}", (like_pattern, *ep))
        if not righe:
            return 0, 0.0
        return int(righe[0]["ordini"] or 0), float(righe[0]["asporto"] or 0)
    except Exception as err:  # noqa: BLE001 - la GUI deve restare viva
        log(f"Errore asporto periodo ({sorgente}, {pattern}): {err}")
        return 0, 0.0


def fetch_asporto_omaggi_periodo(db: DB, pattern: str = "",
                                 per_giorno: bool = True,
                                 cassa: str = "", area: str = "") -> tuple:
    """(ordini omaggio da asporto, importo asporto omaggi, di norma 0).

    Senza bandiera asporto nel database non c'e' modo di distinguere un
    omaggio da asporto da uno consumato al tavolo: in quel caso si ritorna
    (0, 0.0) e la riga semplicemente non compare.
    """
    col_imp = _colonna_ordini(db, COLONNE_ASPORTO_IMP)
    flag = _expr_flag_asporto(db)
    if flag is None:
        return 0, 0.0
    chiave, sorgente = _chiave_data(db, per_giorno)
    omaggio = cond_omaggio(db)
    like_pattern = f"{pattern}%" if pattern else "%"
    expr_importo = f"COALESCE(o.{col_imp}, 0)" if col_imp else "0"
    extra, ep = _cond_cassa_area(db, cassa, area)
    try:
        righe = db.query(
            f"SELECT SUM(CASE WHEN {flag} AND {omaggio} THEN 1 ELSE 0 END) AS ordini, "
            f"SUM(CASE WHEN {omaggio} THEN {expr_importo} ELSE 0 END) "
            f"AS asporto_omaggi "
            f"FROM ordini o WHERE {chiave} LIKE ?{extra}", (like_pattern, *ep))
        if not righe:
            return 0, 0.0
        return (int(righe[0]["ordini"] or 0),
                float(righe[0]["asporto_omaggi"] or 0))
    except Exception as err:  # noqa: BLE001 - la GUI deve restare viva
        log(f"Errore asporto omaggi periodo ({sorgente}, {pattern}): {err}")
        return 0, 0.0


def fetch_cauzioni_periodo(db: DB, pattern: str = "",
                           per_giorno: bool = True,
                           cassa: str = "", area: str = "") -> float:
    col = _colonna_ordini(db, COLONNE_CAUZIONI)
    if col is None:
        return 0.0
    chiave, sorgente = _chiave_data(db, per_giorno)
    omaggio = cond_omaggio(db)
    like_pattern = f"{pattern}%" if pattern else "%"
    extra, ep = _cond_cassa_area(db, cassa, area)
    try:
        righe = db.query(
            f"SELECT SUM(CASE WHEN {omaggio} THEN 0 ELSE COALESCE(o.{col}, 0) END) "
            f"AS cauzioni FROM ordini o WHERE {chiave} LIKE ?{extra}", (like_pattern, *ep))
        return float(righe[0]["cauzioni"] or 0) if righe else 0.0
    except Exception as err:  # noqa: BLE001 - la GUI deve restare viva
        log(f"Errore cauzioni periodo ({sorgente}, {pattern}): {err}")
        return 0.0


def fetch_pagamenti_periodo(db: DB, pattern: str = "",
                            per_giorno: bool = True,
                            cassa: str = "", area: str = "") -> list:
    """[(metodo, totale netto)] per gli ordini paganti, al netto del resto."""
    reali = db.colonne_reali("ordini")
    col_pag = next((reali[c] for c in COLONNE_PAGAMENTO_ORDINE if c in reali), None)
    if col_pag is None:
        _segnala_una_volta(
            "no_pagamenti",
            "ATTENZIONE: nessuna colonna tipo_pagamento in 'ordini': "
            "la sezione pagamenti viene saltata",
        )
        return []

    chiave, sorgente = _chiave_data(db, per_giorno)
    netto = _expr_pagato(db)
    omaggio = cond_omaggio(db)
    like_pattern = f"{pattern}%" if pattern else "%"
    extra, ep = _cond_cassa_area(db, cassa, area)

    try:
        righe = db.query(
            f"SELECT COALESCE(TRIM(o.{db.quot(col_pag)}), '') AS metodo, "
            f"SUM(CASE WHEN {omaggio} THEN 0 ELSE {netto} END) AS totale "
            f"FROM ordini o WHERE {chiave} LIKE ?{extra} GROUP BY 1",
            (like_pattern, *ep))
    except Exception as err:  # noqa: BLE001 - la GUI deve restare viva
        log(f"Errore totali per pagamento ({sorgente}, {pattern}): {err}")
        return []

    metodi = _metodi_pagamento(db)
    canonico = {m.casefold(): m for m in metodi}
    indice = {m.casefold(): i for i, m in enumerate(metodi)}
    indice[SENZA_METODO.casefold()] = len(metodi) + 1

    accorpati: dict = {}
    for r in righe:
        grezzo = str(r["metodo"] or "").strip()
        nome = SENZA_METODO if not grezzo else canonico.get(grezzo.casefold(), grezzo)
        accorpati[nome] = accorpati.get(nome, 0.0) + float(r["totale"] or 0)

    if SENZA_METODO in accorpati and abs(accorpati[SENZA_METODO]) > 0.005:
        _segnala_una_volta(
            "senza_metodo",
            f"ATTENZIONE: ci sono ordini senza metodo di pagamento compilato "
            f"(EUR {accorpati[SENZA_METODO]:.2f}): restano in una riga propria "
            f"e non vengono contati come Contanti",
        )

    return [(nome, round(tot, 2))
            for nome, tot in sorted(
                accorpati.items(),
                key=lambda kv: (indice.get(kv[0].casefold(), len(metodi)), kv[0]))]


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


def _separa_omaggi(righe) -> tuple:
    """Divide il risultato in (articoli paganti, articoli omaggio), ordine intatto."""
    paganti = [r for r in righe if not int(r["is_omaggio"] or 0)]
    regalati = [r for r in righe if int(r["is_omaggio"] or 0)]
    return _righe_to_articoli(paganti), _righe_to_articoli(regalati)


def _distinta_con_categorie(db: DB, chiave: str, like_pattern: str,
                            extra: str = "", ep: tuple = ()):
    """Distinta da righe_articoli, paganti e omaggi INSIEME (colonna is_omaggio).

    Il dettaglio righe viene ridotto a UN record per riga (con piu' articoli
    sulla stessa riga il JOIN diretto moltiplicherebbe quantita' e importi) e
    SOLO per le righe del periodo scelto: la funzione di finestra non scorre
    piu' l'intera tabella righe_articoli di tutte le sagre, che e' cio' che
    faceva esplodere i tempi con un database grosso. Una query sola invece di
    due (paganti, omaggi) dimezza ancora il costo.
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

    prezzo_riga = _prezzo_unitario_riga(db)
    omaggio = cond_omaggio(db)
    prezzo_sel = f"{prezzo_riga} AS prezzo_riga" if prezzo_riga else "NULL AS prezzo_riga"
    prezzo = "p.prezzo_riga" if prezzo_riga else "d.prezzo"

    return db.query(
        "WITH periodo AS ("
        f"  SELECT o.{o_id} AS id_ordine, "
        f"         CASE WHEN {omaggio} THEN 1 ELSE 0 END AS is_omaggio "
        f"  FROM ordini o WHERE {chiave} LIKE ?{extra}"
        "), righe_p AS ("
        f"  SELECT r.{r_id} AS id_riga, r.{r_desc} AS descrizione, "
        f"         r.{r_qta} AS quantita, {prezzo_sel}, pe.is_omaggio AS is_omaggio "
        f"  FROM righe r JOIN periodo pe ON r.{r_ord} = pe.id_ordine"
        "), dettaglio AS ("
        f"  SELECT a.{a_riga} AS id_riga, a.{a_cat} AS desc_tipologia, "
        f"         a.{a_pcat} AS pos_tipologia, a.{a_pos} AS posizione, "
        f"         a.{a_prezzo} AS prezzo, "
        f"         ROW_NUMBER() OVER (PARTITION BY a.{a_riga} "
        f"             ORDER BY COALESCE(a.{a_pos}, 999999), a.{a_id}) AS rn "
        "  FROM righe_articoli a "
        f"  WHERE a.{a_riga} IN (SELECT id_riga FROM righe_p)"
        ") "
        "SELECT p.descrizione AS descrizione, "
        "COALESCE(NULLIF(TRIM(d.desc_tipologia), ''), 'Altro') AS categoria, "
        "p.is_omaggio AS is_omaggio, "
        "MIN(COALESCE(d.pos_tipologia, 999999)) AS pos_cat, "
        "MIN(COALESCE(d.posizione, 999999)) AS pos_art, "
        "SUM(p.quantita) AS qta_tot, "
        f"SUM(p.quantita * COALESCE({prezzo}, 0)) AS tot_euro "
        "FROM righe_p p "
        "LEFT JOIN dettaglio d ON d.id_riga = p.id_riga AND d.rn = 1 "
        "GROUP BY 1, 2, 3 "
        "ORDER BY pos_cat ASC, categoria ASC, pos_art ASC, descrizione ASC",
        (like_pattern, *ep),
    )


def _distinta_base(db: DB, chiave: str, like_pattern: str,
                   extra: str = "", ep: tuple = ()):
    """Ripiego sul listino articoli, paganti e omaggi insieme."""
    r_ord = db.col("righe", "id_ordine")
    r_desc = db.col("righe", "descrizione")
    r_qta = db.col("righe", "quantita")
    o_id = db.col("ordini", "id")

    prezzo_riga = _prezzo_unitario_riga(db)
    if prezzo_riga is None:
        _segnala_una_volta(
            "prezzi_listino",
            "ATTENZIONE: nessuna colonna prezzo nelle righe ne' dettaglio righe: "
            "la distinta usa i prezzi ATTUALI di listino, non quelli dell'ordine",
        )

    listino = db.colonne_reali("articoli")
    a_desc = db.col("articoli", "descrizione")
    prezzo_listino = db.col("articoli", "prezzo") if "prezzo" in listino else "0"
    cat_reale = next((nome for kc, nome in listino.items()
                      if kc in ("desc_tipologia", "tipologia",
                                "desc_categoria", "categoria")), None)
    categoria = db.quot(cat_reale) if cat_reale else "'Altro'"
    prezzo = prezzo_riga or f"l.{prezzo_listino}"
    omaggio = cond_omaggio(db)

    return db.query(
        "WITH periodo AS ("
        f"  SELECT o.{o_id} AS id_ordine, "
        f"         CASE WHEN {omaggio} THEN 1 ELSE 0 END AS is_omaggio "
        f"  FROM ordini o WHERE {chiave} LIKE ?{extra}"
        "), listino AS ("
        f"  SELECT {a_desc} AS descrizione, MIN({prezzo_listino}) AS prezzo, "
        f"         MIN({categoria}) AS categoria "
        f"  FROM articoli GROUP BY {a_desc}"
        ") "
        f"SELECT r.{r_desc} AS descrizione, "
        "COALESCE(NULLIF(TRIM(l.categoria), ''), 'Altro') AS categoria, "
        "pe.is_omaggio AS is_omaggio, "
        f"SUM(r.{r_qta}) AS qta_tot, "
        f"SUM(r.{r_qta} * COALESCE({prezzo}, 0)) AS tot_euro "
        "FROM righe r "
        f"JOIN periodo pe ON r.{r_ord} = pe.id_ordine "
        f"LEFT JOIN listino l ON l.descrizione = r.{r_desc} "
        "GROUP BY 1, 2, 3 "
        "ORDER BY categoria ASC, descrizione ASC",
        (like_pattern, *ep),
    )


def _distinta_periodo(db: DB, pattern: str, per_giorno: bool,
                      cassa: str = "", area: str = "") -> tuple:
    """(articoli paganti, articoli omaggio) con UNA sola query pesante."""
    like_pattern = f"{pattern}%" if pattern else "%"
    chiave, _ = _chiave_data(db, per_giorno)
    extra, ep = _cond_cassa_area(db, cassa, area)
    if db.colonne_reali("righe_articoli"):
        try:
            return _separa_omaggi(
                _distinta_con_categorie(db, chiave, like_pattern, extra, ep))
        except Exception as err:  # noqa: BLE001 - si prova il ripiego
            log(f"Distinta da righe_articoli non riuscita, uso il listino: {err}")
    try:
        return _separa_omaggi(_distinta_base(db, chiave, like_pattern, extra, ep))
    except Exception as err:  # noqa: BLE001 - la GUI deve restare viva
        log(f"Errore caricamento distinta: {err}")
        return [], []


def fetch_articoli_venduti(db: DB, pattern: str = "", per_giorno: bool = True,
                           omaggi: bool = False) -> list[ArticoloVenduto]:
    """Articoli del periodo (omaggi=True: solo gli omaggi).

    Se servono entrambi, meglio fetch_dati_periodo: una query sola.
    """
    paganti, regalati = _distinta_periodo(db, pattern, per_giorno)
    return regalati if omaggi else paganti


def _impronta_periodo(db: DB, pattern: str, per_giorno: bool,
                      cassa: str = "", area: str = ""):
    """Impronta leggera del periodo: se non cambia, la distinta e' ancora valida.

    Numero ordini, ultimo id, incasso netto e omaggi: una scansione di 'ordini'
    senza toccare righe ne' dettagli. None se non calcolabile (niente cache).
    """
    chiave, _ = _chiave_data(db, per_giorno)
    o_id = db.col("ordini", "id")
    netto = _expr_pagato(db)
    omaggio = cond_omaggio(db)
    like_pattern = f"{pattern}%" if pattern else "%"
    extra, ep = _cond_cassa_area(db, cassa, area)
    try:
        r = db.query(
            f"SELECT COUNT(*) AS n, MAX(o.{o_id}) AS ultimo, "
            f"SUM(CASE WHEN {omaggio} THEN 0 ELSE {netto} END) AS tot, "
            f"SUM(CASE WHEN {omaggio} THEN 1 ELSE 0 END) AS om "
            f"FROM ordini o WHERE {chiave} LIKE ?{extra}", (like_pattern, *ep))[0]
        return (int(r["n"] or 0), r["ultimo"], round(float(r["tot"] or 0), 2),
                int(r["om"] or 0))
    except Exception as err:  # noqa: BLE001 - senza impronta niente cache
        log(f"Impronta periodo non calcolabile: {err}")
        return None


def _distinta_con_cache(db: DB, pattern: str, per_giorno: bool,
                        usa_cache: bool = True,
                        cassa: str = "", area: str = "") -> tuple:
    """(articoli, omaggi) dalla cache se il periodo non e' cambiato."""
    impronta = _impronta_periodo(db, pattern, per_giorno, cassa, area) if usa_cache else None
    chiave = (db.url, pattern, per_giorno, cassa, area)
    if impronta is not None:
        with _CACHE_LOCK:
            voce = _CACHE.get(chiave)
            if voce is not None and voce[0] == impronta:
                _CACHE.move_to_end(chiave)
                return voce[1], voce[2]
    articoli, regalati = _distinta_periodo(db, pattern, per_giorno, cassa, area)
    if impronta is not None and (articoli or regalati):
        with _CACHE_LOCK:
            _CACHE[chiave] = (impronta, articoli, regalati)
            _CACHE.move_to_end(chiave)
            while len(_CACHE) > CACHE_MAX:
                _CACHE.popitem(last=False)
    return articoli, regalati


def fetch_dati_periodo(db: DB, pattern: str = "", per_giorno: bool = True,
                       importo_coperto_cfg: float = 0.0,
                       importo_asporto_cfg: float = 0.0,
                       usa_cache: bool = True,
                       cassa: str = "", area: str = "") -> DatiPeriodo:
    """Raccoglie tutto cio' che serve a schermo e in stampa, in un colpo solo."""
    prezzo_coperto_db, prezzo_asporto_db = fetch_prezzi_unitari(db)
    prezzo_coperto = prezzo_coperto_db if prezzo_coperto_db > 0 else importo_coperto_cfg
    prezzo_asporto = prezzo_asporto_db if prezzo_asporto_db > 0 else importo_asporto_cfg

    coperti, importo_da_db, ordini_omaggio, coperti_omaggio, \
        importo_coperti_omaggio = fetch_coperti_periodo(db, pattern, per_giorno, cassa, area)
    if importo_da_db is not None:
        importo_coperti = round(importo_da_db, 2)
    else:
        importo_coperti = round(coperti * float(prezzo_coperto or 0), 2)
        if coperti and not prezzo_coperto:
            _segnala_una_volta(
                "coperto_zero",
                "ATTENZIONE: ci sono coperti ma il prezzo unitario e' 0: "
                "controlla la tabella configurazione del gestionale o "
                "'Importo coperto' nella scheda Configurazione",
            )
    if coperti and prezzo_coperto_unitario(coperti, importo_coperti) is None:
        _segnala_una_volta(
            "coperto_misto",
            f"ATTENZIONE: importo coperti EUR {importo_coperti:.2f} non coerente "
            f"con {coperti} coperti a prezzo unico: alcuni ordini hanno un "
            f"coperto diverso o un extra incluso",
        )

    ordini_asporto, importo_asporto = fetch_asporto_periodo(db, pattern, per_giorno, cassa, area)
    # Se il gestionale non ha proprio la colonna dell'importo asporto, il
    # fallback configurato da' almeno un ordine di grandezza. E' una stima,
    # non un dato letto: per questo finisce nel diario una volta sola.
    if (ordini_asporto and abs(importo_asporto) < 0.005
            and _colonna_ordini(db, COLONNE_ASPORTO_IMP) is None
            and prezzo_asporto > 0):
        importo_asporto = round(ordini_asporto * prezzo_asporto, 2)
        _segnala_una_volta(
            "asporto_stimato",
            f"Nessuna colonna importo asporto in 'ordini': importo stimato come "
            f"{ordini_asporto} ordini x EUR {prezzo_asporto:.2f} (fallback "
            f"configurato), non e' un dato letto dal gestionale",
        )

    ordini_asp_om, importo_asp_om = fetch_asporto_omaggi_periodo(
        db, pattern, per_giorno, cassa, area)
    # NESSUN ricalcolo sull'asporto omaggio: l'importo resta quello del
    # database (zero, perche' l'omaggio non addebita). Il costo unitario
    # reale viaggia a parte (prezzo_asporto) e serve solo all'etichetta
    # "quantita' x costo" della riga omaggio.

    # la distinta e' la parte pesante: una query sola per paganti e omaggi,
    # e nessuna query se il periodo non e' cambiato dall'ultima volta
    articoli, omaggi = _distinta_con_cache(db, pattern, per_giorno, usa_cache, cassa, area)

    return DatiPeriodo(
        totale=fetch_totale_periodo(db, pattern, per_giorno, cassa, area),
        articoli=articoli,
        omaggi=omaggi,
        coperti=coperti,
        importo_coperti=importo_coperti,
        coperti_omaggio=coperti_omaggio,
        importo_coperti_omaggio=round(importo_coperti_omaggio, 2),
        ordini_asporto=ordini_asporto,
        importo_asporto=round(importo_asporto, 2),
        ordini_asporto_omaggi=ordini_asp_om,
        importo_asporto_omaggi=round(importo_asp_om, 2),
        prezzo_coperto=prezzo_coperto,
        prezzo_asporto=prezzo_asporto,
        cauzioni=round(fetch_cauzioni_periodo(db, pattern, per_giorno, cassa, area), 2),
        ordini_omaggio=ordini_omaggio,
        pagamenti=fetch_pagamenti_periodo(db, pattern, per_giorno, cassa, area),
    )


def costruisci_layout_stampa(
    data: str,
    totale: float,
    articoli: list[ArticoloVenduto],
    larghezza: int = LARGHEZZA_DEFAULT,
    titolo: str = "TOTALI SERATA",
    coperti: int = 0,
    importo_coperti: float = 0.0,
    coperti_omaggio: int = 0,
    ordini_asporto: int = 0,
    importo_asporto: float = 0.0,
    ordini_asporto_omaggi: int = 0,
    importo_asporto_omaggi: float = 0.0,
    prezzo_coperto: float = 0.0,
    prezzo_asporto: float = 0.0,
    cauzioni: float = 0.0,
    omaggi: list[ArticoloVenduto] | None = None,
    ordini_omaggio: int = 0,
    importo_coperti_omaggio: float = 0.0,
    pagamenti: list | None = None,
    note_personalizzate: str = "",
    nome_sagra: str = "",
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
        testo = testo[:larghezza // 2]
        sinistra = max(0, (larghezza - len(testo) * 2) // 2)
        return f"{' ' * sinistra}{SEGNA_GRANDE}{testo}{SEGNA_NORMALE}"

    def riga(desc: str, qta, importo: float | None) -> str:
        campo_qta = "" if qta is None else str(qta)
        campo_imp = "" if importo is None else f"{importo:.2f}"
        return (
            f"{desc[:desc_w]:<{desc_w}} "
            f"{campo_qta:>{qta_w}} "
            f"{campo_imp:>{imp_w}}"
        )

    def riga_asporto(ordini: int, importo: float) -> str:
        """Riga ASPORTO paganti con quantita' x prezzo, come i coperti."""
        unitario = prezzo_asporto_unitario(ordini, importo)
        etichetta = (f"ASPORTO {ordini} x {unitario:.2f}" if unitario is not None
                     else f"ASPORTO {ordini}")
        return riga(etichetta, None, importo)

    def riga_gratuita(base: str, quantita: int, prezzo_unitario: float,
                      importo_reale: float) -> str:
        """Voce omaggio: quantita' x costo unitario REALE, totale incassato 0.

        Il costo unitario e' quello vero (letto dalla configurazione del
        gestionale), ma l'omaggio non addebita nulla: il totale e' l'importo
        reale del database, cioe' zero. Niente numeri inventati.
        """
        etichetta = (f"{base} {quantita} x {prezzo_unitario:.2f}"
                     if prezzo_unitario > 0 else f"{base} {quantita}")
        return riga(etichetta, None, importo_reale)

    intestazione = (
        f"{'DESCRIZIONE':<{desc_w}} "
        f"{'QTA':>{qta_w}} "
        f"{'TOTALE':>{imp_w}}"
    )

    out = [
        centra(nome_sagra) if nome_sagra else "",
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

    totale_distinta = 0.0
    pezzi = 0
    if not articoli:
        out.append(centra("Nessun articolo"))
    else:
        categoria_corrente = None
        subtotale = 0.0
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
    if coperti:
        unitario = prezzo_coperto_unitario(coperti, importo_coperti)
        etichetta = (f"COPERTI {coperti} x {unitario:.2f}" if unitario is not None
                     else f"COPERTI {coperti}")
        out.append(riga(etichetta, None, importo_coperti))
    if ordini_asporto or abs(importo_asporto) > 0.005:
        out.append(riga_asporto(ordini_asporto, importo_asporto))
    if abs(cauzioni) > 0.005:
        out.append(riga("CAUZIONI/DEPOSITI", None, cauzioni))
    residuo = totale - (totale_distinta + importo_coperti + importo_asporto + cauzioni)
    if abs(residuo) > 0.005:
        out.append(riga("Sconti/rettifiche", None, residuo))
    out.append(linea_piena)
    out.append(riga("INCASSO", None, totale))

    if pagamenti:
        out += [linea_trattini, centra("PAGAMENTI"), linea_trattini]
        for nome, importo in pagamenti:
            out.append(riga(nome, None, importo))

    # Sezione omaggi: compare anche se l'ordine omaggio contiene solo asporto
    # e nessun articolo, altrimenti la riga asporto degli omaggi sparirebbe.
    if omaggi or ordini_asporto_omaggi or abs(importo_asporto_omaggi) > 0.005:
        out += [
            linea_trattini,
            centra(f"OMAGGI - {ordini_omaggio} ordini (non incassati)"),
            linea_trattini,
        ]
        for articolo in (omaggi or []):
            out.append(riga(articolo.descrizione,
                            articolo.quantita_totale, articolo.totale))
        if ordini_asporto_omaggi or abs(importo_asporto_omaggi) > 0.005:
            unitario = prezzo_asporto_unitario(ordini_asporto_omaggi,
                                               importo_asporto_omaggi)
            etichetta = (f"ASPORTO {ordini_asporto_omaggi} x {unitario:.2f}"
                         if unitario is not None
                         else f"ASPORTO {ordini_asporto_omaggi}")
            out.append(riga(etichetta, None, importo_asporto_omaggi))
        if coperti_omaggio:
            unitario = prezzo_coperto_unitario(coperti_omaggio,
                                               importo_coperti_omaggio)
            etichetta = (f"COPERTI {coperti_omaggio} x {unitario:.2f}"
                         if unitario is not None
                         else f"COPERTI {coperti_omaggio}")
            out.append(riga(etichetta, None, importo_coperti_omaggio))

    out += [linea_piena, centra("Grazie e buona serata!")]

    note = [r.strip() for r in str(note_personalizzate or "").splitlines()
            if r.strip()][:RIGHE_NOTE_MAX]
    if note:
        out.append(linea_trattini)
        out.extend(centra(r) for r in note)

    out += [linea_piena, "\n\n\n"]
    return "\n".join(out)