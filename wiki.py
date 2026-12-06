"""Manuale d'uso del Talloncini Daemon: guida operativa per chi usa l'eseguibile.

Finestra fissa 800x600, indice laterale, ricerca full-text, anteprima del
talloncino e blocchi copiabili. Aggiornato alle sei schede correnti:
Ristampa, Chiusura, Articoli, Configurazione, Personalizzazione e
Manutenzione. Le operazioni di pulizia (sospesi e movimenti) stanno solo in
Manutenzione: la scheda Configurazione non le contiene piu'.
"""
from contextlib import suppress

import customtkinter as ctk

from tema import PALETTE

# ============================================================================
# CONTENUTI
# Tipi di blocco: p, h, ul, steps, kv, code, warn, ok, ticket
# ============================================================================
SEZIONI = [
    {
        "titolo": "Panoramica",
        "breve": "A cosa serve il programma",
        "blocchi": [
            ("p", (
                "Talloncini Daemon lavora accanto alla cassa di Gestione Stand "
                "Gastronomico. Quando in cassa viene salvato un ordine, il programma "
                "fa uscire un talloncino separato per ogni pezzo degli articoli che "
                "sono stati scelti: dieci birre diventano dieci talloncini tagliati, "
                "non una riga cumulativa da contare al volo mentre si spillano le "
                "birre."
            )),
            ("h", "Le sei schede del programma"),
            ("kv", [
                ("Ristampa", (
                    "Fa uscire di nuovo i talloncini di un ordine gia' emesso, "
                    "ragionando sul giorno reale dell'ordine. E' la scheda che si "
                    "apre all'avvio."
                )),
                ("Chiusura", (
                    "Totali, distinta articoli per categoria, coperti, pagamenti e "
                    "omaggi del periodo scelto, con stampa del riepilogo su termica. "
                    "I dati si caricano da soli all'apertura."
                )),
                ("Articoli", (
                    "Decide quali articoli devono generare i talloncini singoli, con "
                    "pre-selezione dal reparto di appoggio."
                )),
                ("Configurazione", (
                    "Stampante, modalita' di stampa, interruttori di servizio e "
                    "importo del coperto."
                )),
                ("Personalizzazione", (
                    "Testo libero fino a cinque righe che viene stampato in coda allo "
                    "scontrino di chiusura."
                )),
                ("Manutenzione", (
                    "Operazioni straordinarie e non reversibili: svuota gli ordini "
                    "sospesi e pulisce tutti i movimenti del database, con backup "
                    "automatico su SQLite."
                )),
            ]),
            ("h", "Come funziona, in pratica"),
            ("steps", [
                "La cassa salva l'ordine normalmente, come sempre.",
                "Entro un paio di secondi il programma se ne accorge da solo.",
                "Controlla se l'ordine contiene articoli scelti nella scheda Articoli.",
                (
                    "Per ogni pezzo manda in stampa un talloncino con il numero dello "
                    "scontrino di riferimento."
                ),
                "Si segna da solo fin dove e' arrivato: riavviarlo non ristampa nulla.",
            ]),
            ("ok", (
                "Il programma legge soltanto il database della cassa e non lo modifica "
                "mai durante il servizio. Le uniche scritture sul database sono quelle "
                "della scheda Manutenzione, che richiedono una conferma esplicita."
            )),
            ("warn", (
                "Il programma deve restare aperto durante il servizio. Se viene "
                "chiuso, gli ordini emessi nel frattempo non producono talloncini "
                "finche' non lo riapri: al riavvio recupera da solo quelli mancanti."
            )),
        ],
    },
    {
        "titolo": "Avvio e primo controllo",
        "breve": "Aprire il programma e verificare che sia pronto",
        "blocchi": [
            ("p", (
                "Si apre con un doppio clic sull'icona TallonciniDaemon, come "
                "qualsiasi altro programma. La prima apertura dopo l'accensione del "
                "computer puo' richiedere qualche secondo: e' normale, il programma "
                "si sta preparando. Non cliccare due volte pensando che non abbia "
                "risposto."
            )),
            ("h", "Le quattro spie in alto a destra"),
            ("kv", [
                ("DB", (
                    "Il database della cassa a cui il programma e' collegato: SQLITE "
                    "se e' sul computer o sul NAS, POSTGRES se la cassa e' in rete con "
                    "piu' postazioni."
                )),
                ("MODE", (
                    "DRIVER oppure RAW: il modo in cui i talloncini vengono mandati "
                    "alla stampante. Si cambia nella scheda Configurazione."
                )),
                ("Stampante", (
                    "Il nome della stampante che ricevera' i talloncini. Se leggi "
                    "nessuna stampante, vai nella scheda Configurazione."
                )),
                ("LOG", (
                    "LOG ON significa che il programma sta tenendo il diario di "
                    "servizio. LOG OFF significa che il diario e' sospeso."
                )),
            ]),
            ("h", "Il controllo da fare ogni sera, prima di aprire la cassa"),
            ("steps", [
                (
                    "Accendi la stampante termica, carica il rotolo e chiudi lo "
                    "sportello fino a sentire il clic."
                ),
                (
                    "Apri TallonciniDaemon e guarda le spie: database, modalita' e "
                    "nome della stampante devono essere quelli giusti."
                ),
                (
                    "Vai nella scheda Configurazione e premi Stampa talloncino di TEST."
                ),
                "Deve uscire un talloncino con la scritta TEST STAMPANTE, tagliato.",
                "Controlla che la casella Abilita stampa talloncini sia spuntata.",
            ]),
            ("ok", (
                "Alla prima apertura il programma non stampa gli ordini gia' "
                "presenti: si mette in ascolto da quel momento in avanti. E' una "
                "protezione voluta, per non far uscire l'intera serata mentre stai "
                "ancora preparando il banco."
            )),
            ("p", (
                "In basso, la barra di stato mostra l'ultimo ordine letto e quanti "
                "talloncini sono usciti dall'apertura del programma. Se quei numeri "
                "crescono mentre la cassa lavora, tutto sta funzionando."
            )),
        ],
    },
    {
        "titolo": "Il talloncino",
        "breve": "Cosa esce per ogni pezzo venduto",
        "blocchi": [
            ("p", (
                "Ogni talloncino e' pensato per essere letto in un secondo, con le "
                "mani occupate. Tre righe, niente altro: che cosa e', quanti pezzi "
                "sono, a quale scontrino appartiene."
            )),
            ("ticket", {
                "caption": (
                    "Tre birre medie ordinate insieme: escono tre talloncini "
                    "separati, ognuno con lo stesso numero di scontrino."
                ),
                "righe": ["BIRRA MEDIA", "1 PZ", "Scontrino n. 12"],
                "copie": 3,
            }),
            ("kv", [
                ("Riga grande", (
                    "Il nome dell'articolo, in stampatello e in carattere doppio: si "
                    "legge anche da lontano."
                )),
                ("1 PZ", (
                    "Ogni talloncino vale un pezzo. Non troverai mai scritto x3: se "
                    "sono tre, escono tre talloncini."
                )),
                ("Scontrino n.", (
                    "Il numero progressivo dell'ordine, lo stesso che vedi in cassa e "
                    "sullo scontrino del cliente. Serve per rimettere insieme i pezzi "
                    "dello stesso ordine e per la ristampa."
                )),
            ]),
            ("warn", (
                "Se il TEST non esce, o esce un foglio intero invece di un "
                "talloncino, quasi sempre e' selezionata la stampante sbagliata: una "
                "multifunzione o un convertitore PDF al posto della termica. "
                "Controlla il nome nella scheda Configurazione."
            )),
        ],
    },
    {
        "titolo": "Lo scontrino di chiusura",
        "breve": "La struttura completa del riepilogo stampato",
        "blocchi": [
            ("p", (
                "Lo scontrino di chiusura e' composto su 42 colonne per la carta da "
                "80 mm (32 se usi rotoli da 58 mm). Le tre colonne DESCRIZIONE, QTA e "
                "TOTALE hanno larghezza fissa, quindi i numeri sono sempre "
                "incolonnati uno sotto l'altro."
            )),
            ("code", (
                "==========================================\n"
                "              TOTALI GIORNO\n"
                "==========================================\n"
                "               PERIODO\n"
                "             2026-10-30\n"
                "\n"
                "               INCASSO\n"
                "            EUR 3342.50\n"
                "==========================================\n"
                "          ARTICOLI VENDUTI (EUR)\n"
                "------------------------------------------\n"
                "DESCRIZIONE                  QTA    TOTALE\n"
                "------------------------------------------\n"
                "                [ BIRRE ]\n"
                "Birra Media                   62    248.00\n"
                "  Subtotale                         248.00\n"
                "------------------------------------------\n"
                "TOTALE DISTINTA               602   3160.50\n"
                "COPERTI 181 x 1.00                  181.00\n"
                "==========================================\n"
                "INCASSO                            3342.50\n"
                "------------------------------------------\n"
                "               PAGAMENTI\n"
                "------------------------------------------\n"
                "BANCOMAT                           1886.00\n"
                "CONTANTI                           1456.50\n"
                "------------------------------------------\n"
                "   OMAGGI - 2 ordini (non incassati)\n"
                "------------------------------------------\n"
                "Gnocchi all'Anatra               1      8.00\n"
                "==========================================\n"
                "        Grazie e buona serata!\n"
                "------------------------------------------\n"
                "       Pro Loco - grazie volontari!\n"
                "=========================================="
            )),
            ("h", "Le parti, dall'alto in basso"),
            ("kv", [
                ("PERIODO e INCASSO", (
                    "In grassetto a doppia dimensione, centrati: sono le due "
                    "informazioni che il responsabile cerca per prime."
                )),
                ("Articoli per categoria", (
                    "Raggruppati come nel gestionale, con subtotale per ogni "
                    "categoria. Gli importi sono quelli reali dell'ordine, non "
                    "quantita' per prezzo di listino."
                )),
                ("TOTALE DISTINTA + COPERTI", (
                    "La somma degli articoli piu' l'importo dei coperti deve dare "
                    "l'INCASSO. Se resta uno scarto, compare la riga "
                    "Sconti/rettifiche con la differenza vera."
                )),
                ("PAGAMENTI", (
                    "Quanto e' entrato per ciascun metodo, letto dalla tabella dei "
                    "metodi di pagamento. Gli ordini senza metodo compilato escono in "
                    "una riga propria '(senza metodo)', cosi' i Contanti coincidono "
                    "con quelli del gestionale."
                )),
                ("OMAGGI", (
                    "Gli ordini omaggio non sono incassati: restano fuori da incasso, "
                    "distinta e coperti, e compaiono qui solo per promemoria, con il "
                    "totale del singolo articolo."
                )),
                ("Note personalizzate", (
                    "Le righe scritte nella scheda Personalizzazione, centrate, dopo "
                    "la riga di saluto."
                )),
            ]),
            ("ok", (
                "Incasso e pagamenti sono calcolati al netto del resto: se la cassa "
                "registra in 'totalePagato' la banconota consegnata, il programma "
                "sottrae il resto esattamente come fa il gestionale nei suoi totali."
            )),
            ("ok", (
                "Nello scontrino non compare il simbolo euro: su molte termiche "
                "economiche non e' codificabile e uscirebbe un punto interrogativo. "
                "L'unita' e' dichiarata una volta sola nell'intestazione (EUR)."
            )),
        ],
    },
    {
        "titolo": "Ristampa di un ordine",
        "breve": "Quando un talloncino si perde o si strappa",
        "blocchi": [
            ("p", (
                "Un talloncino finisce sotto una birra, si strappa, oppure la "
                "stampante era senza carta proprio in quel momento. La ristampa "
                "serve a questo: rifare i talloncini di un ordine gia' emesso, senza "
                "disturbare il lavoro della cassa."
            )),
            ("steps", [
                (
                    "Leggi il numero sul talloncino o sullo scontrino del cliente: e' "
                    "la voce Scontrino n."
                ),
                (
                    "Scrivi quel numero nel campo grande della scheda Ristampa. In "
                    "alternativa clicca una delle etichette sotto Ultimi ordini: il "
                    "numero si compila da solo."
                ),
                "Premi Ristampa talloncini, oppure premi INVIO sulla tastiera.",
                (
                    "Il messaggio sotto il pulsante diventa verde e dice quanti "
                    "talloncini sono usciti e di che giorno era l'ordine."
                ),
            ]),
            ("h", "Le etichette degli ultimi ordini"),
            ("p", (
                "Sotto il campo numero trovi le dodici vendite piu' recenti, con "
                "numero, giorno e importo. L'elenco si aggiorna da solo mentre la "
                "cassa lavora, e mostra sempre da quale database sta leggendo: se "
                "compare un messaggio rosso o giallo, li' e' scritto il motivo."
            )),
            ("h", "I colori del messaggio"),
            ("kv", [
                ("Verde", (
                    "Ristampa riuscita, con il numero di talloncini usciti e il giorno "
                    "dell'ordine."
                )),
                ("Giallo", (
                    "L'ordine esiste ma non contiene articoli scelti nella scheda "
                    "Articoli: non c'e' nulla da ristampare, non e' un guasto."
                )),
                ("Rosso", (
                    "Il numero non corrisponde a nessun ordine, oppure hai scritto "
                    "qualcosa che non e' un numero, oppure la stampante non e' "
                    "configurata."
                )),
            ]),
            ("h", "Cose che la ristampa non fa"),
            ("ul", [
                (
                    "Non cambia il punto in cui il programma e' arrivato: gli ordini "
                    "nuovi continuano a uscire normalmente, senza salti e senza "
                    "doppioni."
                ),
                "Non ristampa tutta la serata: lavora solo sull'ordine indicato.",
                (
                    "Non tiene conto del filtro Cassa veloce: se hai chiesto proprio "
                    "quell'ordine, viene ristampato comunque."
                ),
            ]),
            ("warn", (
                "Il numero di scontrino ricomincia da capo ogni giornata, quindi il "
                "numero 12 esiste in piu' giorni. La ristampa prende sempre quello "
                "piu' recente e te lo dice nel messaggio, indicando il giorno."
            )),
        ],
    },
    {
        "titolo": "Chiusura: giorni e serate",
        "breve": "Il selettore Giorno/Serata, il filtro e le card cliccabili",
        "blocchi": [
            ("p", (
                "La scheda Chiusura risponde alle tre domande del responsabile: "
                "quanto si e' incassato, quanti ordini sono stati battuti, quanti "
                "pezzi sono usciti per ogni articolo."
            )),
            ("h", "Giorno oppure Serata"),
            ("kv", [
                ("Giorno", (
                    "Raggruppa per la data reale dell'ordine. E' il criterio "
                    "predefinito: vedi una riga per ogni giornata, anche se il "
                    "gestionale non ha ancora chiuso la cassa."
                )),
                ("Serata", (
                    "Raggruppa per la sessione di cassa del gestionale. Una serata "
                    "puo' accorpare piu' giorni se non e' stata eseguita la fine "
                    "giornata: usala quando vuoi il totale esattamente come lo vede "
                    "il gestionale."
                )),
            ]),
            ("h", "L'elenco e il filtro"),
            ("ul", [
                (
                    "L'elenco mostra i dieci giorni piu' recenti: in sagra servono "
                    "quelli, e la lista resta corta e immediata."
                ),
                (
                    "Per stampare o consultare una data piu' vecchia usa il filtro "
                    "GG/MM/AAAA: il totale viene comunque calcolato sul periodo "
                    "richiesto, non solo sui giorni in elenco."
                ),
                (
                    "Clicca una card per selezionare quel giorno: il filtro si "
                    "compila da solo e la distinta a destra si ricarica subito."
                ),
                (
                    "Con il cursore dentro i campi del filtro, le frecce Su e Giu' "
                    "scorrono l'elenco dei giorni."
                ),
                (
                    "Lasciando vuoto il campo GG ottieni il mese intero; lasciando "
                    "vuoto anche MM ottieni l'anno."
                ),
            ]),
            ("steps", [
                "Apri la scheda Chiusura: l'elenco e' gia' caricato all'avvio.",
                (
                    "Scegli Giorno o Serata dal selettore in alto, se ti serve "
                    "l'altro criterio."
                ),
                "Clicca la card del giorno che ti interessa, oppure usa il filtro.",
                (
                    "Controlla distinta, coperti e pagamenti nel pannello a destra."
                ),
                "Premi Stampa Totali per far uscire il riepilogo sulla termica.",
            ]),
            ("ok", (
                "Puoi stampare lo stesso riepilogo quante volte vuoi, per esempio una "
                "copia per la cassa e una per la cucina: non altera nulla e non "
                "interferisce con i talloncini."
            )),
        ],
    },
    {
        "titolo": "Chiusura: come tornano i numeri",
        "breve": "Distinta, coperti, resto, pagamenti e omaggi senza sorprese",
        "blocchi": [
            ("h", "La riconciliazione in una riga"),
            ("code", (
                "TOTALE DISTINTA  +  COPERTI  +  CAUZIONI  =  INCASSO\n"
                "(lo scarto che resta, se c'e', e' Sconti/rettifiche)"
            )),
            ("kv", [
                ("TOTALE DISTINTA", (
                    "Somma degli importi reali degli articoli venduti nel periodo, "
                    "presi dal dettaglio dell'ordine: se un prezzo e' stato "
                    "modificato a meta' serata, vale il prezzo di ogni singola "
                    "vendita, non quello attuale di listino."
                )),
                ("COPERTI", (
                    "Numero di coperti degli ordini paganti moltiplicato per "
                    "l'importo unitario. Se il gestionale salva gia' l'importo "
                    "coperti nell'ordine, vince quel valore; altrimenti conta "
                    "l'Importo coperto impostato in Configurazione. I coperti si "
                    "sommano alla distinta, non si sottraggono."
                )),
                ("Resto", (
                    "In questo gestionale 'totalePagato' contiene la banconota "
                    "consegnata: il programma sottrae la colonna 'resto', cosi' "
                    "l'INCASSO e i PAGAMENTI coincidono con i totali del gestionale "
                    "al centesimo."
                )),
                ("(senza metodo)", (
                    "Gli ordini battuti senza metodo di pagamento compilato non "
                    "vengono travasati nei Contanti: restano in una riga propria, "
                    "cosi' la differenza salta all'occhio invece di nascondersi."
                )),
                ("Sconti/rettifiche", (
                    "Compare solo se, dopo coperti e cauzioni, resta una differenza "
                    "vera fra distinta e incasso: sconti, arrotondamenti o rettifiche "
                    "del gestionale."
                )),
                ("OMAGGI", (
                    "Gli ordini segnati come omaggio non entrano nell'incasso, nella "
                    "distinta e nei coperti, esattamente come nei totali del "
                    "gestionale. Compaiono in una sezione a parte, con il totale del "
                    "singolo articolo."
                )),
            ]),
            ("warn", (
                "Se l'importo coperto esce a zero ma sai di aver avuto coperti, "
                "imposta Importo coperto nella scheda Configurazione: il gestionale "
                "in alcuni impianti non salva quell'importo nell'ordine, e senza "
                "unita' configurata il programma non puo' inventarsela."
            )),
            ("ok", (
                "Nel pannello a destra vedi la stessa riconciliazione che finisce "
                "sullo scontrino: distinta, coperti, eventuale scarto, incasso e "
                "pagamenti. Schermo e carta dicono sempre la stessa cosa."
            )),
        ],
    },
    {
        "titolo": "Personalizzazione stampe",
        "breve": "Il tuo messaggio in coda allo scontrino di chiusura",
        "blocchi": [
            ("p", (
                "La scheda Personalizzazione permette di scrivere un testo libero "
                "che viene stampato in fondo allo scontrino di chiusura, dopo la "
                "riga di saluto: un ringraziamento, il nome dell'associazione, un "
                "appuntamento della prossima serata."
            )),
            ("steps", [
                "Apri la scheda Personalizzazione.",
                (
                    "Scrivi il testo nel riquadro: al massimo cinque righe, ognuna "
                    "larga quanto lo scontrino (42 caratteri)."
                ),
                (
                    "Guarda il contatore sotto al riquadro: dice quante righe stai "
                    "usando su cinque."
                ),
                (
                    "Controlla l'anteprima in basso: mostra le righe centrate come "
                    "usciranno sulla carta."
                ),
                "Premi Salva testo: da quel momento ogni stampa di chiusura le include.",
            ]),
            ("kv", [
                ("Limite righe", (
                    "Cinque. Se provi ad andare oltre, la riga in piu' non viene "
                    "accettata."
                )),
                ("Limite colonne", (
                    "Quarantadue caratteri per riga, quanti ne sta in una riga dello "
                    "scontrino da 80 mm. I caratteri in eccesso vengono scartati "
                    "mentre scrivi."
                )),
                ("Allineamento", (
                    "Le righe vengono centrate automaticamente sulla larghezza dello "
                    "scontrino: non serve mettere spazi a mano."
                )),
                ("Dove finisce", (
                    "Dopo Grazie e buona serata!, separato da una linea tratteggiata, "
                    "prima del taglio."
                )),
            ]),
            ("code", (
                "; nel file di configurazione il testo e' salvato cosi':\n"
                "[stampa]\n"
                "note_fine_scontrino = Prima riga\\nSeconda riga"
            )),
            ("ok", (
                "Se il riquadro resta vuoto, lo scontrino chiude con la sola riga di "
                "saluto: la personalizzazione e' del tutto facoltativa."
            )),
        ],
    },
    {
        "titolo": "Configurazione: stampante e modalita'",
        "breve": "Dove e come stampare",
        "blocchi": [
            ("p", (
                "La scheda Configurazione contiene la tendina con le stampanti "
                "installate sul computer. La selezione viene salvata nell'istante in "
                "cui la cambi: non serve premere nulla per confermarla. Il pulsante "
                "Aggiorna elenco rilegge le stampanti senza riavviare il programma."
            )),
            ("h", "Le due modalita' di stampa"),
            ("kv", [
                ("driver", (
                    "Il talloncino viene preparato da Windows, come una qualsiasi "
                    "stampa. Funziona con tutte le stampanti. Il taglio dipende dalla "
                    "stampante: se la termica lo prevede, ogni talloncino viene "
                    "tagliato."
                )),
                ("raw", (
                    "Il programma parla direttamente la lingua della stampante "
                    "termica. Il taglio e' garantito e il carattere grande e' quello "
                    "nativo della stampante. Funziona solo con termiche da scontrino."
                )),
            ]),
            ("h", "Quale scegliere"),
            ("steps", [
                (
                    "Con la termica da scontrino collegata e funzionante, prova prima "
                    "driver e premi Stampa talloncino di TEST."
                ),
                (
                    "Se il talloncino esce ma non viene tagliato, passa a raw e ripeti "
                    "il TEST."
                ),
                (
                    "Se anche in raw non taglia, la stampante potrebbe non avere la "
                    "taglierina: la carta si strappa a mano sul bordo, il contenuto e' "
                    "identico."
                ),
            ]),
            ("p", (
                "Le operazioni di pulizia del database non stanno piu' qui: le trovi "
                "nella scheda Manutenzione, insieme al loro backup automatico."
            )),
            ("warn", (
                "Una stampante da ufficio o un convertitore PDF non possono produrre "
                "talloncini tagliati. In modalita' raw, anzi, non stampano nulla: "
                "ricevono i dati, si svegliano e restano ferme. Se il TEST non "
                "produce niente, controlla prima di tutto il nome della stampante."
            )),
        ],
    },
    {
        "titolo": "Interruttori e importo coperto",
        "breve": "Le caselle di servizio della scheda Configurazione",
        "blocchi": [
            ("h", "Abilita stampa talloncini"),
            ("p", (
                "E' l'interruttore generale. Spento, il programma continua a leggere "
                "gli ordini e a tenere il conto, ma non manda nulla in stampa. Si "
                "spegne per cambiare il rotolo, per una pausa, o quando la stampante "
                "ha un problema."
            )),
            ("h", "Ignora ordini in CASSA VELOCE"),
            ("p", (
                "Con la casella spuntata gli ordini di cassa veloce non producono "
                "talloncini, perche' il pezzo viene consegnato subito al banco. Se "
                "nella vostra organizzazione serve il talloncino anche li', togli la "
                "spunta."
            )),
            ("h", "Produci il file di log"),
            ("p", (
                "Il diario di servizio: ogni ordine letto e ogni talloncino stampato "
                "vengono annotati con l'ora. Prima di chiedere assistenza riattivalo "
                "sempre e ripeti l'operazione che non funziona."
            )),
            ("h", "Importo coperto (EUR)"),
            ("p", (
                "Il prezzo unitario del coperto, per esempio 2.00. Serve alla scheda "
                "Chiusura per calcolare l'importo coperti quando il gestionale non lo "
                "salva gia' nell'ordine. Se il gestionale lo salva, quel valore vince "
                "e questo campo resta inutilizzato."
            )),
            ("kv", [
                ("Pausa o cambio rotolo", "Spegni Abilita stampa talloncini."),
                ("Stampante in guasto", (
                    "Spegni Abilita stampa talloncini e usa una stampante di riserva "
                    "dalla tendina."
                )),
                ("Richiesta di assistenza", (
                    "Riaccendi Produci il file di log e riprova l'operazione."
                )),
            ]),
        ],
    },
    {
        "titolo": "Manutenzione database",
        "breve": "Sospesi e pulizia completa, con doppia conferma e backup",
        "blocchi": [
            ("p", (
                "L'ultima scheda raccoglie le operazioni straordinarie, quelle che "
                "modificano il database della cassa. Ogni pulsante chiede una "
                "conferma esplicita e scrive nel diario cosa ha fatto: niente parte "
                "per sbaglio."
            )),
            ("h", "Svuota ordini sospesi"),
            ("kv", [
                ("Cosa fa", (
                    "Elimina gli ordini lasciati in sospeso dalla cassa e riporta il "
                    "loro progressivo a zero. Non tocca gli ordini gia' battuti."
                )),
                ("Cosa vedi", (
                    "Accanto al pulsante c'e' il conteggio live dei sospesi presenti: "
                    "si aggiorna ogni volta che apri la scheda."
                )),
                ("Quando serve", (
                    "A inizio stagione, o quando restano impigliati ordini di prova "
                    "che la cassa non chiudera' mai."
                )),
            ]),
            ("h", "Pulisci database"),
            ("p", (
                "Cancella TUTTI i movimenti: ordini, righe, articoli venduti, sospesi "
                "e totali per serata, azzerando i progressivi. Restano intatti "
                "articoli, tipologie, metodi di pagamento e configurazione del "
                "gestionale, quindi alla riapertura la cassa ritrova il suo listino."
            )),
            ("steps", [
                (
                    "Primo avviso: elenca cosa viene cancellato e cosa resta. Se non "
                    "confermi, non succede nulla."
                ),
                (
                    "Su SQLite il programma crea prima un backup automatico coerente "
                    "in C:\\sagra, con nome backup_movimenti_<data>_<ora>.db, e te ne "
                    "mostra il percorso nel secondo avviso."
                ),
                (
                    "Su PostgreSQL non esiste backup automatico: il secondo avviso ti "
                    "chiede di avere un dump tuo prima di procedere."
                ),
                (
                    "Secondo avviso: conferma finale. Solo dopo parte la pulizia, con "
                    "i pulsanti disattivati finche' non finisce."
                ),
                (
                    "Alla fine il messaggio dice quante righe ha tolto per tabella e "
                    "il demone riparte da zero senza ristampare nulla."
                ),
            ]),
            ("h", "La casella delle anagrafiche"),
            ("warn", (
                "Spuntando 'Cancella anche le anagrafiche' vengono svuotate pure "
                "articoli, tipologie e metodi di pagamento: la cassa resta senza "
                "listino e senza metodi finche' non li reimporti dal gestionale. "
                "Usala solo su un database di prova, mai durante il servizio."
            )),
            ("ok", (
                "Il backup automatico usa la copia online di SQLite: e' coerente "
                "anche se la cassa sta scrivendo in quel momento, a differenza di un "
                "semplice copia-e-incolla del file."
            )),
        ],
    },
    {
        "titolo": "Articoli da spacchettare",
        "breve": "Scegliere quali articoli generano i talloncini",
        "blocchi": [
            ("p", (
                "Non tutti gli articoli hanno bisogno del talloncino singolo. Le "
                "birre si', un piatto di gnocchi no: quello va in cucina con la sua "
                "copia. La scheda Articoli serve a scegliere."
            )),
            ("steps", [
                "Scegli il Reparto di appoggio dalla tendina in alto.",
                (
                    "Premi il pulsante Flagga tutti gli articoli con COPIA del reparto "
                    "scelto: le caselle si allineano da sole al listino del "
                    "gestionale."
                ),
                "Rifinisci a mano le singole caselle, se serve.",
                (
                    "Usa la casella Filtra articoli per trovare una voce quando il "
                    "listino e' lungo: l'elenco si accorcia mentre scrivi."
                ),
                "Premi Salva articoli selezionati.",
            ]),
            ("h", "Il reparto di appoggio"),
            ("p", (
                "Nel listino del gestionale ogni articolo ha una casella di copia per "
                "ciascun reparto. Il programma le legge e ti permette di scegliere "
                "quale usare come riferimento. La scelta consigliata e' un reparto "
                "libero, per esempio Reparto 3, cosi' il flusso del Bar non viene "
                "toccato."
            )),
            ("ok", (
                "La selezione si conserva anche se rinomini un articolo: il programma "
                "memorizza l'identita' dell'articolo, non la sua etichetta."
            )),
            ("warn", (
                "Se non premi Salva articoli selezionati, le spunte restano solo "
                "sullo schermo e vanno perse alla chiusura."
            )),
        ],
    },
    {
        "titolo": "Preparare il gestionale",
        "breve": "I due interventi da fare in cassa, una volta sola",
        "blocchi": [
            ("h", "1. Nel listino articoli"),
            ("steps", [
                "Apri l'amministrazione del gestionale e vai al listino articoli.",
                (
                    "Per ogni articolo che deve produrre i talloncini metti la spunta "
                    "sulla copia del reparto di appoggio, per esempio Copia Reparto 3."
                ),
                (
                    "Se non vuoi piu' vedere la riga cumulativa sulla stampante del "
                    "bar, togli a quegli stessi articoli la spunta Copia Bar."
                ),
                "Salva il listino.",
            ]),
            ("h", "2. Nelle stampanti del gestionale"),
            ("steps", [
                "Apri la configurazione del gestionale, sezione stampanti.",
                (
                    "Assegna al reparto di appoggio una destinazione: una stampantina "
                    "di servizio, oppure un convertitore PDF se ti basta conservare "
                    "la copia."
                ),
                "Non toccare le assegnazioni di Cliente, Cucina e Bar.",
            ]),
            ("warn", (
                "Non togliere Copia Bar agli articoli se al barista serve ancora la "
                "riga cumulativa per capire il totale. I talloncini sono aggiuntivi: "
                "potete tenerli entrambi, oppure decidere di avere solo i "
                "talloncini."
            )),
        ],
    },
    {
        "titolo": "I file di servizio",
        "breve": "Dove il programma tiene configurazione, diario e backup",
        "blocchi": [
            ("p", (
                "Il programma tiene i suoi file nella cartella C:\\sagra, la stessa "
                "del gestionale. Non serve aprirli per lavorare, ma e' utile sapere "
                "che esistono."
            )),
            ("kv", [
                ("talloncini_daemon.ini", (
                    "La configurazione: stampante, modalita', articoli, interruttori, "
                    "importo coperto, note di fine scontrino e il punto in cui il "
                    "programma e' arrivato."
                )),
                ("talloncini_daemon.log", (
                    "Il diario di servizio, con l'ora di ogni operazione. E' il file "
                    "da guardare quando qualcosa non va."
                )),
                ("backup_movimenti_<data>_<ora>.db", (
                    "La copia automatica del database creata da Pulisci database su "
                    "SQLite, prima di cancellare i movimenti. Conservala finche' non "
                    "hai chiuso la stagione."
                )),
            ]),
            ("code", (
                "[stampante]\n"
                "nome = POS-80\n"
                "modalita = driver\n"
                "\n"
                "[opzioni]\n"
                "ignora_cassa_veloce = true\n"
                "talloncini_attivi = true\n"
                "log_attivo = true\n"
                "importo_coperto = 2.00\n"
                "\n"
                "[stampa]\n"
                "note_fine_scontrino = Pro Loco\\nGrazie volontari!"
            )),
            ("warn", (
                "Non cancellare il file di configurazione fra una serata e l'altra: "
                "contiene la memoria di cosa e' gia' stato stampato. Se devi "
                "modificarlo a mano, chiudi prima il programma e riaprilo dopo."
            )),
        ],
    },
    {
        "titolo": "Problemi e rimedi",
        "breve": "I casi reali, con la soluzione verificata",
        "blocchi": [
            ("h", "Il totale non corrisponde a quello del gestionale"),
            ("p", (
                "Controlla la riconciliazione nello scontrino: distinta piu' coperti "
                "piu' cauzioni deve dare l'INCASSO. Se compare una riga "
                "Sconti/rettifiche, e' li' che sta la differenza. Le cause piu' "
                "frequenti sono il resto non sottratto (impianti vecchi), ordini "
                "senza metodo di pagamento compilato, o coperti con importo unitario "
                "non configurato."
            )),
            ("h", "I Contanti sono piu' alti di quelli del gestionale"),
            ("p", (
                "Quasi sempre sono ordini battuti senza metodo di pagamento: il "
                "programma li mostra nella riga '(senza metodo)' invece di "
                "contarli come contanti. Verifica in cassa quei numeri di scontrino."
            )),
            ("h", "I coperti escono a zero"),
            ("p", (
                "Imposta Importo coperto nella scheda Configurazione. Se il tuo "
                "gestionale salva gia' l'importo coperti nell'ordine, invece, "
                "segnalalo: il programma preferisce quel valore e ignora l'unita' "
                "configurata."
            )),
            ("h", "Ho pulito il database e ora non vedo piu' nulla"),
            ("p", (
                "E' l'effetto voluto: i movimenti sono cancellati. Il listino "
                "articoli e i metodi di pagamento ci sono ancora, a meno che tu non "
                "abbia spuntato la casella delle anagrafiche. Per recuperare i dati "
                "di prima, ripristina il file backup_movimenti_*.db creato in "
                "C:\\sagra."
            )),
            ("h", "Il TEST non stampa nulla"),
            ("p", (
                "Nella maggior parte dei casi la stampante selezionata non e' la "
                "termica. Controlla il nome nella scheda Configurazione; se e' "
                "giusto, stampa una pagina di prova dalle impostazioni di Windows."
            )),
            ("h", "Stampa ma non taglia"),
            ("ul", [
                "Verifica che la stampante abbia la taglierina.",
                "Passa dalla modalita' driver alla modalita' raw e ripeti il TEST.",
                (
                    "Se la stampante e' stata installata da poco, cerca nelle sue "
                    "preferenze una voce di taglio a fine lavoro."
                ),
            ]),
            ("h", "Gli ordini nuovi non producono talloncini"),
            ("steps", [
                "Guarda la casella Abilita stampa talloncini: se e' spenta, riaccendila.",
                (
                    "Controlla che l'articolo sia fra quelli selezionati nella scheda "
                    "Articoli e che tu abbia premuto Salva."
                ),
                (
                    "Se l'ordine era una cassa veloce, verifica la casella Ignora "
                    "ordini in CASSA VELOCE."
                ),
                (
                    "Guarda la barra di stato in basso: se il numero dell'ultimo "
                    "ordine letto non cresce, chiudi e riapri il programma."
                ),
            ]),
            ("h", "Nella scheda Ristampa l'elenco e' vuoto o rosso"),
            ("p", (
                "Il riquadro dice sempre da quale database sta leggendo. Se riporta "
                "zero ordini, la cassa sta scrivendo altrove: correggi database_url "
                "in C:\\sagra\\sagra.ini e riavvia. Se riporta un errore, il testo "
                "del messaggio e' lo stesso che trovi nel diario."
            )),
            ("h", "Il programma non si apre"),
            ("p", (
                "Aspetta qualche secondo: la prima apertura dopo l'accensione e' piu' "
                "lenta. Se compare una finestra di errore, leggila e annotala, poi "
                "controlla che la cartella C:\\sagra esista."
            )),
        ],
    },
    {
        "titolo": "Procedure di servizio",
        "breve": "Apertura, durante la serata, chiusura, inizio stagione",
        "blocchi": [
            ("h", "Apertura"),
            ("steps", [
                "Accendi la termica, carica il rotolo, chiudi lo sportello.",
                "Apri TallonciniDaemon prima di iniziare a battere ordini.",
                "Controlla le spie in alto: database, modalita', stampante, LOG ON.",
                "Premi Stampa talloncino di TEST e verifica il taglio.",
                "Verifica che Abilita stampa talloncini sia spuntata.",
            ]),
            ("h", "Durante la serata"),
            ("kv", [
                ("Cambio rotolo", (
                    "Spegni Abilita stampa talloncini, sostituisci, riaccendi. "
                    "Recupera gli ordini della pausa con la Ristampa."
                )),
                ("Talloncino perso", (
                    "Scheda Ristampa, numero dello scontrino, Ristampa talloncini."
                )),
                ("Articolo nuovo", (
                    "Listino del gestionale, poi scheda Articoli, Flagga tutti, Salva."
                )),
                ("Messaggio per la serata", (
                    "Scheda Personalizzazione: scrivi le righe e premi Salva testo; "
                    "da li' in poi escono su ogni chiusura."
                )),
            ]),
            ("h", "Chiusura"),
            ("steps", [
                (
                    "Scheda Chiusura: i dati sono gia' caricati, clicca il giorno o "
                    "imposta il filtro."
                ),
                (
                    "Controlla distinta, coperti, pagamenti e l'eventuale sezione "
                    "omaggi."
                ),
                "Premi Stampa Totali e consegna il riepilogo al responsabile.",
                "Esegui la fine giornata nel gestionale, come sempre.",
                (
                    "Il programma puo' restare aperto: al giorno successivo si "
                    "riposiziona da solo e non ristampa lo storico."
                ),
            ]),
            ("h", "Inizio stagione o cambio manifestazione"),
            ("steps", [
                (
                    "Stampa e archivia l'ultima chiusura: dopo la pulizia quei numeri "
                    "non saranno piu' leggibili dal programma."
                ),
                (
                    "Copia al sicuro il file backup_movimenti_*.db piu' recente, se "
                    "vuoi conservarlo anche fuori dalla cartella della sagra."
                ),
                (
                    "Scheda Manutenzione: Svuota ordini sospesi, per partire senza "
                    "code appese."
                ),
                (
                    "Scheda Manutenzione: Pulisci database, confermando i due avvisi. "
                    "Il listino articoli resta, i movimenti ripartono da zero."
                ),
                "Riavvia il programma: il demone si posiziona sul database vuoto.",
            ]),
        ],
    },
    {
        "titolo": "Domande frequenti",
        "breve": "Le risposte che servono piu' spesso",
        "blocchi": [
            ("kv", [
                ("Perche' vedo solo dieci giorni?", (
                    "L'elenco mostra i dieci piu' recenti per restare immediato. Per "
                    "una data piu' vecchia usa il filtro GG/MM/AAAA: totale e "
                    "distinta vengono calcolati sul periodo richiesto."
                )),
                ("Giorno o Serata: quale uso?", (
                    "Giorno per la cassa quotidiana, Serata quando vuoi il totale "
                    "esattamente come lo conta il gestionale, fine giornata compresa."
                )),
                ("Gli omaggi dove finiscono?", (
                    "Fuori dall'incasso, come nel gestionale. Li trovi elencati in "
                    "fondo allo scontrino, solo per promemoria."
                )),
                ("Posso cambiare il messaggio finale?", (
                    "Si', nella scheda Personalizzazione: cinque righe al massimo, "
                    "centrate automaticamente."
                )),
                ("Dove sono finite le pulizie del database?", (
                    "Nella scheda Manutenzione, l'ultima a destra. In Configurazione "
                    "restano solo stampante, modalita', interruttori e importo "
                    "coperto."
                )),
                ("Pulisci database cancella anche gli articoli?", (
                    "No, a meno che tu non spunti esplicitamente la casella delle "
                    "anagrafiche. Di default restano articoli, tipologie, metodi di "
                    "pagamento e configurazione."
                )),
                ("Se pulisco per sbaglio, recupero i dati?", (
                    "Su SQLite si': ripristina il file backup_movimenti_*.db creato "
                    "in C:\\sagra prima della pulizia. Su PostgreSQL serve un dump "
                    "tuo, il programma non puo' crearlo."
                )),
                ("Se chiudo il programma perdo dei talloncini?", (
                    "Quelli emessi mentre era chiuso si', ma al riavvio il programma "
                    "recupera da solo gli ordini mancanti."
                )),
                ("Posso usarlo su due casse?", (
                    "Si', ma ogni programma deve stampare su una stampante diversa: "
                    "due programmi sulla stessa stampante producono talloncini doppi."
                )),
                ("Come aggiorno il programma?", (
                    "Sostituendo l'eseguibile con la versione nuova. La configurazione "
                    "in C:\\sagra resta e non perdi le impostazioni."
                )),
            ]),
        ],
    },
    {
        "titolo": "Chiedere assistenza",
        "breve": "Cosa preparare per farsi aiutare subito",
        "blocchi": [
            ("steps", [
                "Riaccendi la casella Produci il file di log in Configurazione.",
                "Ripeti l'operazione che non funziona, annotando l'ora esatta.",
                "Fai una copia delle ultime righe di C:\\sagra\\talloncini_daemon.log.",
                (
                    "Annota il nome della stampante e la modalita' che leggi nelle "
                    "spie in alto."
                ),
                (
                    "Descrivi cosa vedi: niente carta, carta bianca, carta senza "
                    "taglio, messaggio rosso, totale che non torna."
                ),
            ]),
            ("h", "Le tre domande a cui il diario risponde"),
            ("kv", [
                ("Il programma vede la cassa?", (
                    "C'e' una riga Connesso al database all'apertura."
                )),
                ("Il programma legge gli ordini?", (
                    "La barra di stato in basso mostra l'ultimo ordine letto, e il "
                    "diario lo registra."
                )),
                ("Il programma manda in stampa?", (
                    "Ci sono le righe Stampato talloncino con il nome dell'articolo e "
                    "il numero dello scontrino."
                )),
            ]),
            ("ok", (
                "Se tutte e tre le risposte sono si', il software sta lavorando: "
                "concentra i controlli sulla stampante, sul rotolo e sulla coda di "
                "stampa di Windows."
            )),
        ],
    },
]


def _testo_sezione(sezione):
    """Testo piatto di una sezione, usato dalla ricerca."""
    parti = [sezione["titolo"], sezione["breve"]]
    for _, corpo in sezione["blocchi"]:
        if isinstance(corpo, str):
            parti.append(corpo)
        elif isinstance(corpo, dict):
            parti.append(str(corpo.get("caption", "")))
            parti.extend(str(x) for x in corpo.get("righe", []))
        elif isinstance(corpo, list):
            for voce in corpo:
                if isinstance(voce, (tuple, list)):
                    parti.extend(str(x) for x in voce)
                else:
                    parti.append(str(voce))
    return " ".join(parti).lower()


class WikiWindow(ctk.CTkToplevel):
    """Manuale operativo: indice a sinistra, contenuto a destra, ricerca in alto."""

    LARGHEZZA = 800
    ALTEZZA = 600
    LARGHEZZA_TESTO = 496

    def __init__(self, master):
        super().__init__(master)
        self.title("Manuale d'uso · Talloncini Daemon")
        self.configure(fg_color=PALETTE["bg"])
        self.resizable(False, False)
        self.transient(master)

        self._master = master
        self._indice = list(range(len(SEZIONI)))
        self._corrente = 0
        self._bottoni = {}

        self._build_header()
        self._build_body()
        self._build_footer()

        self.bind("<Escape>", lambda e: self.destroy())
        self.bind("<F1>", lambda e: self.entry_cerca.focus_set())
        self.bind("<Control-f>", lambda e: self.entry_cerca.focus_set())
        self.bind("<Prior>", lambda e: self._passo(-1))
        self.bind("<Next>", lambda e: self._passo(1))

        self._popola_sidebar()
        self._mostra(0)
        self._centra()
        # CustomTkinter applica lo scaling in ritardo: riapplichiamo la geometria.
        self.after(220, self._centra)
        self.after(250, self.lift)
        self.after(280, self.focus_force)

    # ------------------------------ geometria ------------------------------
    def _centra(self):
        self.update_idletasks()
        x, y = 120, 80
        with suppress(AttributeError, RuntimeError, ValueError):
            x = self._master.winfo_rootx() + max(
                0, (self._master.winfo_width() - self.LARGHEZZA) // 2)
            y = self._master.winfo_rooty() + max(
                0, (self._master.winfo_height() - self.ALTEZZA) // 2)
        self.geometry(f"{self.LARGHEZZA}x{self.ALTEZZA}+{x}+{y}")

    # ------------------------------ header ------------------------------
    def _build_header(self):
        head = ctk.CTkFrame(self, fg_color=PALETTE["surface"], corner_radius=10)
        head.pack(fill="x", padx=10, pady=(8, 4))

        testi = ctk.CTkFrame(head, fg_color="transparent")
        testi.pack(side="left", padx=12, pady=6)
        ctk.CTkLabel(
            testi, text="MANUALE D'USO",
            font=ctk.CTkFont(size=17, weight="bold"), text_color=PALETTE["amber"],
        ).pack(anchor="w")
        ctk.CTkLabel(
            testi, text="Guida operativa per il servizio di sagra",
            font=ctk.CTkFont(size=11), text_color=PALETTE["muted"],
        ).pack(anchor="w")

        ctk.CTkButton(
            head, text="✕", width=30, height=28, corner_radius=8,
            fg_color=PALETTE["overlay"], hover_color=PALETTE["red"],
            text_color=PALETTE["paper"], font=ctk.CTkFont(size=13, weight="bold"),
            command=self.destroy,
        ).pack(side="right", padx=(6, 12), pady=6)

        self.entry_cerca = ctk.CTkEntry(
            head, width=196, height=28, placeholder_text="Cerca nel manuale...",
            font=ctk.CTkFont(size=11),
        )
        self.entry_cerca.pack(side="right", padx=6, pady=6)
        self.entry_cerca.bind("<KeyRelease>", lambda e: self._cerca())

        self.lbl_risultati = ctk.CTkLabel(
            head, text=f"{len(SEZIONI)} capitoli",
            font=ctk.CTkFont(size=10, weight="bold"), text_color=PALETTE["blue"],
        )
        self.lbl_risultati.pack(side="right", padx=6)

    # ------------------------------ corpo ------------------------------
    def _build_body(self):
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=10, pady=2)

        lato = ctk.CTkFrame(
            body, fg_color=PALETTE["surface"], corner_radius=10, width=190)
        lato.pack(side="left", fill="y", padx=(0, 6))
        lato.pack_propagate(False)
        ctk.CTkLabel(
            lato, text="INDICE", font=ctk.CTkFont(size=10, weight="bold"),
            text_color=PALETTE["muted"],
        ).pack(anchor="w", padx=12, pady=(10, 4))

        self.nav = ctk.CTkScrollableFrame(lato, fg_color=PALETTE["surface"])
        self.nav.pack(fill="both", expand=True, padx=6, pady=(0, 8))

        destra = ctk.CTkFrame(body, fg_color=PALETTE["surface"], corner_radius=10)
        destra.pack(side="left", fill="both", expand=True)

        self.area = ctk.CTkScrollableFrame(destra, fg_color=PALETTE["surface"])
        self.area.pack(fill="both", expand=True, padx=8, pady=8)
        self.contenuto = ctk.CTkFrame(self.area, fg_color="transparent")
        self.contenuto.pack(fill="x")

    # ------------------------------ footer ------------------------------
    def _build_footer(self):
        foot = ctk.CTkFrame(self, fg_color=PALETTE["surface"], corner_radius=10)
        foot.pack(fill="x", padx=10, pady=(4, 8))

        ctk.CTkLabel(
            foot, text="Ctrl+F cerca · PagSu/PagGiu' cambia capitolo · Esc chiude",
            font=ctk.CTkFont(size=10), text_color=PALETTE["muted"],
        ).pack(side="left", padx=12, pady=7)

        ctk.CTkButton(
            foot, text="Chiudi", width=78, height=28,
            font=ctk.CTkFont(size=11), command=self.destroy,
        ).pack(side="right", padx=(6, 12), pady=6)

        self.btn_next = ctk.CTkButton(
            foot, text="Successivo ▸", width=106, height=28,
            fg_color=PALETTE["overlay"], hover_color=PALETTE["amber_deep"],
            text_color=PALETTE["paper"], font=ctk.CTkFont(size=11),
            command=lambda: self._passo(1),
        )
        self.btn_next.pack(side="right", padx=3, pady=6)

        self.btn_prev = ctk.CTkButton(
            foot, text="◂ Precedente", width=106, height=28,
            fg_color=PALETTE["overlay"], hover_color=PALETTE["amber_deep"],
            text_color=PALETTE["paper"], font=ctk.CTkFont(size=11),
            command=lambda: self._passo(-1),
        )
        self.btn_prev.pack(side="right", padx=3, pady=6)

        self.lbl_posizione = ctk.CTkLabel(
            foot, text="", font=ctk.CTkFont(size=10, weight="bold"),
            text_color=PALETTE["amber"],
        )
        self.lbl_posizione.pack(side="right", padx=8)

    # ------------------------------ navigazione ------------------------------
    def _popola_sidebar(self):
        for w in self.nav.winfo_children():
            w.destroy()
        self._bottoni = {}

        if not self._indice:
            ctk.CTkLabel(
                self.nav, text="Nessun capitolo\ncorrisponde alla ricerca.",
                font=ctk.CTkFont(size=11), text_color=PALETTE["muted"], justify="left",
            ).pack(anchor="w", padx=8, pady=10)
            return

        for numero, idx in enumerate(self._indice, start=1):
            btn = ctk.CTkButton(
                self.nav, text=f"{numero:02d}  {SEZIONI[idx]['titolo']}",
                anchor="w", height=30, corner_radius=6,
                fg_color="transparent", hover_color=PALETTE["overlay"],
                text_color=PALETTE["muted"], font=ctk.CTkFont(size=11),
                command=lambda i=idx: self._mostra(i),
            )
            btn.pack(fill="x", padx=2, pady=2)
            self._bottoni[idx] = btn

    def _stile_sidebar(self):
        for idx, btn in self._bottoni.items():
            attivo = idx == self._corrente
            btn.configure(
                fg_color=PALETTE["amber_deep"] if attivo else "transparent",
                text_color=PALETTE["paper"] if attivo else PALETTE["muted"],
                font=ctk.CTkFont(size=11, weight="bold" if attivo else "normal"),
            )

    def _cerca(self):
        query = self.entry_cerca.get().strip().lower()
        if query:
            self._indice = [
                i for i, s in enumerate(SEZIONI) if query in _testo_sezione(s)
            ]
        else:
            self._indice = list(range(len(SEZIONI)))

        self.lbl_risultati.configure(
            text=(f"{len(self._indice)} risultati" if query
                  else f"{len(SEZIONI)} capitoli"),
            text_color=PALETTE["blue"] if self._indice else PALETTE["red"],
        )
        self._popola_sidebar()

        if self._indice:
            self._mostra(
                self._corrente if self._corrente in self._indice else self._indice[0])
            return

        self._svuota()
        ctk.CTkLabel(
            self.contenuto, text="Nessun risultato",
            font=ctk.CTkFont(size=16, weight="bold"), text_color=PALETTE["amber"],
        ).pack(anchor="w", pady=(6, 4))
        ctk.CTkLabel(
            self.contenuto,
            text=(
                f"Nessun capitolo contiene \"{self.entry_cerca.get().strip()}\". "
                "Prova con una parola piu' corta: taglio, stampante, ristampa, "
                "coperti, omaggi, pagamenti, resto, sospesi, backup, note."
            ),
            font=ctk.CTkFont(size=12), text_color=PALETTE["muted"],
            wraplength=self.LARGHEZZA_TESTO, justify="left",
        ).pack(anchor="w")
        self.lbl_posizione.configure(text="0 / 0")
        self.btn_prev.configure(state="disabled")
        self.btn_next.configure(state="disabled")

    def _passo(self, delta):
        if not self._indice:
            return
        pos = (self._indice.index(self._corrente)
               if self._corrente in self._indice else 0)
        pos = max(0, min(len(self._indice) - 1, pos + delta))
        self._mostra(self._indice[pos])

    def _svuota(self):
        for w in self.contenuto.winfo_children():
            w.destroy()

    def _mostra(self, idx):
        self._corrente = idx
        sezione = SEZIONI[idx]
        self._svuota()

        ctk.CTkLabel(
            self.contenuto, text=sezione["titolo"],
            font=ctk.CTkFont(size=19, weight="bold"), text_color=PALETTE["amber"],
            wraplength=self.LARGHEZZA_TESTO, justify="left",
        ).pack(anchor="w", pady=(2, 0))
        ctk.CTkLabel(
            self.contenuto, text=sezione["breve"],
            font=ctk.CTkFont(size=11), text_color=PALETTE["muted"],
            wraplength=self.LARGHEZZA_TESTO, justify="left",
        ).pack(anchor="w", pady=(0, 8))
        ctk.CTkFrame(
            self.contenuto, height=2, fg_color=PALETTE["amber_deep"],
        ).pack(fill="x", pady=(0, 10))

        for tipo, corpo in sezione["blocchi"]:
            self._blocco(tipo, corpo)

        self._stile_sidebar()
        if self._indice:
            pos = self._indice.index(idx) + 1 if idx in self._indice else 1
            self.lbl_posizione.configure(text=f"{pos} / {len(self._indice)}")
            self.btn_prev.configure(state="normal" if pos > 1 else "disabled")
            self.btn_next.configure(
                state="normal" if pos < len(self._indice) else "disabled")
        self._scroll_su()

    def _scroll_su(self):
        with suppress(AttributeError, RuntimeError, ValueError):
            self.area.update_idletasks()
            self.area._parent_canvas.yview_moveto(0.0)

    # ------------------------------ blocchi ------------------------------
    def _blocco(self, tipo, corpo):
        if tipo == "p":
            ctk.CTkLabel(
                self.contenuto, text=corpo, font=ctk.CTkFont(size=12),
                text_color=PALETTE["paper"],
                wraplength=self.LARGHEZZA_TESTO, justify="left",
            ).pack(anchor="w", pady=(0, 8))

        elif tipo == "h":
            ctk.CTkLabel(
                self.contenuto, text=corpo,
                font=ctk.CTkFont(size=13, weight="bold"), text_color=PALETTE["blue"],
                wraplength=self.LARGHEZZA_TESTO, justify="left",
            ).pack(anchor="w", pady=(6, 4))

        elif tipo == "ul":
            for voce in corpo:
                riga = ctk.CTkFrame(self.contenuto, fg_color="transparent")
                riga.pack(fill="x", pady=1)
                ctk.CTkLabel(
                    riga, text="▸", font=ctk.CTkFont(size=12, weight="bold"),
                    text_color=PALETTE["amber"], width=16,
                ).pack(side="left", anchor="n")
                ctk.CTkLabel(
                    riga, text=voce, font=ctk.CTkFont(size=12),
                    text_color=PALETTE["paper"],
                    wraplength=self.LARGHEZZA_TESTO - 22, justify="left",
                ).pack(side="left", fill="x", expand=True)

        elif tipo == "steps":
            for numero, voce in enumerate(corpo, start=1):
                riga = ctk.CTkFrame(self.contenuto, fg_color="transparent")
                riga.pack(fill="x", pady=2)
                ctk.CTkLabel(
                    riga, text=str(numero), width=22, height=22, corner_radius=11,
                    fg_color=PALETTE["amber_deep"], text_color=PALETTE["paper"],
                    font=ctk.CTkFont(size=11, weight="bold"),
                ).pack(side="left", anchor="n", padx=(0, 6))
                ctk.CTkLabel(
                    riga, text=voce, font=ctk.CTkFont(size=12),
                    text_color=PALETTE["paper"],
                    wraplength=self.LARGHEZZA_TESTO - 30, justify="left",
                ).pack(side="left", fill="x", expand=True)

        elif tipo == "kv":
            for chiave, valore in corpo:
                card = ctk.CTkFrame(
                    self.contenuto, fg_color=PALETTE["surface2"], corner_radius=6)
                card.pack(fill="x", pady=2)
                ctk.CTkLabel(
                    card, text=chiave, font=ctk.CTkFont(size=12, weight="bold"),
                    text_color=PALETTE["amber"],
                    wraplength=self.LARGHEZZA_TESTO - 24, justify="left",
                ).pack(anchor="w", padx=10, pady=(6, 0))
                ctk.CTkLabel(
                    card, text=valore, font=ctk.CTkFont(size=11),
                    text_color=PALETTE["paper"],
                    wraplength=self.LARGHEZZA_TESTO - 24, justify="left",
                ).pack(anchor="w", padx=10, pady=(0, 6))

        elif tipo == "code":
            box = ctk.CTkFrame(
                self.contenuto, fg_color=PALETTE["bg"], corner_radius=6,
                border_width=1, border_color=PALETTE["line"],
            )
            box.pack(fill="x", pady=(2, 8))
            barra = ctk.CTkFrame(box, fg_color="transparent")
            barra.pack(fill="x", padx=8, pady=(6, 0))
            ctk.CTkLabel(
                barra, text="ESEMPIO", font=ctk.CTkFont(size=9, weight="bold"),
                text_color=PALETTE["muted"],
            ).pack(side="left")
            btn = ctk.CTkButton(
                barra, text="Copia", width=58, height=22, corner_radius=6,
                fg_color=PALETTE["overlay"], hover_color=PALETTE["amber_deep"],
                text_color=PALETTE["paper"], font=ctk.CTkFont(size=10),
            )
            btn.configure(command=lambda t=corpo, b=btn: self._copia(t, b))
            btn.pack(side="right")
            ctk.CTkLabel(
                box, text=corpo, font=ctk.CTkFont(family="Consolas", size=11),
                text_color=PALETTE["green"], justify="left", anchor="w",
                wraplength=self.LARGHEZZA_TESTO - 24,
            ).pack(fill="x", padx=10, pady=(2, 8))

        elif tipo == "ticket":
            self._blocco_ticket(corpo)

        elif tipo == "warn":
            self._box_avviso(corpo, PALETTE["amber"], "ATTENZIONE")

        elif tipo == "ok":
            self._box_avviso(corpo, PALETTE["green"], "NOTA UTILE")

    def _blocco_ticket(self, dati):
        """Anteprima dei talloncini su carta termica: il soggetto del programma."""
        ctk.CTkLabel(
            self.contenuto, text=dati["caption"], font=ctk.CTkFont(size=11),
            text_color=PALETTE["muted"],
            wraplength=self.LARGHEZZA_TESTO, justify="left",
        ).pack(anchor="w", pady=(2, 6))

        fila = ctk.CTkFrame(self.contenuto, fg_color="transparent")
        fila.pack(fill="x", pady=(0, 10))
        righe = dati["righe"]
        for _ in range(max(1, int(dati.get("copie", 1)))):
            scontrino = ctk.CTkFrame(
                fila, fg_color=PALETTE["paper"], corner_radius=3,
                border_width=1, border_color=PALETTE["muted"], width=150,
            )
            scontrino.pack(side="left", padx=(0, 8))
            ctk.CTkLabel(
                scontrino, text="- - - - - - - - - - - -",
                font=ctk.CTkFont(family="Consolas", size=9),
                text_color=PALETTE["muted"],
            ).pack(padx=8, pady=(6, 2))
            ctk.CTkLabel(
                scontrino, text=righe[0],
                font=ctk.CTkFont(family="Consolas", size=13, weight="bold"),
                text_color=PALETTE["ink"],
            ).pack(padx=8)
            for riga in righe[1:]:
                ctk.CTkLabel(
                    scontrino, text=riga,
                    font=ctk.CTkFont(family="Consolas", size=11),
                    text_color=PALETTE["ink"],
                ).pack(padx=8)
            ctk.CTkLabel(
                scontrino, text="- - - - - - - - - - - -",
                font=ctk.CTkFont(family="Consolas", size=9),
                text_color=PALETTE["muted"],
            ).pack(padx=8, pady=(2, 6))

    def _box_avviso(self, testo, colore, etichetta):
        box = ctk.CTkFrame(
            self.contenuto, fg_color=PALETTE["surface2"], corner_radius=6,
            border_width=1, border_color=colore,
        )
        box.pack(fill="x", pady=(2, 8))
        ctk.CTkLabel(
            box, text=etichetta, font=ctk.CTkFont(size=9, weight="bold"),
            text_color=colore,
        ).pack(anchor="w", padx=10, pady=(6, 0))
        ctk.CTkLabel(
            box, text=testo, font=ctk.CTkFont(size=11),
            text_color=PALETTE["paper"],
            wraplength=self.LARGHEZZA_TESTO - 24, justify="left",
        ).pack(anchor="w", padx=10, pady=(0, 8))

    def _copia(self, testo, bottone):
        self.clipboard_clear()
        self.clipboard_append(testo)
        bottone.configure(
            text="Copiato ✓", fg_color=PALETTE["green"], text_color=PALETTE["ink"])
        self.after(1200, lambda b=bottone: b.configure(
            text="Copia", fg_color=PALETTE["overlay"], text_color=PALETTE["paper"]))