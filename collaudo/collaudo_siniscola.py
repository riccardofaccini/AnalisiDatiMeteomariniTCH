"""Collaudo di regressione sui dati reali di Siniscola (tutti i campi automatici).
Uso: python collaudo_siniscola.py <cartella con SINISCOLA_OK.csv ed era5_hindcast_point.csv>
I valori attesi sono quelli della versione 2.1."""
import os, re, sys
from _comune import nuova_app, imposta, verifica, esito
cart = sys.argv[1] if len(sys.argv) > 1 else '.'
app = nuova_app()
imposta(app, 'file_m', os.path.join(cart, 'SINISCOLA_OK.csv'))
imposta(app, 'file_h', os.path.join(cart, 'era5_hindcast_point.csv'))
imposta(app, 'stazione', 'Siniscola'); imposta(app, 'operatore', 'collaudo')
imposta(app, 'lat', '40.60'); imposta(app, 'lon', '9.80')
app.esegui_validazione()
reg = open(os.path.join(cart, 'validazione_misure_registro.txt'), encoding='utf-8').read()
print("VALIDAZIONE")
verifica("2024-11-13 08:00 -> 2025-04-11 10:00" in reg and "GUASTO CONFERMATO" in reg, "fermo nov 2024-apr 2025 = guasto")
verifica(re.search(r"2026-06-19.*CALMA REALE", reg) is not None, "bonaccia 19-22/06/2026 = calma reale")
verifica("Hs massima validata: 5.49 m" in reg, "colmo da 5,49 m conservato")
verifica("mesi 1, 2, 3, 4, 11, 12" in reg, "stagione energetica ricavata dai dati")
app.esegui_analisi()
log = app.txt.get()
print("ANALISI")
u = float(re.search(r"POT: u = ([\d.]+) m", log).group(1))
h100 = float(re.search(r"\n\s+100\s+([\d.]+)", log).group(1))
verifica(abs(u - 3.14) < 0.05, f"soglia automatica {u} m (attesa 3,14)")
verifica(abs(h100 - 7.07) < 0.15, f"Hs100 = {h100} m (atteso 7,07)")
verifica("SENSIBILITA' DEI LIVELLI DI RITORNO" in log, "tabella di sensibilita' alla calibrazione presente")
esito()
