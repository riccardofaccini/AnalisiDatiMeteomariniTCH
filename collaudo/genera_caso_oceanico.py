"""Genera un caso sintetico oceanico australe, opposto a Siniscola.
Uso: python genera_caso_oceanico.py [cartella]
Amplificazione imposta boa/largo = 1,15; fermo 10/01-20/02/2021; spike il
03/03/2020 12:00; blocco di 6 valori dal 10/09/2020."""
# Sito oceanico dell'emisfero australe: Hs media ~3 m, mareggiate fino a ~14 m,
# inverno australe (maggio-ottobre), hindcast TRIORARIO, boa semioraria con
# amplificazione 1.15, un fermo di 6 settimane in estate australe, uno spike,
# un blocco strumentale. Nulla in comune con Siniscola.
import os, sys, numpy as np, pandas as pd
OUT = sys.argv[1] if len(sys.argv) > 1 else 'caso_oceanico'
os.makedirs(OUT, exist_ok=True)
rng=np.random.default_rng(7)
t=pd.date_range('1998-01-01','2021-12-31 21:00',freq='3h')
doy=t.dayofyear.values; ore=(t-t[0]).total_seconds().values/3600
base=3.0+1.2*np.cos(2*np.pi*(doy-196)/365.25)          # massimo a meta' luglio
hs=base*np.exp(rng.normal(0,0.18,len(t)))
anni=(t[-1]-t[0]).days/365.25
n_st=rng.poisson(9*anni); c=rng.uniform(0,ore[-1],n_st)
for ci in c:
    mese=pd.Timestamp(t[0]+pd.Timedelta(hours=ci)).month
    peso=1.6 if mese in (5,6,7,8,9,10) else 0.6
    amp=peso*rng.exponential(2.4); dur=rng.uniform(18,60)
    hs=np.maximum(hs, base*1.1+amp*np.exp(-0.5*((ore-ci)/dur)**2))
dirm=(250+40*np.sin(ore/300)+rng.normal(0,15,len(t)))%360
tp=np.clip(4.5*np.sqrt(hs)+rng.normal(0,1,len(t)),3,24)
tm=np.clip(0.75*tp+rng.normal(0,0.4,len(t)),2,18)
h=pd.DataFrame({'time':t.strftime('%Y-%m-%dT%H:%M:%S'),'swh':hs.round(3),'mwd':dirm.round(1),'mwp':tm.round(2),'pp1d':tp.round(2)})
h.to_csv(os.path.join(OUT,'hindcast_3h.csv'),index=False)                # separatore , e nomi ERA5 grezzi
tb=pd.date_range('2019-06-01','2021-12-31 23:30',freq='30min')
hb=np.interp(tb.values.astype('int64'),t.values.astype('int64'),hs)*1.15*np.exp(rng.normal(0,0.06,len(tb)))
hb=np.round(hb,2)
down=(tb>='2021-01-10')&(tb<'2021-02-20'); hb[down]=np.abs(rng.normal(0,0.02,down.sum())).round(2)
i=np.argmin(np.abs(tb-pd.Timestamp('2020-03-03 12:00'))); hb[i]+=6.0              # spike
j=np.argmin(np.abs(tb-pd.Timestamp('2020-09-10 00:00'))); hb[j:j+6]=hb[j]           # blocco
b=pd.DataFrame({'Timestamp':tb.strftime('%d/%m/%Y %H:%M'),'Hm0':[str(x).replace('.',',') for x in hb]})
b.to_csv(os.path.join(OUT,'boa_30min.csv'),sep=';',index=False)
print("hindcast", len(h), "max %.1f"%hs.max(), "| boa", len(b), "max %.1f"%np.nanmax(hb[~down]))
print("Hs media mensile hindcast:", pd.Series(hs,index=t).groupby(t.month).mean().round(1).to_dict())
