"""Perche' le tipologie non arrivano? Diagnosi e sincronizzazione diretta."""
import sqlite3

import preordini
from configurazione import Config
from database import DB

print("modulo:", preordini.__file__)
print("versione con tipologie:", hasattr(preordini, "_tipologie"))

db = DB(Config().url, log_connessione=False)
reali = db.colonne_reali("articoli")
fk = next((reali[c] for c in getattr(preordini, "CHIAVI_TIPOLOGIA", ("id_tipologia",))
           if c in reali), None)
print("colonna di collegamento:", fk)

if hasattr(preordini, "_tipologie"):
    tipi = preordini._tipologie(db)
    print("tipologie lette:", len(tipi))
    for k, v in tipi.items():
        print("   ", k, v)

if fk:
    righe = db.query(f"SELECT {db.quot(fk)} AS t, COUNT(*) AS n "
                     f"FROM articoli GROUP BY 1 ORDER BY 1")
    print("articoli per id_tipologia:", [(r["t"], r["n"]) for r in righe])

n, cop, asp = preordini.sincronizza_articoli(db)
print(f"sync eseguita: {n} articoli, coperto {cop}, asporto {asp}")
db.close()

c = sqlite3.connect(preordini.DB_WEB)
try:
    print("categorie scritte nel db web:")
    for r in c.execute("SELECT categoria, pos_cat, colore, COUNT(*) FROM articoli "
                       "GROUP BY categoria, pos_cat, colore ORDER BY pos_cat, categoria"):
        print("   ", tuple(r))
finally:
    c.close()