# Talloncini Chiusura — Release 2.27

Release centrata sui totali di chiusura e sulla manutenzione del database:
lo scontrino ora quadra al centesimo con i totali di Gestione Stand
Gastronomico, e le pulizie di inizio stagione hanno una scheda propria con
backup automatico.

## Totali sistemati (riscontro con GSG)

- **Resto**: nel database del gestionale `totalePagato` contiene la banconota
  consegnata, non il conto. Incasso, riepilogo giorni e pagamenti sono ora
  calcolati come `totalePagato - resto`, come fa GSG. Il caso del 30/10
  (3650.50 contro 3342.50) era esattamente la somma dei resti (308.00).
- **Contanti non piu' gonfiati**: gli ordini battuti senza metodo di pagamento
  non vengono piu' travasati nei Contanti; escono in una riga propria
  `(senza metodo)`, cosi' il totale Contanti coincide con quello del gestionale.
- **Coperti sommati, non sottratti**: la riconciliazione ora e'
  distinta + coperti (+ cauzioni) = incasso. L'importo coperti viene letto da
  `totale_coperto` se il gestionale lo salva, altrimenti dal nuovo campo
  "Importo coperto" nella scheda Configurazione.
- **Ordini omaggio**: esclusi da incasso, distinta e coperti, come nei totali
  di GSG. Nello scontrino compaiono in una sezione dedicata con il totale del
  singolo articolo, senza righe aggregate fuorvianti.
- **Cauzioni/depositi**: se il gestionale li salva in una colonna dedicata,
  escono come riga propria della riconciliazione invece di finire in
  "Sconti/rettifiche".

## Novita': scheda Manutenzione

- **Svuota ordini sospesi**: elimina gli ordini lasciati in sospeso dalla cassa
  e riporta il loro progressivo a zero (sqlite_sequence su SQLite, sequence su
  PostgreSQL). Accanto al pulsante c'e' il conteggio live.
- **Pulisci database**: cancella tutti i movimenti (ordini, righe, articoli
  venduti, sospesi, totali per serata) e azzera i progressivi. Le anagrafiche
  (articoli, tipologie, metodi di pagamento, configurazione) restano intatte,
  a meno di spuntare esplicitamente la casella dedicata.
- **Backup automatico**: su SQLite, prima della pulizia, viene creata una copia
  online e coerente in `C:\sagra\backup_movimenti_<data>_<ora>.db`, e il
  percorso compare nel secondo avviso. Su PostgreSQL il backup automatico non
  esiste: l'avviso chiede di avere un dump proprio.
- **Doppia conferma**: entrambe le operazioni richiedono due avvisi espliciti;
  niente parte con un clic solo.
- Il pulsante dei sospesi non sta piu' in Configurazione: tutte le operazioni
  non reversibili vivono in Manutenzione.

## Interfaccia e manuale

- Configurazione: unica riga di comando sempre visibile (stampante, Aggiorna
  elenco, Salva configurazione, TEST); nessun pulsante fuori schermo anche ad
  altezza minima.
- Il manuale integrato (F1) ha il capitolo "Manutenzione database" e documenta
  backup, anagrafiche e procedura di inizio stagione.

## Note per chi aggiorna

- Sostituire l'eseguibile: la configurazione in `C:\sagra\talloncini_daemon.ini`
  viene conservata.
- Se un incasso precedente non quadrava, ristampare la chiusura: i numeri ora
  tornano.
- Conservare i file `backup_movimenti_*.db` finche' la stagione non e' chiusa.
