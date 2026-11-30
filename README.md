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



.
├── main.py              # Entry point, icona, gestore errori fatale
├── gui.py               # Interfaccia a schede (CustomTkinter)
├── wiki.py              # Manuale d'uso navigabile 800x600
├── tema.py              # Palette e tema condivisi
├── worker.py            # Thread di polling sugli ordini
├── ristampa.py          # Ristampa manuale di un ordine
├── chiusura.py          # Totali serata, distinta articoli, layout di stampa
├── stampante.py         # Dispatcher driver/raw, ESC/POS, elenco stampanti
├── database.py          # Accesso SQLite/PostgreSQL e introspezione schema
├── configurazione.py    # Lettura/scrittura INI thread-safe
├── logger.py            # Diario su file con interruttore
├── percorsi.py          # Percorsi di lavoro e risorse
├── requirements.txt
└── favicon.ico