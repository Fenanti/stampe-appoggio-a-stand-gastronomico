"""Aggiunge a configurazione.py nome_sagra e cassa_filtro (default, seed da
sagra.ini, property e setter). Si usa una volta: python aggiorna_configurazione.py
"""
import pathlib

p = pathlib.Path("configurazione.py")
t = p.read_text(encoding="utf-8")
stato = []


def applica(nome, vecchio, nuovo):
    global t
    if vecchio in t:
        t = t.replace(vecchio, nuovo, 1)
        stato.append((nome, True))
    else:
        stato.append((nome, False))


# 1. default della sezione stampa
applica("default nome_sagra",
        '"stampa": {"note_fine_scontrino": ""},',
        '"stampa": {"note_fine_scontrino": "", "nome_sagra": ""},')

# 2. guardie in __init__ (nome_sagra + seed cassa da sagra.ini)
applica("guardie __init__",
        "        self._articoli_ids_cache = self._parse_articoli_ids()",
        '        if "nome_sagra" not in self.cp["stampa"]:\n'
        '            self.cp["stampa"]["nome_sagra"] = ""\n'
        '        if "cassa_filtro" not in self.cp["opzioni"]:\n'
        '            self.cp["opzioni"]["cassa_filtro"] = leggi_cassa_sagra_ini()\n'
        "        self._articoli_ids_cache = self._parse_articoli_ids()")

# 3. lettore della chiave cassa da sagra.ini, prima della classe
applica("lettore sagra cassa",
        "class Config:",
        'def _leggi_chiave_sagra_ini(chiave: str) -> str:\n'
        '    if not SAGRA_INI.exists():\n'
        '        return ""\n'
        '    try:\n'
        '        testo = SAGRA_INI.read_text(encoding="utf-8", errors="ignore")\n'
        '    except OSError as err:\n'
        '        log(f"Lettura di sagra.ini non riuscita: {err}")\n'
        '        return ""\n'
        '    for riga in testo.splitlines():\n'
        '        riga = riga.strip()\n'
        '        if not riga or riga.startswith(("#", ";")) or "=" not in riga:\n'
        '            continue\n'
        '        k, v = riga.split("=", 1)\n'
        '        if k.strip().lower() == chiave:\n'
        '            return v.strip().strip(\'"\').strip("\'")\n'
        '    return ""\n'
        '\n'
        '\n'
        'def leggi_cassa_sagra_ini() -> str:\n'
        '    return _leggi_chiave_sagra_ini("cassa")\n'
        '\n'
        '\n'
        "class Config:")

# 4. property nome_sagra e cassa_filtro
applica("property",
        "    @property\n    def giorni_chiusura(self) -> int:",
        '    @property\n'
        '    def nome_sagra(self) -> str:\n'
        '        """Intestazione del talloncino: vuota = nessuna riga."""\n'
        '        with self.lock:\n'
        '            return self.cp["stampa"].get("nome_sagra", "").strip()\n'
        '\n'
        '    @property\n'
        '    def cassa_filtro(self) -> str:\n'
        '        """Nome cassa da stampare; vuoto = tutte le casse."""\n'
        '        with self.lock:\n'
        '            return self.cp["opzioni"].get("cassa_filtro", "").strip()\n'
        '\n'
        "    @property\n    def giorni_chiusura(self) -> int:")

# 5. setter nome_sagra e cassa_filtro
applica("setter",
        "    def set_giorni_chiusura(self, n):",
        '    def set_nome_sagra(self, testo: str):\n'
        '        with self.lock:\n'
        '            self.cp["stampa"]["nome_sagra"] = str(testo).strip()\n'
        '\n'
        '    def set_cassa_filtro(self, valore):\n'
        '        with self.lock:\n'
        '            self.cp["opzioni"]["cassa_filtro"] = str(valore).strip()\n'
        '\n'
        "    def set_giorni_chiusura(self, n):")

for nome, ok in stato:
    print(f"{'OK  ' if ok else 'SALT'} {nome}")
if not all(ok for _, ok in stato):
    raise SystemExit("Ancoraggio mancante: configurazione.py diverso dal "
                     "previsto, non ho scritto nulla.")
p.write_text(t, encoding="utf-8")
print("configurazione.py aggiornato.")