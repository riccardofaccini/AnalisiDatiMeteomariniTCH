"""
era5.py
-------
Download delle onde ERA5 (Hs, direzione media, Tm, Tp) da Copernicus CDS
attorno a un punto di griglia e conversione in un CSV pronto per la riga
"Hindcast" della scheda 1 (colonne DATA, Hs, Dir, Tm, Tp).

Usato in tre modi:
  * dal pulsante "Scarica ERA5" dell'applicazione;
  * dallo script download_era5.py generato dalla scheda 4 (stesso codice);
  * da riga di comando: python era5.py --lat 40.88 --lon 10.45 --da 1990 --a 2026

Requisiti:
  1. account su https://cds.climate.copernicus.eu e licenza del dataset
     "ERA5 hourly data on single levels from 1940 to present" accettata in
     fondo al modulo di download della pagina del dataset;
  2. il token personale (pagina del profilo CDS), inserito nell'applicazione
     oppure scritto nel file .cdsapirc della cartella utente
     (Windows: C:/Users/<nome>/.cdsapirc) con le due righe
         url: https://cds.climate.copernicus.eu/api
         key: <token personale>
  3. con Python: pip install "cdsapi>=0.7.7" xarray netCDF4

Il download si puo' interrompere e riprendere: i trimestri gia' scaricati
sono saltati.
"""
import os, glob, zipfile, shutil

URL_CDS = "https://cds.climate.copernicus.eu/api"
TRIMESTRI = [("q1", ["01", "02", "03"]), ("q2", ["04", "05", "06"]),
             ("q3", ["07", "08", "09"]), ("q4", ["10", "11", "12"])]
VARIABILI = ['significant_height_of_combined_wind_waves_and_swell',
             'mean_wave_direction', 'mean_wave_period', 'peak_wave_period']
NOME_CSV = "era5_hindcast_point.csv"
NOME_NODO = "era5_hindcast_point_nodo.txt"


class Interrotto(Exception):
    pass


def area_bbox(lat, lon, semilato):
    """[Nord, Ovest, Sud, Est] attorno al punto."""
    return [round(lat + semilato, 2), round(lon - semilato, 2),
            round(lat - semilato, 2), round(lon + semilato, 2)]


def _scompatta(tmp, base):
    # Il CDS puo' restituire uno zip anche chiedendo netCDF non archiviato
    # (variabili separate per stepType): si estraggono tutti i .nc.
    with zipfile.ZipFile(tmp) as z:
        membri = [m for m in z.namelist() if m.endswith('.nc')]
        for i, m in enumerate(membri):
            with z.open(m) as src, open(f"{base}_{i}.nc", 'wb') as dst:
                shutil.copyfileobj(src, dst)
    os.remove(tmp)


def scarica(area, anno0, anno1, cartella, chiave=None, log=print, stop=None):
    """Scarica i trimestri mancanti in <cartella>/era5_nc_files. Restituisce
    l'elenco dei trimestri non scaricati."""
    nc_folder = os.path.join(cartella, "era5_nc_files")
    os.makedirs(nc_folder, exist_ok=True)
    client, mancanti = None, []
    for anno in range(anno0, anno1 + 1):
        for q, mesi in TRIMESTRI:
            if stop is not None and stop.is_set():
                raise Interrotto("download interrotto dall'utente")
            base = os.path.join(nc_folder, f"era5_wave_{anno}_{q}")
            if glob.glob(base + "*.nc"):
                continue
            tmp = base + ".tmp"
            log(f"Download {anno} {q.upper()}...")
            try:
                if client is None:          # creato solo se serve davvero
                    import cdsapi
                    client = (cdsapi.Client(url=URL_CDS, key=chiave) if chiave
                              else cdsapi.Client())
                client.retrieve('reanalysis-era5-single-levels', {
                    'product_type': ['reanalysis'],
                    'data_format': 'netcdf',
                    'download_format': 'unarchived',
                    'variable': VARIABILI,
                    'year': [str(anno)], 'month': mesi,
                    'day': [f"{d:02d}" for d in range(1, 32)],
                    'time': [f"{h:02d}:00" for h in range(24)],
                    'area': area,
                }, tmp)
                if zipfile.is_zipfile(tmp):
                    _scompatta(tmp, base)
                else:
                    os.replace(tmp, base + ".nc")
            except Exception as e:
                mancanti.append(f"{anno} {q}")
                log(f"Errore {anno} {q}: {e}")
                if os.path.exists(tmp):
                    os.remove(tmp)
    return mancanti


def _trova(nomi, *chiavi):
    for c_ in nomi:
        if any(k in c_.lower() for k in chiavi):
            return c_
    return None


def _dist_km(la1, lo1, la2, lo2):
    import numpy as np
    p = np.pi / 180
    a = (np.sin((la2 - la1) * p / 2) ** 2 +
         np.cos(la1 * p) * np.cos(la2 * p) * np.sin((lo2 - lo1) * p / 2) ** 2)
    return 2 * 6371.0 * np.arcsin(np.sqrt(a))


def estrai(lat, lon, cartella, mancanti=(), log=print):
    """Dai netCDF scaricati al CSV nel nodo piu' vicino CON DATI D'ONDA.
    Sulla terraferma le variabili d'onda sono vuote: il nodo geometricamente
    piu' vicino puo' non avere dati. Restituisce un dizionario di riepilogo."""
    import numpy as np
    import pandas as pd
    import xarray as xr
    files = sorted(glob.glob(os.path.join(cartella, "era5_nc_files", "*.nc")))
    if not files:
        raise RuntimeError("Nessun file scaricato: controllare token CDS e licenza del dataset.")

    v_hs = None
    for f in files:
        with xr.open_dataset(f, engine='netcdf4') as ds0:
            v_hs = _trova(list(ds0.data_vars), 'swh')
            if v_hs is None:
                continue
            la_n, lo_n = _trova(list(ds0.coords), 'lat'), _trova(list(ds0.coords), 'lon')
            lat_g, lon_g = np.meshgrid(ds0[la_n].values, ds0[lo_n].values, indexing='ij')
            altre = [d for d in ds0[v_hs].dims if d not in (la_n, lo_n)]
            valido = ds0[v_hs].notnull().any(dim=altre).transpose(la_n, lo_n).values
            break
    if v_hs is None:
        raise RuntimeError("Nessun file contiene l'altezza d'onda (swh).")
    d_tutti = _dist_km(lat, lon, lat_g, lon_g)
    d = np.where(valido, d_tutti, np.inf)
    if not np.isfinite(d).any():
        raise RuntimeError("Nessun nodo con dati d'onda nell'area: aumentare il semi-lato della bbox.")
    i, j = np.unravel_index(np.argmin(d), d.shape)
    nodo_lat, nodo_lon, nodo_km = float(lat_g[i, j]), float(lon_g[i, j]), float(d[i, j])
    i0, j0 = np.unravel_index(np.argmin(d_tutti), d_tutti.shape)
    nota_terra = "" if (i0, j0) == (i, j) else (
        f" (il nodo piu' vicino, {lat_g[i0, j0]:.2f} N {lon_g[i0, j0]:.2f} E, non ha dati d'onda)")

    parti = []
    for f in files:
        with xr.open_dataset(f, engine='netcdf4') as ds:
            if not any(_trova([v], 'swh', 'mwd', 'mwp', 'pp1d') for v in ds.data_vars):
                continue
            parti.append(ds.sel({la_n: nodo_lat, lo_n: nodo_lon}, method='nearest')
                         .to_dataframe().reset_index())
    df = pd.concat(parti, ignore_index=True)

    ren = {}
    for nome, chiavi in (('DATA', ('valid_time', 'time')), ('Hs', ('swh',)),
                         ('Dir', ('mwd',)), ('Tm', ('mwp',)), ('Tp', ('pp1d',))):
        c_ = _trova(df.columns, *chiavi)
        if c_:
            ren[c_] = nome
    df = df[list(ren)].rename(columns=ren)
    # file separati dello stesso trimestre: una riga per istante
    df = df.groupby('DATA', as_index=False).first().dropna(subset=['Hs'])
    df = df.sort_values('DATA')
    csv = os.path.join(cartella, NOME_CSV)
    df.to_csv(csv, index=False, sep=';', decimal='.')

    passo = df['DATA'].diff().dropna()
    buchi = int((passo > passo.mode().iloc[0]).sum()) if len(passo) else 0
    righe = [
        f"Punto richiesto      : {lat:.3f} N  {lon:.3f} E",
        f"Nodo ERA5 usato      : {nodo_lat:.3f} N  {nodo_lon:.3f} E, a {nodo_km:.1f} km{nota_terra}",
        f"Record               : {len(df)}, {df['DATA'].min()} -> {df['DATA'].max()}",
        f"Colonne              : {', '.join(df.columns)}",
        f"Interruzioni         : {buchi}",
        f"Trimestri non scaricati: {', '.join(mancanti) or 'nessuno'}",
        "Nella scheda 1 inserire come punto di griglia le coordinate del nodo usato.",
    ]
    with open(os.path.join(cartella, NOME_NODO), 'w', encoding='utf-8') as f:
        f.write('\n'.join(righe) + '\n')
    for r in righe:
        log(r)
    return {'csv': csv, 'nodo_lat': nodo_lat, 'nodo_lon': nodo_lon, 'nodo_km': nodo_km,
            'n': len(df), 'righe': righe, 'colonne': list(df.columns)}


def esegui(lat, lon, semilato, anno0, anno1, cartella='.', chiave=None, log=print, stop=None):
    """Download e conversione in un solo passo."""
    area = area_bbox(lat, lon, semilato)
    log(f"Area [N, O, S, E] = {area}, anni {anno0}-{anno1}, cartella {os.path.abspath(cartella)}")
    mancanti = scarica(area, anno0, anno1, cartella, chiave, log, stop)
    return estrai(lat, lon, cartella, mancanti, log)


# --- fine del modulo (lo script generato dalla scheda 4 si ferma qui) ---

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Download delle onde ERA5 in un punto")
    ap.add_argument('--lat', type=float, required=True)
    ap.add_argument('--lon', type=float, required=True)
    ap.add_argument('--semilato', type=float, default=0.5)
    ap.add_argument('--da', type=int, required=True)
    ap.add_argument('--a', type=int, required=True)
    ap.add_argument('--cartella', default='.')
    a = ap.parse_args()
    esegui(a.lat, a.lon, a.semilato, a.da, a.a, a.cartella)
