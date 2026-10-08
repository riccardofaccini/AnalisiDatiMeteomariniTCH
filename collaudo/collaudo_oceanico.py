"""Collaudo di generalita' su un caso sintetico opposto a Siniscola.
Uso: python collaudo_oceanico.py   (genera i dati se mancano)"""
import os, re, sys, subprocess
import pandas as pd
from _comune import nuova_app, imposta, verifica, esito, QUI
cart = os.path.join(QUI, 'caso_oceanico')
if not os.path.exists(os.path.join(cart, 'boa_30min.csv')):
    subprocess.run([sys.executable, os.path.join(QUI, 'genera_caso_oceanico.py'), cart], check=True)
app = nuova_app()
imposta(app, 'file_m', os.path.join(cart, 'boa_30min.csv'))
imposta(app, 'file_h', os.path.join(cart, 'hindcast_3h.csv'))
imposta(app, 'col_m_time', 'Timestamp'); imposta(app, 'col_m_hs', 'Hm0')
for k, v in (('time', 'time'), ('hs', 'swh'), ('tp', 'pp1d'), ('tm', 'mwp'), ('dir', 'mwd')):
    imposta(app, f'col_h_{k}', v)
imposta(app, 'stazione', 'oceanica di prova'); imposta(app, 'operatore', 'collaudo')
imposta(app, 'lat', '-38.5'); imposta(app, 'lon', '141.2')
app.esegui_validazione()
reg = open(os.path.join(cart, 'validazione_misure_registro.txt'), encoding='utf-8').read()
l1 = pd.read_csv(os.path.join(cart, 'validazione_misure_livello1_flaggato.csv'), sep=';', decimal=',')
l1['T'] = pd.to_datetime(l1['Timestamp'], format='ISO8601')
print("VALIDAZIONE")
verifica(re.search(r"2021-01-10.*GUASTO CONFERMATO", reg) is not None, "fermo di 6 settimane = guasto (non calma)")
verifica("mesi 5, 6, 7, 8, 9, 10" in reg, "stagione energetica australe")
verifica("meta' del passo del riferimento = 90 min" in reg, "tolleranza adattata al modello triorario")
verifica(int(l1.loc[l1['T'] == pd.Timestamp('2020-03-03 12:00'), 'qc_flag'].iloc[0]) == 3, "spike inserito segnalato")
verifica(int((l1['qc_flag'] == 7).sum()) == 6, "blocco di 6 valori segnalato")
verifica("Hs massima validata: 22.34 m" in reg, "mareggiate oltre 12 m conservate")
app.esegui_analisi()
log = app.txt.get()
h100 = float(re.search(r"\n\s+100\s+([\d.]+)", log).group(1))
print("ANALISI")
verifica(abs(h100 - 28.4) / 28.4 < 0.10, f"Hs100 = {h100} m (atteso circa 28,4: hindcast x 1,15)")
esito()
