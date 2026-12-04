# Istruzioni di lavoro – AnalisiDatiMeteomariniTCH

Queste istruzioni valgono per chiunque lavori sulla repo, Claude compreso. Prevalgono sulle abitudini generiche; in caso di dubbio vale il dossier `docs/Dossier_Validazione_ISPRA_Estremi_Ondosi.md`.

## 1. Prima di iniziare

1. Leggere **per intero** il dossier: contesto, decisioni (sezione 3), stato (sezione 4), errori da non reintrodurre (sezione 5.2), prossimi passi (sezione 6).
2. Per il comportamento dell'interfaccia e dei controlli, consultare `docs/Guida_uso_Validazione_ISPRA_Estremi.md`.
3. Il prossimo lavoro si sceglie dalla sezione 6 del dossier, salvo diversa indicazione dell'utente.

## 2. Regole vincolanti sul software

- **Validità generale.** Nessun valore può essere tarato su un sito, un bacino o un emisfero. Ciò che dipende dal clima va ricavato dai dati; il resto va esposto nella GUI. Prima di introdurre un default, chiedersi se vale per un oceano australe con modello triorario.
- **Validazione prima dell'analisi.** Il livello 2 si ottiene solo dal livello 1; l'analisi resta bloccata finché la validazione non è eseguita.
- **Niente automatismi silenziosi.** Ogni valore ricavato dai dati va dichiarato nel registro o nel log, con il criterio usato.
- **Non reintrodurre** gli errori della sezione 5.2 del dossier.
- **Errori e limiti si dichiarano apertamente**, anche quando smentiscono una spiegazione già data.
- Le citazioni bibliografiche non tratte dai documenti del progetto vanno verificate prima di essere usate.

## 3. Ambiente di lavoro

- **Claude lavora solo in cloud.** Non usa il computer dell'utente (file, terminale, browser o desktop) salvo richiesta esplicita nella conversazione.
- I dati delle stazioni non stanno nella repo: l'utente li allega alla conversazione quando servono.
- Ambiente dell'utente: Windows, conda `geo_env`, VS Code. Il codice deve restare compatibile con Python ≥ 3.10 e pandas ≥ 2.0 (verificato anche con pandas 3).
- Download ERA5: lo esegue l'utente con il proprio token Copernicus CDS, dall'applicazione o con lo script; Claude non usa mai il token e controlla il CSV risultante.
- L'utente usa l'applicazione autonoma (Release su GitHub): una modifica arriva all'utente solo con una nuova versione unita su `main`.
- Dopo modifiche a dipendenze o import, verificare che il workflow `applicazione.yml` sia verde: l'autotest avvia l'eseguibile vero ed esegue validazione e analisi complete.

## 4. Struttura della repo

| Percorso | Contenuto |
| --- | --- |
| `main_gui.py`, `validazione_ispra.py`, `analisi_estremi.py`, `era5.py`, `aiuti.py` | i moduli; devono restare nella stessa cartella (la radice). `aiuti.py` è il catalogo delle descrizioni di ogni voce dell'interfaccia |
| `distribuzione/` | ricetta dell'applicazione autonoma (PyInstaller) e LEGGIMI per l'utente finale |
| `collaudo/` | collaudi automatici; `mock_tk.py` simula Tkinter |
| `docs/` | guida d'uso e dossier |
| `esempi/` | figure di esempio |
| `.github/workflows/collaudi.yml` | esegue i collaudi a ogni push e pull request |
| `.github/workflows/applicazione.yml` | costruisce e prova l'eseguibile Windows; su `main` pubblica la Release della versione |
| `CHANGELOG.md` | storia delle versioni |

## 5. Procedura per ogni modifica al codice

1. Lavorare su un branch `modifica/<argomento>`, mai direttamente su `main`.
2. Rilanciare i collaudi dalla cartella `collaudo`:
   - `python collaudo_sintetico.py`
   - `python collaudo_oceanico.py`
   - `python collaudo_era5.py` (richiede xarray e netCDF4)
   - `python collaudo_gui.py`
   - `python collaudo_siniscola.py <cartella dati>` quando l'utente fornisce i dati di Siniscola.
3. Ogni nuovo campo, pulsante o passo dell'interfaccia va descritto in `aiuti.py`, con il paragrafo della guida che lo spiega; poi `python aggiorna_appendice.py` rigenera l'appendice della guida. `collaudo_gui.py` fallisce se una voce non ha descrizione o se l'appendice non è allineata.
4. Se un risultato atteso cambia per una ragione voluta, aggiornare il collaudo **e** spiegare il motivo nel commit e nel CHANGELOG.
5. Aprire una pull request verso `main` con: cosa cambia, perché, esito dei collaudi, effetti sui risultati di Siniscola se noti.
6. Alla chiusura di una versione:
   - aggiornare `VERSIONE` in `main_gui.py` (determina il nome della Release) e `CHANGELOG.md`;
   - aggiornare gli MD5 in `README.md` e nella sezione 7 del dossier;
   - aggiornare le sezioni 4 e 6 del dossier e, se cambia il comportamento, la guida (che è anche la guida interna dell'applicazione);
   - aggiornare nel progetto Claude la guida e il dossier.

Documentazione e file di servizio possono andare direttamente su `main`.

**Protezione di `main` su GitHub.** È previsto il ruleset `protezione-main` (Settings → Rules → Rulesets), con stato *Active* e destinazione il branch predefinito. Le regole sono:
- divieto di cancellare `main` e di forzarne il push;
- pull request obbligatoria, con 0 approvazioni perché si lavora da soli, e unione *Squash*;
- controlli obbligatori `collaudi (ubuntu-latest)`, `collaudi (windows-latest)` e `costruzione`, senza obbligo di branch aggiornato;
- ruolo *Repository admin* nella lista di esenzione (bypass, *Always allow*), per pubblicare la documentazione direttamente.

Finché la repo resta privata su un account GitHub Free, il ruleset **non viene applicato**: GitHub lo applica solo con GitHub Pro o su una repo pubblica. Fino ad allora l'unica garanzia è rispettare questa procedura. Se si rinominano i job dei workflow, aggiornare i nomi dei controlli nel ruleset.

## 6. Convenzioni

- Lingua: italiano per codice, commenti, messaggi, documenti e commit.
- Nel codice Python apostrofo al posto delle lettere accentate (`e'`, `piu'`), come nei moduli esistenti. I testi di `aiuti.py` sono convertiti in lettere accentate quando vengono mostrati (`aiuti.accenta`).
- Separatore CSV `;` e decimale `,` per i file prodotti.
- Versioni numerate `maggiore.minore` (oggi 2.3; anteprime con lettera, es. `2.4a1`, pubblicate come pre-release): minore per correzioni e funzioni compatibili, maggiore se cambiano formati o flusso.
- Mai committare dati delle stazioni, chiavi CDS o output delle esecuzioni (vedi `.gitignore`).

## 7. Come comunicare con l'utente

- Quando serve una decisione, proporre **opzioni a scelta multipla complete**: ognuna dice cosa succede se scelta, con la raccomandata indicata per prima.
- Riportare i risultati con intervallo, soglia e metodo, non il solo valore centrale.
- Segnalare subito ciò che non si è potuto verificare.
