# Collaudi automatici – versione 2.2

Mettere la cartella `collaudo` accanto ai tre moduli (`main_gui.py`, `validazione_ispra.py`, `analisi_estremi.py`). Ogni script stampa OK o FALLITO per ciascun controllo ed esce con codice 1 se qualcosa non torna. Vanno rilanciati dopo ogni modifica del codice: proteggono dagli errori già corretti.

| Script | Cosa verifica | Uso |
| --- | --- | --- |
| `collaudo_sintetico.py` | i singoli test V4, V5, V7, V8 su una serie con Tp, Tm e direzione | `python collaudo_sintetico.py` |
| `collaudo_siniscola.py` | regressione sui dati reali: fermo, bonaccia, soglia e Hs100 attesi | `python collaudo_siniscola.py <cartella dati>` |
| `collaudo_oceanico.py` | generalità su un sito oceanico australe sintetico | `python collaudo_oceanico.py` |
| `collaudo_era5.py` | script ERA5 della scheda 4 con un CDS simulato: zip, nodo sulla terraferma, ripresa, lettura nella GUI (richiede xarray e netCDF4) | `python collaudo_era5.py` |

`mock_tk.py` sostituisce Tkinter per eseguire l'interfaccia senza finestra; `genera_caso_oceanico.py` crea i dati del caso oceanico. La finestra reale va comunque provata a mano.
