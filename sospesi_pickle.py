"""Lettura e scrittura del pickle protocollo 0 degli ordini sospesi di GSG.

GSG (Python 2 + SQLAlchemy) salva in sospesi.ordine il base64 di un pickle
testuale di business.Ordine. Qui lo si legge con classi fantasma (nessun
import del gestionale, nessuna esecuzione di codice suo) e lo si riscrive
con un emettitore protocollo 0 che gestisce il memo, cosi' i riferimenti
circolari restano intatti.

Il writer NON inventa la struttura: clona oggetti veri letti da un sospeso
creato da GSG, quindi l'apparato SQLAlchemy arriva cosi' com'e'.
"""
import base64
import builtins
import copy
import datetime
import decimal
import io
import pickle


class Fantasma:
    """Segnaposto di una classe del gestionale, con modulo e nome originali."""

    _modulo = None
    _nome = None

    def __setstate__(self, stato):
        if isinstance(stato, dict):
            self.__dict__.update(stato)
        else:
            self.__dict__["_stato"] = stato


class ListaFantasma(list):
    _modulo = None
    _nome = None

    def __setstate__(self, stato):
        if isinstance(stato, dict):
            self.__dict__.update(stato)


class Simbolo:
    """sqlalchemy.util.langhelpers.symbol('NO_VALUE'): uno per nome."""

    _cache = {}

    def __new__(cls, nome):
        if nome not in cls._cache:
            obj = super().__new__(cls)
            obj.nome = nome
            cls._cache[nome] = obj
        return cls._cache[nome]

    def __deepcopy__(self, memo):
        return self

    def __repr__(self):
        return f"<{self.nome}>"


_CLASSI = {}


def _classe(modulo, nome, base):
    chiave = (modulo, nome, base)
    if chiave not in _CLASSI:
        cls = type(nome, (ListaFantasma if base is list else Fantasma,), {})
        cls._modulo, cls._nome = modulo, nome
        _CLASSI[chiave] = cls
    return _CLASSI[chiave]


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
            return Simbolo
        base = list if nome in ("InstrumentedList",) else object
        return _classe(modulo, nome, base)


def carica(blob):
    """base64 (o bytes pickle) -> oggetto Ordine fantasma."""
    if isinstance(blob, (bytes, bytearray)):
        try:
            dati = base64.b64decode(blob.decode("ascii"))
        except (UnicodeDecodeError, ValueError):
            dati = bytes(blob)
    else:
        dati = base64.b64decode(str(blob))
    return Lettore(io.BytesIO(dati), encoding="latin-1").load()


class Scrittore:
    """Emettitore pickle protocollo 0 con memo gestito a mano."""

    def __init__(self):
        self.pezzi = []
        self.memo = {}
        self.n = 0
        self._vivi = []          # tiene vivi gli oggetti: niente riuso di id()

    def put(self):
        self.pezzi.append(f"p{self.n}\n")
        i = self.n
        self.n += 1
        return i

    def glob(self, modulo, nome):
        chiave = ("G", modulo, nome)
        if chiave in self.memo:
            self.pezzi.append(f"g{self.memo[chiave]}\n")
            return
        self.pezzi.append(f"c{modulo}\n{nome}\n")
        self.memo[chiave] = self.put()

    def _ricorda(self, chiave, obj):
        self._vivi.append(obj)
        self.memo[chiave] = self.put()

    def reduce(self, modulo, nome, argomenti):
        self.glob(modulo, nome)
        self.pezzi.append("(")
        for a in argomenti:
            self.valore(a)
        self.pezzi.append("t")
        self.put()
        self.pezzi.append("R")
        self.put()

    def valore(self, obj):
        if obj is None:
            self.pezzi.append("N")
            return
        if isinstance(obj, bool):
            self.pezzi.append("I01\n" if obj else "I00\n")
            return
        if isinstance(obj, int):
            self.pezzi.append(f"I{obj}\n")
            return
        if isinstance(obj, Simbolo):
            chiave = ("SYM", obj.nome)
            if chiave in self.memo:
                self.pezzi.append(f"g{self.memo[chiave]}\n")
                return
            self.reduce("sqlalchemy.util.langhelpers", "symbol", (obj.nome,))
            self.memo[chiave] = self.n - 1
            return
        if isinstance(obj, decimal.Decimal):
            self.reduce("decimal", "Decimal", (str(obj),))
            return
        if isinstance(obj, datetime.datetime):
            stato = obj.__reduce__()[1][0]
            self.glob("datetime", "datetime")
            self.pezzi.append("(")
            self.pezzi.append("S" + repr(stato)[1:] + "\n")
            self.put()
            self.pezzi.append("t")
            self.put()
            self.pezzi.append("R")
            self.put()
            return
        if isinstance(obj, str):
            chiave = ("S", obj)
            if chiave in self.memo:
                self.pezzi.append(f"g{self.memo[chiave]}\n")
                return
            if "\n" in obj or "\r" in obj:
                self.pezzi.append("S" + repr(obj.encode("utf-8"))[1:] + "\n")
            else:
                self.pezzi.append("V" + obj.encode("raw_unicode_escape").decode("latin-1") + "\n")
            self.memo[chiave] = self.put()
            return
        if isinstance(obj, dict):
            chiave = id(obj)
            if chiave in self.memo:
                self.pezzi.append(f"g{self.memo[chiave]}\n")
                return
            self.pezzi.append("(d")
            self._ricorda(chiave, obj)
            for k, v in obj.items():
                self.valore(k)
                self.valore(v)
                self.pezzi.append("s")
            return
        if isinstance(obj, (Fantasma, ListaFantasma)):
            self.oggetto(obj)
            return
        if isinstance(obj, list):
            chiave = id(obj)
            if chiave in self.memo:
                self.pezzi.append(f"g{self.memo[chiave]}\n")
                return
            self.pezzi.append("(l")
            self._ricorda(chiave, obj)
            for voce in obj:
                self.valore(voce)
                self.pezzi.append("a")
            return
        if isinstance(obj, type):
            self.classe(obj)
            return
        if isinstance(obj, float):
            self.pezzi.append(f"G{repr(obj)}\n")
            return
        if isinstance(obj, bytes):
            self.pezzi.append("S" + repr(obj)[1:] + "\n")
            self.put()
            return
        if isinstance(obj, tuple):
            if not obj:
                self.pezzi.append(")")
            else:
                self.pezzi.append("(")
                for voce in obj:
                    self.valore(voce)
                self.pezzi.append("t")
            self.put()
            return
        if isinstance(obj, (set, frozenset)):
            self.reduce("__builtin__",
                        "set" if isinstance(obj, set) else "frozenset",
                        (list(obj),))
            return
        raise TypeError(f"tipo non gestito: {type(obj)}")

    def classe(self, obj):
        """Un oggetto-classe si emette come GLOBAL, come fa GSG (g15)."""
        modulo = getattr(obj, "_modulo", None)
        nome = getattr(obj, "_nome", None)
        if modulo and nome:
            self.glob(modulo, nome)
            return
        if obj.__module__ in ("builtins", "__builtin__"):
            self.glob("__builtin__", obj.__name__)
            return
        self.glob(obj.__module__, obj.__qualname__)

    def oggetto(self, obj):
        chiave = id(obj)
        if chiave in self.memo:
            self.pezzi.append(f"g{self.memo[chiave]}\n")
            return
        cls = type(obj)
        self.glob("copy_reg", "_reconstructor")
        self.pezzi.append("(")
        self.glob(cls._modulo, cls._nome)
        if isinstance(obj, list):
            self.glob("__builtin__", "list")
            self.pezzi.append("(l")
            self.put()
            for voce in obj:
                self.valore(voce)
                self.pezzi.append("a")
        else:
            self.glob("__builtin__", "object")
            self.pezzi.append("N")
        self.pezzi.append("t")
        self.put()
        self.pezzi.append("R")
        self._ricorda(chiave, obj)
        stato = obj.__dict__
        if stato:
            self.valore(stato)
            self.pezzi.append("b")


def scarica(obj) -> bytes:
    """Oggetto -> pickle protocollo 0 (bytes, pronti per il base64)."""
    s = Scrittore()
    s.valore(obj)
    s.pezzi.append(".")
    return "".join(s.pezzi).encode("latin-1")


def in_base64(obj) -> str:
    return base64.b64encode(scarica(obj)).decode("ascii")


def clona(ordine):
    """Copia profonda che preserva i riferimenti interni e i simboli."""
    return copy.deepcopy(ordine)