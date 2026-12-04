"""Manuale d'uso del Talloncini Daemon: guida operativa per chi usa l'eseguibile.

Finestra fissa 800x600, indice laterale, ricerca full-text, anteprima del
talloncino e blocchi copiabili. Nessun riferimento a sorgenti o compilazione:
questo manuale accompagna chi lavora in sagra con il programma già installato.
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
            ("h", "Le quattro schede del programma"),
            ("kv", [
                ("Ristampa", (
                    "Fa uscire di nuovo i talloncini di un ordine già emesso. "
                    "È la scheda che si apre all'avvio."
                )),
                ("Chiusura", (
                    "Totale incassato, numero di ordini e quantità vendute per ogni "
                    "articolo, con stampa del riepilogo di serata. I dati si "
                    "caricano da soli all'apertura."
                )),
                ("Stampante", (
                    "Sceglie su quale stampante stampare e contiene i tre "
                    "interruttori di servizio."
                )),
                ("Articoli", (
                    "Decide quali articoli devono generare i talloncini singoli."
                )),
            ]),
            ("h", "Come funziona, in pratica"),
            ("steps", [
                "La cassa salva l'ordine normalmente, come sempre.",
                "Entro un paio di secondi il programma se ne accorge da solo.",
                "Controlla se l'ordine contiene articoli scelti nella scheda Articoli.",
                (
                    "Per ogni pezzo manda in stampa un talloncino con il numero "
                    "dello scontrino di riferimento."
                ),
                "Si segna da solo fin dove è arrivato: riavviarlo non ristampa nulla.",
            ]),
            ("ok", (
                "Il programma legge soltanto il database della cassa e non lo "
                "modifica mai. Scontrini, copie ai reparti e contabilità restano "
                "compito del gestionale: i talloncini sono un aiuto in più per il "
                "banco, non sostituiscono nulla."
            )),
            ("warn", (
                "Il programma deve restare aperto durante il servizio. Se viene "
                "chiuso, gli ordini emessi nel frattempo non producono talloncini "
                "finché non lo riapri: al riavvio recupera da solo quelli mancanti."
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
                "computer può richiedere qualche secondo: è normale, il programma si "
                "sta preparando. Non cliccare due volte pensando che non abbia "
                "risposto."
            )),
            ("h", "Le quattro spie in alto a destra"),
            ("kv", [
                ("DB", (
                    "Il database della cassa a cui il programma è collegato: SQLITE "
                    "se è sul computer o sul NAS, POSTGRES se la cassa è in rete con "
                    "più postazioni."
                )),
                ("MODE", (
                    "DRIVER oppure RAW: il modo in cui i talloncini vengono mandati "
                    "alla stampante. Si cambia nella scheda Stampante."
                )),
                ("Stampante", (
                    "Il nome della stampante che riceverà i talloncini. Se leggi "
                    "nessuna stampante, vai nella scheda Stampante."
                )),
                ("LOG", (
                    "LOG ON significa che il programma sta tenendo il diario di "
                    "servizio. LOG OFF significa che il diario è sospeso."
                )),
            ]),
            ("h", "Il controllo da fare ogni sera, prima di aprire la cassa"),
            ("steps", [
                (
                    "Accendi la stampante termica, carica il rotolo e chiudi lo "
                    "sportello fino a sentire il clic."
                ),
                (
                    "Apri TallonciniDaemon e guarda le spie: database, modalità e "
                    "nome della stampante devono essere quelli giusti."
                ),
                "Vai nella scheda Stampante e premi Stampa talloncino di TEST.",
                "Deve uscire un talloncino con la scritta TEST STAMPANTE, tagliato.",
                "Controlla che la casella Abilita stampa talloncini sia spuntata.",
            ]),
            ("ok", (
                "Alla prima apertura il programma non stampa gli ordini già "
                "presenti: si mette in ascolto da quel momento in avanti. È una "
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
        "titolo": "Cosa esce dalla stampante",
        "breve": "Il talloncino, campo per campo",
        "blocchi": [
            ("p", (
                "Ogni talloncino è pensato per essere letto in un secondo, con le "
                "mani occupate. Tre righe, niente altro: che cosa è, quanti pezzi "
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
                    "Il nome dell'articolo, in stampatello e in carattere doppio: "
                    "si legge anche da lontano."
                )),
                ("1 PZ", (
                    "Ogni talloncino vale un pezzo. Non troverai mai scritto x3: "
                    "se sono tre, escono tre talloncini."
                )),
                ("Scontrino n.", (
                    "Il numero progressivo dell'ordine, lo stesso che vedi in cassa "
                    "e sullo scontrino del cliente. Serve per rimettere insieme i "
                    "pezzi dello stesso ordine e per la ristampa."
                )),
            ]),
            ("h", "Il riepilogo di chiusura"),
            ("p", (
                "La scheda Chiusura stampa un foglio diverso: intestazione centrata, "
                "periodo, totale incassato e l'elenco degli articoli con le quantità "
                "incolonnate a destra. È il foglio da consegnare al responsabile a "
                "fine serata."
            )),
            ("code", (
                "================================\n"
                "         TOTALI SERATA\n"
                "================================\n"
                "\n"
                "Periodo: 2026-11-24\n"
                "Totale: EUR 428.00\n"
                "\n"
                "================================\n"
                "        ARTICOLI VENDUTI\n"
                "--------------------------------\n"
                "Birra media                    x62\n"
                "Birra piccola                  x41\n"
                "Caffe                          x18\n"
                "--------------------------------"
            )),
            ("warn", (
                "Se il TEST non esce, o esce un foglio intero invece di un "
                "talloncino, quasi sempre è selezionata la stampante sbagliata: una "
                "multifunzione o un convertitore PDF al posto della termica. "
                "Controlla il nome nella scheda Stampante."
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
                "serve a questo: rifare i talloncini di un ordine già emesso, senza "
                "disturbare il lavoro della cassa."
            )),
            ("steps", [
                (
                    "Leggi il numero sul talloncino o sullo scontrino del cliente: "
                    "è la voce Scontrino n."
                ),
                (
                    "Scrivi quel numero nel campo grande della scheda Ristampa. In "
                    "alternativa clicca una delle etichette sotto Ordini recenti: "
                    "il numero si compila da solo."
                ),
                "Premi Ristampa talloncini, oppure premi INVIO sulla tastiera.",
                (
                    "Il messaggio sotto il pulsante diventa verde e dice quanti "
                    "talloncini sono usciti. La stessa riga resta elencata in Ultime "
                    "ristampe, come promemoria."
                ),
            ]),
            ("h", "I colori del messaggio"),
            ("kv", [
                ("Verde", (
                    "Ristampa riuscita, con il numero di talloncini usciti e la "
                    "serata a cui appartiene l'ordine."
                )),
                ("Giallo", (
                    "L'ordine esiste ma non contiene articoli scelti nella scheda "
                    "Articoli: non c'è nulla da ristampare, non è un guasto."
                )),
                ("Rosso", (
                    "Il numero non corrisponde a nessun ordine, oppure hai scritto "
                    "qualcosa che non è un numero, oppure la stampante non è "
                    "configurata."
                )),
            ]),
            ("h", "Cose che la ristampa non fa"),
            ("ul", [
                (
                    "Non cambia il punto in cui il programma è arrivato: gli ordini "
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
                "numero 12 esiste in più serate. La ristampa prende sempre quello "
                "più recente e te lo dice nel messaggio, indicando la serata. Se ti "
                "serve una serata passata, controlla prima la data nella scheda "
                "Chiusura."
            )),
        ],
    },
    {
        "titolo": "Chiusura serata",
        "breve": "Totali, distinta articoli e stampa del riepilogo",
        "blocchi": [
            ("p", (
                "A fine servizio la scheda Chiusura risponde alle tre domande del "
                "responsabile: quanto si è incassato, quanti ordini sono stati "
                "battuti, quanti pezzi sono usciti per ogni articolo."
            )),
            ("ok", (
                "I dati si caricano automaticamente all'apertura del programma e il "
                "filtro si posiziona sulla serata più recente presente: aprendo il "
                "programma a sagra finita vedi subito l'ultima serata, senza premere "
                "nulla."
            )),
            ("steps", [
                "Apri la scheda Chiusura: l'elenco delle serate è già caricato.",
                (
                    "Se vuoi rileggere i dati dopo aver battuto altri ordini, premi "
                    "Aggiorna."
                ),
                (
                    "Imposta il filtro con le tre caselle GG, MM e AAAA. A destra la "
                    "distinta articoli si aggiorna da sola mentre scrivi."
                ),
                (
                    "Controlla i numeri, poi premi Stampa Totali per far uscire il "
                    "riepilogo sulla stampante selezionata."
                ),
            ]),
            ("h", "Come si legge il filtro"),
            ("kv", [
                ("24 / 11 / 2026", "Solo quella serata."),
                ("vuoto / 11 / 2026", "Tutto il mese di novembre."),
                ("vuoto / vuoto / 2026", "Tutto l'anno."),
                ("tutte vuote", "Tutto lo storico disponibile."),
            ]),
            ("h", "Da dove vengono i numeri"),
            ("ul", [
                (
                    "Il totale incassato è la somma degli importi pagati degli "
                    "ordini del periodo scelto."
                ),
                "Il numero di ordini conta gli scontrini battuti, non i pezzi.",
                (
                    "La distinta articoli somma le quantità di ogni voce, raggruppate "
                    "per nome: Birra media x62 significa sessantadue pezzi in tutto "
                    "il periodo."
                ),
            ]),
            ("warn", (
                "Se in cassa è stata usata la funzione di rettifica dopo aver "
                "incassato, il totale può non coincidere con la somma delle righe: "
                "dipende da come il gestionale registra la rettifica. Il programma "
                "riporta fedelmente quello che è scritto negli ordini."
            )),
            ("ok", (
                "Puoi stampare il riepilogo anche più volte, per esempio una copia "
                "per la cassa e una per la cucina: non altera nulla e non interferisce "
                "con i talloncini."
            )),
        ],
    },
    {
        "titolo": "Stampante e modalità",
        "breve": "Scegliere dove e come stampare",
        "blocchi": [
            ("p", (
                "La scheda Stampante contiene la tendina con le stampanti installate "
                "sul computer. La selezione viene salvata nell'istante in cui la "
                "cambi: non serve premere nulla per confermarla. Il pulsante Aggiorna "
                "elenco rilegge le stampanti senza riavviare il programma, utile se la "
                "termica è stata collegata da poco."
            )),
            ("h", "Le due modalità, spiegate semplice"),
            ("kv", [
                ("driver", (
                    "Il talloncino viene preparato da Windows, come una qualsiasi "
                    "stampa. Funziona con tutte le stampanti. Il taglio dipende dalla "
                    "stampante: se la termica lo prevede, ogni talloncino viene "
                    "tagliato."
                )),
                ("raw", (
                    "Il programma parla direttamente la lingua della stampante "
                    "termica. Il taglio è garantito e il carattere grande è quello "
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
                    "taglierina: la carta si strappa a mano sul bordo, il contenuto è "
                    "identico."
                ),
                (
                    "Per una prova al volo senza termica puoi selezionare una "
                    "stampante da ufficio in modalità driver: esce un foglio con il "
                    "talloncino al centro, utile per verificare che il programma "
                    "funzioni."
                ),
            ]),
            ("warn", (
                "Una stampante da ufficio o un convertitore PDF non possono produrre "
                "talloncini tagliati. In modalità raw, anzi, non stampano nulla: "
                "ricevono i dati, si svegliano e restano ferme. Se il TEST non produce "
                "niente, controlla prima di tutto il nome della stampante."
            )),
            ("ok", (
                "Il pulsante Stampa talloncino di TEST stampa sempre, anche quando "
                "l'interruttore Abilita stampa talloncini è spento. Serve apposta per "
                "provare la stampante durante una pausa."
            )),
        ],
    },
    {
        "titolo": "Interruttori di servizio",
        "breve": "Le tre caselle che governano il servizio",
        "blocchi": [
            ("p", (
                "Nella scheda Stampante ci sono tre caselle. Sono gli interruttori che "
                "l'operatore usa davvero durante la serata: vale la pena conoscerli "
                "bene."
            )),
            ("h", "Abilita stampa talloncini"),
            ("p", (
                "È l'interruttore generale. Spento, il programma continua a leggere gli "
                "ordini e a tenere il conto, ma non manda nulla in stampa. Si spegne "
                "per cambiare il rotolo, per una pausa, o quando la stampante ha un "
                "problema e non vuoi accumulare lavori in coda."
            )),
            ("steps", [
                "Spegni la casella prima di aprire la stampante.",
                "Sostituisci il rotolo e richiudi lo sportello.",
                "Riaccendi la casella.",
                (
                    "Per gli ordini emessi durante la pausa, usa la scheda Ristampa "
                    "con il numero dei loro scontrini."
                ),
            ]),
            ("h", "Ignora ordini in CASSA VELOCE"),
            ("p", (
                "La cassa veloce è quella in cui il cliente ritira direttamente al "
                "banco, senza servizio al tavolo. Con la casella spuntata quegli ordini "
                "non producono talloncini, perché il pezzo viene consegnato subito. Se "
                "nella vostra organizzazione serve il talloncino anche per la cassa "
                "veloce, togli la spunta."
            )),
            ("h", "Produci il file di log"),
            ("p", (
                "Il log è il diario di servizio: ogni ordine letto e ogni talloncino "
                "mandato in stampa vengono annotati con l'ora. Spengendolo il file "
                "smette di crescere, ma il programma continua a lavorare normalmente. "
                "Il passaggio viene comunque annotato con una riga di sospensione e una "
                "di ripresa, così non restano buchi inspiegabili."
            )),
            ("warn", (
                "Prima di chiedere assistenza riattiva sempre il log e ripeti "
                "l'operazione che non funziona: senza quelle righe è molto più "
                "difficile capire dove si è fermato il programma."
            )),
            ("kv", [
                ("Pausa o cambio rotolo", "Spegni Abilita stampa talloncini."),
                ("Stampante in guasto", (
                    "Spegni Abilita stampa talloncini e usa una stampante di riserva "
                    "dalla tendina."
                )),
                ("Fine serata", (
                    "Lascia tutto acceso: il programma si riposiziona da solo alla "
                    "serata successiva."
                )),
                ("Richiesta di assistenza", (
                    "Riaccendi Produci il file di log e riprova l'operazione."
                )),
            ]),
        ],
    },
    {
        "titolo": "Articoli da spacchettare",
        "breve": "Scegliere quali articoli generano i talloncini",
        "blocchi": [
            ("p", (
                "Non tutti gli articoli hanno bisogno del talloncino singolo. Le birre "
                "sì, un piatto di gnocchi no: quello va in cucina con la sua copia. La "
                "scheda Articoli serve a scegliere."
            )),
            ("steps", [
                "Scegli il Reparto di appoggio dalla tendina in alto.",
                (
                    "Premi il pulsante Flagga tutti gli articoli con COPIA del reparto "
                    "scelto: le caselle si allineano da sole a come è preparato il "
                    "listino in cassa."
                ),
                (
                    "Rifinisci a mano le singole caselle, se qualche articolo va "
                    "trattato diversamente."
                ),
                (
                    "Usa la casella Filtra articoli per trovare una voce quando il "
                    "listino è lungo: l'elenco si accorcia mentre scrivi."
                ),
                (
                    "Premi Salva articoli selezionati. Il contatore in alto a destra "
                    "dice quanti articoli sono attivi."
                ),
            ]),
            ("h", "Il reparto di appoggio"),
            ("p", (
                "Nel listino del gestionale ogni articolo ha una casella di copia per "
                "ciascun reparto: Cliente, Cucina, Bar, Pizzeria, Rosticceria e i tre "
                "reparti liberi. Il programma legge quelle caselle e ti permette di "
                "scegliere quale usare come riferimento. La scelta consigliata è un "
                "reparto libero, per esempio Reparto 3, così il flusso del Bar non "
                "viene toccato."
            )),
            ("h", "Se aggiungi un articolo nuovo a sagra iniziata"),
            ("steps", [
                (
                    "Aggiungi l'articolo al listino del gestionale e mettigli la "
                    "spunta sul reparto di appoggio."
                ),
                "Torna nella scheda Articoli del programma.",
                "Premi di nuovo Flagga tutti gli articoli con COPIA del reparto.",
                (
                    "Premi Salva articoli selezionati: da quel momento anche il nuovo "
                    "articolo produce i talloncini."
                ),
            ]),
            ("ok", (
                "La selezione si conserva anche se rinomini un articolo: il programma "
                "memorizza l'identità dell'articolo, non la sua etichetta. Cambiare "
                "Birra media in Birra media 0,4 non rompe niente."
            )),
            ("warn", (
                "Se non premi Salva articoli selezionati, le spunte restano solo sullo "
                "schermo e vanno perse alla chiusura. Il pulsante di salvataggio è "
                "l'ultimo della scheda."
            )),
        ],
    },
    {
        "titolo": "Preparare il gestionale",
        "breve": "I due interventi da fare in cassa, una volta sola",
        "blocchi": [
            ("p", (
                "Il programma lavora bene se il gestionale è preparato. Sono due "
                "interventi dentro Gestione Stand Gastronomico, da fare una volta sola "
                "e poi non ci si pensa più."
            )),
            ("h", "1. Nel listino articoli"),
            ("steps", [
                "Apri l'amministrazione del gestionale e vai al listino articoli.",
                (
                    "Per ogni articolo che deve produrre i talloncini metti la spunta "
                    "sulla copia del reparto di appoggio, per esempio Copia Reparto 3."
                ),
                (
                    "Se non vuoi più vedere la riga cumulativa sulla stampante del "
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
            ("h", "Il risultato a regime"),
            ("p", (
                "Il cliente ordina tre birre. Lo scontrino esce dalla stampante "
                "Cliente. La copia Cucina esce se prevista. Il reparto di appoggio "
                "produce la sua copia. Il programma, in parallelo, fa uscire tre "
                "talloncini tagliati con il numero dello scontrino: il barista li "
                "attacca ai bicchieri e non deve contare niente."
            )),
            ("warn", (
                "Non togliere Copia Bar agli articoli se al barista serve ancora la "
                "riga cumulativa per capire il totale. I talloncini sono aggiuntivi: "
                "potete tenerli entrambi, oppure decidere di avere solo i talloncini. "
                "È una scelta di organizzazione del banco, non un obbligo tecnico."
            )),
        ],
    },
    {
        "titolo": "I file di servizio",
        "breve": "Dove il programma tiene configurazione e diario",
        "blocchi": [
            ("p", (
                "Il programma tiene due file nella cartella C:\\sagra, la stessa del "
                "gestionale. Non serve aprirli per lavorare, ma è utile sapere che "
                "esistono e a cosa servono."
            )),
            ("kv", [
                ("talloncini_daemon.ini", (
                    "La configurazione: stampante scelta, modalità, articoli "
                    "selezionati, interruttori e il punto in cui il programma è "
                    "arrivato."
                )),
                ("talloncini_daemon.log", (
                    "Il diario di servizio, con l'ora di ogni operazione. È il file "
                    "da guardare quando qualcosa non va."
                )),
            ]),
            ("h", "Il contenuto della configurazione"),
            ("code", (
                "[stampante]\n"
                "nome = POS-80\n"
                "modalita = driver\n"
                "\n"
                "[articoli]\n"
                "ids = 4,7,12\n"
                "nomi = Birra media, Birra piccola, Spritz\n"
                "reparto_appoggio = reparto3\n"
                "\n"
                "[opzioni]\n"
                "ignora_cassa_veloce = true\n"
                "talloncini_attivi = true\n"
                "log_attivo = true"
            )),
            ("h", "Leggere il diario"),
            ("p", (
                "Apri il file con Blocco note e guarda le ultime righe. Le tre cose che "
                "contano sono: a quale database è collegato, qual è l'ultimo ordine "
                "letto, quale articolo è stato mandato in stampa."
            )),
            ("code", (
                "[28/11 18:56] Connesso al database [sqlite]\n"
                "[28/11 18:56] Worker avviato.\n"
                "[28/11 18:57] Stampato talloncino: Birra media (scontrino 12)\n"
                "[28/11 18:57] Stampato talloncino: Birra media (scontrino 12)\n"
                "[28/11 18:57] Stampato talloncino: Birra media (scontrino 12)"
            )),
            ("ok", (
                "Se nel diario vedi le righe Stampato talloncino, il programma ha fatto "
                "il suo lavoro: in quel caso il problema è nella stampante, non nel "
                "software."
            )),
            ("warn", (
                "Non cancellare il file di configurazione fra una serata e l'altra: "
                "contiene la memoria di cosa è già stato stampato. Cancellarlo "
                "significa ripartire da zero. Se devi modificarlo, chiudi prima il "
                "programma e riaprilo dopo."
            )),
        ],
    },
    {
        "titolo": "Problemi e rimedi",
        "breve": "I casi reali, con la soluzione verificata",
        "blocchi": [
            ("h", "Il TEST non stampa nulla"),
            ("p", (
                "Nella maggior parte dei casi la stampante selezionata non è la "
                "termica: una multifunzione o un convertitore PDF ricevono i dati, si "
                "svegliano e non producono niente. Controlla il nome nella scheda "
                "Stampante. Se il nome è giusto, prova a stampare una pagina di prova "
                "dalle impostazioni stampanti di Windows: se non esce nemmeno quella, "
                "il problema è di collegamento, non del programma."
            )),
            ("h", "La carta esce ma è bianca"),
            ("p", (
                "Il rotolo è montato al contrario. La carta termica scrive su un solo "
                "lato: graffia la superficie con l'unghia, il lato che si segna è "
                "quello che deve guardare verso la testina."
            )),
            ("h", "Stampa ma non taglia"),
            ("ul", [
                (
                    "Verifica che la stampante abbia la taglierina: alcuni modelli da "
                    "80 mm hanno solo il bordo per lo strappo manuale."
                ),
                "Passa dalla modalità driver alla modalità raw e ripeti il TEST.",
                (
                    "Se la stampante è stata installata da poco, apri le sue preferenze "
                    "di stampa in Windows e cerca una voce di taglio a fine lavoro."
                ),
            ]),
            ("h", "Gli ordini nuovi non producono talloncini"),
            ("steps", [
                "Guarda la casella Abilita stampa talloncini: se è spenta, riaccendila.",
                (
                    "Controlla che l'articolo sia fra quelli selezionati nella scheda "
                    "Articoli e che tu abbia premuto Salva."
                ),
                (
                    "Se l'ordine era una cassa veloce, verifica la casella Ignora "
                    "ordini in CASSA VELOCE."
                ),
                (
                    "Guarda la barra di stato in basso: se il numero dell'ultimo ordine "
                    "letto non cresce, il programma non sta vedendo la cassa. Chiudi e "
                    "riapri il programma."
                ),
            ]),
            ("h", "La stampante non compare nella tendina"),
            ("p", (
                "Premi Aggiorna elenco. Se continua a non comparire, la stampante non è "
                "installata su quel computer: va installata dalle impostazioni "
                "stampanti di Windows, con il suo driver, e poi si preme di nuovo "
                "Aggiorna elenco."
            )),
            ("h", "La coda di stampa è ingorgata"),
            ("steps", [
                "Apri Impostazioni, Bluetooth e dispositivi, Stampanti e scanner.",
                "Seleziona la stampante e apri la coda di stampa.",
                "Annulla i lavori bloccati, in particolare quelli molto vecchi.",
                "Spegni e riaccendi la stampante, poi ripeti il TEST dal programma.",
            ]),
            ("h", "Il programma non si apre"),
            ("p", (
                "Aspetta qualche secondo: la prima apertura dopo l'accensione è più "
                "lenta. Se compare una finestra di errore, leggila e annotala: quella "
                "finestra è il modo in cui il programma ti sta spiegando cosa non ha "
                "trovato. Poi controlla che la cartella C:\\sagra esista e che il "
                "gestionale sia installato su quel computer."
            )),
            ("h", "Gli accenti sono strani"),
            ("p", (
                "Se Caffè diventa un simbolo incomprensibile, la stampante usa una "
                "tabella di caratteri diversa. È una regolazione che va fatta "
                "sull'installazione: annota quale articolo lo fa e segnalalo "
                "all'assistenza, indicando il modello della stampante."
            )),
            ("warn", (
                "Se il messaggio dice che il database non è raggiungibile, il problema "
                "è di collegamento con la cassa, non di stampa. Verifica che il "
                "gestionale funzioni e che la rete sia attiva, poi riapri il programma."
            )),
        ],
    },
    {
        "titolo": "Procedure di servizio",
        "breve": "Apertura, durante la serata, chiusura",
        "blocchi": [
            ("h", "Apertura"),
            ("steps", [
                "Accendi la termica, carica il rotolo, chiudi lo sportello.",
                "Apri TallonciniDaemon prima di iniziare a battere ordini.",
                "Controlla le spie in alto: database, modalità, stampante, LOG ON.",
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
                ("Stampante bloccata", (
                    "Spegni Abilita stampa talloncini, libera la coda di Windows, "
                    "riaccendi e ripeti il TEST."
                )),
                ("Birre in arrivo a ondate", (
                    "Nessuna azione: i talloncini escono nell'ordine in cui sono stati "
                    "battuti gli ordini."
                )),
            ]),
            ("h", "Chiusura"),
            ("steps", [
                "Scheda Chiusura: i dati sono già caricati, imposta la data della serata.",
                "Controlla totale incassato, numero ordini e distinta articoli.",
                "Premi Stampa Totali e consegna il riepilogo al responsabile.",
                "Esegui la fine giornata nel gestionale, come sempre.",
                (
                    "Il programma può restare aperto: alla serata successiva si "
                    "riposiziona da solo e non ristampa lo storico."
                ),
            ]),
            ("ok", (
                "Non serve chiudere il programma a fine serata e non serve "
                "riconfigurarlo la sera dopo: stampante, articoli e interruttori restano "
                "memorizzati."
            )),
        ],
    },
    {
        "titolo": "Domande frequenti",
        "breve": "Le risposte che servono più spesso",
        "blocchi": [
            ("kv", [
                ("Devo modificare il gestionale?", (
                    "Solo nel listino e nella assegnazione delle stampanti, una volta "
                    "sola. Il programma non tocca i dati della cassa."
                )),
                ("Funziona con gli ordini presi dai camerieri?", (
                    "Sì: anche gli ordini presi con l'app finiscono negli stessi ordini "
                    "della cassa e vengono intercettati."
                )),
                ("Se chiudo il programma perdo dei talloncini?", (
                    "Quelli emessi mentre era chiuso sì, ma al riavvio il programma "
                    "recupera da solo gli ordini mancanti."
                )),
                ("Posso usarlo su due casse?", (
                    "Sì, ma ogni programma deve stampare su una stampante diversa. Due "
                    "programmi sulla stessa stampante producono talloncini doppi."
                )),
                ("Quanto tempo passa fra ordine e talloncino?", (
                    "Un paio di secondi. Se serve più tempo, guarda la coda di stampa "
                    "di Windows."
                )),
                ("Il taglio è obbligatorio?", (
                    "No: senza taglierina la carta si strappa a mano sul bordo. Il "
                    "contenuto del talloncino è identico."
                )),
                ("Posso provare senza termica?", (
                    "Sì, scegliendo una stampante da ufficio in modalità driver: esce "
                    "un foglio con il talloncino al centro."
                )),
                ("Come aggiorno il programma?", (
                    "Sostituendo l'icona del programma con la versione nuova. La "
                    "configurazione in C:\\sagra resta e non perdi le impostazioni."
                )),
                ("I talloncini sostituiscono lo scontrino?", (
                    "No. Lo scontrino del cliente e le copie ai reparti continuano a "
                    "uscire dal gestionale."
                )),
                ("Posso ristampare tutta la serata?", (
                    "Non con un pulsante: la ristampa lavora su un ordine per volta, "
                    "per evitare uscite involontarie di centinaia di talloncini."
                )),
            ]),
        ],
    },
    {
        "titolo": "Chiedere assistenza",
        "breve": "Cosa preparare per farsi aiutare subito",
        "blocchi": [
            ("p", (
                "Quando qualcosa non si risolve con i rimedi di questo manuale, prepara "
                "queste informazioni: permettono di capire subito se il problema è nel "
                "programma, nella stampante o nel collegamento con la cassa."
            )),
            ("steps", [
                "Riaccendi la casella Produci il file di log nella scheda Stampante.",
                "Ripeti l'operazione che non funziona, annotando l'ora esatta.",
                "Fai una copia delle ultime righe di C:\\sagra\\talloncini_daemon.log.",
                (
                    "Annota il nome della stampante e la modalità che leggi nelle spie "
                    "in alto."
                ),
                (
                    "Descrivi cosa vedi: niente carta, carta bianca, carta senza "
                    "taglio, messaggio rosso, programma che non si apre."
                ),
            ]),
            ("h", "Le tre domande a cui il diario risponde"),
            ("kv", [
                ("Il programma vede la cassa?", (
                    "C'è una riga Connesso al database all'apertura."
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
                "Se tutte e tre le risposte sono sì, il software sta lavorando: "
                "concentra i controlli sulla stampante, sul rotolo e sulla coda di "
                "stampa di Windows."
            )),
            ("warn", (
                "Non inviare il file di configurazione se contiene l'indirizzo di "
                "collegamento alla cassa con le credenziali: per l'assistenza bastano "
                "il diario, il nome della stampante e la descrizione di cosa vedi."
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


_TESTI_SEZIONI = [_testo_sezione(s) for s in SEZIONI]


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
        self._fonts = {}
        self._ultima_query = ""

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

    def _f(self, chiave, **kw):
        if chiave not in self._fonts:
            self._fonts[chiave] = ctk.CTkFont(**kw)
        return self._fonts[chiave]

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
            font=self._f("titolo", size=17, weight="bold"), text_color=PALETTE["amber"],
        ).pack(anchor="w")
        ctk.CTkLabel(
            testi, text="Guida operativa per il servizio di sagra",
            font=self._f("s11", size=11), text_color=PALETTE["muted"],
        ).pack(anchor="w")

        ctk.CTkButton(
            head, text="✕", width=30, height=28, corner_radius=8,
            fg_color=PALETTE["overlay"], hover_color=PALETTE["red"],
            text_color=PALETTE["paper"], font=self._f("x", size=13, weight="bold"),
            command=self.destroy,
        ).pack(side="right", padx=(6, 12), pady=6)

        self.entry_cerca = ctk.CTkEntry(
            head, width=196, height=28, placeholder_text="Cerca nel manuale...",
            font=self._f("s11", size=11),
        )
        self.entry_cerca.pack(side="right", padx=6, pady=6)
        self.entry_cerca.bind("<KeyRelease>", lambda e: self._cerca())

        self.lbl_risultati = ctk.CTkLabel(
            head, text=f"{len(SEZIONI)} capitoli",
            font=self._f("b10", size=10, weight="bold"), text_color=PALETTE["blue"],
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
            lato, text="INDICE", font=self._f("b10", size=10, weight="bold"),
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
            foot, text="Ctrl+F cerca · PagSu/PagGiù cambia capitolo · Esc chiude",
            font=self._f("s10", size=10), text_color=PALETTE["muted"],
        ).pack(side="left", padx=12, pady=7)

        ctk.CTkButton(
            foot, text="Chiudi", width=78, height=28,
            font=self._f("s11", size=11), command=self.destroy,
        ).pack(side="right", padx=(6, 12), pady=6)

        self.btn_next = ctk.CTkButton(
            foot, text="Successivo ▸", width=106, height=28,
            fg_color=PALETTE["overlay"], hover_color=PALETTE["amber_deep"],
            text_color=PALETTE["paper"], font=self._f("s11", size=11),
            command=lambda: self._passo(1),
        )
        self.btn_next.pack(side="right", padx=3, pady=6)

        self.btn_prev = ctk.CTkButton(
            foot, text="◂ Precedente", width=106, height=28,
            fg_color=PALETTE["overlay"], hover_color=PALETTE["amber_deep"],
            text_color=PALETTE["paper"], font=self._f("s11", size=11),
            command=lambda: self._passo(-1),
        )
        self.btn_prev.pack(side="right", padx=3, pady=6)

        self.lbl_posizione = ctk.CTkLabel(
            foot, text="", font=self._f("b10", size=10, weight="bold"),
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
                font=self._f("s11", size=11), text_color=PALETTE["muted"], justify="left",
            ).pack(anchor="w", padx=8, pady=10)
            return

        for numero, idx in enumerate(self._indice, start=1):
            btn = ctk.CTkButton(
                self.nav, text=f"{numero:02d}  {SEZIONI[idx]['titolo']}",
                anchor="w", height=30, corner_radius=6,
                fg_color="transparent", hover_color=PALETTE["overlay"],
                text_color=PALETTE["muted"], font=self._f("s11", size=11),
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
                font=self._f("b11" if attivo else "s11", size=11,
                             weight="bold" if attivo else "normal"),
            )

    def _cerca(self):
        query = self.entry_cerca.get().strip().lower()
        if query == self._ultima_query:
            return
        self._ultima_query = query
        if query:
            self._indice = [
                i for i, testo in enumerate(_TESTI_SEZIONI) if query in testo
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
            font=self._f("b16", size=16, weight="bold"), text_color=PALETTE["amber"],
        ).pack(anchor="w", pady=(6, 4))
        ctk.CTkLabel(
            self.contenuto,
            text=(
                f"Nessun capitolo contiene \"{self.entry_cerca.get().strip()}\". "
                "Prova con una parola più corta: taglio, stampante, ristampa, rotolo, "
                "chiusura, log."
            ),
            font=self._f("s12", size=12), text_color=PALETTE["muted"],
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
            font=self._f("b19", size=19, weight="bold"), text_color=PALETTE["amber"],
            wraplength=self.LARGHEZZA_TESTO, justify="left",
        ).pack(anchor="w", pady=(2, 0))
        ctk.CTkLabel(
            self.contenuto, text=sezione["breve"],
            font=self._f("s11", size=11), text_color=PALETTE["muted"],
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
                self.contenuto, text=corpo, font=self._f("s12", size=12),
                text_color=PALETTE["paper"],
                wraplength=self.LARGHEZZA_TESTO, justify="left",
            ).pack(anchor="w", pady=(0, 8))

        elif tipo == "h":
            ctk.CTkLabel(
                self.contenuto, text=corpo,
                font=self._f("b13", size=13, weight="bold"), text_color=PALETTE["blue"],
                wraplength=self.LARGHEZZA_TESTO, justify="left",
            ).pack(anchor="w", pady=(6, 4))

        elif tipo == "ul":
            for voce in corpo:
                riga = ctk.CTkFrame(self.contenuto, fg_color="transparent")
                riga.pack(fill="x", pady=1)
                ctk.CTkLabel(
                    riga, text="▸", font=self._f("b12", size=12, weight="bold"),
                    text_color=PALETTE["amber"], width=16,
                ).pack(side="left", anchor="n")
                ctk.CTkLabel(
                    riga, text=voce, font=self._f("s12", size=12),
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
                    font=self._f("b11", size=11, weight="bold"),
                ).pack(side="left", anchor="n", padx=(0, 6))
                ctk.CTkLabel(
                    riga, text=voce, font=self._f("s12", size=12),
                    text_color=PALETTE["paper"],
                    wraplength=self.LARGHEZZA_TESTO - 30, justify="left",
                ).pack(side="left", fill="x", expand=True)

        elif tipo == "kv":
            for chiave, valore in corpo:
                card = ctk.CTkFrame(
                    self.contenuto, fg_color=PALETTE["surface2"], corner_radius=6)
                card.pack(fill="x", pady=2)
                ctk.CTkLabel(
                    card, text=chiave, font=self._f("b12", size=12, weight="bold"),
                    text_color=PALETTE["amber"],
                    wraplength=self.LARGHEZZA_TESTO - 24, justify="left",
                ).pack(anchor="w", padx=10, pady=(6, 0))
                ctk.CTkLabel(
                    card, text=valore, font=self._f("s11", size=11),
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
                barra, text="ESEMPIO", font=self._f("b9", size=9, weight="bold"),
                text_color=PALETTE["muted"],
            ).pack(side="left")
            btn = ctk.CTkButton(
                barra, text="Copia", width=58, height=22, corner_radius=6,
                fg_color=PALETTE["overlay"], hover_color=PALETTE["amber_deep"],
                text_color=PALETTE["paper"], font=self._f("s10", size=10),
            )
            btn.configure(command=lambda t=corpo, b=btn: self._copia(t, b))
            btn.pack(side="right")
            ctk.CTkLabel(
                box, text=corpo, font=self._f("m11", family="Consolas", size=11),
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
            self.contenuto, text=dati["caption"], font=self._f("s11", size=11),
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
                font=self._f("m9", family="Consolas", size=9),
                text_color=PALETTE["muted"],
            ).pack(padx=8, pady=(6, 2))
            ctk.CTkLabel(
                scontrino, text=righe[0],
                font=self._f("mb13", family="Consolas", size=13, weight="bold"),
                text_color=PALETTE["ink"],
            ).pack(padx=8)
            for riga in righe[1:]:
                ctk.CTkLabel(
                    scontrino, text=riga,
                    font=self._f("m11", family="Consolas", size=11),
                    text_color=PALETTE["ink"],
                ).pack(padx=8)
            ctk.CTkLabel(
                scontrino, text="- - - - - - - - - - - -",
                font=self._f("m9", family="Consolas", size=9),
                text_color=PALETTE["muted"],
            ).pack(padx=8, pady=(2, 6))

    def _box_avviso(self, testo, colore, etichetta):
        box = ctk.CTkFrame(
            self.contenuto, fg_color=PALETTE["surface2"], corner_radius=6,
            border_width=1, border_color=colore,
        )
        box.pack(fill="x", pady=(2, 8))
        ctk.CTkLabel(
            box, text=etichetta, font=self._f("b9", size=9, weight="bold"),
            text_color=colore,
        ).pack(anchor="w", padx=10, pady=(6, 0))
        ctk.CTkLabel(
            box, text=testo, font=self._f("s11", size=11),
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