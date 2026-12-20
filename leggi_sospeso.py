"""Decodifica un ordine sospeso di GSG senza importare business/sqlalchemy.

Usa un unpickler con classi fantasma: nessuna esecuzione di codice del
gestionale, solo lettura della struttura. Sola lettura sul database.
"""
import base64
import builtins
import datetime
import decimal
import io
import pickle
import pickletools

from configurazione import Config
from database import DB


class Fantasma:
    """Segnaposto per una classe che non abbiamo."""

    def __setstate__(self, stato):
        if isinstance(stato, dict):
            self.__dict__.update(stato)

    def __call__(self, *a, **k):
        return Fantasma()


class ListaFantasma(list):
    def __setstate__(self, stato):
        if isinstance(stato, dict):
            self.__dict__.update(stato)


def _reconstructor(cls, base, state):
    if base is list:
        return cls(state or [])
    return object.__new__(cls)


def _datetime(*args):
    if len(args) == 1 and isinstance(args[0], str):
        return datetime.datetime(args[0].encode("latin-1"))
    return datetime.datetime(*args)


class Lettore(pickle.Unpickler):
    def find_class(self, modulo, nome):
        if nome == "_reconstructor" and modulo in ("copy_reg", "copyreg"):
            return _reconstructor
        if modulo in ("__builtin__", "builtins"):
            return getattr(builtins, nome)
        if modulo == "decimal":
            return decimal.Decimal
        if modulo == "datetime":
            return _datetime
        if nome == "symbol":
            return lambda *a, **k: f"<symbol {a[0] if a else ''}>"
        if nome == "InstrumentedList":
            return type(nome, (ListaFantasma,), {})
        return type(f"{modulo}.{nome}", (Fantasma,), {})


def testo(v):
    return v.decode("utf-8", "replace") if isinstance(v, bytes) else v


def scalare(v):
    return v is None or isinstance(v, (str, bytes, int, float, bool,
                                       decimal.Decimal, datetime.datetime))


def mostra(ordine):
    print("--- ordine ---")
    for k, v in vars(ordine).items():
        if k.startswith("_sa") or k == "righe":
            continue
        if scalare(v):
            print(f"  {k}: {testo(v)!r}")
    righe = getattr(ordine, "righe", []) or []
    print(f"--- righe ({len(righe)}) ---")
    for r in righe:
        d = vars(r)
        print("  ", {k: testo(d.get(k)) for k in
                     ("posizione_su_ordini", "descrizione", "quantita", "prezzo",
                      "desc_tipologia", "posizione", "copia_cliente", "copia_bar")})


def main():
    db = DB(Config().url, log_connessione=False)
    try:
        righe = db.query("SELECT id, ordine, data_creazione FROM sospesi ORDER BY id")
    finally:
        db.close()
    if not righe:
        print("Nessun ordine sospeso.")
        return
    for r in righe:
        print(f"\n===== sospeso id={r['id']} del {r['data_creazione']} =====")
        grezzo = r["ordine"]
        if isinstance(grezzo, (bytes, bytearray)):
            try:
                dati = base64.b64decode(grezzo.decode("ascii"))
            except (UnicodeDecodeError, ValueError):
                dati = bytes(grezzo)
        else:
            dati = base64.b64decode(str(grezzo))
        print("primi byte:", dati[:40])
        print("--- opcodes (prime 25 righe) ---")
        try:
            dis = io.StringIO()
            pickletools.dis(dati, out=dis)
            print("\n".join(dis.getvalue().splitlines()[:25]))
        except Exception as err:
            print("dis non disponibile:", err)
        ordine = Lettore(io.BytesIO(dati), encoding="latin-1").load()
        mostra(ordine)


if __name__ == "__main__":
    main()