# Talloncini Daemon

Demone Python per **Gestione Stand Gastronomico** che intercetta i nuovi ordini dal database e stampa **N talloncini singoli** (uno per pezzo) su stampante termica, con taglio automatico della taglierina.

> Un pezzo, uno scontrino.

## Caratteristiche

- **Intercettazione automatica** dei nuovi ordini da SQLite o PostgreSQL
- **Stampa multipla**: un ordine di 10 birre genera 10 talloncini tagliati
- **Doppia modalità di stampa**:
  - `driver`: spooler Windows (compatibile con qualsiasi stampante, taglio delegato al driver)
  - `raw`: byte ESC/POS puri (taglio taglierina garantito sulle termiche)
- **Configurazione GUI** con tre tab:
  - **Ristampa**: ristampa manuale di ordini già emessi, con shortcut sugli ordini recenti
  - **Stampante**: selezione stampante, modalità, filtro cassa veloce, toggle log
  - **Articoli**: selezione articoli da spacchettare, con pre-flag dal reparto di appoggio
- **Reparto di appoggio configurabile** (Cliente, Cucina, Bar, Pizzeria, Rosticceria, Reparto 1/2/3)
- **Anti-raffica**: il salvataggio della configurazione non ristampa lo storico
- **Log disattivabile** a runtime
- **Icona personalizzata** e tema dedicato

## Requisiti

- Python 3.10+
- Windows (usa `win32print` e `win32ui`)
- Database di Gestione Stand Gastronomico (SQLite o PostgreSQL)

## Installazione

```bash
# Clona il repository
git clone https://github.com/<TUO_UTENTE>/talloncini-daemon.git
cd talloncini-daemon

# Crea e attiva il virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# Installa le dipendenze
pip install -r requirements.txt


talloncini-daemon/
├── main.py              # Entry point
├── gui.py               # Interfaccia CustomTkinter
├── worker.py            # Thread di polling sul DB
├── stampante.py         # Dispatcher driver/raw + ESC/POS
├── configurazione.py    # Gestione INI thread-safe
├── database.py          # Backend SQLite/PostgreSQL
├── ristampa.py          # Ristampa manuale
├── logger.py            # Log su file con toggle
├── percorsi.py          # Costanti di percorso
├── requirements.txt
└── favicon.ico