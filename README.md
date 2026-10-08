# AnalisiDatiMeteomariniTCH – v2.1

Il progetto riguarda la creazione di un toolkit che permetta il download, la validazione, l'analisi statistica degli estremi, e la consegna di risultati grafici e numerici di dati meteomarini.

Validazione di serie ondametriche secondo le linee guida ISPRA e la metodologia RON, e stima dei livelli di ritorno di Hs con POT/GPD e hindcast ERA5 calibrato. Interfaccia Tkinter.

## Avvio

```powershell
conda activate geo_env
pip install -r requirements.txt     # solo la prima volta
python main_gui.py
```

I tre moduli `main_gui.py`, `validazione_ispra.py`, `analisi_estremi.py` devono stare nella stessa cartella. Flusso obbligato: **1. Valida dati → 2. Diagnostica soglia → 3. Analisi estremi**.

## Contenuto

| Percorso | Ruolo |
| --- | --- |
| `main_gui.py` | interfaccia, grafici, configurazione JSON, generatore script ERA5 |
| `validazione_ispra.py` | controlli V0-V9, quality flag ESEAS, livelli 0-1-2 |
| `analisi_estremi.py` | calibrazione, POT/GPD, bootstrap, sensibilità |
| `collaudo/` | collaudi automatici: vanno rilanciati dopo ogni modifica (vedi `collaudo/LEGGIMI.md`) |
| `docs/Guida_uso_Validazione_ISPRA_Estremi.md` | guida d'uso completa |
| `docs/Dossier_Validazione_ISPRA_Estremi_Ondosi.md` | contesto, decisioni, stato, errori da non reintrodurre, prossimi passi |
| `esempi/` | figure di esempio (run 2.1 su Siniscola) |
| `CLAUDE.md` | istruzioni di lavoro sulla repo (regole, procedura per le modifiche, convenzioni) |
| `CHANGELOG.md` | storia delle versioni |
| `.github/workflows/collaudi.yml` | collaudi automatici su Linux e Windows a ogni push |

## Regole di sviluppo

La procedura completa è in `CLAUDE.md`. In sintesi, dal dossier:

- nessun valore può essere tarato su un sito: ciò che dipende dal clima va ricavato dai dati, il resto va esposto in GUI;
- la validazione precede sempre l'analisi;
- non reintrodurre gli errori della sezione 5.2 del dossier;
- dopo ogni modifica rilanciare i collaudi della cartella `collaudo`;
- dichiarare apertamente errori e limiti.

## Verifica d'integrità (v2.1)

| File | MD5 |
| --- | --- |
| `main_gui.py` | `ecdd2b57dc56acc5ffe3dcd40edb37cb` |
| `validazione_ispra.py` | `dfc0e47ac35c3bf6ab07ad6d260d32c4` |
| `analisi_estremi.py` | `6a5a9f8857b262f70db7277923396a7c` |

I dati delle stazioni (`SINISCOLA_OK.csv`, `era5_hindcast_point.csv`) non sono nella repo.
