"""Stampa lo schema reale del database di GSG e alcuni controlli sui totali.

Uso (dalla cartella del programma, con il venv attivo):
    python diagnostica_schema.py                 # usa la URL di talloncini_daemon.ini
    python diagnostica_schema.py "postgresql://sagra:sagra@localhost:5432/sagra"

Scrive tutto anche in diagnostica_schema.txt: incolla quel file in chat.
"""

import sys

from database import DB


def main() -> None:
    if len(sys.argv) > 1:
        url = sys.argv[1]
    else:
        from configurazione import Config
        url = Config().url

    righe_out: list[str] = []

    def out(testo: str = "") -> None:
        print(testo)
        righe_out.append(testo)

    db = DB(url, log_connessione=False)
    out(f"Backend: {db.backend}")
    out()
    for tabella in sorted(db._tabelle()):
        out(f"[{tabella}]  " + ", ".join(db._colonne(tabella)))

    out()
    out("--- Controlli sugli ordini ---")
    reali = db.colonne_reali("ordini")
    for nome in ("menu_omaggio", "omaggio", "coperti", "resto", "per_asporto",
                 "asporto", "per_esportazione", "esportazione"):
        if nome in reali:
            col = db.quot(reali[nome])
            try:
                dist = db.query(
                    f"SELECT CAST(o.{col} AS TEXT) AS valore, COUNT(*) AS n "
                    f"FROM ordini o GROUP BY 1 ORDER BY n DESC LIMIT 6")
                out(f"{reali[nome]}: " + ", ".join(
                    f"{r['valore']!s} x{r['n']}" for r in dist))
            except Exception as err:  # noqa: BLE001 - diagnostica best-effort
                out(f"{reali[nome]}: errore {err}")
        else:
            out(f"{nome}: colonna assente")

    pagato = reali.get("totalepagato")
    omaggio = next((reali[n] for n in ("menu_omaggio", "omaggio") if n in reali), None)
    if pagato and omaggio:
        try:
            r = db.query(
                f"SELECT COUNT(*) AS n, SUM(o.{db.quot(pagato)}) AS pagato "
                f"FROM ordini o WHERE CAST(o.{db.quot(omaggio)} AS INTEGER) <> 0")
            out(f"Ordini omaggio: {r[0]['n']}, somma totalePagato in quegli ordini: "
                f"{r[0]['pagato']}")
        except Exception as err:  # noqa: BLE001
            out(f"Controllo omaggi non riuscito: {err}")

    with open("diagnostica_schema.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(righe_out))
    out()
    out("Salvato in diagnostica_schema.txt")


if __name__ == "__main__":
    main()
