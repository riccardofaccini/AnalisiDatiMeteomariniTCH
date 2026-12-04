"""Collaudo dell'interfaccia (2.4): campi, impostazioni avanzate, colonne, configurazioni.
Uso: python collaudo_gui.py"""
import os, json, tempfile
from _comune import nuova_app, imposta, verifica, esito
import main_gui as mg

# campi presenti nella 2.3: nessuno deve sparire (collaudi e configurazioni salvate li usano)
CAMPI_23 = """anni_min blocco_hs_min cds_key compl_min conf durata_rif durata_terra era5_anno0 era5_anno1
era5_cartella era5_raggio file_h file_m finestra_h finestra_picchi gamma_fr hs_calma hs_max hs_min
hs_rif_min lam_max lam_min lat lat_h lon lon_h mesi_inv n_blocco n_boot n_interp n_sigma operatore
profondita q_sens q_tail ripidita scarto_rel seme separazione sett_a sett_da soglia_terra soglia_u
spike_hs spike_tm spike_tp stazione tempi_ritorno tm_max tm_min toll_rif tolleranza tr_sens u_cal
xi_max xi_min""".split() + [f'col_{p}_{k}' for p in 'mh' for k in ('time', 'hs', 'tp', 'tm', 'dir')]

app = nuova_app()
print("CAMPI")
mancanti = [k for k in CAMPI_23 if k not in app.w]
verifica(not mancanti, f"tutti i campi della 2.3 presenti {mancanti or ''}")
verifica(set(app.chk) == {'integra', 'usa_rif'} and set(app.flag_vars) == {1, 2, 3, 5},
         "caselle di spunta e flag del livello 2 presenti")
avanzate = {k for _, (_, sez) in mg.AVANZATE.items() for _, _, campi in sez for k, _, _ in campi}
verifica(all(k.lstrip('?') in app.w or k.lstrip('?') in app.chk for k in avanzate),
         "ogni impostazione avanzata ha il suo campo")
par = app._par_validazione(); pa = app._par_analisi()
verifica(par.hs_max == 25.0 and par.finestra_mobile_h == 12.0 and pa.n_bootstrap == 1000 and pa.q_tail == 0.95,
         "predefiniti invariati rispetto alla 2.3")

print("IMPOSTAZIONI AVANZATE")
verifica(app._modificate('validazione') == [], "all'avvio nessun valore modificato")
imposta(app, 'finestra_h', '18'); app.chk['integra'].set(0)
verifica(sorted(app._modificate('validazione')) == ['finestra_h', 'integra'], "conteggio dei valori modificati")
app._aggiorna_badge()
verifica(app.badge['validazione'].k.get('text') == "2 valori modificati", "indicazione accanto al pulsante")
app.ripristina('validazione')
verifica(app._modificate('validazione') == [] and app.w['finestra_h'].get() == '12', "ripristino dei predefiniti")

print("COLONNE")
casi = [
    (['DATA', 'Hs'], {'time': 'DATA', 'hs': 'Hs'}),
    (['valid_time', 'latitude', 'longitude', 'swh', 'mwd', 'mwp', 'pp1d'],
     {'time': 'valid_time', 'hs': 'swh', 'dir': 'mwd', 'tm': 'mwp', 'tp': 'pp1d'}),
    (['Timestamp', 'Hm0'], {'time': 'Timestamp', 'hs': 'Hm0'}),
    (['DATA', 'Hs', 'Tp', 'Tm', 'Dir'], {'time': 'DATA', 'hs': 'Hs', 'tp': 'Tp', 'tm': 'Tm', 'dir': 'Dir'}),
    (['Date', 'Hm0 [m]', 'Tm02', 'Dir_media'], {'time': 'Date', 'hs': 'Hm0 [m]', 'tm': 'Tm02', 'dir': 'Dir_media'}),
]
for nomi, atteso in casi:
    verifica(mg.riconosci_colonne(nomi) == atteso, f"riconosciute {', '.join(nomi)}")
d = tempfile.mkdtemp()
f = os.path.join(d, 'boa.csv')
open(f, 'w').write("Timestamp;Hm0\n01/01/2020 00:00;1,2\n01/01/2020 00:30;1,3\n")
imposta(app, 'file_m', f); app.riconosci('file_m')
verifica(app.w['col_m_time'].get() == 'Timestamp' and app.w['col_m_hs'].get() == 'Hm0',
         "colonne proposte leggendo il file")
verifica("Colonne proposte per boa.csv" in app.txt.get(), "la proposta e' dichiarata nel registro")
imposta(app, 'col_m_hs', 'Hm0')
open(f, 'w').write("Timestamp;Hm0;Hs\n01/01/2020 00:00;1,2;1,1\n")
app.riconosci('file_m')
verifica(app.w['col_m_hs'].get() == 'Hm0', "una colonna gia' scelta ed esistente non viene cambiata")

print("AVVISI")
log = ["     ATTENZIONE: la soglia (9.58 m) e' sotto la giunzione del",
       "     quantile mapping (12.52 m). I colmi sotto e sopra quel valore hanno",
       "     ATTENZIONE: lambda fuori dall'intervallo atteso [2.0, 12.0] ev/anno",
       "     il tratto misurato copre il 10.4% della serie"]
av = mg.App._avvisi(log)
verifica(len(av) == 2 and av[0].endswith("valore hanno") and av[1].endswith("ev/anno"),
         "avvisi su piu' righe ricomposti, righe informative escluse")

print("AIUTI")
import re, aiuti
from aggiorna_appendice import GUIDA, separa, appendice_attesa
voci = set(app.w) | set(app.chk) | {'tipo_m', 'metodo'} | {f'flag_{f}' for f in app.flag_vars}
senza = sorted(v for v in voci if v not in aiuti.AIUTI)
verifica(not senza, f"ogni campo ha una descrizione {senza or ''}")
non_collegate = sorted(v for v in voci if not app.registrati.get(v))
verifica(not non_collegate, f"ogni campo mostra la sua descrizione al passaggio del mouse {non_collegate or ''}")
pulsanti = [k for k in aiuti.AIUTI if k.startswith(('btn_', 'passo_')) or k == 'sfoglia']
verifica(all(app.registrati.get(k) for k in pulsanti), "pulsanti e passi hanno la loro descrizione")
nei_gruppi = [k for _, ks in aiuti.GRUPPI for k in ks]
verifica(sorted(nei_gruppi) == sorted(aiuti.AIUTI) and len(nei_gruppi) == len(set(nei_gruppi)),
         "ogni voce del catalogo compare una sola volta nell'appendice")
guida = open(GUIDA, encoding='utf-8').read()
titoli = [m.group(1).lower() for m in re.finditer(r'^#{2,3} (.+)$', separa(guida)[0], re.M)]
paragrafi = {v[2] for v in aiuti.AIUTI.values()} | set(aiuti.PAGINA.values())
mancanti = sorted(p for p in paragrafi if not any(p.lower() in tt for tt in titoli))
verifica(not mancanti, f"ogni paragrafo citato esiste nella guida {mancanti or ''}")
verifica(separa(guida)[1] == appendice_attesa(),
         "appendice della guida allineata al catalogo (altrimenti: python aggiorna_appendice.py)")
verifica(aiuti.accenta("e' piu' facile perche' l'hindcast puo' dell'ora; E' gia'") ==
         "è più facile perché l'hindcast può dell'ora; È già", "accenti nei testi mostrati")
verifica(app.predefinito('soglia_u').startswith("vuoto = automatica") and app.predefinito('hs_max') == "25,0"
         and app.predefinito('integra') == "sì" and app.predefinito('stazione') == "", "predefiniti mostrati")

print("CONFIGURAZIONE")
cfg23 = {k: app.w[k].get() for k in CAMPI_23 if k != 'cds_key'}
cfg23.update({'finestra_h': '24', 'tempi_ritorno': '10,100', '_chk_integra': 0, '_chk_usa_rif': 1,
              '_metodo': 'picchi', '_tipo_m': 'strumento', '_flag': [1, 2, 3, 5]})
fn = os.path.join(d, 'config23.json'); json.dump(cfg23, open(fn, 'w'))
app2 = nuova_app()
mg.filedialog.askopenfilename = lambda **k: fn
app2.carica_config()
verifica(app2.w['finestra_h'].get() == '24' and app2._par_analisi().tempi_ritorno == (10, 100)
         and app2.metodo.get() == 'picchi' and app2.flag_vars[3].get() == 1 and app2.chk['integra'].get() == 0,
         "configurazione salvata con la 2.3 caricata")
verifica(sorted(app2._modificate('validazione')) == ['finestra_h', 'integra'],
         "dopo il caricamento i valori modificati sono indicati")
esito()
