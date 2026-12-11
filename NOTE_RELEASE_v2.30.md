## Novita' v2.30

- Robustezza stampa: l'ID dell'ultimo ordine avanza solo a ordine stampato per intero. Se un talloncino fallisce, al giro successivo escono solo i pezzi mancanti: niente duplicati, niente salti.
- Polling adattivo: a cassa attiva resta l'intervallo configurato; a cassa muta cresce gradualmente fino a 15 s e torna base appena arriva lavoro.
- Configurazione: le scritture di servizio (ultimo_id) sono differite di al massimo 2 s; le azioni dell'operatore restano immediate.
- Sicurezza query: identificatori SQL solo dallo schema e quotati; il reparto di appoggio letto dall'INI viene validato prima dell'uso (colonna_copia). Regole documentate in testa a database.py.
- Tema: patch precalcolato e idempotente, conversione colore memoizzata.
- Struttura: interfaccia in moduli per scheda (package schede), manuale come manuale.json caricato a runtime, build con esclusioni mirate.
- CI GitHub Actions: lint bloccante sugli errori gravi, lint completo informativo, compilazione di tutti i moduli e validazione del manuale a ogni push.
