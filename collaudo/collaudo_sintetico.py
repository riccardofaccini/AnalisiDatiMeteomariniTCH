"""Collaudo dei singoli test di validazione su una serie sintetica con Tp, Tm e direzione.
Uso: python collaudo_sintetico.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd, validazione_ispra as vi
from _comune import verifica, esito
t = pd.date_range('2025-01-01', periods=500, freq='1h'); rng = np.random.default_rng(1)
hs = 1 + 0.5 * np.sin(np.arange(500) / 20) + rng.normal(0, 0.05, 500)
d = 90 + rng.normal(0, 5, 500); d[100:105] = 270; hs[300] = 4.5
df = pd.DataFrame({'DATA': t.strftime('%Y-%m-%d %H:%M'), 'Hs': hs.round(2), 'Tp': 8.33,
                   'Tm': (5 + rng.normal(0, .2, 500)).round(2), 'Dir': d.round(0)}).drop([50, 51, 52, 200])
par = vi.ParametriValidazione(lat=40, lon=9, settore_terra_da=200, settore_terra_a=340)
e = vi.valida(df, {'time': 'DATA', 'hs': 'Hs', 'tp': 'Tp', 'tm': 'Tm', 'dir': 'Dir'}, par)
l1 = e.livello1
spike = l1[l1.DATA == pd.Timestamp('2025-01-13 12:00')]
verifica(len(spike) == 1 and int(spike.qc_flag.iloc[0]) == 3, "spike segnalato, non sostituito da interpolazione")
verifica(l1.DATA.duplicated().sum() == 0, "nessun istante duplicato")
verifica(int((l1.qc_flag == 2).sum()) == 1, "interpolato solo il dato singolo mancante")
verifica(int((l1.qc_tp == 7).sum()) == 0, "Tp costante non scambiato per blocco (nessun flag 7 sul Tp)")
verifica(int((l1.qc_dir == 3).sum()) == 5 and int(l1.loc[l1.qc_dir == 3, 'qc_flag'].ne(1).sum()) == 0,
         "direzione da terra: dubbia la direzione, non la Hs")
verifica(int((l1.qc_flag == 3).sum()) == 1, "nessun falso spike sul rumore")
esito()
