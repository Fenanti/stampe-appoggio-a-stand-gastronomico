"""Round-trip del pickle e inserimento di un sospeso clone nella cassa di PROVA.

1) legge un sospeso vero creato da GSG
2) lo riscrive con il nostro writer e verifica che si rilegga identico
3) ne inserisce una copia con cliente diverso, come nuovo sospeso

Da usare SOLO sul database della cassa di prova.
"""
import time

from configurazione import Config
from database import DB
from sospesi_pickle import carica, clona, in_base64


def riassunto(o):
    righe = getattr(o, "righe", []) or []
    return {
        "cliente": getattr(o, "cliente", None),
        "tipo_pagamento": getattr(o, "tipo_pagamento", None),
        "data": str(getattr(o, "data", None)),
        "righe": [(r.descrizione, r.quantita, str(r.prezzo), r.desc_tipologia)
                  for r in righe],
    }


def main():
    cfg = Config()
    print("DATABASE:", cfg.url)
    if input("E' la cassa di PROVA? scrivi SI per continuare: ").strip() != "SI":
        print("Annullato.")
        return

    db = DB(cfg.url, log_connessione=False)
    try:
        righe = db.query("SELECT id, ordine FROM sospesi ORDER BY id")
        if not righe:
            print("Nessun sospeso di riferimento: creane uno in GSG e riprova.")
            return
        originale = carica(righe[0]["ordine"])
        atteso = riassunto(originale)
        print("originale:", atteso)

        # 1) round-trip: riscrivo e rileggo, deve coincidere
        ricodificato = carica(in_base64(originale))
        ottenuto = riassunto(ricodificato)
        if ottenuto != atteso:
            print("ROUND-TRIP FALLITO")
            print("atteso :", atteso)
            print("ottenuto:", ottenuto)
            return
        print("round-trip OK: il writer riproduce la struttura.")

        # 2) clone con cliente diverso, inserito come nuovo sospeso
        nuovo = clona(originale)
        nuovo.cliente = "PROVA PICKLE"
        blob = in_base64(nuovo)
        adesso = time.strftime("%Y-%m-%d %H:%M:%S")
        db.esegui("INSERT INTO sospesi(ordine, data_creazione) VALUES(?,?)",
                  (blob, adesso))
        n = db.query("SELECT MAX(id) AS m FROM sospesi")[0]["m"]
        print(f"inserito sospeso id={n} con cliente 'PROVA PICKLE'.")
        print("Ora apri la cassa di prova e prova a riprendere quell'ordine.")
    finally:
        db.close()


if __name__ == "__main__":
    main()