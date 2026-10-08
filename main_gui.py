"""
main_gui.py
-----------
Interfaccia per la validazione ISPRA/RON e l'analisi degli estremi di
moto ondoso.

Flusso obbligato:
    1. VALIDA DATI      -> valida prima l'hindcast (se presente), poi le
                           misure usando l'hindcast validato come serie di
                           riferimento (controlli V3 e V9); produce registro,
                           grafico e serie di livello 0, 1 e 2
    2. DIAGNOSTICA SOGLIA
    3. ANALISI ESTREMI  -> abilitati solo dopo il punto 1

Tutti i parametri che dipendono dal sito, dallo strumento o dalle scelte
dell'operatore sono esposti nelle schede. I parametri ricavabili dai dati
(passo di campionamento, durata effettiva, numero di picchi, lambda, xi,
sigma) sono calcolati e non richiesti.
"""

import os
import sys
import json
import queue
import threading
import numpy as np
import pandas as pd
import matplotlib
import matplotlib.pyplot as plt
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

import validazione_ispra as vi
import analisi_estremi as ae
import era5

VERSIONE = "2.3"


# ---------------------------------------------------------------------------
# caricamento file grezzi (nessuna pulizia: la pulizia e' compito del modulo QC)
# ---------------------------------------------------------------------------

def carica_grezzo(path):
    ext = os.path.splitext(path)[1].lower()
    if ext == '.csv':
        for kw in ({'sep': ';', 'decimal': ','}, {'sep': ';', 'decimal': '.'},
                   {'sep': ',', 'decimal': '.'}, {'sep': None, 'engine': 'python'}):
            try:
                df = pd.read_csv(path, **kw)
                if df.shape[1] >= 2:
                    df.columns = [str(c).strip() for c in df.columns]
                    return df
            except Exception:
                continue
        raise ValueError(f"Impossibile leggere il CSV: {path}")
    if ext in ('.xlsx', '.xls'):
        df = pd.read_excel(path)
    elif ext == '.nc':
        import xarray as xr
        df = xr.open_dataset(path).to_dataframe().reset_index()
    else:
        raise ValueError(f"Estensione non supportata: {ext}")
    df.columns = [str(c).strip() for c in df.columns]
    return df


def mappa_colonne(df, cols):
    """Rinomina le colonne riconoscibili quando i nomi attesi non ci sono."""
    sinonimi = {
        'hs': ('swh', 'significant_height', 'wave_height', 'hm0', 'hs'),
        'tp': ('pp1d', 'peak_period', 'tp'),
        'tm': ('mwp', 'mean_period', 'tm', 'mean_wave_period'),
        'dir': ('mwd', 'wave_direction', 'dirm', 'direzione'),
        'time': ('valid_time', 'datetime', 'timestamp', 'date', 'time', 'data'),
    }
    ren = {}
    for k, atteso in cols.items():
        if not atteso or atteso in df.columns:
            continue
        for c in df.columns:
            if c in ren:
                continue
            if any(s in c.lower() for s in sinonimi.get(k, ())):
                ren[c] = atteso
                break
    return df.rename(columns=ren) if ren else df


# ---------------------------------------------------------------------------
# grafici
# ---------------------------------------------------------------------------

def figura_validazione(es, tcol, hcol, par, rif=None):
    df1, df2 = es.livello1, es.livello2
    fig, ax = plt.subplots(2, 2, figsize=(14, 8.5))
    a1, a2, a3, a4 = ax.ravel()

    v = df1[df1[tcol].notna()]
    if rif is not None and len(rif):
        r = rif[(rif.iloc[:, 0] >= v[tcol].min()) & (rif.iloc[:, 0] <= v[tcol].max())]
        a1.plot(r.iloc[:, 0], r.iloc[:, 1], lw=0.4, color='#90caf9', label='riferimento (modello)')
    a1.plot(df2[tcol], df2[hcol], lw=0.4, color='#1b5e20', label='livello 2 (validato)')
    colori = {3: ('#fbc02d', 'dubbio'), 4: ('#e53935', 'errato / boa a terra'),
              7: ('#8e24aa', 'valore costante'), 8: ('#455a64', 'fuori range')}
    for f, (c, lab) in colori.items():
        s = v[v['qc_flag'] == f]
        if len(s):
            a1.scatter(s[tcol], s[hcol], s=4, color=c, label=f'flag {f}: {lab}', zorder=3)
    a1.set_ylabel('Hs [m]'); a1.set_title('Esito della validazione su Hs')
    a1.legend(fontsize=7, loc='upper left', markerscale=2); a1.grid(True, ls=':', alpha=0.6)

    cnt = df1['qc_flag'].value_counts().sort_index()
    a2.barh([f"{int(f)} - {vi.QC_FLAGS.get(int(f), '?')[:30]}" for f in cnt.index],
            cnt.values, color='#546e7a')
    for i, n in enumerate(cnt.values):
        a2.text(n, i, f" {n}", va='center', fontsize=8)
    a2.set_xlabel('numero di record'); a2.set_title('Quality flag ESEAS su Hs')
    a2.grid(True, axis='x', ls=':', alpha=0.6)

    mens = es.tabelle.get('mensile')
    if mens is not None and len(mens):
        etich = [f"{m:02d}/{str(a)[2:]}" for a, m in mens.index]
        c = ['#2e7d32' if x >= par.completezza_min_anno else '#c62828' for x in mens['completezza']]
        a3.bar(range(len(mens)), mens['completezza'].clip(upper=1), color=c)
        a3.axhline(par.completezza_min_anno, color='black', ls='--', lw=1,
                   label=f'soglia {par.completezza_min_anno:.0%}')
        passo = max(1, len(mens) // 18)
        a3.set_xticks(range(0, len(mens), passo))
        a3.set_xticklabels(etich[::passo], rotation=60, fontsize=7)
        a3.set_ylim(0, 1.05); a3.set_ylabel('frazione del mese coperta')
        a3.set_title('Completezza mensile della serie validata')
        a3.legend(fontsize=8); a3.grid(True, axis='y', ls=':', alpha=0.6)

    if len(df2):
        a4.hist(df2[hcol], bins=60, color='#1565c0', alpha=0.85)
        a4.set_yscale('log')
        a4.set_xlabel('Hs [m]'); a4.set_ylabel('frequenza (scala log)')
        a4.set_title(f'Distribuzione Hs validata (n = {len(df2)})')
        a4.grid(True, ls=':', alpha=0.6)

    fig.suptitle(f"Validazione ISPRA/RON - {par.stazione or 'stazione non dichiarata'}", fontsize=12)
    fig.tight_layout()
    return fig


def figura_analisi(res, tcol, hcol, par):
    fig, ax = plt.subplots(2, 2, figsize=(14, 9))
    a1, a2, a3, a4 = ax.ravel()
    dfa, mg = res['df_analisi'], res['merged']

    if mg is not None and len(mg) >= 50:
        a1.scatter(mg['hs_h'], mg['hs_m'], s=8, alpha=0.25, color='gray', label='coppie sincrone')
        lim = max(mg['hs_h'].max(), mg['hs_m'].max()) * 1.05
        a1.plot([0, lim], [0, lim], 'k--', lw=0.8, label='1:1')
        xs = np.linspace(0, lim, 200)
        cal, *_ = ae.quantile_mapping(mg['hs_h'].values, mg['hs_m'].values, xs, par.q_tail)
        a1.plot(xs, cal, 'r-', lw=1.6, label=f'quantile mapping (q_tail={par.q_tail:.2f})')
        pp = res.get('picchi_appaiati')
        if pp:
            a1.scatter(pp['X'], pp['Y'], s=45, facecolors='none', edgecolors='#0d47a1', lw=1.4,
                       label=f"colmi appaiati (R2={pp['r2']:.2f})")
        a1.set_xlabel('Hs hindcast [m]'); a1.set_ylabel('Hs misurato [m]')
        a1.set_title('Calibrazione hindcast - misura'); a1.legend(fontsize=8)
    else:
        a1.plot(dfa[tcol], dfa[hcol], lw=0.3, color='#90a4ae')
        a1.set_title('Serie di analisi (nessuna calibrazione)'); a1.set_ylabel('Hs [m]')
    a1.grid(True, ls=':', alpha=0.6)

    a2.plot(dfa[tcol], dfa[hcol], lw=0.3, color='#b0bec5', label='serie', zorder=1)
    a2.axhline(par.soglia_u, color='red', ls='--', lw=1, label=f'u = {par.soglia_u:.2f} m')
    a2.scatter(res['picchi_t'], res['picchi_v'], s=14, color='darkred', zorder=3,
               label=f"colmi POT (N={res['picchi_v'].size})")
    a2.set_ylabel('Hs [m]'); a2.set_title(f"Selezione dei colmi - {res['anni']:.1f} anni")
    a2.legend(fontsize=8, loc='upper left'); a2.grid(True, ls=':', alpha=0.6)

    pv, lam = res['picchi_v'], res['lambda']
    srt = np.sort(pv)[::-1]
    tr_emp = (srt.size + 1) / (lam * np.arange(1, srt.size + 1))
    trc = np.logspace(np.log10(1.0 / lam), np.log10(max(res['Tr']) * 1.5), 300)
    hsc = ae.livello_ritorno(par.soglia_u, res['xi'], res['sigma'], lam, trc)
    lo, hi = ae.intervalli_bootstrap(pv, par.soglia_u, res['anni'], trc,
                                     max(200, par.n_bootstrap // 4),
                                     1 - par.livello_confidenza, par.seme)
    a3.fill_between(trc, lo, hi, color='steelblue', alpha=0.18,
                    label=f'intervallo {par.livello_confidenza:.0%} (bootstrap)')
    a3.semilogx(trc, hsc, 'b-', lw=1.8, label='fit GPD')
    a3.scatter(tr_emp, srt, s=20, facecolors='none', edgecolors='black', label='empirici (Weibull)')
    sens = res.get('sensibilita')
    if sens is not None and len(sens):
        t_ref = par.tr_sensibilita[-1]
        vals = sens[f'Hs_{int(t_ref)}'].dropna()
        if len(vals):
            a3.errorbar([t_ref * 1.25], [vals.mean()],
                        yerr=[[vals.mean() - vals.min()], [vals.max() - vals.mean()]],
                        fmt='none', ecolor='#e65100', elinewidth=2, capsize=4,
                        label=f'escursione fra calibrazioni (Tr={int(t_ref)})')
    for t_, h_ in zip(res['Tr'], res['hr']):
        if t_ >= 2 and not np.isnan(h_):
            a3.scatter(t_, h_, color='red', s=26, zorder=5)
            a3.annotate(f'{h_:.2f}', (t_, h_), textcoords='offset points', xytext=(0, 8),
                        ha='center', fontsize=8)
    a3.set_xlabel('tempo di ritorno [anni]'); a3.set_ylabel('Hs [m]')
    a3.set_title('Livelli di ritorno GPD'); a3.set_ylim(bottom=par.soglia_u * 0.95)
    a3.legend(fontsize=7.5, loc='upper left'); a3.grid(True, which='both', ls=':', alpha=0.6)

    d = res['diagnostica']
    if len(d):
        a4.plot(d['u'], d['xi'], 'o-', ms=3, color='#c62828', label='xi')
        a4.axhline(0, color='gray', lw=0.6)
        a4.axvline(par.soglia_u, color='black', ls='--', lw=1, label=f'u = {par.soglia_u:.2f}')
        a4.set_xlabel('soglia u [m]'); a4.set_ylabel('xi', color='#c62828')
        b = a4.twinx()
        b.plot(d['u'], d['sigma_mod'], 's-', ms=3, color='#1565c0')
        b.set_ylabel('sigma* = sigma - xi*u', color='#1565c0')
        a4.set_title('Stabilita dei parametri GPD'); a4.grid(True, ls=':', alpha=0.6)
        a4.legend(fontsize=8, loc='upper left')
    fig.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------

class App:
    def __init__(self, root):
        self.root = root
        root.title(f"Validazione ISPRA e analisi degli estremi di moto ondoso - versione {VERSIONE}")
        root.geometry("1000x860")
        self.esito = self.esito_h = None
        self.w, self.chk = {}, {}
        self._stop_era5, self._coda_era5 = None, None

        nb = ttk.Notebook(root); nb.pack(fill='x', padx=10, pady=(10, 4))
        tabs = [ttk.Frame(nb) for _ in range(4)]
        for t, nome in zip(tabs, (' 1. Dati e stazione ', ' 2. Validazione ISPRA/RON ',
                                   ' 3. Analisi degli estremi ', ' 4. Download ERA5 ')):
            nb.add(t, text=nome)
        self._tab_dati(tabs[0]); self._tab_validazione(tabs[1])
        self._tab_analisi(tabs[2]); self._tab_era5(tabs[3])

        fb = tk.Frame(root); fb.pack(pady=4)
        tk.Button(fb, text="Carica config", command=self.carica_config).pack(side='left', padx=3)
        tk.Button(fb, text="Salva config", command=self.salva_config).pack(side='left', padx=3)
        tk.Button(fb, text="1. VALIDA DATI", bg='#ef6c00', fg='white', font=('Segoe UI', 9, 'bold'),
                  padx=10, pady=6, command=self.esegui_validazione).pack(side='left', padx=8)
        self.btn_diag = tk.Button(fb, text="2. DIAGNOSTICA SOGLIA", bg='#6a1b9a', fg='white',
                                  font=('Segoe UI', 9, 'bold'), padx=10, pady=6, state='disabled',
                                  command=self.esegui_diagnostica)
        self.btn_diag.pack(side='left', padx=4)
        self.btn_an = tk.Button(fb, text="3. ANALISI ESTREMI", bg='#1b5e20', fg='white',
                                font=('Segoe UI', 9, 'bold'), padx=10, pady=6, state='disabled',
                                command=self.esegui_analisi)
        self.btn_an.pack(side='left', padx=4)
        tk.Button(fb, text="Script ERA5", bg='#0d47a1', fg='white', font=('Segoe UI', 9, 'bold'),
                  padx=10, pady=6, command=self.genera_script_era5).pack(side='left', padx=8)

        self.txt = scrolledtext.ScrolledText(root, height=20, font=('Consolas', 9))
        self.txt.pack(fill='both', expand=True, padx=10, pady=(4, 10))
        self.log("Selezionare i file e premere '1. VALIDA DATI'.\n\n"
                 "Diagnostica e analisi restano disabilitate finche' la validazione non e'\n"
                 "stata eseguita: ISPRA par. 3.2.1 prescrive che il livello 2 si ottenga solo\n"
                 "a valle dei controlli di livello 1, mai direttamente dal dato grezzo.")

    # ---------------- costruzione ----------------

    def _campo(self, parent, chiave, etichetta, default, r, c, larghezza=11):
        tk.Label(parent, text=etichetta).grid(row=r, column=c, sticky='w',
                                              padx=(12 if c else 6, 2), pady=2)
        e = tk.Entry(parent, width=larghezza); e.insert(0, str(default))
        e.grid(row=r, column=c + 1, sticky='w', pady=2)
        self.w[chiave] = e
        return e

    def _spunta(self, parent, chiave, etichetta, default, r, c, span=2):
        v = tk.IntVar(value=1 if default else 0)
        tk.Checkbutton(parent, text=etichetta, variable=v).grid(row=r, column=c, columnspan=span,
                                                                sticky='w', padx=6)
        self.chk[chiave] = v

    def _tab_dati(self, t):
        for etic, k in (("File dati misurati (obbligatorio):", 'file_m'),
                        ("File hindcast / modello (consigliato: abilita i controlli V3 e V9):", 'file_h')):
            tk.Label(t, text=etic, font=('Segoe UI', 9, 'bold')).pack(anchor='w', padx=12, pady=(8, 2))
            f = tk.Frame(t); f.pack(fill='x', padx=12)
            e = tk.Entry(f); e.pack(side='left', fill='x', expand=True, ipady=3)
            tk.Button(f, text="Sfoglia...", command=lambda w=e: self.sfoglia(w)).pack(side='right', padx=(5, 0))
            self.w[k] = e

        g = tk.LabelFrame(t, text=" Nomi delle colonne (vuoto = parametro assente) ", padx=8, pady=4)
        g.pack(fill='x', padx=12, pady=6)
        tk.Label(g, text="", width=10).grid(row=0, column=0)
        for j, lab in enumerate(("Tempo", "Hs / Hm0", "Tp", "Tm", "Direzione")):
            tk.Label(g, text=lab, font=('Segoe UI', 8, 'bold')).grid(row=0, column=j + 1)
        for i, (pref, nome, dflt) in enumerate((('m', 'Misure', ("DATA", "Hs", "", "", "")),
                                                ('h', 'Hindcast', ("DATA", "Hs", "Tp", "Tm", "Dir")))):
            tk.Label(g, text=nome).grid(row=i + 1, column=0, sticky='w')
            for j, (k, d) in enumerate(zip(('time', 'hs', 'tp', 'tm', 'dir'), dflt)):
                e = tk.Entry(g, width=11); e.insert(0, d); e.grid(row=i + 1, column=j + 1, padx=2, pady=2)
                self.w[f'col_{pref}_{k}'] = e

        g2 = tk.LabelFrame(t, text=" Metadati della stazione di misura (ISPRA par. 3.1.3) ", padx=8, pady=4)
        g2.pack(fill='x', padx=12, pady=4)
        self._campo(g2, 'stazione', "Stazione:", "", 0, 0, 22)
        self._campo(g2, 'operatore', "Operatore:", "", 0, 2, 18)
        self._campo(g2, 'lat', "Latitudine (N):", "", 1, 0)
        self._campo(g2, 'lon', "Longitudine (E):", "", 1, 2)
        self._campo(g2, 'profondita', "Fondale (m):", "", 2, 0)
        self._campo(g2, 'gamma_fr', "gamma frangimento:", "0.55", 2, 2)
        tk.Label(g2, text="Tipo serie misurata:").grid(row=3, column=0, sticky='w', padx=6)
        self.tipo_m = tk.StringVar(value='strumento')
        ttk.Combobox(g2, textvariable=self.tipo_m, width=12, state='readonly',
                     values=('strumento', 'modello')).grid(row=3, column=1, sticky='w')

        g3 = tk.LabelFrame(t, text=" Punto di griglia dell'hindcast ", padx=8, pady=4)
        g3.pack(fill='x', padx=12, pady=4)
        self._campo(g3, 'lat_h', "Latitudine (N):", "", 0, 0)
        self._campo(g3, 'lon_h', "Longitudine (E):", "", 0, 2)
        tk.Label(g3, fg='#555', text="Usate per il download ERA5. Il limite di frangimento non si "
                 "applica al modello, che rappresenta il largo.").grid(row=1, column=0, columnspan=4,
                                                                       sticky='w', padx=6)

    def _tab_validazione(self, t):
        g = tk.LabelFrame(t, text=" V2 range fisico (ISPRA 3.2.2.5) ", padx=8, pady=3); g.pack(fill='x', padx=12, pady=3)
        self._campo(g, 'hs_min', "Hs min (m):", "0.05", 0, 0); self._campo(g, 'hs_max', "Hs max (m):", "25.0", 0, 2)
        self._campo(g, 'tp_min', "Tp min (s):", "1.0", 0, 4); self._campo(g, 'tp_max', "Tp max (s):", "25.0", 1, 0)
        self._campo(g, 'tm_min', "Tm min (s):", "1.0", 1, 2); self._campo(g, 'tm_max', "Tm max (s):", "20.0", 1, 4)

        g = tk.LabelFrame(t, text=" V3 boa a terra (RON 1.1.2)  ·  V4 blocco (ISPRA 3.2.2.3) ", padx=8, pady=3)
        g.pack(fill='x', padx=12, pady=3)
        self._campo(g, 'soglia_terra', "Hs soglia (m):", "0.20", 0, 0)
        self._campo(g, 'durata_terra', "durata min (h):", "48", 0, 2)
        self._campo(g, 'n_blocco', "n. valori costanti:", "4", 1, 0)
        self._campo(g, 'blocco_hs_min', "solo se Hs >= (m):", "0.30", 1, 2)

        g = tk.LabelFrame(t, text=" V5 spike (RON 1.1.4 / ISPRA 3.2.2.1) ", padx=8, pady=3); g.pack(fill='x', padx=12, pady=3)
        self._campo(g, 'spike_hs', "salto Hs (m):", "1.0", 0, 0); self._campo(g, 'spike_tp', "salto Tp (s):", "15.0", 0, 2)
        self._campo(g, 'spike_tm', "salto Tm (s):", "10.0", 0, 4); self._campo(g, 'finestra_h', "finestra (h):", "12", 1, 0)
        self._campo(g, 'n_sigma', "n. sigma:", "3.5", 1, 2)
        self._campo(g, 'scarto_rel', "scarto min (frazione):", "0.25", 1, 4)

        g = tk.LabelFrame(t, text=" V7 doppia entrata (RON 1.1.3)  ·  V8 lacune (ISPRA 3.2.2.4) ", padx=8, pady=3)
        g.pack(fill='x', padx=12, pady=3)
        self._campo(g, 'ripidita', "ripidita max:", "0.0625", 0, 0)
        self._campo(g, 'sett_da', "settore terra da (N):", "", 0, 2)
        self._campo(g, 'sett_a', "settore terra a (N):", "", 0, 4)
        self._spunta(g, 'integra', "integra le lacune brevi (flag 2)", True, 1, 0)
        self._campo(g, 'n_interp', "max dati interpolabili:", "1", 1, 2)

        g = tk.LabelFrame(t, text=" V9 confronto con il riferimento (ISPRA livello 2) ", padx=8, pady=3)
        g.pack(fill='x', padx=12, pady=3)
        self._spunta(g, 'usa_rif', "usa l'hindcast validato come riferimento", True, 0, 0, 4)
        self._campo(g, 'hs_calma', "V3: calma se rif. < (m):", "", 1, 0)
        self._campo(g, 'hs_rif_min', "V9: mare formato se rif. >= (m):", "", 1, 2)
        self._campo(g, 'durata_rif', "V9: durata min (h):", "6", 2, 0)
        self._campo(g, 'toll_rif', "tolleranza (min):", "", 2, 2)
        tk.Label(g, fg='#555', text="Vuoto = automatico: 25 e 75 percentile del riferimento, "
                 "meta' del suo passo.").grid(row=3, column=0, columnspan=6, sticky='w', padx=6)

        g = tk.LabelFrame(t, text=" Copertura e livello 2 ", padx=8, pady=3); g.pack(fill='x', padx=12, pady=3)
        self._campo(g, 'compl_min', "completezza min:", "0.70", 0, 0)
        self._campo(g, 'mesi_inv', "stagione energetica (mesi):", "", 0, 2, 16)
        tk.Label(g, fg='#555', text="vuoto = i 6 mesi con Hs media piu' alta").grid(row=0, column=4, sticky='w')
        f = tk.Frame(g); f.grid(row=1, column=0, columnspan=6, sticky='w', pady=(4, 0))
        tk.Label(f, text="Flag ammessi al livello 2:", font=('Segoe UI', 9, 'bold')).pack(side='left')
        self.flag_vars = {}
        for fl in (1, 2, 3, 5):
            v = tk.IntVar(value=1 if fl in (1, 2, 5) else 0)
            tk.Checkbutton(f, text=f"{fl} {vi.QC_FLAGS[fl][:18]}", variable=v).pack(side='left', padx=3)
            self.flag_vars[fl] = v

    def _tab_analisi(self, t):
        g = tk.LabelFrame(t, text=" Selezione dei colmi ", padx=8, pady=4); g.pack(fill='x', padx=12, pady=4)
        self._campo(g, 'soglia_u', "Soglia u (m):", "", 0, 0)
        tk.Label(g, fg='#555', text="vuoto = scelta automatica sulla serie calibrata").grid(row=0, column=4, sticky='w')
        self._campo(g, 'separazione', "Separazione (h):", "48", 0, 2)

        g = tk.LabelFrame(t, text=" Calibrazione dell'hindcast ", padx=8, pady=4); g.pack(fill='x', padx=12, pady=4)
        tk.Label(g, text="Metodo:").grid(row=0, column=0, sticky='w', padx=6)
        self.metodo = tk.StringVar(value='qmap')
        ttk.Combobox(g, textvariable=self.metodo, width=12, state='readonly',
                     values=('qmap', 'lineare', 'picchi', 'nessuna')).grid(row=0, column=1, sticky='w')
        self._campo(g, 'q_tail', "q_tail:", "0.95", 0, 2)
        self._campo(g, 'tolleranza', "Tolleranza (min):", "", 1, 0)
        self._campo(g, 'finestra_picchi', "Finestra colmi (h):", "12", 1, 2)
        self._campo(g, 'u_cal', "u calibrazione (m):", "", 2, 0)
        tk.Label(g, text="vuoti = automatici (95 percentile; meta' passo)", fg='#555').grid(row=2, column=2, columnspan=2, sticky='w', padx=12)
        self._campo(g, 'q_sens', "q_tail per sensibilita':", "0.80,0.90,0.95", 3, 0, 16)
        self._campo(g, 'tr_sens', "Tr per sensibilita':", "50,100", 3, 2, 12)

        g = tk.LabelFrame(t, text=" Stima e incertezza ", padx=8, pady=4); g.pack(fill='x', padx=12, pady=4)
        self._campo(g, 'tempi_ritorno', "Tempi di ritorno (anni):", "1,2,5,10,20,50,100,200", 0, 0, 26)
        self._campo(g, 'n_boot', "N. bootstrap:", "1000", 1, 0)
        self._campo(g, 'conf', "Livello confidenza:", "0.95", 1, 2)
        self._campo(g, 'seme', "Seme casuale:", "42", 2, 0)

        g = tk.LabelFrame(t, text=" Limiti di plausibilita' (solo avvisi) ", padx=8, pady=4); g.pack(fill='x', padx=12, pady=4)
        self._campo(g, 'lam_min', "lambda min:", "2.0", 0, 0); self._campo(g, 'lam_max', "lambda max:", "12.0", 0, 2)
        self._campo(g, 'xi_min', "xi min:", "-0.30", 1, 0); self._campo(g, 'xi_max', "xi max:", "0.20", 1, 2)
        self._campo(g, 'anni_min', "anni min consigliati:", "5", 2, 0)

    def _tab_era5(self, t):
        g = tk.LabelFrame(t, text=" Parametri del download ", padx=8, pady=6); g.pack(fill='x', padx=12, pady=(10, 4))
        self._campo(g, 'era5_anno0', "Anno iniziale:", "1990", 0, 0)
        self._campo(g, 'era5_anno1', "Anno finale:", str(pd.Timestamp.today().year), 0, 2)
        self._campo(g, 'era5_raggio', "Semi-lato bbox (gradi):", "0.5", 1, 0)

        g = tk.LabelFrame(t, text=" Copernicus CDS ", padx=8, pady=6); g.pack(fill='x', padx=12, pady=4)
        tk.Label(g, text="Token personale CDS:").grid(row=0, column=0, sticky='w', padx=6, pady=2)
        e = tk.Entry(g, width=44, show='*'); e.grid(row=0, column=1, columnspan=3, sticky='w', pady=2)
        self.w['cds_key'] = e
        tk.Label(g, fg='#555', text="Facoltativo: vuoto = si usa il file .cdsapirc della cartella utente. "
                 "Non viene mai salvato nella configurazione.").grid(row=1, column=0, columnspan=4, sticky='w', padx=6)
        tk.Label(g, text="Cartella di destinazione:").grid(row=2, column=0, sticky='w', padx=6, pady=(6, 2))
        e = tk.Entry(g, width=44); e.grid(row=2, column=1, columnspan=2, sticky='w', pady=(6, 2))
        self.w['era5_cartella'] = e
        tk.Button(g, text="Sfoglia...", command=self.sfoglia_cartella_era5).grid(row=2, column=3, sticky='w', padx=4)
        tk.Label(g, fg='#555', text="Vuoto = cartella del file di misura.").grid(row=3, column=0, columnspan=4, sticky='w', padx=6)

        f = tk.Frame(t); f.pack(anchor='w', padx=12, pady=6)
        self.btn_era5 = tk.Button(f, text="Scarica ERA5", bg='#0d47a1', fg='white',
                                  font=('Segoe UI', 9, 'bold'), padx=10, pady=4,
                                  command=self.scarica_era5)
        self.btn_era5.pack(side='left', padx=(2, 6))
        self.btn_era5_stop = tk.Button(f, text="Interrompi", state='disabled', padx=8, pady=4,
                                       command=self.interrompi_era5)
        self.btn_era5_stop.pack(side='left')
        tk.Label(t, justify='left', fg='#333',
                 text="Le coordinate sono quelle del punto di griglia (scheda 1). Si usa il nodo piu'\n"
                      "vicino con dati d'onda; nodo e distanza sono riportati nel registro.\n\n"
                      "L'anno finale deve coprire tutto il periodo di misura validato: senza\n"
                      "sovrapposizione la calibrazione e i controlli V3/V9 sono impossibili.\n\n"
                      "Prima del primo download: accettare la licenza del dataset ERA5 single levels\n"
                      "sul sito Copernicus. Il download si puo' interrompere e riprendere."
                 ).pack(anchor='w', padx=14, pady=4)

    # ---------------- lettura parametri ----------------

    def sfoglia(self, entry):
        fn = filedialog.askopenfilename(filetypes=[("Dati", "*.csv *.xlsx *.xls *.nc"), ("Tutti", "*.*")])
        if fn:
            entry.delete(0, tk.END); entry.insert(0, fn)

    def log(self, testo):
        self.txt.delete('1.0', tk.END); self.txt.insert(tk.END, testo)
        self.txt.see('1.0'); self.root.update()

    def _accoda(self, testo):
        self.txt.insert(tk.END, testo + "\n"); self.txt.see(tk.END)

    def sfoglia_cartella_era5(self):
        d = filedialog.askdirectory()
        if d:
            self.w['era5_cartella'].delete(0, tk.END); self.w['era5_cartella'].insert(0, d)

    def _f(self, k, default=np.nan):
        s = self.w[k].get().strip().replace(',', '.')
        return float(s) if s else default

    def _i(self, k, default=0):
        v = self._f(k, default)
        return int(v) if not np.isnan(v) else default

    def _lista(self, k, tipo=float):
        return tuple(tipo(float(x)) for x in self.w[k].get().replace(';', ',').split(',') if x.strip())

    def _colonne(self, pref):
        c = {k: self.w[f'col_{pref}_{k}'].get().strip() for k in ('time', 'hs', 'tp', 'tm', 'dir')}
        c = {k: v for k, v in c.items() if v}
        if 'time' not in c or 'hs' not in c:
            raise ValueError("Le colonne del tempo e della Hs sono obbligatorie.")
        return c

    def _par_validazione(self):
        flag = tuple(f for f, v in self.flag_vars.items() if v.get())
        if not flag:
            raise ValueError("Selezionare almeno un quality flag per il livello 2.")
        return vi.ParametriValidazione(
            stazione=self.w['stazione'].get().strip(), operatore=self.w['operatore'].get().strip(),
            tipo_serie=self.tipo_m.get(), lat=self._f('lat'), lon=self._f('lon'),
            profondita_m=self._f('profondita'), gamma_frangimento=self._f('gamma_fr', 0.55),
            hs_min=self._f('hs_min', 0.05), hs_max=self._f('hs_max', 25.0),
            tp_min=self._f('tp_min', 1.0), tp_max=self._f('tp_max', 25.0),
            tm_min=self._f('tm_min', 1.0), tm_max=self._f('tm_max', 20.0),
            soglia_boa_terra=self._f('soglia_terra', 0.20), durata_boa_terra_h=self._f('durata_terra', 48.0),
            n_costanti_blocco=self._i('n_blocco', 4), blocco_hs_min=self._f('blocco_hs_min', 0.30),
            spike_hs=self._f('spike_hs', 1.0), spike_tp=self._f('spike_tp', 15.0),
            spike_tm=self._f('spike_tm', 10.0), finestra_mobile_h=self._f('finestra_h', 12.0),
            n_sigma_mobile=self._f('n_sigma', 3.5), scarto_min_rel=self._f('scarto_rel', 0.25),
            ripidita_max=self._f('ripidita', 0.0625),
            settore_terra_da=self._f('sett_da'), settore_terra_a=self._f('sett_a'),
            integra_lacune=bool(self.chk['integra'].get()), n_max_interp=self._i('n_interp', 1),
            usa_riferimento=bool(self.chk['usa_rif'].get()), hs_calma_rif=self._f('hs_calma'),
            hs_rif_min=self._f('hs_rif_min'), durata_rif_h=self._f('durata_rif', 6.0),
            tolleranza_rif_min=self._f('toll_rif'),
            completezza_min_anno=self._f('compl_min', 0.70),
            mesi_invernali=self._lista('mesi_inv', int), flag_validi=flag)

    def _par_analisi(self):
        return ae.ParametriAnalisi(
            soglia_u=self._f('soglia_u'), separazione_h=self._f('separazione', 48.0),
            metodo_calibrazione=self.metodo.get(), q_tail=self._f('q_tail', 0.95),
            tolleranza_merge_min=self._f('tolleranza'),
            finestra_picchi_h=self._f('finestra_picchi', 12.0), u_calibrazione=self._f('u_cal'),
            tempi_ritorno=self._lista('tempi_ritorno', int), n_bootstrap=self._i('n_boot', 1000),
            livello_confidenza=self._f('conf', 0.95), seme=self._i('seme', 42),
            lambda_min=self._f('lam_min', 2.0), lambda_max=self._f('lam_max', 12.0),
            xi_min_atteso=self._f('xi_min', -0.3), xi_max_atteso=self._f('xi_max', 0.2),
            anni_min=self._f('anni_min', 5.0), q_tail_sensibilita=self._lista('q_sens'),
            tr_sensibilita=self._lista('tr_sens', int))

    def _cartella(self):
        return os.path.dirname(self.w['file_m'].get().strip()) or '.'

    # ---------------- azioni ----------------

    def esegui_validazione(self):
        try:
            cm = self._colonne('m')
            par = self._par_validazione()
            pm = self.w['file_m'].get().strip()
            if not pm or not os.path.exists(pm):
                raise ValueError("Selezionare un file di dati misurati valido.")
            out = self._cartella()
            self.log("Validazione in corso...\n")
            testo, files = "", []

            # 1) hindcast per primo: diventa il riferimento per V3 e V9
            self.esito_h, rif = None, None
            ph = self.w['file_h'].get().strip()
            if ph and os.path.exists(ph):
                ch = self._colonne('h')
                par_h = self._par_validazione()
                par_h.stazione = (par.stazione + " - hindcast").strip(' -')
                par_h.tipo_serie = 'modello'
                par_h.lat, par_h.lon = self._f('lat_h'), self._f('lon_h')
                par_h.profondita_m = np.nan
                self.esito_h = vi.valida(mappa_colonne(carica_grezzo(ph), ch), ch, par_h)
                files += vi.salva_esito(self.esito_h, out, "validazione_hindcast", salva_livello0=False)
                rif = self.esito_h.livello2[[ch['time'], ch['hs']]]

            # 2) misure, con il riferimento
            self.esito = vi.valida(mappa_colonne(carica_grezzo(pm), cm), cm, par, riferimento=rif)
            files += vi.salva_esito(self.esito, out, "validazione_misure")
            testo = '\n'.join(self.esito.registro)
            if self.esito_h is not None:
                testo += ("\n\n" + "#" * 78 + "\nVALIDAZIONE DELLA SERIE HINDCAST (riferimento)\n"
                          "V3 e V4 non si applicano a un modello numerico\n" + "#" * 78 + "\n\n"
                          + '\n'.join(self.esito_h.registro))

            fig = figura_validazione(self.esito, cm['time'], cm['hs'], par, rif)
            fp = os.path.join(out, "validazione_grafico.png"); fig.savefig(fp, dpi=150); files.append(fp)
            self.log(testo + "\n\nFile prodotti:\n" + '\n'.join("  " + f for f in files))
            self.btn_diag.config(state='normal'); self.btn_an.config(state='normal')
            plt.show()
        except Exception as e:
            self.log(f"ERRORE IN VALIDAZIONE\n\n{e}")
            messagebox.showerror("Errore", str(e))

    def _serie_validate(self):
        if self.esito is None:
            raise ValueError("Eseguire prima la validazione.")
        cm = self._colonne('m')
        tc, hc = cm['time'], cm['hs']
        m = self.esito.livello2[[tc, hc]]
        h = None
        if self.esito_h is not None:
            ch = self._colonne('h')
            h = self.esito_h.livello2[[ch['time'], ch['hs']]].rename(
                columns={ch['time']: tc, ch['hs']: hc})
        return m, h, tc, hc

    def esegui_diagnostica(self):
        try:
            m, h, tc, hc = self._serie_validate()
            par = self._par_analisi()
            df = h if (h is not None and ae.anni_effettivi(h[tc]) > ae.anni_effettivi(m[tc])) else m
            nome = "hindcast" if df is h else "misure"
            q = df[hc].quantile([0.95, 0.999]).values
            anni = ae.anni_effettivi(df[tc])
            d = ae.diagnostica_soglia(df[tc], df[hc], ae.griglia_soglie(df[hc]),
                                      par.separazione_h, anni)
            if d.empty:
                raise ValueError("Nessuna soglia con colmi sufficienti.")
            sug = ae.soglia_suggerita(d, par.lambda_min, par.lambda_max)
            t = (f"DIAGNOSTICA DI SOGLIA (serie {nome} validata, {ae.anni_effettivi(df[tc]):.1f} anni)\n\n"
                 "Scegliere la soglia piu' bassa oltre la quale xi e sigma* restano stabili,\n"
                 f"con lambda fra {par.lambda_min:.0f} e {par.lambda_max:.0f} eventi/anno.\n\n"
                 + d.to_string(index=False))
            if sug:
                t += f"\n\nSoglia suggerita dal criterio di stabilita': u = {sug:.2f} m"
                ss = ae.sensibilita_separazione(df[tc], df[hc], sug, anni)
                t += ("\n\nSENSIBILITA' ALLA SEPARAZIONE FRA MAREGGIATE (a u suggerita)\n"
                      + ss.to_string(index=False)
                      + "\nSe N cambia molto fra 24 e 72 h, le mareggiate del sito durano piu' del"
                        "\nvalore scelto: aumentare la separazione.")
            if nome == "hindcast":
                t += ("\n\nNota: la diagnostica e' sull'hindcast NON calibrato. Lasciando vuota la"
                      "\nsoglia, l'analisi la sceglie da se' sulla serie calibrata.")
            self.log(t)
            d.to_csv(os.path.join(self._cartella(), "diagnostica_soglia.csv"), sep=';', decimal=',', index=False)
        except Exception as e:
            self.log(f"ERRORE\n\n{e}"); messagebox.showerror("Errore", str(e))

    def esegui_analisi(self):
        try:
            m, h, tc, hc = self._serie_validate()
            par = self._par_analisi()
            self.log("Analisi in corso (con la sensibilita' alla calibrazione puo' richiedere "
                     "qualche decina di secondi)...\n")
            res = ae.analizza(m, h, tc, hc, par)
            par = res['par']          # con i parametri automatici risolti
            out = self._cartella()
            res['risultati'].to_csv(os.path.join(out, "livelli_di_ritorno.csv"), sep=';', decimal=',', index=False)
            pd.DataFrame({'DATA': res['picchi_t'], 'Hs': res['picchi_v']}).to_csv(
                os.path.join(out, "colmi_POT.csv"), sep=';', decimal=',', index=False)
            if res.get('sensibilita') is not None:
                res['sensibilita'].to_csv(os.path.join(out, "sensibilita_calibrazione.csv"),
                                          sep=';', decimal=',', index=False)
            intest = ("Analisi su serie di livello 2 validate (ISPRA par. 3.2, RON 1.1.1-1.1.5).\n"
                      f"Parametri: {json.dumps(par.to_dict(), default=str)}\n" + "=" * 70 + "\n\n")
            with open(os.path.join(out, "report_analisi.txt"), 'w', encoding='utf-8') as f:
                f.write(intest + res['log'])
            fig = figura_analisi(res, tc, hc, par)
            fig.savefig(os.path.join(out, "analisi_estremi.png"), dpi=150)
            self.log(intest + res['log'] + f"\n\nOutput salvati in: {out}")
            plt.show()
        except Exception as e:
            self.log(f"ERRORE IN ANALISI\n\n{e}"); messagebox.showerror("Errore", str(e))

    # ---------------- configurazione ----------------

    def salva_config(self):
        fn = filedialog.asksaveasfilename(defaultextension='.json', filetypes=[("JSON", "*.json")])
        if not fn:
            return
        d = {k: w.get() for k, w in self.w.items() if k != 'cds_key'}   # il token non si salva
        d.update({f'_chk_{k}': v.get() for k, v in self.chk.items()})
        d['_metodo'], d['_tipo_m'] = self.metodo.get(), self.tipo_m.get()
        d['_flag'] = [f for f, v in self.flag_vars.items() if v.get()]
        with open(fn, 'w', encoding='utf-8') as f:
            json.dump(d, f, indent=2, ensure_ascii=False)
        messagebox.showinfo("Configurazione", f"Salvata in\n{fn}")

    def carica_config(self):
        fn = filedialog.askopenfilename(filetypes=[("JSON", "*.json")])
        if not fn:
            return
        with open(fn, encoding='utf-8') as f:
            d = json.load(f)
        for k, w in self.w.items():
            if k in d:
                w.delete(0, tk.END); w.insert(0, d[k])
        for k, v in self.chk.items():
            if f'_chk_{k}' in d:
                v.set(d[f'_chk_{k}'])
        if '_metodo' in d: self.metodo.set(d['_metodo'])
        if '_tipo_m' in d: self.tipo_m.set(d['_tipo_m'])
        if '_flag' in d:
            for fl, v in self.flag_vars.items():
                v.set(1 if fl in d['_flag'] else 0)
        self.log(f"Configurazione caricata da {fn}")

    # ---------------- ERA5 ----------------

    def _par_era5(self):
        lat, lon = self._f('lat_h'), self._f('lon_h')
        r = self._f('era5_raggio', 0.5)
        a0, a1 = self._i('era5_anno0', 1990), self._i('era5_anno1', pd.Timestamp.today().year)
        if np.isnan(lat) or np.isnan(lon):
            raise ValueError("Inserire le coordinate del punto di griglia nella scheda 1.")
        if a1 < a0:
            raise ValueError("L'anno finale precede quello iniziale.")
        return lat, lon, r, a0, a1

    def _cartella_era5(self):
        c = self.w['era5_cartella'].get().strip()
        if c:
            return c
        if self.w['file_m'].get().strip():
            return self._cartella()
        raise ValueError("Indicare la cartella di destinazione (scheda 4) o il file di misura (scheda 1).")

    def scarica_era5(self, sincrono=False):
        """Download nella cartella scelta. In background, per non bloccare la
        finestra; sincrono=True serve ai collaudi."""
        try:
            lat, lon, r, a0, a1 = self._par_era5()
            cart = self._cartella_era5()
            os.makedirs(cart, exist_ok=True)
        except Exception as e:
            messagebox.showerror("Errore", str(e)); return
        chiave = self.w['cds_key'].get().strip() or None
        self.log(f"DOWNLOAD ERA5 - nodo richiesto {lat} N {lon} E, anni {a0}-{a1}\n"
                 f"Token: {'inserito nella scheda 4' if chiave else 'dal file .cdsapirc'}\n\n")
        if sincrono:
            try:
                ris = era5.esegui(lat, lon, r, a0, a1, cart, chiave, log=self._accoda)
                self._fine_era5(ris)
            except Exception as e:
                self._accoda(f"\nERRORE: {e}")
            return
        self._stop_era5, self._coda_era5 = threading.Event(), queue.Queue()
        self.btn_era5.config(state='disabled'); self.btn_era5_stop.config(state='normal')

        def lavoro():
            try:
                ris = era5.esegui(lat, lon, r, a0, a1, cart, chiave,
                                  log=lambda m: self._coda_era5.put(('log', m)), stop=self._stop_era5)
                self._coda_era5.put(('fine', ris))
            except Exception as e:
                self._coda_era5.put(('errore', e))
        threading.Thread(target=lavoro, daemon=True).start()
        self.root.after(300, self._controlla_era5)

    def _controlla_era5(self):
        try:
            while True:
                tipo, val = self._coda_era5.get_nowait()
                if tipo == 'log':
                    self._accoda(val)
                    continue
                self.btn_era5.config(state='normal'); self.btn_era5_stop.config(state='disabled')
                if tipo == 'fine':
                    self._fine_era5(val)
                else:
                    self._accoda(f"\nERRORE: {val}")
                    if not isinstance(val, era5.Interrotto):
                        messagebox.showerror("Download ERA5", str(val))
                return
        except queue.Empty:
            self.root.after(300, self._controlla_era5)

    def interrompi_era5(self):
        if self._stop_era5 is not None:
            self._stop_era5.set()
            self._accoda("Interruzione richiesta: termina il trimestre in corso, poi si ferma.")

    def _fine_era5(self, ris):
        self.w['file_h'].delete(0, tk.END); self.w['file_h'].insert(0, ris['csv'])
        for k, v in zip(('time', 'hs', 'tp', 'tm', 'dir'), ('DATA', 'Hs', 'Tp', 'Tm', 'Dir')):
            self.w[f'col_h_{k}'].delete(0, tk.END); self.w[f'col_h_{k}'].insert(0, v)
        self._accoda(f"\nFile hindcast impostato nella scheda 1: {ris['csv']}\n"
                     f"Punto di griglia nella scheda 1 NON modificato: se diverso, inserire il nodo usato "
                     f"({ris['nodo_lat']:.3f} N, {ris['nodo_lon']:.3f} E).")

    @staticmethod
    def _sorgente_era5():
        base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(base, 'era5.py'), encoding='utf-8') as f:
            return f.read().split("# --- fine del modulo")[0].rstrip() + "\n"

    def genera_script_era5(self):
        """Script autonomo per chi usa Python: stesso codice del pulsante Scarica ERA5."""
        try:
            lat, lon, r, a0, a1 = self._par_era5()
            cart = self._cartella_era5()
        except Exception as e:
            messagebox.showerror("Errore", str(e)); return
        script = (self._sorgente_era5() +
                  f"\n\nif __name__ == \"__main__\":\n"
                  f"    # generato da main_gui.py versione {VERSIONE}; scrive nella cartella corrente\n"
                  f"    esegui({lat}, {lon}, {r}, {a0}, {a1}, '.')\n")
        fn = os.path.join(cart, "download_era5.py")
        with open(fn, 'w', encoding='utf-8') as f:
            f.write(script)
        messagebox.showinfo("Script generato",
                            f"Creato:\n{fn}\n\nBounding box [N,W,S,E]: {era5.area_bbox(lat, lon, r)}\n"
                            f"Periodo: {a0} - {a1}\n\n"
                            "Requisiti e configurazione Copernicus sono scritti in testa\n"
                            "allo script. Senza Python usare il pulsante Scarica ERA5.")


def autotest(percorso, caso=None):
    """Verifica che l'eseguibile contenga tutto il necessario (usata dalla
    costruzione su GitHub): librerie, backend grafico, netCDF, cdsapi. Con
    caso = cartella del caso oceanico di collaudo, esegue anche validazione e
    analisi complete dentro l'eseguibile."""
    import tempfile, traceback
    righe, ok = [f"versione {VERSIONE}"], True
    try:
        import scipy.stats, matplotlib, xarray as xr, cdsapi  # noqa: F401
        righe.append(f"backend grafico: {matplotlib.get_backend()}")
        d = tempfile.mkdtemp()
        f = os.path.join(d, 'prova.nc')
        xr.Dataset({'swh': ('t', np.arange(3.0))}, coords={'t': [0, 1, 2]}).to_netcdf(f, engine='netcdf4')
        with xr.open_dataset(f, engine='netcdf4') as ds:
            assert float(ds['swh'].sum()) == 3.0
        righe.append("netCDF: scrittura e lettura ok")
        xi, sg, _ = ae.fit_gpd(np.random.default_rng(1).exponential(1, 200) + 2, 2)
        righe.append(f"GPD: xi = {xi:+.3f}")
        App._sorgente_era5()
        righe.append("sorgente era5.py incluso")
        r = tk.Tk(); r.withdraw(); App(r); r.update(); r.destroy()
        righe.append("finestra creata")
        if caso:
            cm = {'time': 'Timestamp', 'hs': 'Hm0'}
            ch = {'time': 'time', 'hs': 'swh', 'tp': 'pp1d', 'tm': 'mwp', 'dir': 'mwd'}
            eh = vi.valida(carica_grezzo(os.path.join(caso, 'hindcast_3h.csv')), ch,
                           vi.ParametriValidazione(tipo_serie='modello'))
            rif = eh.livello2[['time', 'swh']]
            em = vi.valida(carica_grezzo(os.path.join(caso, 'boa_30min.csv')), cm,
                           vi.ParametriValidazione(lat=-38.5, lon=141.2), riferimento=rif)
            h = eh.livello2[['time', 'swh']].rename(columns={'time': 'Timestamp', 'swh': 'Hm0'})
            res = ae.analizza(em.livello2[['Timestamp', 'Hm0']], h, 'Timestamp', 'Hm0',
                              ae.ParametriAnalisi())
            h100 = float(res['risultati'].set_index('Tr_anni').loc[100, 'Hs_m'])
            righe.append(f"caso oceanico: Hs100 = {h100:.2f} m (collaudo: 28.78)")
            assert abs(h100 - 28.78) < 0.05, "Hs100 diverso dal collaudo"
    except Exception:
        ok = False
        righe.append(traceback.format_exc())
    righe.append("AUTOTEST " + ("SUPERATO" if ok else "FALLITO"))
    with open(percorso, 'w', encoding='utf-8') as f:
        f.write('\n'.join(righe) + '\n')
    return ok


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == '--autotest':
        sys.exit(0 if autotest(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None) else 1)
    root = tk.Tk()
    App(root)
    root.mainloop()
