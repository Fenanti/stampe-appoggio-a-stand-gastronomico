# Stampe Appoggio a Stand Gastronomico

**Talloncini Daemon** — un pezzo, uno scontrino.

Programma Windows che affianca [Gestione Stand Gastronomico](https://www.gestionestandgastronomico.it/)
e stampa **un talloncino separato per ogni pezzo** degli articoli selezionati.
Dieci birre ordinate insieme diventano dieci talloncini tagliati, non una riga
cumulativa da contare al volo mentre si spillano le birre.

Include anche il **riepilogo di chiusura serata** (totale incassato, numero ordini,
distinta articoli venduti) con stampa su termica 80 mm.

---

## Funzionalità

| Scheda | Cosa fa |
|---|---|
| **Ristampa** *(predefinita all'avvio)* | Rigenera i talloncini di un ordine già emesso, con scorciatoie sugli ordini recenti e storico delle ristampe |
| **Chiusura** | Totali di serata e distinta articoli, con caricamento automatico all'avvio e filtro per giorno/mese/anno |
| **Stampante** | Selezione stampante, modalità di stampa e tre interruttori di servizio |
| **Articoli** | Selezione degli articoli da spacchettare, con pre-selezione dal reparto di appoggio e filtro di ricerca |

### Caratteristiche

- **Doppio backend database**: SQLite (locale/NAS) e PostgreSQL (multicassa in rete),
  rilevato automaticamente dalla URL. Al primo avvio la URL viene ereditata da `sagra.ini`.
- **Doppia modalità di stampa**:
  - `driver` — job Windows renderizzato dal driver, compatibile con qualsiasi stampante;
  - `raw` — byte ESC/POS puri con taglio taglierina garantito sulle termiche.
- **Auto-rilevamento dello schema**: individua la tabella righe ordine e, in assenza
  della chiave verso gli articoli, confronta le descrizioni (con ripiego sulla
  descrizione base per le pietanze con ingredienti).
- **Anti-raffica**: il salvataggio della configurazione e il primo avvio non
  ristampano lo storico. Il demone si posiziona sull'ultimo ordine presente.
- **Interruttori di servizio**: abilita/disabilita stampa talloncini, ignora cassa
  veloce, produzione del file di log.
- **Manuale integrato**: pulsante `?` in alto a destra (o `F1`), finestra 800×600 con
  indice navigabile, ricerca full-text e blocchi copiabili.
- **Reset automatico** dello stato se il database viene azzerato per una nuova sagra.
- **Icona e tema dedicati**, palette calda pensata per l'ambiente di servizio.

---

## Requisiti

- Windows 10 / 11
- Python 3.10+ (solo per l'esecuzione da sorgente)
- Database di Gestione Stand Gastronomico già inizializzato
- Una stampante installata in Windows; per il taglio automatico serve una termica
  con taglierina

## Installazione da sorgente

```powershell
git clone https://github.com/Fenanti/stampe-appoggio-a-stand-gastronomico.git
cd stampe-appoggio-a-stand-gastronomico
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python main.py


StampaTalloncini/
├── .gitignore
├── Licenza.md
├── README.md
├── build.ps1
├── chiusura.py
├── configurazione.py
├── database.py
├── diagnostica_schema.py
├── favicon.ico
├── gui.py
├── logger.py
├── main.py
├── manuale.json
├── misura_tempi.py
├── percorsi.py
├── prestazioni.py
├── release.ps1
├── release_eseguibile.ps1
├── requirements.txt
├── ristampa.py
├── rrelease.ps1
├── splash_screen.jpg
├── stampante.py
├── tema.py
├── versione.py
├── versione.txt
├── wiki.py
├── worker.py
└── schede/
    ├── __init__.py
    ├── scheda_articoli.py
    ├── scheda_chiusura.py
    ├── scheda_configurazione.py
    ├── scheda_manutenzione.py
    ├── scheda_personalizzazione.py
    └── scheda_ristampa.py
