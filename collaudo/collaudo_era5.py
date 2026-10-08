"""Collaudo del download ERA5 (scheda 4): pulsante Scarica ERA5 e script generato, senza rete.
Uso: python collaudo_era5.py   (richiede xarray e netCDF4)

Il CDS e' simulato da un modulo cdsapi fittizio che risponde come il servizio
attuale: un trimestre arriva come zip anche chiedendo netCDF, la coordinata
del tempo si chiama valid_time e il nodo piu' vicino al punto richiesto e'
sulla terraferma (variabili d'onda vuote)."""
import os, sys, shutil, subprocess, tempfile
import numpy as np, pandas as pd
from _comune import nuova_app, imposta, verifica, esito
import main_gui as mg
import validazione_ispra as vi

CDSAPI_FINTO = r'''
import os, zipfile, numpy as np, pandas as pd, xarray as xr
class Client:
    def __init__(self, url=None, key=None):
        self.url, self.key = url, key
        with open('chiamate_client.txt', 'a') as f:
            f.write(f"{url}|{key}\n")
    def retrieve(self, nome, req, target):
        assert nome == 'reanalysis-era5-single-levels'
        assert req['data_format'] == 'netcdf' and req['download_format'] == 'unarchived'
        anno, mesi = int(req['year'][0]), [int(m) for m in req['month']]
        fine = pd.Timestamp(anno, mesi[-1], 1) + pd.offsets.MonthEnd(0) + pd.Timedelta(hours=23)
        t = pd.date_range(pd.Timestamp(anno, mesi[0], 1), fine, freq='h')
        N, W, S, E = req['area']
        lat = np.arange(N, S - 1e-9, -0.5); lon = np.arange(W, E + 1e-9, 0.5)
        rng = np.random.default_rng(anno * 10 + mesi[0])
        forma = (len(t), len(lat), len(lon))
        hs = 1 + 0.5 * np.sin(np.arange(len(t)) / 30)[:, None, None] + rng.normal(0, .05, forma)
        terra = np.zeros((len(lat), len(lon)), bool)
        terra[np.argmin(abs(lat - 40.88)), np.argmin(abs(lon - 10.45))] = True   # nodo piu' vicino
        dati = {}
        for v, val in (('swh', hs), ('mwd', 180 + 0 * hs), ('mwp', 5 + 0 * hs), ('pp1d', 7 + 0 * hs)):
            val = val.copy(); val[:, terra] = np.nan
            dati[v] = (('valid_time', 'latitude', 'longitude'), val)
        ds = xr.Dataset(dati, coords={'valid_time': t, 'latitude': lat, 'longitude': lon,
                                      'number': 0, 'expver': ('valid_time', ['0001'] * len(t))})
        if mesi[0] == 1:                       # risposta compressa, in due file: il primo senza Hs
            a, b = target + '_a.nc', target + '_b.nc'
            ds[['swh', 'mwd']].to_netcdf(a); ds[['mwp', 'pp1d']].to_netcdf(b)
            with zipfile.ZipFile(target, 'w') as z:
                z.write(b, 'altro.nc'); z.write(a, 'data_stream-wave_stepType-instant.nc')
            os.remove(a); os.remove(b)
        else:
            ds.to_netcdf(target)
'''

tmp = tempfile.mkdtemp(prefix='collaudo_era5_')
try:
    app = nuova_app()
    imposta(app, 'file_m', os.path.join(tmp, 'misure.csv'))   # la cartella di uscita
    imposta(app, 'lat_h', '40.88'); imposta(app, 'lon_h', '10.45')
    imposta(app, 'era5_anno0', '2000'); imposta(app, 'era5_anno1', '2000')
    app.genera_script_era5()
    script = os.path.join(tmp, 'download_era5.py')
    print("GENERAZIONE")
    verifica(os.path.exists(script), "script generato nella cartella del file di misura")
    with open(os.path.join(tmp, 'cdsapi.py'), 'w') as f:
        f.write(CDSAPI_FINTO)
    r = subprocess.run([sys.executable, script], cwd=tmp, capture_output=True, text=True)
    print(r.stdout[-1500:] if r.returncode == 0 else r.stdout + r.stderr)
    print("ESECUZIONE")
    verifica(r.returncode == 0, "lo script termina senza errori")
    csv = os.path.join(tmp, 'era5_hindcast_point.csv')
    df = pd.read_csv(csv, sep=';')
    verifica(list(df.columns) == ['DATA', 'Hs', 'Dir', 'Tm', 'Tp'], f"colonne {list(df.columns)}")
    verifica(len(df) == 8784 and df['DATA'].is_unique, f"un record per ogni ora del 2000 ({len(df)})")
    verifica(df[['Hs', 'Dir', 'Tm', 'Tp']].notna().all().all(), "zip in due file ricomposto: nessun valore vuoto")
    nodo = open(os.path.join(tmp, 'era5_hindcast_point_nodo.txt'), encoding='utf-8').read()
    verifica("Nodo ERA5 usato      : 40.880 N  10.450 E" not in nodo,
             "scartato il nodo piu' vicino privo di dati (terraferma)")
    verifica("non ha dati d'onda" in nodo, "il registro dichiara il nodo scartato")
    verifica(not [f for f in os.listdir(os.path.join(tmp, 'era5_nc_files')) if not f.endswith('.nc')],
             "nessuno zip o file temporaneo residuo")
    r2 = subprocess.run([sys.executable, script], cwd=tmp, capture_output=True, text=True)
    verifica(r2.returncode == 0 and "Download" not in r2.stdout, "rilancio: i trimestri presenti non si riscaricano")
    print("LETTURA NELLA GUI")
    cols = {'time': 'DATA', 'hs': 'Hs', 'tp': 'Tp', 'tm': 'Tm', 'dir': 'Dir'}
    es = vi.valida(mg.mappa_colonne(mg.carica_grezzo(csv), cols), cols,
                   vi.ParametriValidazione(tipo_serie='modello', lat=41.0, lon=10.0))
    reg = '\n'.join(es.registro)
    verifica(len(es.livello2) == 8784, "il CSV passa la validazione come serie di modello")
    verifica("V6 MISURE RIPETUTE - chiavi" in reg, "con direzione e periodi si attiva V6")

    print("PULSANTE SCARICA ERA5 (dentro l'applicazione)")
    cart = os.path.join(tmp, 'app')
    os.makedirs(cart)
    sys.path.insert(0, tmp)                      # il cdsapi simulato
    cwd = os.getcwd(); os.chdir(cart)            # chiamate_client.txt finisce qui
    try:
        app2 = nuova_app()
        imposta(app2, 'lat_h', '40.88'); imposta(app2, 'lon_h', '10.45')
        imposta(app2, 'era5_anno0', '2000'); imposta(app2, 'era5_anno1', '2000')
        imposta(app2, 'era5_cartella', cart); imposta(app2, 'cds_key', 'TOKEN-DI-PROVA')
        app2.scarica_era5(sincrono=True)
    finally:
        os.chdir(cwd)
    log = app2.txt.get()
    csv2 = os.path.join(cart, 'era5_hindcast_point.csv')
    verifica(os.path.exists(csv2) and 'ERRORE' not in log, "download completato nella cartella scelta")
    verifica(pd.read_csv(csv2, sep=';').equals(df), "risultato identico a quello dello script")
    verifica(app2.w['file_h'].get() == csv2 and app2.w['col_h_dir'].get() == 'Dir',
             "file e colonne hindcast impostati nella scheda 1")
    verifica(app2.w['lat_h'].get() == '40.88', "punto di griglia NON modificato in silenzio")
    verifica("NON modificato" in log and "Nodo ERA5 usato" in log, "nodo usato dichiarato nel registro")
    chiamate = open(os.path.join(cart, 'chiamate_client.txt')).read()
    verifica("|TOKEN-DI-PROVA" in chiamate and "cds.climate.copernicus.eu/api|" in chiamate,
             "token della scheda 4 passato al client CDS")
    cfg = os.path.join(tmp, 'config.json')
    mg.filedialog.asksaveasfilename = lambda **k: cfg
    app2.salva_config()
    verifica('TOKEN-DI-PROVA' not in open(cfg, encoding='utf-8').read(), "il token non finisce nella configurazione")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
esito()
