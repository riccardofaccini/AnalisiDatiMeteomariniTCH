# Registro delle versioni

## 2.4a2 – anteprima (fase 2 di 3 della nuova interfaccia)

Calcoli invariati: `validazione_ispra.py`, `analisi_estremi.py` ed `era5.py` identici alla 2.3.

- **Descrizioni al passaggio del mouse** su ogni campo, pulsante e passo: cos'è, valore predefinito, riferimento ISPRA/RON. Una sola aperta alla volta.
- **Icona ⓘ** accanto alle voci: apre la guida al paragrafo che le spiega.
- **F1**: guida al paragrafo della voce sotto il mouse, altrimenti a quello della pagina aperta.
- **Guida interna** (pulsante *Guida*): la guida d'uso dentro l'applicazione, con indice, ricerca con evidenziazione e tabelle adattate alla larghezza della finestra; ridimensionandola restano il paragrafo selezionato e la posizione di lettura.
- Nuovo catalogo `aiuti.py`, unica fonte dei testi: genera anche la nuova appendice **13. Riferimento dei campi** della guida (`collaudo/aggiorna_appendice.py`).
- Guida aggiornata alla nuova interfaccia (percorso a passi, pagine, impostazioni avanzate, colonne proposte, aiuti).
- `collaudo_gui.py` verifica che ogni voce abbia una descrizione collegata, che ogni paragrafo citato esista nella guida e che l'appendice sia allineata al catalogo; l'autotest dell'eseguibile apre la guida.

## 2.4a1 – anteprima (fase 1 di 3 della nuova interfaccia)

Calcoli invariati: `validazione_ispra.py`, `analisi_estremi.py` ed `era5.py` identici alla 2.3.

- Nuova finestra con percorso a passi a sinistra (Dati, Validazione, Soglia, Estremi, Scarica ERA5), ciascuno con il suo stato; Soglia ed Estremi si attivano dopo la validazione.
- A vista solo gli input essenziali; le soglie di dettaglio sono in finestre **Impostazioni avanzate...** per passo, con il numero di valori modificati rispetto ai predefiniti e il pulsante *Ripristina predefiniti*.
- Colonne dei file proposte leggendo l'intestazione (anche i nomi grezzi di ERA5); la proposta è scritta nel registro e si corregge con *Colonne...*.
- Riquadri di esito: sintesi della validazione, soglia suggerita, risultato degli estremi con intervallo, sensibilità alla calibrazione, metodo, avvisi e tabella dei livelli di ritorno.
- Tema in stile Windows 11 (sv-ttk); numeri con la virgola decimale nell'interfaccia.
- Nessun campo rimosso: le configurazioni salvate con la 2.3 si caricano. Nuovo `collaudo_gui.py`.
- Ancora da fare: descrizioni al passaggio del mouse, ⓘ/F1 e guida interna (fase 2); grafici nella finestra e rifiniture (fase 3). La guida d'uso descrive ancora la disposizione della 2.3.

## 2.3 – 8 ottobre 2026

Applicazione per Windows che non richiede Python, con download ERA5 integrato. Validazione e analisi invariate (`validazione_ispra.py` e `analisi_estremi.py` identici alla 2.1).

- Applicazione autonoma: cartella con `AnalisiMeteomarina.exe`, costruita su GitHub e pubblicata come Release a ogni nuova versione su `main`.
- Scheda 4: pulsante **Scarica ERA5** che scarica e converte l'hindcast senza Python, in background con pulsante **Interrompi**; al termine imposta file e colonne hindcast nella scheda 1 (il punto di griglia non viene cambiato: il nodo usato è dichiarato nel registro).
- Token CDS facoltativo nella scheda 4, in alternativa a `.cdsapirc`; non viene mai salvato nella configurazione.
- Cartella di destinazione del download selezionabile.
- Logica del download spostata nel nuovo modulo `era5.py`, usato sia dal pulsante sia dallo script generato da *Script ERA5* (stesso codice).
- Versione mostrata nel titolo della finestra; opzione `--autotest` usata per provare l'eseguibile.
- `collaudo_era5.py` esteso al pulsante, al passaggio del token e alla sua esclusione dalla configurazione.

## 2.2 – 8 ottobre 2026

Cambia solo lo script ERA5 generato dalla scheda 4; validazione e analisi sono invariate (`validazione_ispra.py` e `analisi_estremi.py` identici alla 2.1).

- Richieste conformi al CDS attuale: `download_format: unarchived`, istruzioni per `.cdsapirc` e `cdsapi>=0.7.7` in testa allo script.
- Gestione delle risposte compresse: se il CDS restituisce uno zip, i file netCDF vengono estratti e ricomposti.
- Scelta del nodo: il più vicino al punto richiesto fra quelli con dati d'onda; il nodo usato e la distanza sono stampati e salvati in `era5_hindcast_point_nodo.txt`.
- Lettura file per file, senza `open_mfdataset`: non serve più `dask`.
- Download interrotti ripresi senza file parziali; riepilogo di trimestri mancanti e interruzioni.
- Nuovo collaudo `collaudo/collaudo_era5.py` con un CDS simulato, eseguito anche su GitHub.

## 2.1 – 28 settembre 2026

- Eliminati tutti i valori legati a un sito: stagione energetica, soglie di calma e di mare formato, soglia POT, tolleranze e griglie diagnostiche sono ricavati dai dati.
- Hs massima ammessa portata da 12 a 25 m.
- Soglia POT automatica secondo il criterio di stabilità di ξ, in tre gradi dichiarati.
- Collaudo di generalità su un caso oceanico australe sintetico.

8 ottobre 2026 – prova in cloud senza modifiche al codice: collaudi sintetico e oceanico superati con pandas 3; finestra Tkinter reale aperta e usata su display virtuale. Repo impostata con istruzioni (`CLAUDE.md`) e collaudi automatici.

## 2

- Completezza come tempo coperto, con passo di campionamento locale.
- Quantile mapping con coda ancorata all'ultimo quantile (calibrazione monotona).
- Lacune interpolate solo dove manca ogni record.
- Flag per parametro, verifica dei tratti di boa a terra sul modello, controllo V9, sensibilità alla calibrazione.

## 1

- Prima architettura a tre moduli con validazione ISPRA/RON.
