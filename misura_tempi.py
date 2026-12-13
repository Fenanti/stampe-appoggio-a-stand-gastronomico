"""Misura i tempi della scheda Chiusura da riga di comando.

Fa la stessa misura del pulsante "Misura tempi" della scheda Manutenzione, ma
senza aprire il programma: utile sul PC server o se la finestra non parte.

Uso (dalla cartella del programma, con il venv attivo):
    python misura_tempi.py                    # ultimo giorno, URL da talloncini_daemon.ini
    python misura_tempi.py 2026-09            # un mese intero
    python misura_tempi.py 2026-09-20 "postgresql://sagra:sagra@192.168.1.10:5432/sagra"

Scrive anche misura_tempi.txt. Non scrive nulla nel database.
"""
import sys

from database import DB
from prestazioni import misura_chiusura


def main() -> None:
    pattern = sys.argv[1] if len(sys.argv) > 1 else ""
    if len(sys.argv) > 2:
        url = sys.argv[2]
    else:
        from configurazione import Config
        url = Config().url

    righe: list[str] = []

    def scrivi(testo: str) -> None:
        print(testo)
        righe.append(testo)

    misura_chiusura(DB(url, log_connessione=False), pattern, True, scrivi=scrivi)
    with open("misura_tempi.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(righe))
    print("Salvato in misura_tempi.txt")


if __name__ == "__main__":
    main()
