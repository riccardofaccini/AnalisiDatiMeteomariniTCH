# Dossier – Validazione ISPRA/RON e analisi degli estremi di moto ondoso

| Voce | Valore |
| --- | --- |
| Redatto | 2 ottobre 2026 |
| Aggiornato | 9 ottobre 2026 – versioni 2.2 (script ERA5), 2.3 (applicazione autonoma), anteprime 2.4a1-2.4a2 (nuova interfaccia con aiuti) |
| Origine | conversazione su account `innovazione@technital.it`, all'interno di un progetto Claude con i documenti ISPRA/RON |
| Ambito | solo questa conversazione (gli altri lavori dello stesso progetto, come `mareggiate.py` e l'analisi Goda, sono esclusi) |
| Versione del software descritta | 2.3 stabile; 2.4a2 in anteprima (validazione e analisi invariate rispetto alla 2.1) |
| Utente | Innovazione (Technital) – ingegneria costiera |

## 0. Come usare questo dossier

Questo file sostituisce la conversazione originale, che non sarà più accessibile. Contiene il contesto, le decisioni con la loro motivazione, lo stato del lavoro, gli errori già commessi e corretti, i punti aperti e l'elenco dei file.

Per riprendere il lavoro in un nuovo account:

1. scaricare i file elencati nella sezione 7;
2. creare un progetto con i documenti della sezione 8;
3. aprire una conversazione nel progetto, allegare questo dossier e incollare il prompt dell'appendice B.

Quando nella conversazione originale due informazioni erano in conflitto, qui è riportata la più recente. Nessun conflitto riguardava una decisione.

## 1. Scopo e contesto

### Obiettivo

Un software Python con interfaccia Tkinter per:

1. **validare** serie ondametriche secondo le linee guida ISPRA e la metodologia della Rete Ondametrica Nazionale (RON), producendo i livelli di qualità 0, 1 e 2 con quality flag per ogni valore;
2. **stimare i livelli di ritorno** dell'altezza d'onda significativa Hs con il metodo POT e la distribuzione GPD;
3. **integrare un hindcast** (ERA5 da Copernicus) come riferimento per la validazione e, dopo calibrazione sulle misure, come serie lunga per gli estremi.

### Requisiti fondanti posti dall'utente

- **Validità generale.** Il software deve funzionare per qualsiasi sito. Nessun valore può essere tarato sul caso di studio.
- **Parametri esposti.** Tutto ciò che dipende dalle condizioni al contorno va inserito nella finestra di input, a meno che non sia calcolabile dai dati.
- **Validazione prima dell'analisi.** Prima di qualsiasi analisi va prodotto l'esito della validazione, seguendo passo passo le linee guida ISPRA.

### Caso di studio

Boa RON di **Siniscola** (costa orientale della Sardegna), coordinate di stazione usate nei collaudi 40,60 N / 9,80 E. Il nodo ERA5 usato è 40,88 N / 10,45 E. Questi valori sono dati del caso, non impostazioni del software.

### Ambiente dell'utente

Windows, ambiente conda `geo_env` (miniforge3), VS Code con Pylance. Cartella di lavoro `C:\Utn\PYTHON\PY VS test\<sottocartella>`, con i tre moduli nella sottocartella.

### Cronologia sintetica

| Fase | Cosa è successo | Esito |
| --- | --- | --- |
| 1 | L'utente fornisce uno script monofile POT/GPD con GUI e generatore ERA5; i risultati sono assurdi (u = 0, ξ = 2,6, Hs₁₀₀ = 6,68 m con Hs sub-centimetriche) | diagnosi: boa ferma fino ad aprile 2025, ERA5 fermo al 2024, nessuna sovrapposizione utile; più errori di codice |
| 2 | Prima riscrittura monofile con correzioni e avvisi | obsoleta |
| 3 | L'utente estende ERA5 al 2026: c'è sovrapposizione, ma la calibrazione risulta indifendibile (risposta bimodale fra largo e boa) | aggiunti controlli di affidabilità della calibrazione |
| 4 | Richiesta di generalità e di validazione ISPRA: architettura a tre moduli | versione 1 modulare |
| 5 | Supporto ambiente (avvisi Pylance, file in sottocartella) e spiegazione del grafico di validazione | la spiegazione conteneva un errore, corretto in fase 6 |
| 6 | Revisione metodologica completa | versione 2 e guida d'uso |
| 7 | Verifica che nessun valore sia tarato su Siniscola; collaudo su un caso sintetico opposto | versione 2.1, stato attuale |
| 8 | Nuovo account: prova in cloud della finestra Tkinter reale e dei collaudi, con le librerie più recenti | superata; codice invariato |
| 9 | Repo GitHub `riccardofaccini/AnalisiDatiMeteomariniTCH` impostata con `CLAUDE.md` e collaudi automatici; script ERA5 adeguato al CDS attuale | versione 2.2 |
| 10 | L'utente chiede un'applicazione lanciabile senza Python: cartella con .exe costruita su GitHub, download ERA5 dentro l'app, Release a ogni versione | versione 2.3 |
| 11 | L'utente chiede un'interfaccia più intuitiva (input essenziali a vista, dettagli in finestre dedicate) e una guida di ogni comando. Piano in tre fasi approvato su bozza: fase 1 struttura, fase 2 aiuti, fase 3 estetica e grafici | anteprime 2.4a1 e 2.4a2 |

## 2. Architettura del software

### Moduli

| File | Ruolo | Righe |
| --- | --- | --- |
| `main_gui.py` | interfaccia a quattro schede, grafici, configurazione JSON, generatore di `download_era5.py` | 715 |
| `validazione_ispra.py` | controlli V0-V9, flag ESEAS per parametro, livelli 0-1-2, copertura e statistiche | 965 |
| `analisi_estremi.py` | calibrazione, declustering, GPD, livelli di ritorno, bootstrap, diagnostica e sensibilità | 647 |
| `era5.py` (dalla 2.3) | download ERA5 e conversione in CSV nel nodo con dati d'onda; usato dal pulsante e dallo script | 211 |
| `aiuti.py` (dalla 2.4) | catalogo delle descrizioni di ogni voce dell'interfaccia: passaggio del mouse, F1, appendice della guida | ~400 |

I due moduli di calcolo non dipendono dall'interfaccia e si possono usare da script.

### Flusso obbligato

1. **Valida dati.** Prima l'hindcast, come serie di tipo "modello"; poi le misure, usando il livello 2 dell'hindcast come riferimento per V3 e V9.
2. **Diagnostica soglia.** Tabella di stabilità, soglia suggerita, sensibilità alla separazione.
3. **Analisi estremi.** Abilitata solo dopo il passo 1.

### Sequenza dei controlli

V0 metadati → V1 formattazione → V3 boa a terra → V2 range fisico → V4 blocco → V5 spike → V6 misure ripetute → V7 tabelle a doppia entrata → V9 confronto col riferimento → V8 lacune → copertura.

L'ordine segue la sequenza RON 1.1.1-1.1.5, con V3 prima di V2. V9 e V8 stanno in coda perché il livello 2 ISPRA richiede prima il livello 1.

### Interfaccia

Dalla 2.4 la finestra ha un **percorso a passi** a sinistra, ciascuno con il suo stato (da fare, fatto, avvisi, errore); Soglia ed Estremi si attivano dopo la validazione. Ogni pagina mostra solo gli input essenziali; le soglie di dettaglio sono nelle finestre **Impostazioni avanzate...** con il conteggio dei valori modificati. I nomi interni dei campi sono quelli della 2.3, quindi collaudi e configurazioni salvate restano validi.

- **Dati:** file, colonne proposte leggendo i file (*Colonne...*), stazione, operatore, tipo serie, coordinate, fondale, nodo hindcast. Avanzate: γ.
- **Validazione:** flag ammessi al livello 2 ed esito. Avanzate: soglie V2-V9 e copertura.
- **Soglia:** soglia u e separazione, diagnostica. Avanzate: limiti di plausibilità.
- **Estremi:** tempi di ritorno, metodo di calibrazione, risultato e livelli di ritorno. Avanzate: calibrazione, sensibilità, incertezza.
- **Scarica ERA5:** anni, cartella, token. Avanzate: semi-lato del riquadro.

Aiuti (2.4a2): descrizione al passaggio del mouse su ogni voce, icona ⓘ e F1 che aprono la guida al paragrafo giusto, guida interna con indice e ricerca. I testi stanno in `aiuti.py`, da cui si genera anche l'appendice della guida.

## 3. Decisioni prese

| # | Decisione | Motivazione |
| --- | --- | --- |
| D1 | Struttura ISPRA (livelli, flag, principi) con test RON per le onde | le linee guida ISPRA del progetto riguardano i mareografi; la RON fornisce i test ondametrici |
| D2 | Il livello 0 non si modifica mai; copia salvata per le misure | prescrizione ISPRA: la validazione deve poter essere rifatta |
| D3 | Flag per parametro (`qc_flag` su Hs, `qc_tp`, `qc_tm`, `qc_dir`) | un'anomalia di direzione non deve escludere la Hs; la RON recuperava le direzioni ruotandole di 180° |
| D4 | Fra i flag che escludono il dato (4, 7, 8, 9) vale il primo assegnato; le note elencano tutte le cause | la causa registrata è quella individuata per prima nella sequenza |
| D5 | I candidati spike ricevono il flag 3 e sono esclusi di default, ma ammissibili dall'operatore | la linea guida prescrive il giudizio soggettivo prima della rimozione |
| D6 | Interpolazione solo di un singolo dato mancante, solo fra due valori validi, mai sopra un record esistente | regola RON; interpolare sopra un dubbio equivale a correggerlo d'ufficio |
| D7 | Passo di campionamento locale (mediana mobile delle differenze) per durate, lacune e copertura | le serie cambiano frequenza di acquisizione (Siniscola: oraria, poi semioraria) |
| D8 | Completezza come tempo coperto su tempo di calendario, con copertura della stagione energetica | un conteggio di record dipende dal passo; gli estremi vengono dalla stagione energetica |
| D9 | V3 verificato sul riferimento con la Hs attesa alla boa (modello × rapporto tipico misura/modello) | una soglia sul clima del modello sbaglia negli oceani |
| D10 | V4 su Hs e Tm, non su Tp e direzione | Tp spettrale è discreto e resta costante per ore |
| D11 | V5 non si applica alle serie di modello; sul modello la ripidità rende dubbio solo il Tp | un modello non ha errori di sensore; Hs è la grandezza più robusta |
| D12 | Spike mediana mobile con scala locale MAD, criterio di isolamento e scarto minimo del 25% del livello locale | evitare di scartare i colmi di mareggiata e il rumore di stima |
| D13 | Calibrazione predefinita: quantile mapping con coda lineare ancorata all'ultimo quantile | la regressione su tutte le coppie sottostima gli estremi; l'ancoraggio garantisce continuità e monotonia |
| D14 | Bootstrap con numero di colmi poissoniano; tabella di sensibilità dei livelli di ritorno alla calibrazione | propagare l'incertezza su λ; rendere visibile l'incertezza di metodo che il bootstrap non vede |
| D15 | Soglia POT automatica: la più bassa con ξ coerente con tutte le soglie superiori, in tre gradi dichiarati | è la definizione di stabilità; la scelta non deve mai essere silenziosa |
| D16 | Ogni parametro dipendente dal clima è ricavato dai dati; una casella compilata prevale sull'automatico | requisito di validità generale |
| D17 | Hs massima ammessa 25 m | limite fisico globale; 12 m avrebbe scartato mareggiate oceaniche reali |
| D18 | Gli avvisi usano soglie relative o probabilistiche, non valori in metri | le soglie assolute dipendono dalla scala del sito |

## 4. Stato attuale

### Versione e collaudi

La versione 2.1 è collaudata su tre casi, tutti superati. Gli script della cartella `collaudo` li ripetono automaticamente.

| Collaudo | Verifica |
| --- | --- |
| sintetico | singoli test V4, V5, V7 e V8 con Tp, Tm e direzione |
| Siniscola | regressione sui dati reali, con tutti i campi automatici |
| oceanico australe sintetico | generalità: mareggiate fino a 22 m, inverno a luglio, modello triorario, formati diversi |

### Prova in cloud dell'8 ottobre 2026

Eseguita su Linux, senza usare il PC dell'utente. I tre moduli ricostruiti dal progetto hanno gli MD5 della sezione 7: il codice è quello della 2.1, invariato.

| Prova | Ambiente | Esito |
| --- | --- | --- |
| `collaudo_sintetico.py` | Python 3.13, pandas 3.0.5, numpy 2.5.3, scipy 1.18.1, matplotlib 3.11.2 | 6 controlli su 6 superati |
| `collaudo_oceanico.py` | idem | 7 controlli su 7 superati; Hs₁₀₀ = 28,78 m (atteso circa 28,4) |
| finestra Tkinter reale | Python 3.12, Tk 8.6, pandas 3.0.6, display virtuale Xvfb | le quattro schede si aprono; compilazione dei campi, Valida dati, Diagnostica soglia e Analisi estremi completati senza errori; i pulsanti 2 e 3 passano da disabilitati ad abilitati solo dopo la validazione; livelli di ritorno identici al collaudo con widget simulati |
| `collaudo_siniscola.py` | – | non eseguito: i file dati dell'utente non erano disponibili in cloud |

### Versione 2.2 dell'8 ottobre 2026

Modificato solo il generatore di `download_era5.py` in `main_gui.py` (dettagli nel `CHANGELOG.md` della repo). Motivi: il CDS attuale può restituire uno zip anche chiedendo netCDF; `open_mfdataset` richiedeva `dask`, non elencato fra i requisiti; la selezione `nearest` poteva cadere su un nodo di terraferma privo di dati d'onda; un download interrotto lasciava un file parziale che veniva poi saltato. Il nuovo `collaudo_era5.py` lo verifica con un CDS simulato; i collaudi sintetico e oceanico danno gli stessi risultati della 2.1. **Il download reale da Copernicus non è ancora stato eseguito.**

### Versione 2.3 dell'8 ottobre 2026

Applicazione autonoma per Windows (cartella con `AnalisiMeteomarina.exe`, PyInstaller), costruita dal workflow `applicazione.yml` e pubblicata come Release a ogni nuova versione su `main`. La scheda 4 scarica ERA5 senza Python (pulsante *Scarica ERA5*, in background, con *Interrompi*; token facoltativo mai salvato). Prove: `collaudo_era5.py` 18/18, sintetico e oceanico invariati; finestra reale con download in background su display virtuale; eseguibile costruito su Linux con `--autotest` superato, compreso il caso oceanico completo dentro l'eseguibile (Hs₁₀₀ = 28,78 m, identico al collaudo). Su Windows lo stesso autotest gira a ogni costruzione su GitHub. **Non provati:** il download reale da Copernicus e l'avvio dell'exe sul PC dell'utente (SmartScreen e antivirus aziendale).

### Anteprime 2.4a1 e 2.4a2 dell'8-9 ottobre 2026

Nuova interfaccia (fase 1, PR #3, pubblicata come pre-release v2.4a1) e aiuti (fase 2). Calcoli invariati: MD5 di `validazione_ispra.py`, `analisi_estremi.py`, `era5.py` uguali alla 2.3. Prove: `collaudo_gui.py` (campi 2.3 presenti, impostazioni avanzate, colonne, configurazione 2.3, descrizione per ogni voce, paragrafi della guida esistenti, appendice allineata), collaudi sintetico, oceanico ed ERA5 invariati; finestra reale con tema su display virtuale per l'intero flusso e per descrizioni, F1, ⓘ e ricerca nella guida; eseguibile con `--autotest` (guida interna con 64 paragrafi, 95 voci descritte, Hs₁₀₀ oceanico 28,78 m). **Non provato:** l'aspetto su Windows con Segoe UI e scala dello schermo dell'utente.

**Restano da provare a mano sul PC Windows:** l'aspetto della finestra con i caratteri Segoe UI e Consolas, i pulsanti *Sfoglia…*, *Carica config* e *Salva config* (aprono dialoghi di sistema, non automatizzabili su display virtuale), la comparsa delle figure con `plt.show()` e il collaudo su Siniscola.

### Risultati correnti su Siniscola

| Voce | Valore |
| --- | --- |
| record letti | 19.789 |
| record validi su Hs | 16.151 (81,6%) |
| fermo strumento (V3) | 13/11/2024 → 11/04/2025, 3.579 h; modello a 0,90 m, Hs attesa 0,77 m → guasto (3.504 record, flag 4) |
| bonaccia reale (V3) | 19/06 → 22/06/2026, 66 h; modello a 0,15 m, attesa 0,13 m → mantenuta |
| spike dubbi (V5) | 15 su 238 punti oltre 3,5 σ |
| blocchi (V4) | 18 blocchi, 75 record |
| confronto con ERA5 (V9) | r = 0,777, errore medio −0,12 m, rapporto delle mediane 0,88 |
| stagione energetica | novembre-aprile (ricavata dai dati) |
| Hs massima validata | 5,49 m |
| durata della serie di analisi | circa 36,6 anni (ERA5 calibrato prima dell'11/04/2025, misure dopo) |
| soglia automatica | 3,14 m, criterio di stabilità; λ = 4,95 colmi/anno; ξ = −0,161; σ = 1,0015 |
| giunzione del quantile mapping | 3,32 m (la soglia vi cade sotto: avviso emesso) |
| colmi appaiati | n = 19, R² = 0,17, 13 attenuati e 6 no |
| **Hs₁₀₀** | **7,07 m, intervallo al 95% fra 6,09 e 7,90 m** |
| sensibilità alla calibrazione su Hs₁₀₀ | da 5,79 a 7,32 m: escursione 1,53 m, contro un intervallo bootstrap di 1,80 m |

Il risultato è **provvisorio**. La relazione fra largo e boa dipende dalla direzione, e una calibrazione scalare non la rappresenta.

### Risultati superati (solo per tracciabilità)

Nella conversazione Hs₁₀₀ è cambiato più volte con l'evolvere del codice: 6,68 m (script originale), 7,23 m (ERA5 non calibrato), 5,77 m (prima calibrazione), 7,50 m (versione 2 con u = 3,65), 7,07 m (versione 2.1). Vale solo l'ultimo.

## 5. Regole e learnings

### 5.1 Regole di lavoro

- Nessun valore predefinito può contenere ipotesi su un sito, un bacino o un emisfero. Prima di introdurre un default, chiedersi se vale per un oceano australe con modello triorario.
- Dopo ogni modifica al codice vanno rilanciati i tre collaudi.
- Un automatismo non deve mai scegliere in silenzio: deve dichiarare nel registro o nel log il valore ricavato e il criterio usato.
- Gli errori del codice vanno dichiarati apertamente, anche quando invalidano una spiegazione già data.
- Le citazioni bibliografiche non tratte dai documenti del progetto erano riportate a memoria: vanno verificate.

### 5.2 Errori trovati e corretti (da non reintrodurre)

| Errore | Effetto osservato | Correzione |
| --- | --- | --- |
| Tempo di ritorno empirico calcolato come (anni+1)/(i/λ·anni) | punti empirici a Tr ≈ 0,03 anni | Weibull: Tr = (N+1)/(λ·i) |
| Durata calcolata come intervallo fra primo e ultimo record | λ e Tr falsati in presenza di lacune | durata effettiva in tempo coperto |
| Calibrazione OLS su tutte le coppie | estremi sottostimati | quantile mapping |
| Completezza in record con passo unico semiorario | 2025 al 49,8% invece del 72% | tempo coperto con passo locale |
| Retta di coda del quantile mapping non ancorata | gradino di −0,26 m: calibrazione non monotona | retta ancorata all'ultimo quantile |
| V8 interpolava sopra record dubbi | uno spike veniva sostituito ed entrava nel livello 2 | lacune solo dove manca ogni record |
| V3 con durata in numero di campioni | "24 h" valevano 12 o 48 h col passo misto | durata in tempo |
| V3 senza verifica sul modello | bonaccia estiva scartata come guasto | verifica sul riferimento |
| V3 con soglia di calma sul 25° percentile del modello | nel caso oceanico un fermo (0,02 m con 2,1 m di mare) classificato come calma | Hs attesa alla boa |
| V5 con sigma globale | colmi da 5,49 m scartati come spike | scala locale MAD e isolamento |
| V5 senza scarto minimo | oscillazioni di pochi centimetri segnalate (90 candidati invece di 15) | scarto minimo del 25% |
| V6 eseguito con la sola Hs | 69% dei record segnalati come ripetuti | richiede almeno tre parametri |
| V4 applicato a Tp | Tp spettrali costanti segnalati come blocco | escluso Tp e direzione |
| Gerarchia dei flag | gli zeri del fermo attribuiti a "fuori range" invece che a "boa a terra" | fra flag esclusivi vale il primo |
| Flag per record | una direzione da terra avrebbe escluso la Hs | flag per parametro |
| Soglia automatica sul tratto di ξ più piatto | Siniscola: u = 2,21 m in una zona distorta dalla calibrazione | criterio di coerenza con le soglie superiori |
| Soglia automatica senza gradi | caso oceanico: Hs₁₀₀ = 141 m da una soglia instabile scelta in silenzio | tre gradi dichiarati |
| Regola fissa sulla provenienza dei colmi | falso allarme con 2 colmi su 10 da un tratto del 10% | test binomiale |
| λT < 1 ammesso | livelli di ritorno sotto la soglia | valore vuoto |
| Limite di frangimento applicato anche al modello | la Hs al largo poteva essere tagliata | solo alla boa |
| Default legati al sito (coordinate ERA5, u = 3 m, Hs max 12 m, inverno ottobre-marzo, soglie in metri) | software non generale | ricavati dai dati |

### 5.3 Fatti sui dati di Siniscola

- File `SINISCOLA_OK.csv`: colonne `DATA;Hs`, separatore `;`, decimale `,`, date `gg/mm/aaaa hh:mm`, dal 13/11/2024 al 01/08/2026.
- La boa è stata ferma dal 13/11/2024 all'11/04/2025: zeri con rumore fino a 0,19 m.
- Il campionamento è orario nel 2025 e semiorario nel 2026.
- Due mareggiate (19-21/01/2026 e 31/03-02/04/2026) sono rimaste circa un giorno sopra 4 m. Producono una gobba reale nella coda dell'istogramma, non un errore.
- File `era5_hindcast_point.csv`: colonne `DATA;Hs`, ISO, orario, dal 01/01/1990 al 06/09/2026, 321.542 record senza lacune, Hs massima 7,36 m.
- La correlazione oraria fra boa ed ERA5 è buona (r ≈ 0,78), ma la risposta ai colmi è bimodale: attenuazione a circa metà per la maggioranza delle mareggiate, nessuna attenuazione per le altre. È il segno della direzione di provenienza (settori esposti contro settori riparati).

### 5.4 Note metodologiche

- **Fonti.** Le linee guida ISPRA del progetto sono per i mareografi. Gli adattamenti al moto ondoso sono scelte del software, dichiarate: blocco solo sopra 0,30 m; spline sostituita da mediana mobile robusta.
- **Giunzione del quantile mapping.** Sopra la giunzione la coda calibrata è una trasformazione lineare dell'hindcast e ne eredita ξ. Una soglia POT sotto la giunzione mescola due trasformazioni e produce salti di ξ che sono artefatti.
- **Diagnostica di soglia.** Va valutata sulla serie calibrata, non sull'hindcast grezzo. Per questo, con la casella vuota, l'analisi sceglie la soglia da sé dopo la calibrazione.
- **Durata del test boa a terra.** Senza riferimento V3 non distingue guasto e calma. Nei bacini con calme estive lunghe conviene alzare la durata a 72-96 h.

### 5.5 Note di ambiente

- Gli avvisi Pylance su `str`, `len`, `Exception` "not defined" dipendono dalla configurazione di VS Code, non dal codice. Le cause possibili sono un file che maschera la libreria standard, due estensioni Pylance attive (l'owner "Pylance2" lo suggeriva), un interprete non valido o un `typeshedPaths` errato.
- I tre moduli devono stare nella stessa cartella. Si lanciano dalla sottocartella oppure con il percorso: `python ".\sottocartella\main_gui.py"`.
- Gli output vengono scritti nella cartella del file di misura selezionato.
- Il codice 2.1 gira senza modifiche anche con pandas 3 e numpy 2.5 (prova dell'8 ottobre 2026).
- Per lo script ERA5 servono `cdsapi>=0.7.7`, `xarray`, `netCDF4` e il file `.cdsapirc` nella cartella utente (`url: https://cds.climate.copernicus.eu/api`, `key:` token personale).

## 6. Aperti e prossimi passi

In ordine di priorità consigliata:

0. **Fase 3 della nuova interfaccia** (in corso): grafici dentro la finestra al posto delle finestre separate, icona dell'applicazione, rifiniture; poi versione 2.4 stabile.
1. **Collaudo della finestra Tkinter reale su Windows.** In cloud la finestra si apre e i tre pulsanti funzionano (sezione 4); restano da verificare a mano i dialoghi *Sfoglia*, *Carica/Salva config*, `plt.show()` e il collaudo su Siniscola.
2. **Riscaricare ERA5 con la direzione.** Il generatore estrae `Hs`, `Dir`, `Tm`, `Tp`, ma il CSV in uso contiene solo `Hs`. La direzione è il prerequisito del punto 3 e attiva V6 e V7 sull'hindcast. Dalla 2.3 si scarica con il pulsante *Scarica ERA5* dell'applicazione (nodo richiesto 40,88 N / 10,45 E, 1990-2026), con il token CDS dell'utente; poi va controllato il CSV e verificato quale nodo è stato effettivamente usato.
3. **Calibrazione per settore direzionale.** È il miglioramento più rilevante per Siniscola.
4. **Fuso orario delle misure ISPRA** (UTC o ora locale), da accertare: incide su calibrazione e V9.
5. **Revisione record per record dei flag 3**, con riclassificazione in 1, 4 o 5 e decisioni nel registro.
6. **Esporre in GUI `fattore_calma`** (oggi 2,0, solo nel codice). Valutare anche `gap_max_giorni` e le ampiezze delle classi delle tabelle a doppia entrata.
7. **Limite di ripidità dipendente da Tp**, in sostituzione dell'unico 1/16.
8. **Test di omogeneità** per cambi di strumento o posizione (flag 6).
9. **Incertezza della calibrazione per ricampionamento** dei colmi appaiati, da combinare con il bootstrap.
10. **Confronto con il metodo dei massimi annui** come verifica indipendente.
11. **Verifica delle citazioni bibliografiche** della guida: Coles 2001 e fonti IOC, ESEAS, EuroGOOS, Raicich.

## 7. File

### Da scaricare (ultima versione valida)

| File | Versione | MD5 | Ruolo |
| --- | --- | --- | --- |
| `main_gui.py` | 2.3 | `2cf773cd01ef54f336bd70910128564a` | interfaccia |
| `era5.py` | 2.3 | `21679e4a6251353903c1d8d243b02191` | download ERA5 |
| `aiuti.py` | 2.4a2 | `31613323746c7012525d49fe383ca110` | descrizioni delle voci |
| `AnalisiMeteomarina_<versione>_windows.zip` | 2.3 (2.4a2 anteprima) | – | applicazione autonoma, dalla pagina Releases della repo |
| `validazione_ispra.py` | 2.1 | `dfc0e47ac35c3bf6ab07ad6d260d32c4` | validazione |
| `analisi_estremi.py` | 2.1 | `6a5a9f8857b262f70db7277923396a7c` | statistica |
| `Guida_uso_Validazione_ISPRA_Estremi.md` | rev. 25 del Claude Doc | – | guida d'uso completa |
| `Dossier_Validazione_ISPRA_Estremi_Ondosi.md` | questo file | – | contesto e stato |
| `collaudo/` (8 file) | 2.2 | – | collaudi automatici di regressione, generalità e script ERA5 |
| `validazione_grafico.png`, `analisi_estremi.png` | run 2.1 su Siniscola | – | esempi di output, rigenerabili |

La cartella `collaudo` contiene `LEGGIMI.md`, `_comune.py`, `mock_tk.py`, `collaudo_sintetico.py`, `collaudo_siniscola.py`, `collaudo_oceanico.py`, `collaudo_era5.py` e `genera_caso_oceanico.py`. Va posta accanto ai tre moduli.

Tutti i file sono nella repo GitHub `riccardofaccini/AnalisiDatiMeteomariniTCH`, che è la fonte di riferimento; le istruzioni di lavoro sono in `CLAUDE.md`.

La guida esisteva anche come Claude Doc nell'account che verrà chiuso: il file .md ne è la copia completa. Il diagramma del flusso, che nel Doc era un widget, è ricostruito come testo.

### Obsoleti, da non usare

- `analisi_estremi_pot_gpd.py`: prima riscrittura monofile.
- I vecchi `report_analisi.txt` e `livelli_di_ritorno.csv` della stessa versione.
- Lo script originale dell'utente e lo script ERA5 incollato in chat, con chunk trimestrali e anni 2007-2024: sostituiti dal generatore della scheda 4.

### Dati dell'utente (già in suo possesso)

- `SINISCOLA_OK.csv`.
- `era5_hindcast_point.csv` nella versione estesa al 06/09/2026.
- `Guida_introduttiva_a_Python.pdf`: caricato ma mai usato.

### Prodotti a ogni esecuzione (non vanno conservati come sorgenti)

- **Validazione:** `validazione_misure_*` e `validazione_hindcast_*` (registro, livelli 1 e 2, copia del livello 0 per le misure, copertura, statistiche mensili, tratti di boa a terra, tabelle a doppia entrata) e `validazione_grafico.png`.
- **Diagnostica e analisi:** `diagnostica_soglia.csv`, `livelli_di_ritorno.csv`, `colmi_POT.csv`, `sensibilita_calibrazione.csv`, `report_analisi.txt`, `analisi_estremi.png`.
- **Script ERA5:** `download_era5.py`.

## 8. Collegamento a un progetto

La conversazione apparteneva a un progetto. Consiglio di ricreare nel nuovo account un progetto dedicato, per esempio "Analisi ondametrica – validazione ed estremi", con questa conoscenza di progetto:

- `ISPRA_Linee_guida_Validazione_dati_meteo.pdf`;
- `capitolo1.pdf` (metodologia RON 1.1.1-1.1.5 e dati eliminati per stazione);
- `picone.pdf` (dati mancanti RON);
- questo dossier;
- la guida d'uso;
- i tre moduli .py.

Se nello stesso progetto confluiranno anche i lavori delle altre conversazioni (`mareggiate.py`, metodo Goda), andranno documentati con dossier propri.

## Appendice A – Parametri

"Auto" indica un valore ricavato dai dati quando la casella è vuota. Una casella compilata prevale sempre.

### Validazione (`ParametriValidazione`)

| Parametro nel codice | Predefinito | Regola o significato |
| --- | --- | --- |
| `stazione`, `operatore` | vuoti | tracciabilità; V0 avvisa se mancano |
| `tipo_serie` | `strumento` | `modello` salta V3, V4, V5 |
| `lat`, `lon` | vuoti | V0 avvisa se mancano |
| `profondita_m` | vuoto | se presente, Hs max = γ × h |
| `gamma_frangimento` | 0,55 | rapporto Hs/fondale al frangimento |
| `hs_min`, `hs_max` | 0,05 / 25,0 m | V2 |
| `tp_min`, `tp_max` | 1 / 25 s | V2 |
| `tm_min`, `tm_max` | 1 / 20 s | V2 |
| `soglia_boa_terra` | 0,20 m | V3 (RON) |
| `durata_boa_terra_h` | 48 h | V3, misurata in tempo |
| `fattore_calma` | 2,0 | V3: calma se Hs attesa < 2 × 0,20 m (solo nel codice) |
| `hs_calma_rif` | auto | se impostato, soglia assoluta sul riferimento al posto della Hs attesa |
| `n_costanti_blocco` | 4 | V4 |
| `blocco_hs_min` | 0,30 m | V4 applicato solo sopra |
| `spike_hs`, `spike_tp`, `spike_tm` | 1,0 m / 15 s / 10 s | V5 RON, con minimo del 25% del livello locale |
| `finestra_mobile_h` | 12 h | V5 mediana mobile |
| `n_sigma_mobile` | 3,5 | V5 |
| `scarto_min_rel` | 0,25 | V5, frazione della mediana locale |
| `ripidita_max` | 0,0625 | V7, 1/16 |
| `settore_terra_da`, `settore_terra_a` | vuoti | V7, gradi N in senso orario |
| `classe_hs`, `classe_dir`, `classe_t` | 0,5 m / 22,5° / 1 s | classi delle tabelle (solo nel codice) |
| `integra_lacune`, `n_max_interp` | sì / 1 | V8 |
| `usa_riferimento` | sì | V3 e V9 |
| `hs_rif_min` | auto | V9: 75° percentile del riferimento |
| `durata_rif_h` | 6 h | V9 |
| `tolleranza_rif_min` | auto | metà del passo del riferimento |
| `completezza_min_anno` | 0,70 | anno utilizzabile |
| `mesi_invernali` | auto | i sei mesi con Hs media più alta |
| `flag_validi` | 1, 2, 5 | flag ammessi al livello 2 |

### Analisi (`ParametriAnalisi`)

| Parametro nel codice | Predefinito | Regola o significato |
| --- | --- | --- |
| `soglia_u` | auto | criterio di stabilità sulla serie calibrata, in tre gradi |
| `separazione_h` | 48 h | indipendenza dei colmi; la diagnostica mostra 24-96 h |
| `metodo_calibrazione` | `qmap` | anche `lineare`, `picchi`, `nessuna` |
| `q_tail` | 0,95 | quantile da cui si stima la pendenza della coda |
| `tolleranza_merge_min` | auto | metà del passo dell'hindcast |
| `finestra_picchi_h` | 12 h | appaiamento dei colmi |
| `u_calibrazione` | auto | 95° percentile dell'hindcast nella sovrapposizione |
| `tempi_ritorno` | 1, 2, 5, 10, 20, 50, 100, 200 | anni |
| `n_bootstrap`, `livello_confidenza`, `seme` | 1000 / 0,95 / 42 | incertezza |
| `lambda_min`, `lambda_max` | 2 / 12 | intervallo di tasso raccomandato |
| `xi_min_atteso`, `xi_max_atteso` | −0,3 / 0,2 | plausibilità per Hs |
| `anni_min` | 5 | sotto: avviso sull'estrapolazione |
| `q_tail_sensibilita`, `tr_sensibilita` | 0,80, 0,90, 0,95 / 50, 100 | tabella di sensibilità |
| `gap_max_giorni` | 1 | per la durata effettiva (solo nel codice) |

## Appendice B – Prompt di ripartenza

Da incollare nella prima conversazione del nuovo account, allegando questo dossier, la guida e i tre moduli:

> Riprendo un progetto di cui allego il dossier completo (`Dossier_Validazione_ISPRA_Estremi_Ondosi.md`), la guida d'uso e i tre moduli Python della versione 2.1 (`main_gui.py`, `validazione_ispra.py`, `analisi_estremi.py`). Il software valida serie ondametriche secondo ISPRA/RON e stima i livelli di ritorno di Hs con POT/GPD, con hindcast ERA5 calibrato. Leggi il dossier per intero prima di proporre modifiche.
>
> Regole vincolanti:
> - nessun valore può essere tarato su un sito: ciò che dipende dal clima va ricavato dai dati, il resto va esposto in GUI;
> - la validazione precede sempre l'analisi;
> - non reintrodurre gli errori della sezione 5.2;
> - dopo ogni modifica rilancia i collaudi della cartella `collaudo`;
> - dichiara apertamente errori e limiti.
>
> Il prossimo passo è [scegliere dalla sezione 6].
