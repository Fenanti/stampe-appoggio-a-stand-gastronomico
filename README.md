# Talloncini & Chiusura — stampe d'appoggio per stand gastronomici

Programma Windows che affianca **Gestione Stand Gastronomico (GSG)** e fa tre cose:

- **Talloncini singoli**: quando la cassa salva un ordine, esce un talloncino
  separato per ogni pezzo degli articoli selezionati. Dieci birre ordinate
  insieme diventano dieci talloncini tagliati, non una riga cumulativa da
  contare al volo mentre si spillano le birre.
- **Riepilogo di chiusura**: incasso, numero ordini, distinta articoli per
  categoria, coperti, asporto, cauzioni, pagamenti e omaggi del periodo scelto,
  con stampa del riepilogo su termica 80 mm (32 colonne su 58 mm).
- **Preordini dal telefono**: pagina web locale dove i clienti ordinano dal
  telefono; i preordini diventano ordini sospesi in GSG, pronti per essere
  ripresi in cassa.

## Le sette schede

| Scheda | Cosa fa |
| --- | --- |
| **Chiusura** _(predefinita all'avvio)_ | Totali e distinta del periodo, con caricamento automatico. Criterio Giorno/Serata memorizzato, casella `Mostra N` (1–100) e filtri **Cassa** / **Area** letti dal database (vuoti = nessun filtro). |
| **Ristampa** | Rigenera i talloncini di un ordine già emesso, con scorciatoie sugli ordini recenti, storico delle ristampe e campo **Nome Sagra**. |
| **Articoli** | Decide quali articoli generare i talloncini, con pre-selezione dal reparto di appoggio e filtro di ricerca. |
| **Configurazione** | Stampante, modalità di stampa, interruttori di servizio, filtro cassa per la stampa automatica, prezzi di fallback per coperto e asporto. |
| **Personalizzazione** | Testo libero (max 5 righe) stampato in coda allo scontrino di chiusura. |
| **Preordini** | Pagina web per ordini dal telefono, sincronizzazione listino, import automatico in cassa, diario degli eventi. |
| **Manutenzione** | Svuota ordini sospesi; pulizia completa dei movimenti con backup e doppia conferma, protetta dalla password amministratore di GSG se impostata; **Misura tempi** per la diagnostica prestazioni; **Aggiorna campione** e **Verifica sospesi** per il formato pickle degli ordini sospesi. |

## Caratteristiche

- **Doppio backend database**: SQLite (locale/NAS) e PostgreSQL (multicassa in
  rete), rilevato automaticamente dalla URL. Al primo avvio la URL viene
  ereditata da `C:\sagra\sagra.ini` (chiave `database_url`).
- **Doppia modalità di stampa**: `driver` (job Windows renderizzato dal driver,
  compatibile con qualsiasi stampante) e `raw` (byte ESC/POS puri, taglio
  taglierina garantito sulle termiche).
- **Talloncino leggibile in un secondo**: nome articolo in carattere doppio,
  `1 PZ`, numero scontrino e data reale dell'ordine. Con **Nome Sagra**
  compilato, il nome compare in testa; vuoto = nessuna intestazione.
- **Chiusura fedele al gestionale**: incasso al netto del resto; omaggi esclusi
  dall'incasso ma elencati in una sezione a parte con i totali letti dal
  database; riconciliazione distinta + coperti + asporto + cauzioni = incasso.
- **Filtri di chiusura**: Giorno/Serata, `Mostra N`, Cassa e Area. I filtri
  Cassa/Area filtrano card, distinta, incasso e stampa; vuoti = ignorati.
- **Filtro cassa per la stampa automatica**: tendina in Configurazione, default
  letto da `sagra.ini` (chiave `cassa`); vuoto = tutte le casse. La ristampa
  manuale resta esplicita e non filtrata.
- **Auto-rilevamento dello schema**: individua la tabella righe ordine e, in
  assenza della chiave verso gli articoli, confronta le descrizioni (con
  ripiego sulla descrizione base per le pietanze con ingredienti).
- **Anti-raffica**: il salvataggio della configurazione e il primo avvio non
  ristampano lo storico; il demone si posiziona sull'ultimo ordine presente.
- **Manutenzione sicura**: pulizia protetta dalla password amministratore di
  GSG (se impostata), backup SQLite coerente in `C:\sagra\backups`, doppia
  conferma; `Misura tempi` misura il caricamento della Chiusura e scrive nel
  diario (richiede log attivo, non modifica il database).
- **Splash screen** all'avvio dell'eseguibile, che si chiude da solo quando la
  finestra è pronta.
- **Manuale integrato**: pulsante `?` in alto a destra (o `F1`), finestra con
  indice navigabile, ricerca full-text e blocchi copiabili.
- **Reset automatico** dello stato se il database viene azzerato per una nuova
  sagra. Icona e tema dedicati, palette calda pensata per l'ambiente di servizio.

### Preordini dal telefono

La scheda **Preordini** permette ai clienti di ordinare dal telefono, con i
preordini che diventano automaticamente ordini sospesi in GSG.

- **Sincronizzazione listino**: copia articoli, prezzi, tipologie e colori dal
  database del gestionale in un database separato (`preordinievo.db`). La pagina
  web legge e scrive solo lì, il gestionale non viene mai toccato direttamente.
- **Pagina web locale**: server su porta 8080, accessibile da qualsiasi
  dispositivo nella stessa rete Wi-Fi. Menu a tendina per categoria con i colori
  delle tipologie di GSG, riepilogo laterale, logo personalizzabile.
- **Import automatico**: i preordini in attesa vengono trasformati in ordini
  sospesi di GSG a intervalli configurabili (10–3600 secondi). Il formato pickle
  viene costruito clonando un ordine sospeso campione.
- **Campione gestibile**: il formato pickle degli ordini sospesi viene
  preservato da `C:\sagra\esempiosospeso.txt`, generato dal pulsante **Aggiorna
  campione** in Manutenzione. Se il file manca, il programma usa un template
  incorporato nell'eseguibile.
- **Logo personalizzabile**: se `logo.png` esiste nella cartella della pagina
  web, viene mostrato in testa; altrimenti il riquadro non compare.
- **Diario degli eventi**: sotto "Preordini in attesa" compare un riquadro che
  mostra le ultime righe del log di servizio (salvataggi, import, sync, server).
- **Tracciabilità completa**: ogni preordine salvato riceve un codice (es.
  `P2412-003`) che viene scritto nelle note dell'ordine sospeso, così la cassa
  sa da dove arriva.

## Requisiti

- Windows 10 / 11
- Python 3.10+ (solo per l'esecuzione da sorgente)
- Database di Gestione Stand Gastronomico già inizializzato
- Una stampante installata in Windows; per il taglio automatico serve una
  termica con taglierina
- Per i preordini dal telefono: dispositivo nella stessa rete Wi-Fi del PC cassa


StampaTalloncini/
├── build.ps1 / release.ps1 / release_eseguibile.ps1
├── main.py / gui.py / worker.py
├── chiusura.py / ristampa.py / stampante.py
├── database.py / configurazione.py / logger.py / percorsi.py
├── prestazioni.py / misura_tempi.py / diagnostica_schema.py
├── preordini.py / importa_preordini.py / sospesi_pickle.py
├── tema.py / versione.py / versione.txt / wiki.py
├── manuale.json / favicon.ico / splash_screen.jpg
├── requirements.txt / README.md / Licenza.md
└── schede/
    ├── scheda_chiusura.py / scheda_ristampa.py / scheda_articoli.py
    ├── scheda_configurazione.py / scheda_personalizzazione.py
    ├── scheda_manutenzione.py / scheda_preordini.py


Licenza
Talloncini & Chiusura — stampe d'appoggio per stand gastronomici è gratuito ma
non è libero: si può usare quanto si vuole, non si può vendere né spacciare per
proprio. Il testo completo è in LICENSE e va tenuto insieme al programma anche
quando lo si passa a qualcun altro.
Si può:
usarlo gratis, su quante macchine servono, per sempre
passarlo a un'altra sagra, intero e senza chiedere soldi
ritoccare le pagine di wwwroot per la propria sagra
Non si può:
venderlo, noleggiarlo, includerlo in un prodotto a pagamento
toglierne il nome dell'autore o presentarlo come proprio

Questo repository pubblica il programma compilato e restano valide: 
la licenza di Talloncini e Chiusura non le sostituisce.
Progetto indipendente, non affiliato né approvato dagli autori 
di Gestione Stand Gastronomico, di cui non ridistribuisce nessuna parte.


Licenza
Talloncini & Chiusura — stampe d'appoggio per stand gastronomici è gratuito ma non è libero: si può usare quanto si vuole, non si può vendere né spacciare per proprio. Il testo completo è in LICENSE e va tenuto insieme al programma anche quando lo si passa a qualcun altro.

Si può	
usarlo gratis, su quante macchine servono, per sempre	
passarlo a un'altra sagra, intero e senza chiedere soldi	
ritoccare le pagine di wwwroot per la propria sagra	
Non si può
venderlo, noleggiarlo, includerlo in un prodotto a pagamento
toglierne il nome dell'autore o presentarlo come proprio

Questo repository pubblica il programma compilato e restano valide: la licenza di GSG Dashboard non le sostituisce.

Progetto indipendente, non affiliato né approvato dagli autori di Gestione Stand Gastronomico, di cui non ridistribuisce nessuna parte.
