import os, sqlite3
from database import DB
import chiusura as c

import tempfile
PATH = os.path.join(tempfile.gettempdir(), "prova_chiusura.db")

def crea(con_righe_articoli=True, pagato_omaggio=15.0, colonna_omaggio="menu_omaggio"):
    if os.path.exists(PATH):
        os.remove(PATH)
    s = sqlite3.connect(PATH)
    om = f', "{colonna_omaggio}" BOOLEAN' if colonna_omaggio else ""
    s.executescript(f'''
    CREATE TABLE ordini (id INTEGER PRIMARY KEY, data TEXT, serata TEXT,
        "totalePagato" REAL, coperti INTEGER{om});
    CREATE TABLE righe (id INTEGER PRIMARY KEY, id_ordine INTEGER, descrizione TEXT, quantita INTEGER);
    CREATE TABLE articoli (id INTEGER PRIMARY KEY, descrizione TEXT, prezzo REAL, desc_tipologia TEXT);
    ''')
    if con_righe_articoli:
        s.executescript('''
        CREATE TABLE righe_articoli (id INTEGER PRIMARY KEY, id_riga INTEGER, desc_tipologia TEXT,
            pos_tipologia INTEGER, posizione INTEGER, prezzo REAL);
        ''')
    s.executemany("INSERT INTO articoli VALUES (?,?,?,?)", [
        (1, "Penne", 5.0, "Primi"), (2, "Birra", 2.0, "BAR"), (3, "Pizza", 5.0, "Pizze")])
    flag = (", 0", ", 1", ", 0") if colonna_omaggio else ("", "", "")
    # ordine 1 pagante, coperti 2, pagato 14: 2 penne + 1 birra + 2 coperti da 1 euro
    # ordine 2 OMAGGIO, coperti 3, pagato (anomalo) 15: 3 penne + 3 birre
    # ordine 3 pagante, coperti 1, pagato 6: 1 pizza + 1 coperto
    # ordine 4 pagante giorno dopo, coperti 1, pagato 7: 1 penne + 1 coperto + 1 birra
    ords = [
        (1, "2026-11-30", "2026-11-30", 14.0, 2), (2, "2026-11-30", "2026-11-30", pagato_omaggio, 3),
        (3, "2026-11-30", "2026-11-30", 6.0, 1), (4, "2026-12-01", "2026-12-01", 8.0, 1)]
    for (i, d, se, p, co), f in zip(ords, flag + (", 0",)):
        if colonna_omaggio:
            s.execute(f'INSERT INTO ordini VALUES (?,?,?,?,?{f})', (i, d, se, p, co))
        else:
            s.execute('INSERT INTO ordini VALUES (?,?,?,?,?)', (i, d, se, p, co))
    righe = [(1,1,"Penne",2),(2,1,"Birra",1),(3,2,"Penne",3),(4,2,"Birra",3),(5,3,"Pizza",1),
             (6,4,"Penne",1),(7,4,"Birra",1)]
    prezzi = {"Penne":5.0,"Birra":2.0,"Pizza":5.0}
    cat = {"Penne":("Primi",1),"Birra":("BAR",3),"Pizza":("Pizze",2)}
    s.executemany("INSERT INTO righe VALUES (?,?,?,?)", righe)
    if con_righe_articoli:
        s.executemany("INSERT INTO righe_articoli VALUES (?,?,?,?,?,?)",
            [(r[0], r[0], cat[r[2]][0], cat[r[2]][1], 1, prezzi[r[2]]) for r in righe])
    s.commit(); s.close()

def esegui(titolo, **kw):
    print("=" * 20, titolo)
    crea(**{k: v for k, v in kw.items() if k != "importo"})
    db = DB("sqlite:///" + PATH)
    importo = kw.get("importo", 1.0)
    print("serate:", c.fetch_riepilogo_serate(db))
    d = c.fetch_dati_periodo(db, "2026-11-30", True, importo)
    print(d)
    print(c.costruisci_layout_stampa("2026-11-30", d.totale, d.articoli, 42,
          coperti=d.coperti, importo_coperti=d.importo_coperti,
          omaggi=d.omaggi, ordini_omaggio=d.ordini_omaggio))
    return d

d = esegui("A) schema completo, omaggio con pagato anomalo 15")
assert d.totale == 20.0, d.totale                 # 14 + 6, omaggio escluso
assert d.coperti == 3 and d.importo_coperti == 3.0
assert d.ordini_omaggio == 1
assert sum(a.totale for a in d.articoli) + d.importo_coperti == 20.0   # quadra con l'incasso
assert [(a.descrizione, a.quantita_totale) for a in d.omaggi] == [("Penne", 3), ("Birra", 3)] or \
       sorted((a.descrizione, a.quantita_totale) for a in d.omaggi) == [("Birra", 3), ("Penne", 3)]

d = esegui("B) senza righe_articoli (ripiego sul listino)", con_righe_articoli=False)
assert d.totale == 20.0 and sum(a.totale for a in d.articoli) + d.importo_coperti == 20.0

d = esegui("C) senza colonna omaggio (nessuna esclusione, avviso nel log)", colonna_omaggio=None)
assert d.ordini_omaggio == 0 and d.omaggi == []

d = esegui("D) importo coperto 0 (config mancante)", importo=0.0)
assert d.importo_coperti == 0.0
print("TUTTI I TEST OK")
