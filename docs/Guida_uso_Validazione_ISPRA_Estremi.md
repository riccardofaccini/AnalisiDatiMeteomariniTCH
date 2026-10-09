# Guida all'uso – Validazione ISPRA e analisi degli estremi di moto ondoso

Versione del software 2.4 (anteprima 2.4a2) · redatta il 28 settembre 2026 · aggiornata il 9 ottobre 2026 · Innovazione (Technital)

## 1. A cosa serve e come si usa

Il software trasforma una serie grezza di altezze d'onda significative in stime dei livelli di ritorno, per esempio l'Hs che mediamente si supera una volta ogni 100 anni. Lo fa in tre passi obbligati: prima valida i dati secondo le linee guida ISPRA, poi aiuta a scegliere la soglia statistica, infine stima gli estremi.

```text
L'analisi degli estremi parte solo da dati validati

 Serie misurata ──┐
                  ├──> 2. Validazione ──livello 2──> 3. Soglia ──────> 4. Estremi
 Serie hindcast ──┘      (controlli V0-V9)            (scelta soglia u)   (POT e GPD)
  (opzionale)              │        ▲                                        │
                           ▼        │ soglie da ritarare                     ▼
                    Esito validazione                                    Risultati
                    registro, grafico,                                   livelli di ritorno,
                    CSV livello 1 e 2                                    intervalli e avvisi
```

La validazione produce la serie di livello 2 e un registro da leggere prima di proseguire. Se l'esito non convince, si ritarano le soglie dei controlli e si ripete: i passi Soglia ed Estremi restano disabilitati finché la validazione non è stata eseguita.

L'ordine non è una scelta di comodo. Le linee guida ISPRA stabiliscono che i dati di livello 2 si ottengono solo dopo aver completato i controlli di livello 1, mai direttamente dal dato grezzo. Un errore non intercettato in validazione, come un mese di strumento fermo, si propaga intatto fino ai livelli di ritorno.

### La finestra

A sinistra c'è il **percorso**: *1. Dati*, *2. Validazione*, *3. Soglia*, *4. Estremi* e, facoltativo, *Scarica ERA5*. Un clic su un passo ne apre la pagina. Accanto a ogni passo un segno ne indica lo stato: cerchio vuoto da fare, spunta verde fatto, punto esclamativo giallo fatto con avvisi da leggere, croce rossa errore. Sotto compare una sintesi (per esempio la percentuale di dati validi o Hs₁₀₀).

Ogni pagina mostra solo gli **input essenziali**. Le soglie di dettaglio sono nella finestra **Impostazioni avanzate...** in fondo alla pagina, divisa per controllo. Accanto al pulsante è indicato quanti valori sono diversi dai predefiniti, così nessuna modifica resta nascosta; *Ripristina predefiniti* li riporta tutti al valore iniziale. Una casella vuota significa "ricavato dai dati": il valore usato è scritto nel registro.

In basso c'è il **registro**: tutto ciò che il software fa, con i valori ricavati dai dati, gli avvisi e i file prodotti. In alto, **Apri config** e **Salva config** caricano e salvano in un file JSON tutti i campi tranne il token Copernicus.

### Gli aiuti

- **Passando il mouse** su un campo, un pulsante o un passo compare dopo mezzo secondo una descrizione: cos'è, il valore predefinito e il riferimento ISPRA/RON.
- **L'icona ⓘ** accanto alle voci apre questa guida al paragrafo che le spiega.
- **F1** apre la guida al paragrafo della voce sotto il mouse; se il mouse non è su una voce, a quello della pagina aperta.
- **Guida (F1)** in alto apre questa guida dentro l'applicazione, con indice a sinistra e ricerca: *Invio* evidenzia tutte le occorrenze, *Successivo* passa alla seguente.

L'appendice *13. Riferimento dei campi*, in fondo, riporta in una tabella le stesse descrizioni, con i predefiniti.

## 2. Installazione e avvio

### Applicazione autonoma (consigliata)

Dalla pagina *Releases* della repo GitHub si scarica `AnalisiMeteomarina_<versione>_windows.zip`. Si scompatta in una cartella e si fa doppio clic su `AnalisiMeteomarina.exe`: non serve Python. L'eseguibile non è firmato, quindi al primo avvio Windows SmartScreen può chiedere conferma (*Ulteriori informazioni* → *Esegui comunque*). Il file `LEGGIMI.txt` nella cartella riassume avvio e flusso di lavoro. La versione è indicata nel titolo della finestra.

### Avvio con Python

Il software è composto da quattro file che devono stare nella stessa cartella. L'interfaccia importa gli altri: se ne manca uno si interrompe con `ModuleNotFoundError`.

| File | Contenuto |
| --- | --- |
| `main_gui.py` | interfaccia, grafici, salvataggio della configurazione, generatore dello script ERA5 |
| `validazione_ispra.py` | controlli di qualità V0-V9, quality flag, livelli 0-1-2, copertura temporale |
| `analisi_estremi.py` | calibrazione dell'hindcast, POT, GPD, bootstrap, sensibilità |
| `era5.py` | download e conversione dell'hindcast ERA5 |

Servono Python 3.10 o successivo, pandas 2.0 o successivo, numpy, scipy e matplotlib. Tkinter è già incluso in Python per Windows. Per i file NetCDF serve xarray; per scaricare ERA5 servono `cdsapi` e un account Copernicus Climate Data Store.

Si avvia dal terminale, dopo aver attivato l'ambiente e raggiunto la cartella dei file:

```powershell
conda activate geo_env
cd "C:\Utn\PYTHON\PY VS test\nome_sottocartella"
python main_gui.py
```

Tutti i file prodotti finiscono nella cartella del file di misura selezionato, non in quella da cui si lancia il programma. Gli avvisi di Pylance del tipo "`str` is not defined" dipendono dalla configurazione di VS Code e non impediscono l'esecuzione.

Conviene salvare una configurazione per ogni stazione con **Salva config**. Il file JSON conserva percorsi, colonne, metadati e tutte le soglie: ricaricandolo, un'analisi si ripete identica anche a distanza di mesi.

## 3. Preparazione dei dati in ingresso

Si possono usare due serie: quella **misurata** dalla boa, obbligatoria, e quella **di modello** (hindcast), fortemente consigliata. Servono a cose diverse e si completano.

La serie misurata è il dato vero nel punto che interessa, ma di solito copre pochi anni e contiene guasti e manutenzioni. L'hindcast copre decenni senza interruzioni, ma rappresenta un punto di griglia al largo e tende a smussare i picchi. Il software usa l'hindcast in due modi: come riferimento per validare le misure (controlli V3 e V9) e, dopo la calibrazione, come serie lunga per stimare gli estremi.

### Formati e colonne

Sono accettati CSV (separatore `;` o `,`, decimale `,` o `.`), XLSX e NetCDF. Le date possono essere in formato ISO (`2026-01-20 09:00`) o italiano (`20/01/2026 09:00`). Il tempo e la Hs sono obbligatori; gli altri parametri sono facoltativi, ma ognuno attiva controlli in più.

| Parametro fornito | Controlli che attiva |
| --- | --- |
| solo Hs | V0-V5, V8, V9: è il minimo per un'analisi degli estremi |
| + Tp | spike su Tp, ripidità d'onda, tabella Hs-Tp |
| + Tm | spike su Tm, tabella Hs-Tm |
| + direzione | onde dal settore di terra, tabella Hs-D, calibrazione per settore (futura) |
| almeno tre parametri | V6 misure ripetute |

Le colonne vengono **proposte leggendo l'intestazione del file** appena lo si sceglie: si riconoscono nomi comuni come `DATA`, `Timestamp`, `Hs`, `Hm0`, `Tp`, `Tm02`, `Dir` e i nomi grezzi di ERA5 (`valid_time`, `swh`, `pp1d`, `mwp`, `mwd`). La proposta è scritta nel registro e riassunta sotto i file; il pulsante **Colonne...** la mostra e la corregge, separatamente per misure e hindcast. Una colonna già scelta che esiste nel file non viene cambiata. Una casella vuota significa parametro assente.

### Riferimento orario

Misure e modello devono essere nello stesso fuso. ERA5 è in UTC: se la boa registra in ora locale, lo sfasamento di una o due ore abbassa la correlazione del controllo V9 e sporca la calibrazione. In quel caso va corretto il file prima di caricarlo.

### Download dell'hindcast ERA5

Il pulsante **Scarica ERA5** della pagina omonima scarica da Copernicus Hs, direzione, Tm e Tp nel punto di griglia indicato nella pagina Dati e li salva in `era5_hindcast_point.csv`, con le colonne `DATA`, `Hs`, `Dir`, `Tm`, `Tp`. Al termine il file e i nomi delle colonne dell'hindcast vengono impostati da soli nella pagina Dati. Il download gira in background: la finestra resta utilizzabile e il pulsante **Interrompi** lo ferma alla fine del trimestre in corso. Rilanciandolo, i trimestri già scaricati vengono saltati.

Servono un account Copernicus CDS e la licenza del dataset ERA5 accettata dalla sua pagina. Il token personale si incolla nella pagina Scarica ERA5, dove non viene mai salvato nella configurazione, oppure si scrive nel file `.cdsapirc` della cartella utente. Nella stessa pagina si sceglie la cartella di destinazione; se vuota, è quella del file di misura. Il semi-lato del riquadro scaricato è fra le impostazioni avanzate.

Il pulsante **Script Python...** produce invece `download_era5.py`, con lo stesso codice, per chi preferisce lanciarlo con Python: richiede i pacchetti `cdsapi` (0.7.7 o successivo), `xarray` e `netCDF4`, indicati in testa allo script.

Lo script usa il nodo più vicino al punto richiesto **fra quelli con dati d'onda**: sulla terraferma le variabili d'onda sono vuote. Il nodo effettivamente usato e la sua distanza sono stampati a video e salvati in `era5_hindcast_point_nodo.txt`; sono quelle le coordinate da riportare nella pagina Dati come punto di griglia.

L'anno finale deve coprire tutto il periodo di misura. Senza sovrapposizione temporale né la calibrazione né i controlli V3 e V9 sono possibili. Come ordine di grandezza servono almeno un anno di sovrapposizione, inverno compreso, e 20-30 anni di hindcast per stime a 100 anni.

## 4. Pagina Dati e stazione

In questa pagina si dichiara cosa si analizza e dove. Sono informazioni che il software non può ricavare dai dati, e alcune cambiano direttamente l'esito dei controlli.

| Campo | Cosa inserire | Perché serve, e cosa succede se manca |
| --- | --- | --- |
| File misurati | la serie della boa | obbligatorio |
| File hindcast | la serie di modello nel punto di griglia | senza, V3 non distingue un guasto da una calma reale, V9 e la calibrazione non si eseguono |
| Colonne | proposte leggendo il file, correggibili con *Colonne...* | una casella vuota disattiva i controlli su quel parametro |
| Stazione, operatore | nome o codice della boa, chi valida | tracciabilità richiesta da ISPRA; se mancano, V0 lo segnala nel registro |
| Coordinate stazione | latitudine e longitudine WGS84 | metadato obbligatorio ISO 19115; V0 ne verifica la plausibilità |
| Fondale | profondità in metri alla boa | impone Hs massima = gamma × fondale; se manca vale solo il limite assoluto delle impostazioni avanzate della validazione |
| gamma frangimento (impostazioni avanzate) | di norma 0,5-0,6 | rapporto fra Hs e fondale al frangimento; da verificare per il sito |
| Tipo serie misurata | strumento o modello | con "modello" i controlli strumentali V3, V4 e V5 vengono saltati |
| Punto di griglia | coordinate del nodo hindcast | usate per il download ERA5; il limite di frangimento non si applica al modello |

Il fondale va inserito solo se la boa è in acque intermedie o basse. In acque profonde il frangimento non limita la Hs e il campo va lasciato vuoto: un valore sbagliato taglierebbe proprio le mareggiate più forti.

Il nodo di griglia va scelto in mare, vicino alla boa e con la stessa esposizione ai settori di traversia. La griglia delle onde ERA5 è rada, circa mezzo grado: un nodo troppo vicino alla costa può risentire della terraferma, uno troppo al largo vede mareggiate che alla boa arrivano attenuate.

### Cosa il software ricava da solo

Nessun valore è tarato su un sito particolare. Ciò che dipende dal clima ondoso si calcola dai dati; le caselle corrispondenti si lasciano vuote, e il registro riporta i valori ottenuti sotto la voce **Parametri ricavati dai dati**. Una casella compilata a mano prevale sempre sul calcolo automatico.

| Parametro | Come viene ricavato | Perché non può essere fisso |
| --- | --- | --- |
| stagione energetica | i sei mesi con Hs media più alta, dal riferimento o dalla serie stessa | l'inverno cade in mesi opposti nei due emisferi |
| verifica della boa a terra (V3) | Hs attesa alla boa = modello × rapporto tipico misura/modello | una soglia fissa di calma vale per un mare chiuso, non per un oceano |
| mare formato (V9) | 75° percentile del riferimento | dipende dal clima del sito |
| salto minimo di uno spike | il maggiore fra la soglia RON e il 25% del livello locale | con 10 m di Hs la sola variabilità di stima supera il metro |
| tolleranza di appaiamento | metà del passo del modello | ERA5 è orario, altri modelli triorari |
| soglia POT | criterio di stabilità di ξ sulla serie calibrata | scala con le altezze d'onda del sito |
| soglia per i colmi appaiati | 95° percentile del modello nella sovrapposizione | idem |
| griglie diagnostiche | fra il 95° e il 99,9° percentile della serie | idem |

Restano da impostare solo i valori che i dati non possono dare: metadati, fondale, settore di terra, flag ammessi, tempi di ritorno, livello di confidenza. A questi si aggiungono i limiti di plausibilità fisica e statistica, validi per il moto ondoso in generale: per esempio Hs massima di 25 m, oltre i record mondiali, o ξ fra −0,3 e 0,2.

La versione attuale è stata provata anche su un caso costruito per essere l'opposto di Siniscola. Era un sito oceanico australe con mareggiate oltre i 20 m, inverno a luglio, modello triorario e formati di file diversi. Con tutti i campi vuoti il software ha riconosciuto fermo, spike e blocco inseriti di proposito. Ha poi recuperato l'amplificazione imposta fra largo e boa: Hs₁₀₀ stimata 28,8 m contro 28,4 m attesi.

## 5. La validazione secondo ISPRA: i concetti

Validare un dato significa rendere evidenti all'utente la sua qualità e i suoi errori, così che possa giudicare se è adatto all'uso che ne vuole fare. È la definizione IOC ripresa dalle linee guida ISPRA, e spiega perché il software marca i dati invece di limitarsi a cancellarli.

### Da dove vengono i riferimenti

Le linee guida ISPRA nel progetto riguardano i mareografi. I controlli specifici per il moto ondoso vengono dalla metodologia della Rete Ondametrica Nazionale (RON), applicata anche alla boa di Siniscola, che prevede cinque passi in sequenza: formattazione, boa a terra, tabelle a doppia entrata, spike, misure ripetute. Il software unisce le due fonti: la struttura (livelli, flag, principi) è ISPRA, i test sulle onde sono RON.

Due test ISPRA sono stati adattati, e l'adattamento è una scelta del software, non del testo delle linee guida. Il blocco a valore costante (IOC: tre osservazioni uguali) è applicato solo sopra 0,30 m, perché in mare calmo una Hs arrotondata al centimetro resta ferma in modo del tutto fisiologico. Il test spike su spline mobile è sostituito da una mediana mobile con scala locale e criterio di isolamento, perché la marea è un segnale liscio e il moto ondoso no.

### Due tipi di errore

Gli errori **casuali** sono guasti, avarie, problemi di trasmissione, calibrazioni sbagliate: colpiscono singoli dati o periodi. Gli errori **sistematici** nascono da cambi di strumento o di procedura, spostamenti della stazione, modifiche dell'ambiente circostante: spostano l'intera serie. I controlli automatici intercettano bene i primi; i secondi richiedono i metadati e il confronto con altre serie.

### I livelli di qualità

| Livello | Contenuto (ISPRA par. 3.2.1) | Nel software |
| --- | --- | --- |
| 0 | dato grezzo come registrato | il file d'ingresso, mai modificato; copia in `livello0_grezzo.csv` |
| 1 | dato con controllo di base e codice di qualità per ogni valore | `livello1_flaggato.csv`: tutti i record, con flag e note |
| 2 | controllo completo, confronto con stazioni confrontabili, prodotti derivati | `livello2_validato.csv`, controllo V9, statistiche mensili e annue |
| 3 | ulteriori correzioni, per esempio moti del suolo da GPS | non trattato |

I livelli sono gerarchici: il livello 2 si ottiene solo dal livello 1, mai direttamente dal grezzo. Per questo l'analisi resta bloccata finché la validazione non è stata eseguita.

### I quality flag

Ogni valore riceve un codice secondo lo schema ESEAS (tabella 3.3 delle linee guida).

| Flag | Significato | Nel software | Ammesso al livello 2 |
| --- | --- | --- | --- |
| 1 | valore corretto | ha superato tutti i test | sì |
| 2 | valore interpolato | lacuna di un solo dato colmata da V8 | sì |
| 3 | valore dubbio | candidato spike, incoerenza col riferimento, orario non standard | a scelta dell'operatore (no di default) |
| 4 | spike isolato o valore errato | boa a terra confermata | no |
| 5 | valore estremo ma corretto | mai assegnato in automatico; previsto per la revisione manuale (vedi sezione 11) | sì |
| 7 | costante oltre l'intervallo definito | blocco strumentale (V4) | no |
| 8 | fuori range | fuori dai limiti fisici (V2) | no |
| 9 | valore mancante | non numerico, data illeggibile, orario ripetuto | no |

### I principi applicati

1. **Il grezzo non si tocca.** Il livello 0 non va mai cancellato né sostituito: una validazione può essere rivista, e si deve poter ripartire dall'originale.
2. **Correggere è meglio che eliminare, ma con cautela.** L'unica correzione automatica è l'interpolazione di un singolo dato mancante, come fa la RON; tutto il resto è segnalato e lasciato al giudizio dell'operatore.
3. **Il flag è del valore, non del record.** Una direzione proveniente da terra rende dubbia la direzione, non l'altezza: la RON stessa recuperava quelle direzioni ruotandole di 180°.
4. **Sospetto non significa errato.** I candidati spike vanno giudicati guardando la serie. Per questo finiscono nel flag 3 e sei tu a decidere se ammetterli al livello 2.
5. **Fra le cause di scarto vale la prima.** Se un dato fallisce più test, il flag registra la causa trovata per prima nella sequenza; le note le elencano tutte.
6. **Tutto è tracciato.** Il registro riporta data, operatore, parametri e ogni intervento, come le linee guida richiedono.

## 6. I controlli uno per uno

I controlli girano in una sequenza fissa, che segue quella RON e mette in coda il confronto col riferimento e le lacune. L'ordine conta: un dato scartato da un test porta con sé quella causa anche se fallisce i successivi. Tutte le soglie citate sono modificabili nelle **Impostazioni avanzate** della pagina Validazione, una sezione per controllo; i valori fra parentesi sono i predefiniti.

| Ordine | Controllo | Riferimento | Flag assegnato |
| --- | --- | --- | --- |
| 1 | V0 metadati | ISPRA 3.1.3, EuroGOOS 2010 | solo avvisi |
| 2 | V1 formattazione | RON 1.1.1 | 9 (illeggibile, ripetuto), 3 (orario anomalo) |
| 3 | V3 boa a terra | RON 1.1.2 | 4 |
| 4 | V2 range fisico | ISPRA 3.2.2.5 | 8 |
| 5 | V4 blocco | ISPRA 3.2.2.3, IOC 1992 | 7 |
| 6 | V5 spike | RON 1.1.4, ISPRA 3.2.2.1 | 3 |
| 7 | V6 misure ripetute | RON 1.1.5 | 3 |
| 8 | V7 tabelle a doppia entrata | RON 1.1.3 | 3 |
| 9 | V9 confronto col riferimento | ISPRA livello 2 | 3 |
| 10 | V8 lacune | ISPRA 3.2.2.4 | 2 (interpolato) |

Gli esempi numerici vengono dalla boa di Siniscola, validata con ERA5 come riferimento.

### V0 – Metadati

Verifica che coordinate, anni, mesi, ore e minuti siano in intervalli plausibili e segnala se mancano stazione, operatore o coordinate. Non scarta dati. Ricorda anche che misure e modello devono essere nello stesso fuso orario: il software non può accorgersene da solo, ma V9 ne mostra gli effetti.

### V1 – Formattazione

Cerca date illeggibili, valori non numerici e orari ripetuti; di questi ultimi conserva il primo e scarta gli altri. Riconosce anche i cambi di frequenza di acquisizione. A Siniscola la boa registra ogni ora fino al 2025 e ogni 30 minuti dal 2026: tutti i test successivi usano per questo un **passo locale**, calcolato istante per istante, invece di un passo unico.

### V3 – Boa a terra

Durante le manutenzioni la boa può restare accesa a terra e trasmettere valori nulli o quasi. La RON li riconosce da una Hs molto bassa protratta nel tempo: conta la **persistenza**, non il singolo valore. Il software cerca tratti con Hs sotto 0,20 m per almeno 48 ore, misurate in tempo.

Ogni tratto viene poi verificato sul riferimento. Il software stima prima il rapporto tipico fra boa e modello, fuori dai tratti sospetti; poi calcola la Hs che la boa avrebbe dovuto leggere. Se questa è sotto il doppio della soglia, cioè 0,40 m, il tratto è una calma reale e il dato resta; altrimenti è un guasto confermato e riceve il flag 4.

A Siniscola il rapporto tipico è 0,86. Dal 13 novembre 2024 all'11 aprile 2025 (3.579 ore) il modello sta a 0,90 m: la boa avrebbe dovuto leggere 0,77 m, quindi è un guasto. Dal 19 al 22 giugno 2026 (66 ore) il modello sta a 0,15 m: attesa 0,13 m, è una bonaccia vera.

Il confronto va fatto su ciò che la boa dovrebbe leggere, non sul clima del modello. In un oceano dove la Hs mediana è di 3 m, 2 m di mare sono una giornata calma in senso statistico. Una boa che in quelle condizioni legge 0,02 m, però, è comunque guasta.

**Come tararlo.** Senza riferimento il software non può distinguere i due casi e scarta entrambi. In bacini con calme estive lunghe, come il Mediterraneo, conviene allora alzare la durata a 72-96 ore.

### V2 – Range fisico

Scarta i valori fisicamente impossibili: Hs fuori da 0,05-25 m, periodi fuori dai limiti, direzioni fuori da 0-360°. Se è dichiarato il fondale, il limite superiore diventa gamma × fondale. Il flag colpisce solo il parametro fuori range.

**Come tararlo.** È un filtro contro gli errori grossolani, non un filtro statistico. Il massimo va tenuto ben sopra l'estremo plausibile del sito: avvicinarlo all'Hs attesa taglierebbe proprio le mareggiate che l'analisi deve stimare.

### V4 – Blocco a valore costante

Uno strumento bloccato ripete lo stesso valore. Il criterio IOC per i mareografi è di tre osservazioni uguali; qui si usano 4 osservazioni e solo per Hs sopra 0,30 m, perché in mare calmo una Hs arrotondata al centimetro resta ferma in modo normale. Si applica a Hs e Tm, non a Tp e direzione: Tp nelle boe spettrali assume valori discreti e resta costante per ore con mare lungo stabile. A Siniscola: 18 blocchi, 75 record.

**Come tararlo.** Se la Hs è registrata al decimetro, alzare il numero di osservazioni; con campionamento semiorario, 4 osservazioni sono appena 2 ore.

### V5 – Spike

Due test complementari, applicati solo alle serie strumentali: un modello numerico non ha errori di sensore o di trasmissione, e i suoi colmi rapidi sono fisici. Quello RON cerca un valore che si discosta di oltre 1 m (15 s per Tp, 10 s per Tm) sia dal precedente sia dal successivo, nello stesso verso. Il salto deve superare anche il 25% del livello locale: la soglia RON è nata per i mari italiani, e con 10 m di Hs la sola variabilità di stima supera il metro. Il confronto si fa solo fra campioni contigui, perché un salto a cavallo di una lacuna non è uno spike.

Quello ISPRA confronta ogni valore con la mediana mobile su 12 ore. Tre accorgimenti evitano di scartare i colmi di mareggiata, che sono proprio il dato che serve:

- **scala locale**: la dispersione è stimata nella stessa finestra (deviazione assoluta mediana), perché durante una mareggiata lo scostamento dalla mediana è fisiologicamente grande;
- **isolamento**: uno spike è un punto singolo, mentre il colmo di una mareggiata ha vicini anch'essi elevati;
- **scarto minimo**: la stima di Hs su un record di 20-30 minuti oscilla del 10% circa, quindi scarti sotto il 25% della mediana locale sono rumore, non spike.

A Siniscola 238 valori superano 3,5 sigma, ma solo 15 sono isolati e con scarto rilevante. I candidati ricevono il flag 3: la linea guida prescrive di giudicarli guardando la serie, e sei tu a decidere se ammetterli.

### V6 – Misure ripetute

Cerca registrazioni identiche in ora, Hs, Tp, Tm e direzione in date diverse: nel database RON indicavano pacchetti trasmessi due volte. Serve almeno tre parametri, altrimenti le coincidenze fortuite dominano: con la sola Hs al centimetro, due valori uguali alla stessa ora sono frequentissimi. Con meno di tre parametri il test viene saltato e il registro lo dichiara.

### V7 – Tabelle a doppia entrata

La RON incrocia Hs con direzione, Tp e Tm per scoprire combinazioni anomale, per esempio onde alte da un settore dove c'è terra. Il software esporta le tre tabelle per l'ispezione e aggiunge due test oggettivi:

- **ripidità**: se 2π·Hs/(g·Tp²) supera 1/16 l'onda sarebbe più ripida di quanto il mare consenta, e la coppia Hs-Tp diventa dubbia; su una serie di modello il dubbio cade solo sul Tp, perché la Hs è la grandezza integrale più robusta;
- **settore di terra**: se dichiarato, le direzioni che ne provengono diventano dubbie. Il flag tocca solo la direzione: la RON le recuperava ruotandole di 180°.

**Come tararlo.** Il settore di terra si ricava dalla carta nautica del sito, in senso orario da nord. Il limite di ripidità 1/16 è un valore generale; alcune norme lo fanno dipendere da Tp.

### V9 – Confronto con il riferimento

Il livello 2 ISPRA richiede il confronto con stazioni confrontabili; qui la stazione confrontabile è il modello validato. Il registro riporta correlazione, errore medio e rapporto delle mediane: a Siniscola r = 0,777, errore medio −0,12 m, rapporto 0,88.

Il test segnala poi i tratti in cui la boa legge meno di 0,20 m mentre il modello supera il proprio 75° percentile per almeno 6 ore: guasti brevi che V3 non vede perché troppo corti. Un confronto non è una prova, quindi il flag è 3. Se la correlazione scende sotto 0,6 il registro avverte di controllare coordinate e fuso orario.

**Come tararlo.** La soglia di mare formato si ricava dal clima del riferimento, quindi di norma va lasciata vuota; a Siniscola vale 1,20 m. Il ridosso non crea falsi allarmi: le mareggiate più attenuate arrivano alla boa a circa un terzo del valore al largo, ben sopra 0,20 m.

### V8 – Lacune

Una lacuna è un istante in cui manca qualsiasi record. Un record presente ma scartato non è una lacuna e non viene mai sostituito: interpolare sopra un dato sospetto significherebbe correggerlo d'ufficio. Se abilitato, il software interpola linearmente un solo dato mancante fra due validi, come faceva la RON, e gli assegna il flag 2. Le lacune più lunghe non si interpolano mai: si perde un dato, ma non si inventa informazione.

### Copertura temporale

A valle dei controlli si calcola la completezza come **tempo coperto da dato valido sul tempo di calendario**, non come conteggio di record. Ogni record vale il proprio passo locale, quindi il risultato non dipende dalla frequenza di acquisizione. Si riporta a parte la copertura della stagione energetica, i sei mesi con Hs media più alta, che forniscono quasi tutti i colmi di mareggiata. È ricavata dai dati, quindi vale in entrambi gli emisferi: a Siniscola risulta da novembre ad aprile.

## 7. Leggere l'esito della validazione

Prima di passare all'analisi vanno letti il registro e il grafico. Rispondono in sequenza a quattro domande: dove sono i problemi, di che tipo, quanto dato resta, e se quello che resta ha una forma credibile.

### Il riquadro Esito

Dopo la validazione la pagina Validazione riassume l'essenziale: record letti e validi al livello 2, Hs massima validata, durata effettiva, tratti di boa a terra esclusi, valori dubbi e righe di hindcast validate. Gli avvisi del registro sono riportati in giallo. Il passo *2. Validazione* mostra la spunta verde se non ci sono avvisi né dubbi, il punto esclamativo giallo altrimenti: non è un errore, ma un invito a leggere il registro.

### Il registro

È il documento di validazione vero e proprio: intestazione con stazione, operatore, data e parametri, poi l'esito di ogni controllo, il riepilogo dei flag per parametro e la tabella di copertura. Va letto dall'alto, controllo per controllo, e allegato a qualsiasi elaborato che usi i dati. Le righe che iniziano con **AVVISO** o **ATTENZIONE** richiedono una decisione.

### Il grafico a quattro pannelli

**In alto a sinistra, la serie.** In verde il livello 2, in azzurro il modello di riferimento, a punti colorati i dati scartati o dubbi. È il pannello che dice *dove*. A Siniscola si vedono subito i cinque mesi a zero in rosso mentre l'azzurro mostra mareggiate fino a 4 m: un guasto, non una calma.

**In alto a destra, i flag.** Il bilancio dei record per codice, con i conteggi. Serve anche come controllo del controllo: se le barre degli scarti fossero lunghe quanto quella dei dati corretti, il sospetto andrebbe sulle soglie prima che sui dati.

**In basso a sinistra, la completezza mensile.** La frazione di ogni mese coperta da dato valido, in rosso sotto la soglia. I mesi rossi agli estremi della serie sono di solito solo parziali, perché la serie inizia o finisce a metà mese. Quelli rossi in mezzo, soprattutto in inverno, sono i buchi che pesano sulle statistiche degli estremi.

**In basso a destra, la distribuzione.** L'istogramma di Hs in scala logaritmica, che rende visibile la coda. Ci si aspetta un picco intorno a pochi decimetri e una coda che decresce. Un accumulo vicino allo zero indica dati da fermo strumento sfuggiti ai controlli.

Una gobba nella coda non è per forza un errore. A Siniscola ce n'è una fra 4 e 4,7 m: sono due mareggiate (19-21 gennaio e 31 marzo-2 aprile 2026) rimaste circa un giorno sopra i 4 m, campionate ogni 30 minuti. Prima di sospettare, conviene cercare le date nel file di livello 2.

### I file prodotti

I nomi iniziano con `validazione_misure_` o `validazione_hindcast_`.

| File | Contenuto | Uso |
| --- | --- | --- |
| `registro.txt` | esito completo della validazione | da leggere per primo e allegare agli elaborati |
| `livello0_grezzo.csv` | copia del dato originale (solo misure) | conservazione, come prescritto da ISPRA |
| `livello1_flaggato.csv` | tutti i record con `qc_flag` (Hs), `qc_tp`, `qc_tm`, `qc_dir` e le note | verifica dei dubbi e delle cause di scarto |
| `livello2_validato.csv` | solo i record ammessi | ingresso dell'analisi, riutilizzabile altrove |
| `tabella_copertura.csv` | ore valide e completezza per anno e per stagione energetica | scelta degli anni utilizzabili |
| `tabella_mensile.csv` | per mese: record, ore, media, massimo, 95° percentile, completezza | statistiche di livello 2 |
| `tratti_boa_a_terra.csv` | tratti di V3 con durata, mediana del modello, Hs attesa e verdetto | verifica dei guasti |
| `tabella_Hs_Dir.csv`, `Hs_Tp`, `Hs_Tm` | tabelle a doppia entrata (se ci sono i parametri) | ispezione visiva RON |
| `validazione_grafico.png` | i quattro pannelli | controllo e documentazione |

### Come trattare i dubbi

Apri `livello1_flaggato.csv`, filtra `qc_flag = 3` e leggi `qc_note`: dice quale test li ha segnalati. Per ognuno guarda la serie intorno. Se sono dati buoni, spunta il flag 3 fra quelli ammessi nella pagina Validazione e rilancia la validazione; se anche uno solo è un errore, lasciali esclusi. Oggi la scelta vale per tutti i dubbi insieme: la revisione record per record è fra gli sviluppi previsti.

## 8. L'analisi degli estremi: i concetti essenziali

L'obiettivo è il **livello di ritorno**: l'Hs che in media viene superata una volta ogni T anni. Non è un evento che accade "ogni T anni": è una probabilità annua di superamento pari a 1/T. La probabilità di vederlo superato almeno una volta in una vita utile di L anni è:

```latex
P = 1 - \left(1 - \frac{1}{T}\right)^{L}
```

Per T = 100 anni e L = 50 anni vale circa 39%: un'opera dimensionata sull'Hs centennale ha quasi quattro probabilità su dieci di incontrarla.

### POT e declustering

Il metodo Peak Over Threshold usa tutti i colmi di mareggiata sopra una soglia u, non solo il massimo di ogni anno. Con serie di poche decine d'anni questo moltiplica l'informazione disponibile. I superamenti che distano meno di 48 ore sono considerati la stessa mareggiata e se ne tiene solo il colmo, perché la statistica richiede eventi indipendenti.

### La distribuzione di Pareto generalizzata

Gli eccessi sopra soglia, y = Hs − u, seguono una GPD con due parametri. La **scala** σ misura quanto crescono in media gli eccessi. La **forma** ξ decide il comportamento della coda: negativa, la coda ha un limite superiore, come ci si aspetta per le onde che hanno limiti fisici; nulla, decresce in modo esponenziale; positiva, è pesante e le estrapolazioni crescono rapidamente. Per Hs sono tipici valori fra −0,3 e 0,2.

Con λ colmi all'anno, il livello di ritorno è:

```latex
z_T = u + \frac{\sigma}{\xi}\left[(\lambda T)^{\xi} - 1\right]
```

La formula vale solo per λT ≥ 1: un tempo di ritorno più breve dell'intervallo medio fra due colmi non ha significato, e il software restituisce un valore vuoto.

### Il tasso e la durata effettiva

λ è il numero di colmi diviso gli anni di osservazione. Il denominatore deve essere il tempo effettivamente coperto da dati validi, non la distanza fra primo e ultimo record: con mesi di fermo strumento lo span nominale sovrastima la durata, λ risulta troppo basso e tutti i tempi di ritorno ne escono falsati.

### La scelta della soglia

È un compromesso. Troppo bassa, include eventi ordinari che non seguono la GPD e distorce la stima. Troppo alta, lascia pochi colmi e allarga l'incertezza. La diagnostica cerca la soglia più bassa oltre la quale ξ e la scala modificata σ* = σ − ξ·u restano stabili: se la GPD vale sopra u, vale anche sopra ogni soglia più alta, con gli stessi parametri. In pratica si cercano 2-12 colmi all'anno. Il software traduce questa lettura in un criterio numerico: la stima di ξ a una soglia deve cadere nell'intervallo di confidenza di ξ a tutte le soglie superiori. Se nessuna soglia lo soddisfa nell'intervallo di tasso ammesso, lo dichiara: di solito significa che la coda mescola popolazioni diverse e la GPD non la descrive.

### L'incertezza

Gli intervalli sono stimati per bootstrap: si ricampionano i colmi mille volte, con un numero di colmi estratto da una Poisson per includere l'incertezza su λ, e si ripete il fit. Gli intervalli si allargano rapidamente oltre la lunghezza della serie. Come regola pratica, estrapolare oltre tre o quattro volte la durata dei dati produce numeri formalmente corretti ma poco vincolati.

Nel grafico dei livelli di ritorno i cerchi sono i colmi osservati, posizionati con la formula di Weibull Tr = (N+1)/(λ·i) per il colmo di rango i. Se la curva della GPD li attraversa bene, il modello è adatto ai dati.

## 9. La calibrazione dell'hindcast

La calibrazione trasforma l'hindcast al largo in una stima di cosa avrebbe misurato la boa. Si costruisce sul periodo in cui esistono entrambe le serie; poi la serie di analisi è composta dall'hindcast calibrato prima dell'inizio delle misure e dalle misure dopo.

### I metodi disponibili

| Metodo | Come funziona | Quando usarlo |
| --- | --- | --- |
| `qmap` (predefinito) | fa coincidere i quantili delle due serie; oltre il range osservato prosegue con una retta | nella maggior parte dei casi |
| `picchi` | regressione lineare fra i colmi di mareggiata appaiati | quando i colmi appaiati sono numerosi e ben correlati |
| `lineare` | regressione su tutte le coppie orarie | solo per confronto: sottostima gli estremi |
| `nessuna` | usa la serie più lunga così com'è | per la climatologia al largo |

La regressione su tutte le coppie minimizza l'errore dove stanno quasi tutti i punti, cioè sul mare ordinario. La retta viene così schiacciata verso il basso e gli estremi, che contano, risultano sottostimati. Il quantile mapping evita il problema perché confronta le distribuzioni, non i singoli istanti.

Il punto delicato è la coda. La sovrapposizione copre di solito pochi eventi forti, quindi oltre il quantile massimo osservato la calibrazione va estrapolata. La pendenza della retta si stima sui quantili sopra `q_tail`; la retta parte dall'ultimo quantile osservato, così la calibrazione resta continua e un'onda più alta al largo resta più alta anche a riva.

Il punto in cui la calibrazione passa dai quantili osservati alla retta si chiama **giunzione**, e il log ne riporta il valore. Sopra la giunzione la coda calibrata è una trasformazione lineare dell'hindcast, quindi ne eredita ξ e ne scala σ. Sotto, segue i quantili osservati. Una soglia POT sotto la giunzione mescola due trasformazioni diverse: a Siniscola, con giunzione a 3,32 m, ξ vale circa −0,25 fra 2,2 e 2,9 m e circa −0,05 sopra 3,3 m. Quel salto è un prodotto della calibrazione, non del mare.

### I controlli di affidabilità

Il log dell'analisi riporta cinque controlli. Vanno letti tutti, perché guardano la calibrazione da lati diversi.

1. **Correlazione, RMSE ed errore medio** sulle coppie sincrone: dicono se le due serie descrivono lo stesso mare.
2. **Sensibilità dell'estrapolazione**: dove finisce l'Hs massima dell'hindcast al variare di `q_tail`. Se l'escursione supera il 10% dell'Hs massima, la coda non è vincolata dai dati.
3. **Colmi appaiati**: R² e rapporto misura/modello mareggiata per mareggiata. È il confronto che conta davvero per gli estremi.
4. **Provenienza dei colmi maggiori**: si calcola la probabilità che il tratto misurato fornisca per caso tanti colmi fra i dieci maggiori. Sotto il 5% la calibrazione sta comprimendo gli estremi del modello.
5. **Sensibilità dei livelli di ritorno**: l'intera analisi ripetuta con calibrazioni diverse, a parità di soglia. Se l'escursione fra le varianti supera l'ampiezza dell'intervallo bootstrap, è la calibrazione la fonte d'incertezza dominante e l'intervallo da solo la sottostima.

### Cosa dicono per Siniscola

La correlazione oraria è buona (r = 0,78), ma sui colmi appaiati R² scende a 0,17: tredici mareggiate arrivano alla boa attenuate a metà circa, sei no. Due regimi così diversi sono il segno della direzione di provenienza: i settori esposti arrivano a riva interi, quelli riparati dalla costa no. Un unico fattore di calibrazione non può rappresentarli entrambi.

Con la soglia scelta in automatico (3,14 m) l'escursione fra le calibrazioni su Hs₁₀₀ è di 1,53 m, contro un intervallo bootstrap largo 1,80 m. L'incertezza di metodo è ormai pari a quella statistica, e l'intervallo bootstrap da solo la sottostima. Il rimedio è una calibrazione per settore direzionale, possibile appena l'hindcast include la direzione media.

## 10. Procedura consigliata per l'analisi

Dopo la validazione si procede in sei passi. I primi due fissano la soglia, gli altri eseguono l'analisi e ne verificano la tenuta.

1. **Lancia la diagnostica di soglia** dalla pagina Soglia. Usa la serie validata più lunga, di solito l'hindcast non calibrato. Produce la tabella di soglia, numero di colmi, λ, ξ, σ* e Hs₁₀₀, la soglia suggerita e la sensibilità alla separazione fra 24 e 96 ore.
2. **Controlla la separazione.** Se il numero di colmi cambia molto fra 24 e 72 ore, le mareggiate del sito durano più del valore scelto: aumenta la separazione. Se due mareggiate distinte risultano fuse in una, riducila.
3. **Lascia vuota la soglia.** L'analisi la sceglie da sé sulla serie già calibrata, che è quella che conta, e dichiara nel log il criterio usato. Imposta un valore a mano solo se hai motivi per farlo, per esempio per confrontare due siti a parità di soglia.
4. **Esegui l'analisi dalla pagina Estremi e leggi il registro dall'alto.** Il riquadro *Risultato* riassume Hs al tempo di ritorno di riferimento, intervallo, sensibilità alla calibrazione, soglia, metodo e avvisi; sotto ci sono tutti i livelli di ritorno. Nel registro l'ordine è: serie usate, controlli sulla calibrazione, parametri ricavati dai dati, colmi e parametri GPD, sensibilità alla calibrazione, livelli di ritorno.
5. **Ricontrolla la stabilità.** Nel pannello di stabilità della figura d'analisi la soglia deve cadere dove ξ non oscilla. Un salto vicino alla giunzione della calibrazione è un artefatto, non un fenomeno fisico.
6. **Verifica l'adattamento.** Nel pannello dei livelli di ritorno i colmi osservati devono stare intorno alla curva GPD, dentro la fascia d'incertezza.

Un risultato si riporta sempre con l'intervallo, la soglia, il metodo di calibrazione e la tabella di sensibilità. Il solo valore centrale nasconde quanto sia incerto.

Per Siniscola, con tutti i campi automatici, la soglia scelta è 3,14 m (4,95 colmi all'anno, ξ = −0,16). Hs₁₀₀ risulta 7,07 m, con intervallo al 95% fra 6,09 e 7,90 m. Le calibrazioni alternative danno fra 5,79 e 7,32 m. È un risultato provvisorio finché la calibrazione non sarà direzionale.

### Gli avvisi e cosa fare

| Avviso nel log | Significato | Cosa fare |
| --- | --- | --- |
| nessuna sovrapposizione temporale | le due serie non coprono lo stesso periodo | estendere il download ERA5 |
| meno di un anno di sovrapposizione | la calibrazione non vede un ciclo stagionale intero | usare il risultato con cautela, ripetere quando i dati crescono |
| escursione dell'estrapolazione oltre il 10% di Hs max | la coda calibrata dipende da `q_tail` | leggere la tabella di sensibilità dei livelli di ritorno |
| R² < 0,5 sui colmi appaiati | nessuna relazione scalare fra largo e riva | calibrazione per settore direzionale |
| sproporzione improbabile dei colmi misurati | la calibrazione comprime gli estremi del modello | provare `q_tail` più alto o un altro metodo |
| soglia sotto la giunzione | i colmi hanno subito due trasformazioni diverse | verificare ξ nel pannello di stabilità sopra e sotto la giunzione |
| nessuna soglia rende stabile ξ | la coda mescola popolazioni diverse | esaminare la diagnostica; non usare il risultato senza verifica |
| soglia stabile ma con tasso sotto il minimo | la coda è regolare solo per gli eventi più rari | accettabile, con intervalli più larghi |
| escursione fra calibrazioni oltre l'intervallo | domina l'incertezza di metodo | riportare l'intervallo complessivo, non solo il bootstrap |
| λ fuori da 2-12 | soglia troppo bassa o troppo alta | rivedere la soglia |
| ξ fuori da −0,3-0,2 | dati residui non validi o soglia sbagliata | tornare alla validazione e alla diagnostica |
| meno di 5 anni di serie | estrapolazione poco vincolata | non usare i tempi di ritorno lunghi |

## 11. Errori frequenti, limiti e sviluppi previsti

### Errori frequenti

- **Hindcast che non copre il periodo di misura.** Senza sovrapposizione mancano calibrazione, V3 e V9: estendere sempre il download all'anno in corso.
- **Fusi orari diversi.** Se la boa registra in ora locale e il modello in UTC, calibrazione e V9 peggiorano senza un motivo apparente.
- **Fondale inserito per una boa in acque profonde.** Il limite di frangimento taglierebbe le mareggiate più forti.
- **Hs massima di V2 troppo vicina agli estremi attesi.** È un filtro contro gli errori grossolani, non un modo per "pulire" la coda.
- **Flag 3 ammessi senza guardarli.** I dubbi si ammettono dopo averli verificati sulla serie, non per recuperare dati.
- **Soglia scelta senza diagnostica.** Una soglia troppo bassa, al limite zero, fa collassare il declustering e produce parametri privi di senso.

### Limiti del metodo

- La calibrazione è unica per tutte le direzioni: non distingue i settori esposti da quelli riparati.
- Il clima è assunto stazionario: eventuali tendenze nel tempo non sono modellate.
- Si analizza solo Hs; non si stimano estremi congiunti con il periodo o per direzione.
- Le tabelle a doppia entrata sono esportate, ma la loro lettura resta all'operatore, come nella RON.
- ERA5 tende a sottostimare i colmi nei bacini chiusi e sottocosta: è uno dei motivi per cui la calibrazione serve.
- I test mareografici ISPRA sono adattati al moto ondoso con scelte del software, dichiarate nella sezione 5.

### Sviluppi previsti

1. **Calibrazione per settore direzionale**, appena l'hindcast include la direzione media: è il passo che più migliorerebbe l'affidabilità a Siniscola.
2. **Revisione record per record dei dubbi**, con possibilità di riclassificarli in 1, 4 o 5 e con le decisioni scritte nel registro, come chiedono le linee guida.
3. **Limite di ripidità dipendente da Tp**, come previsto da alcune norme offshore, al posto del valore unico 1/16.
4. **Test di omogeneità** per individuare cambi di strumento o di posizione (flag 6), cioè gli errori sistematici che oggi sfuggono.
5. **Incertezza della calibrazione per ricampionamento** dei colmi appaiati, da combinare con il bootstrap in un unico intervallo.
6. **Confronto con il metodo dei massimi annui** come verifica indipendente, quando l'hindcast è abbastanza lungo.

### Versione del software

Questa guida descrive la versione 2.4, in anteprima come 2.4a2 (9 ottobre 2026). Rispetto alla 2.1 del 28 settembre cambiano l'interfaccia, il download ERA5 e la forma di applicazione autonoma; validazione e analisi sono identiche. La versione 2 ha corretto il calcolo della completezza, il gradino all'attacco della coda nel quantile mapping e l'interpolazione delle lacune, che sostituiva dati dubbi. Ha introdotto flag per parametro, verifica dei tratti di boa a terra sul modello, controllo V9 e sensibilità alla calibrazione.

La 2.4 rinnova l'interfaccia: percorso a passi con il loro stato, solo gli input essenziali a vista e le soglie di dettaglio nelle impostazioni avanzate, colonne proposte leggendo i file, riquadri con l'esito di ogni passo, descrizioni al passaggio del mouse, icona ⓘ, tasto F1 e questa guida dentro l'applicazione.

La 2.3 rende il software un'applicazione autonoma per Windows e porta il download ERA5 dentro la finestra (pulsante Scarica ERA5, token facoltativo, download in background); validazione e analisi sono identiche alla 2.1.

La 2.2 aggiorna solo lo script ERA5: richieste conformi al CDS attuale, risposte compresse, scelta di un nodo con dati d'onda, ripresa dei download. Validazione e analisi sono identiche alla 2.1.

La 2.1 elimina ogni valore legato a un sito: stagione, soglie di calma e di mare formato, soglia POT, tolleranze e griglie sono ricavate dai dati, e l'Hs massima ammessa passa da 12 a 25 m. Corregge anche la scelta automatica della soglia, che ora segue la definizione di stabilità invece di cercare il tratto più piatto.

## 12. Riferimenti

### Documenti del progetto

- `ISPRA_Linee_guida_Validazione_dati_meteo.pdf` – linee guida ISPRA per la validazione dei dati mareografici: par. 3.1 (qualità e metadati), 3.2.1 (livelli), tabelle 3.1-3.3 (quality flag), 3.2.2 (controlli di livello 1), 3.2.3 (livello 2).
- `capitolo1.pdf` – analisi dei dati della Rete Ondametrica Nazionale: metodologia 1.1.1-1.1.5 e tabelle dei dati eliminati per stazione, compresa Siniscola.
- `picone.pdf` – studio sui dati mancanti della RON: criteri per boa a terra, spike, misure ripetute e interpolazione.

### Fonti citate dalle linee guida

Raicich (2002) e ESEAS (2002) per i livelli di qualità; IOC (1992) per il criterio di blocco; IOC (2006) per la definizione di controllo di qualità; EuroGOOS (2010) per i test sui metadati e per il test spike su spline.

### Analisi degli estremi

Per POT, GPD, scelta della soglia e livelli di ritorno il riferimento classico è S. Coles, *An Introduction to Statistical Modeling of Extreme Values*, Springer, 2001.

Queste citazioni bibliografiche, a parte i documenti del progetto, sono riportate a memoria senza accesso a una banca dati: prima di inserirle in un elaborato vanno verificate.

## 13. Riferimento dei campi

Questa appendice è generata dal catalogo degli aiuti dell'applicazione (`aiuti.py`): gli stessi testi compaiono passando il mouse sulle voci. "Automatico" indica un valore ricavato dai dati e dichiarato nel registro.

### Pagina Dati e stazione

| Voce | Predefinito | Descrizione | Riferimento |
| --- | --- | --- | --- |
| Misure della boa | – | Serie misurata: CSV (separatore ; o , e decimale , o .), XLSX o NetCDF, con date ISO o gg/mm/aaaa. Tempo e Hs sono obbligatori; Tp, Tm e direzione attivano controlli in più. Il file non viene mai modificato (livello 0) e i risultati sono scritti nella sua cartella. | ISPRA 3.2.1 |
| Hindcast / modello | – | Serie di modello nel punto di griglia, per esempio ERA5 scaricato dalla pagina Scarica ERA5. Viene validata per prima e usata come riferimento: senza, V3 non distingue un guasto da una calma reale, e V9 e la calibrazione non si eseguono. | – |
| Nome o codice della stazione | – | Compare nel registro e nei grafici. Se manca, V0 lo segnala: la tracciabilità è richiesta dalle linee guida. | ISPRA 3.1.3 |
| Operatore | – | Chi esegue la validazione. La linea guida chiede di identificarlo; se manca, V0 lo segnala nel registro. | ISPRA 3.1.3 |
| Tipo di serie | strumento | strumento = boa o altro sensore: si applicano tutti i controlli. modello = serie numerica: V3, V4 e V5 vengono saltati, perché un modello non ha errori di sensore. | – |
| Latitudine della stazione | – | Gradi decimali WGS84, negativi a sud. Metadato obbligatorio (ISO 19115): V0 ne verifica la plausibilità. | ISPRA 3.1.3 |
| Longitudine della stazione | – | Gradi decimali WGS84, negativi a ovest. Metadato obbligatorio (ISO 19115): V0 ne verifica la plausibilità. | ISPRA 3.1.3 |
| Fondale | vuoto = acque profonde | Profondità alla boa in metri. Se indicata, Hs non può superare gamma x fondale (frangimento). Lasciare vuoto in acque profonde: un valore sbagliato taglierebbe proprio le mareggiate più forti. | ISPRA 3.2.2.5 |
| Latitudine del nodo hindcast | – | Punto di griglia del modello, usato per scaricare ERA5. Dopo il download inserire la latitudine del nodo effettivamente usato, riportata nel registro. | – |
| Longitudine del nodo hindcast | – | Punto di griglia del modello, usato per scaricare ERA5. Dopo il download inserire la longitudine del nodo effettivamente usato, riportata nel registro. | – |
| Gamma di frangimento | 0,55 | Rapporto fra Hs e fondale al frangimento, di norma 0,5-0,6. Usato solo se è indicato il fondale. | ISPRA 3.2.2.5 |
| Colonna tempo delle misure | DATA | Nome della colonna del tempo nel file delle misure. Proposto leggendo l'intestazione del file. Obbligatoria. | – |
| Colonna Hs delle misure | Hs | Nome della colonna dell'altezza significativa Hs (o Hm0) nel file delle misure. Proposto leggendo l'intestazione del file. Obbligatoria. | – |
| Colonna Tp delle misure | – | Nome della colonna del periodo di picco Tp nel file delle misure. Proposto leggendo l'intestazione del file. Vuoto = parametro assente: i controlli su di esso sono saltati. | – |
| Colonna Tm delle misure | – | Nome della colonna del periodo medio Tm nel file delle misure. Proposto leggendo l'intestazione del file. Vuoto = parametro assente: i controlli su di esso sono saltati. | – |
| Colonna direzione delle misure | – | Nome della colonna della direzione di provenienza nel file delle misure. Proposto leggendo l'intestazione del file. Vuoto = parametro assente: i controlli su di esso sono saltati. | – |
| Colonna tempo dell'hindcast | DATA | Nome della colonna del tempo nel file dell'hindcast. Proposto leggendo l'intestazione del file. Obbligatoria. | – |
| Colonna Hs dell'hindcast | Hs | Nome della colonna dell'altezza significativa Hs (o Hm0) nel file dell'hindcast. Proposto leggendo l'intestazione del file. Obbligatoria. | – |
| Colonna Tp dell'hindcast | Tp | Nome della colonna del periodo di picco Tp nel file dell'hindcast. Proposto leggendo l'intestazione del file. Vuoto = parametro assente: i controlli su di esso sono saltati. | – |
| Colonna Tm dell'hindcast | Tm | Nome della colonna del periodo medio Tm nel file dell'hindcast. Proposto leggendo l'intestazione del file. Vuoto = parametro assente: i controlli su di esso sono saltati. | – |
| Colonna direzione dell'hindcast | Dir | Nome della colonna della direzione di provenienza nel file dell'hindcast. Proposto leggendo l'intestazione del file. Vuoto = parametro assente: i controlli su di esso sono saltati. | – |

### Pagina Validazione

| Voce | Predefinito | Descrizione | Riferimento |
| --- | --- | --- | --- |
| Flag 1 - valore corretto | ammesso | Valori che hanno superato tutti i controlli. Normalmente sempre ammessi al livello 2. | ISPRA tab. 3.3 |
| Flag 2 - valore interpolato | ammesso | Singoli dati mancanti ricostruiti per interpolazione lineare (V8). Ammessi di default. | ISPRA tab. 3.3 |
| Flag 3 - valore dubbio | escluso | Candidati spike, incoerenze con il riferimento, orari non standard. Esclusi di default: ammetterli solo dopo averli verificati sulla serie (livello1_flaggato.csv, colonna qc_note). | ISPRA tab. 3.3 |
| Flag 5 - valore estremo ma corretto | ammesso | Mai assegnato in automatico: previsto per la revisione manuale dei dubbi. | ISPRA tab. 3.3 |
| Hs minima | 0,05 | V2: sotto questo valore il dato riceve il flag 8 (fuori range). | ISPRA 3.2.2.5 |
| Hs massima | 25,0 | V2: limite contro gli errori grossolani (flag 8). Tenerlo ben sopra l'estremo plausibile del sito: avvicinarlo alla Hs attesa taglierebbe le mareggiate da stimare. | ISPRA 3.2.2.5 |
| Tp minimo | 1,0 | V2: periodo di picco minimo; il flag 8 colpisce solo il Tp, non la Hs. | ISPRA 3.2.2.5 |
| Tp massimo | 25,0 | V2: periodo di picco massimo; il flag 8 colpisce solo il Tp, non la Hs. | ISPRA 3.2.2.5 |
| Tm minimo | 1,0 | V2: periodo medio minimo; il flag 8 colpisce solo il Tm, non la Hs. | ISPRA 3.2.2.5 |
| Tm massimo | 20,0 | V2: periodo medio massimo; il flag 8 colpisce solo il Tm, non la Hs. | ISPRA 3.2.2.5 |
| Soglia di boa a terra | 0,20 | V3: Hs sotto cui una boa è sospetta di essere ferma o a terra. Conta la persistenza, non il singolo valore. | RON 1.1.2 |
| Durata minima del tratto | 48 | V3: durata, misurata in tempo, oltre cui un tratto sotto soglia è sospetto. Senza riferimento e con calme estive lunghe conviene 72-96 h. | RON 1.1.2 |
| Calma secondo il riferimento | vuoto = automatico (Hs attesa alla boa) | V3: soglia assoluta sul riferimento per riconoscere una calma reale. Vuoto (consigliato) = si confronta la Hs attesa alla boa (modello x rapporto tipico misura/modello) con il doppio della soglia di boa a terra. | RON 1.1.2 |
| Valori uguali consecutivi | 4 | V4: numero di osservazioni identiche che indicano uno strumento bloccato (IOC: 3). Si applica a Hs e Tm, non a Tp e direzione, che sono discreti. | ISPRA 3.2.2.3 |
| Hs minima per il blocco | 0,30 | V4 si applica solo sopra questa Hs: in mare calmo una Hs arrotondata al centimetro resta ferma in modo normale. | ISPRA 3.2.2.3 |
| Salto minimo su Hs | 1,0 | V5 RON: scarto dal valore precedente e dal successivo, nello stesso verso, oltre cui il dato è un candidato spike. Deve superare anche lo scarto minimo relativo. | RON 1.1.4 |
| Salto minimo su Tp | 15,0 | V5 RON: come per Hs, sul periodo di picco. | RON 1.1.4 |
| Salto minimo su Tm | 10,0 | V5 RON: come per Hs, sul periodo medio. | RON 1.1.4 |
| Finestra della mediana mobile | 12 | V5: ampiezza in ore della mediana mobile con cui si riconoscono i punti isolati. I colmi di mareggiata hanno vicini elevati e non vengono segnalati. | ISPRA 3.2.2.1 |
| Soglia in deviazioni robuste | 3,5 | V5: quante deviazioni robuste (MAD della finestra) dalla mediana locale servono per un candidato spike. | ISPRA 3.2.2.1 |
| Scarto minimo relativo | 0,25 | V5: scarto minimo come frazione del livello locale. Sotto il 25% le oscillazioni sono variabilità di stima di Hs, non spike. | – |
| Ripidità massima | 0,0625 | V7: limite di 2*pi*Hs/(g*Tp^2), 0,0625 = 1/16. Oltre, la coppia Hs-Tp è dubbia (su una serie di modello solo il Tp). | RON 1.1.3 |
| Settore di terra: inizio | vuoto = nessun settore | V7: gradi da nord in senso orario. Le direzioni di provenienza nel settore diventano dubbie (solo la direzione, non la Hs). Vuoto = controllo non eseguito. | RON 1.1.3 |
| Settore di terra: fine | vuoto = nessun settore | V7: gradi da nord in senso orario; il settore può attraversare il nord (es. da 300 a 30). | RON 1.1.3 |
| Integra le lacune brevi | sì | V8: interpola linearmente i buchi brevi fra due dati validi (flag 2). Le lacune lunghe e i dati scartati non vengono mai sostituiti. | ISPRA 3.2.2.4 |
| Dati interpolabili al massimo | 1 | V8: numero massimo di dati consecutivi mancanti che si possono interpolare (RON: 1). | ISPRA 3.2.2.4 |
| Usa il riferimento | sì | Usa l'hindcast validato come riferimento per V3 (calma o guasto) e V9 (confronto). Consigliato. | ISPRA livello 2 |
| Mare formato secondo il riferimento | vuoto = automatico (75 percentile) | V9: Hs del riferimento oltre cui il mare è formato. Vuoto = 75 percentile del riferimento, dichiarato nel registro. | ISPRA livello 2 |
| Durata minima dell'incoerenza | 6 | V9: ore in cui la boa resta sotto la soglia di boa a terra mentre il riferimento indica mare formato, perché il tratto sia segnalato (flag 3). | ISPRA livello 2 |
| Tolleranza di appaiamento | vuoto = automatico (metà passo) | Minuti entro cui una misura si appaia al valore del riferimento. Vuoto = metà del passo del riferimento. | – |
| Completezza minima | 0,70 | Frazione dell'anno coperta da dato valido perché l'anno sia utilizzabile nella tabella di copertura. | ISPRA 3.2.1 |
| Stagione energetica | vuoto = automatico (6 mesi più energetici) | Mesi separati da virgola (es. 11,12,1,2,3,4). Vuoto = i sei mesi con Hs media più alta, ricavati dai dati: vale in entrambi gli emisferi. | – |

### Pagina Soglia

| Voce | Predefinito | Descrizione | Riferimento |
| --- | --- | --- | --- |
| Soglia u | vuoto = automatica (stabilità di xi) | Soglia POT in metri. Vuoto (consigliato) = scelta automatica sulla serie calibrata con il criterio di stabilità di xi, dichiarata nel registro. | – |
| Separazione fra mareggiate | 48 | Due superamenti più vicini di questo intervallo sono la stessa mareggiata e se ne tiene il colmo. Se il numero di colmi cambia molto fra 24 e 72 h, aumentarla. | – |
| Colmi all'anno: minimo | 2,0 | Limite inferiore raccomandato del tasso di colmi; fuori, il registro avvisa. | – |
| Colmi all'anno: massimo | 12,0 | Limite superiore raccomandato del tasso di colmi; fuori, il registro avvisa. | – |
| xi minimo atteso | -0,30 | Limite inferiore plausibile della forma della GPD per Hs; fuori, il registro avvisa. | – |
| xi massimo atteso | 0,20 | Limite superiore plausibile della forma della GPD per Hs; fuori, il registro avvisa. | – |
| Anni minimi | 5 | Sotto questa durata della serie il registro avverte che i tempi di ritorno lunghi sono poco vincolati. | – |

### Pagina Estremi

| Voce | Predefinito | Descrizione | Riferimento |
| --- | --- | --- | --- |
| Tempi di ritorno | 1; 2; 5; 10; 20; 50; 100; 200 | Anni separati da virgola. Valori più brevi dell'intervallo medio fra due colmi restano vuoti. | – |
| Calibrazione dell'hindcast | qmap | qmap = quantile mapping (consigliato); picchi = regressione sui colmi appaiati; lineare = regressione su tutte le coppie (solo per confronto: sottostima gli estremi); nessuna = serie più lunga senza calibrazione. | – |
| Quantile di partenza della coda | 0,95 | Quantile da cui si stima la pendenza della coda del quantile mapping oltre il massimo osservato. | – |
| Tolleranza di appaiamento | vuoto = automatico (metà passo) | Minuti per appaiare misura e hindcast nella calibrazione. Vuoto = metà del passo dell'hindcast. | – |
| Finestra per appaiare i colmi | 12 | Ore entro cui si cerca il colmo misurato corrispondente a ogni colmo dell'hindcast. | – |
| Soglia dei colmi appaiati | vuoto = automatico (95 percentile) | Metri. Vuoto = 95 percentile dell'hindcast nella sovrapposizione. | – |
| q_tail confrontati | 0,80; 0,90; 0,95 | Valori di q_tail ripetuti nella tabella di sensibilità dei livelli di ritorno. | – |
| Tempi di ritorno confrontati | 50; 100 | Tempi di ritorno riportati nella tabella di sensibilità alla calibrazione; l'ultimo è confrontato con l'intervallo bootstrap. | – |
| Ricampionamenti bootstrap | 1000 | Numero di repliche per gli intervalli di confidenza. | – |
| Livello di confidenza | 0,95 | Livello degli intervalli: 0,95 = 95%. | – |
| Seme casuale | 42 | Con lo stesso seme il bootstrap dà risultati identici. | – |

### Pagina Scarica ERA5

| Voce | Predefinito | Descrizione | Riferimento |
| --- | --- | --- | --- |
| Anno iniziale | 1990 | Primo anno da scaricare. Per stime a 100 anni servono 20-30 anni di hindcast. | – |
| Anno finale | anno in corso | Ultimo anno da scaricare: deve coprire tutto il periodo di misura, altrimenti calibrazione, V3 e V9 sono impossibili. | – |
| Cartella di destinazione | vuoto = cartella delle misure | Dove salvare i file scaricati e il CSV. Vuoto = cartella del file di misura. | – |
| Token Copernicus CDS | vuoto = file .cdsapirc | Token personale dalla pagina del profilo CDS. Facoltativo: vuoto = file .cdsapirc della cartella utente. Non viene mai salvato nella configurazione. | – |
| Semi-lato del riquadro | 0,5 | Gradi attorno al punto da scaricare. Il riquadro deve contenere almeno un nodo con dati d'onda: sulla terraferma sono vuoti. | – |

### Pulsanti e passi

| Voce | Predefinito | Descrizione | Riferimento |
| --- | --- | --- | --- |
| Valida i dati | – | Esegue i controlli V0-V9: prima l'hindcast, poi le misure con l'hindcast come riferimento. Scrive registro, grafico e livelli 0, 1 e 2 nella cartella delle misure. | ISPRA 3.2 |
| Esegui la diagnostica | – | Tabella di stabilità di xi e sigma* al variare della soglia, soglia suggerita e sensibilità alla separazione, sulla serie validata più lunga. | – |
| Esegui l'analisi | – | POT e GPD sulla serie calibrata: livelli di ritorno, intervalli bootstrap, controlli sulla calibrazione e tabella di sensibilità. | – |
| Scarica ERA5 | – | Scarica da Copernicus i trimestri mancanti e crea il CSV nel nodo con dati d'onda; al termine imposta file e colonne dell'hindcast. | – |
| Interrompi | – | Ferma il download alla fine del trimestre in corso; rilanciando si riprende da lì. | – |
| Script Python | – | Salva download_era5.py: lo stesso download come script, per chi usa Python. | – |
| Impostazioni avanzate | – | Apre le soglie di dettaglio di questo passo. Accanto è indicato quanti valori sono diversi dai predefiniti. | – |
| Colonne | – | Mostra e corregge le colonne proposte per ciascun file. | – |
| Ripristina predefiniti | – | Riporta tutte le voci di questa finestra ai valori predefiniti. | – |
| Apri config | – | Carica una configurazione salvata: file, colonne, metadati e tutte le soglie. | – |
| Salva config | – | Salva in un file JSON tutti i campi tranne il token, per ripetere un'analisi identica anche a distanza di mesi. | – |
| Guida | – | Apre questa guida. F1 la apre al paragrafo della voce sotto il mouse. | – |
| Apri cartella risultati | – | Apre la cartella in cui sono stati scritti i risultati. | – |
| Sfoglia | – | Sceglie il file dal disco; le colonne vengono proposte leggendo l'intestazione. | – |
| Passo 1 - Dati | – | File, colonne e metadati della stazione. | – |
| Passo 2 - Validazione | – | Controlli V0-V9 e flag ammessi al livello 2. | – |
| Passo 3 - Soglia | – | Scelta della soglia POT. Si attiva dopo la validazione. | – |
| Passo 4 - Estremi | – | Livelli di ritorno e incertezza. Si attiva dopo la validazione. | – |
| Scarica ERA5 | – | Facoltativo: hindcast di onde da Copernicus. | – |
