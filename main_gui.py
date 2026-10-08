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
import json
import numpy as np
import pandas as pd
import matplotlib
import matplotlib.pyplot as plt
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, scrolledtext

import validazione_ispra as vi
import analisi_estremi as ae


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
        root.title("Validazione ISPRA e analisi degli estremi di moto ondoso")
        root.geometry("1000x860")
        self.esito = self.esito_h = None
        self.w, self.chk = {}, {}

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
        g = tk.LabelFrame(t, text=" Parametri del download ", padx=8, pady=6); g.pack(fill='x', padx=12, pady=10)
        self._campo(g, 'era5_anno0', "Anno iniziale:", "1990", 0, 0)
        self._campo(g, 'era5_anno1', "Anno finale:", str(pd.Timestamp.today().year), 0, 2)
        self._campo(g, 'era5_raggio', "Semi-lato bbox (gradi):", "0.5", 1, 0)
        tk.Label(t, justify='left', fg='#333',
                 text="Le coordinate sono quelle del punto di griglia (scheda 1).\n\n"
                      "L'anno finale deve coprire tutto il periodo di misura validato: senza\n"
                      "sovrapposizione la calibrazione e i controlli V3/V9 sono impossibili.\n\n"
                      "Lo script estrae Hs, direzione, Tm e Tp: attivano i test V6 e V7 e\n"
                      "permettono in futuro una calibrazione per settore direzionale."
                 ).pack(anchor='w', padx=14, pady=8)

    # ---------------- lettura parametri ----------------

    def sfoglia(self, entry):
        fn = filedialog.askopenfilename(filetypes=[("Dati", "*.csv *.xlsx *.xls *.nc"), ("Tutti", "*.*")])
        if fn:
            entry.delete(0, tk.END); entry.insert(0, fn)

    def log(self, testo):
        self.txt.delete('1.0', tk.END); self.txt.insert(tk.END, testo)
        self.txt.see('1.0'); self.root.update()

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
        d = {k: w.get() for k, w in self.w.items()}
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

    def genera_script_era5(self):
        try:
            lat, lon = self._f('lat_h'), self._f('lon_h')
            r = self._f('era5_raggio', 0.5)
            a0, a1 = self._i('era5_anno0', 1990), self._i('era5_anno1',
                                                          pd.Timestamp.today().year)
            if np.isnan(lat) or np.isnan(lon):
                raise ValueError("Inserire le coordinate del punto di griglia nella scheda 1.")
        except Exception as e:
            messagebox.showerror("Errore", str(e)); return

        area = [round(lat + r, 2), round(lon - r, 2), round(lat - r, 2), round(lon + r, 2)]
        script = f'''"""
download_era5.py - generato da main_gui.py (versione 2.2)

Scarica da Copernicus le onde ERA5 (Hs, direzione media, Tm, Tp) attorno al
punto di griglia e le salva in era5_hindcast_point.csv, pronte per la riga
"Hindcast" della scheda 1 (colonne DATA, Hs, Dir, Tm, Tp).

Prima di lanciarlo:
  1. account su https://cds.climate.copernicus.eu e licenza del dataset
     "ERA5 hourly data on single levels from 1940 to present" accettata in
     fondo al modulo di download della pagina del dataset;
  2. file .cdsapirc nella cartella utente (Windows: C:/Users/<nome>/.cdsapirc)
     con le due righe
         url: https://cds.climate.copernicus.eu/api
         key: <token personale, dalla pagina del profilo CDS>
  3. pip install "cdsapi>=0.7.7" xarray netCDF4

Si puo' interrompere e rilanciare: i trimestri gia' scaricati sono saltati.
"""
import os, glob, zipfile, shutil
import numpy as np
import pandas as pd
import xarray as xr

area = {area}          # [Nord, Ovest, Sud, Est]
point_lat, point_lon = {lat}, {lon}
start_year, end_year = {a0}, {a1}

nc_folder = "era5_nc_files"
os.makedirs(nc_folder, exist_ok=True)
quarters = [("q1", ["01","02","03"]), ("q2", ["04","05","06"]),
            ("q3", ["07","08","09"]), ("q4", ["10","11","12"])]

_client = None


def client():
    # creato solo se c'e' davvero qualcosa da scaricare
    global _client
    if _client is None:
        import cdsapi
        _client = cdsapi.Client()
    return _client


def scompatta(tmp, base):
    # Il CDS puo' restituire uno zip anche chiedendo netCDF non archiviato
    # (variabili separate per stepType): si estraggono tutti i .nc.
    with zipfile.ZipFile(tmp) as z:
        membri = [m for m in z.namelist() if m.endswith('.nc')]
        for i, m in enumerate(membri):
            with z.open(m) as src, open(f"{{base}}_{{i}}.nc", 'wb') as dst:
                shutil.copyfileobj(src, dst)
    os.remove(tmp)


mancanti = []
for year in range(start_year, end_year + 1):
    for q, months in quarters:
        base = os.path.join(nc_folder, f"era5_wave_{{year}}_{{q}}")
        if glob.glob(base + "*.nc"):
            continue
        tmp = base + ".tmp"
        print(f"Download {{year}} {{q.upper()}}...")
        try:
            client().retrieve('reanalysis-era5-single-levels', {{
                'product_type': ['reanalysis'],
                'data_format': 'netcdf',
                'download_format': 'unarchived',
                'variable': ['significant_height_of_combined_wind_waves_and_swell',
                             'mean_wave_direction',
                             'mean_wave_period',
                             'peak_wave_period'],
                'year': [str(year)], 'month': months,
                'day': [f"{{d:02d}}" for d in range(1, 32)],
                'time': [f"{{h:02d}}:00" for h in range(24)],
                'area': area,
            }}, tmp)
            if zipfile.is_zipfile(tmp):
                scompatta(tmp, base)
            else:
                os.replace(tmp, base + ".nc")
        except Exception as e:
            mancanti.append(f"{{year}} {{q}}")
            print(f"Errore {{year}} {{q}}: {{e}}")
            if os.path.exists(tmp):
                os.remove(tmp)


def trova(nomi, *chiavi):
    for c_ in nomi:
        if any(k in c_.lower() for k in chiavi):
            return c_
    return None


def dist_km(la1, lo1, la2, lo2):
    p = np.pi / 180
    a = (np.sin((la2 - la1) * p / 2) ** 2 +
         np.cos(la1 * p) * np.cos(la2 * p) * np.sin((lo2 - lo1) * p / 2) ** 2)
    return 2 * 6371.0 * np.arcsin(np.sqrt(a))


files = sorted(glob.glob(os.path.join(nc_folder, "*.nc")))
if not files:
    raise SystemExit("Nessun file scaricato: controllare .cdsapirc e licenza del dataset.")

# Scelta del nodo: il piu' vicino al punto richiesto FRA QUELLI CON DATI D'ONDA.
# Sulla terraferma le variabili d'onda sono vuote: il nodo geometricamente piu'
# vicino puo' non avere dati.
v_hs = None
for f in files:
    with xr.open_dataset(f) as ds0:
        v_hs = trova(list(ds0.data_vars), 'swh')
        if v_hs is None:
            continue
        la_n, lo_n = trova(list(ds0.coords), 'lat'), trova(list(ds0.coords), 'lon')
        lat_g, lon_g = np.meshgrid(ds0[la_n].values, ds0[lo_n].values, indexing='ij')
        altre = [d for d in ds0[v_hs].dims if d not in (la_n, lo_n)]
        valido = ds0[v_hs].notnull().any(dim=altre).transpose(la_n, lo_n).values
        break
if v_hs is None:
    raise SystemExit("Nessun file contiene l'altezza d'onda (swh).")
d_tutti = dist_km(point_lat, point_lon, lat_g, lon_g)
d = np.where(valido, d_tutti, np.inf)
if not np.isfinite(d).any():
    raise SystemExit("Nessun nodo con dati d'onda nell'area: aumentare il semi-lato della bbox.")
i, j = np.unravel_index(np.argmin(d), d.shape)
nodo_lat, nodo_lon, nodo_km = float(lat_g[i, j]), float(lon_g[i, j]), float(d[i, j])
i0, j0 = np.unravel_index(np.argmin(d_tutti), d_tutti.shape)
nota_terra = "" if (i0, j0) == (i, j) else (
    f" (il nodo piu' vicino, {{lat_g[i0, j0]:.2f}} N {{lon_g[i0, j0]:.2f}} E, non ha dati d'onda)")

parti = []
for f in files:
    with xr.open_dataset(f) as ds:
        if not any(trova([v], 'swh', 'mwd', 'mwp', 'pp1d') for v in ds.data_vars):
            continue
        parti.append(ds.sel({{la_n: nodo_lat, lo_n: nodo_lon}}, method='nearest')
                     .to_dataframe().reset_index())
df = pd.concat(parti, ignore_index=True)

ren = {{}}
for nome, chiavi in (('DATA', ('valid_time', 'time')),
                     ('Hs', ('swh',)),
                     ('Dir', ('mwd',)),
                     ('Tm', ('mwp',)),
                     ('Tp', ('pp1d',))):
    c_ = trova(df.columns, *chiavi)
    if c_:
        ren[c_] = nome

df = df[list(ren)].rename(columns=ren)
# file separati dello stesso trimestre: una riga per istante
df = df.groupby('DATA', as_index=False).first().dropna(subset=['Hs'])
df = df.sort_values('DATA')
df.to_csv("era5_hindcast_point.csv", index=False, sep=';', decimal='.')

passo = df['DATA'].diff().dropna()
buchi = int((passo > passo.mode().iloc[0]).sum()) if len(passo) else 0
righe = [
    f"Punto richiesto      : {{point_lat:.3f}} N  {{point_lon:.3f}} E",
    f"Nodo ERA5 usato      : {{nodo_lat:.3f}} N  {{nodo_lon:.3f}} E, a {{nodo_km:.1f}} km{{nota_terra}}",
    f"Record               : {{len(df)}}, {{df['DATA'].min()}} -> {{df['DATA'].max()}}",
    f"Colonne              : {{', '.join(df.columns)}}",
    f"Interruzioni         : {{buchi}}",
    f"Trimestri non scaricati: {{', '.join(mancanti) or 'nessuno'}}",
    "Nella scheda 1 inserire come punto di griglia le coordinate del nodo usato.",
]
with open("era5_hindcast_point_nodo.txt", 'w', encoding='utf-8') as f:
    f.write('\\n'.join(righe) + '\\n')
print('\\n'.join(righe))
'''
        fn = os.path.join(self._cartella(), "download_era5.py")
        with open(fn, 'w', encoding='utf-8') as f:
            f.write(script)
        messagebox.showinfo("Script generato",
                            f"Creato:\n{fn}\n\nBounding box [N,W,S,E]: {area}\n"
                            f"Periodo: {a0} - {a1}\n\n"
                            "Requisiti e configurazione Copernicus sono scritti in testa\n"
                            "allo script. Estrae Hs, direzione e periodi: servono ai test\n"
                            "V6 e V7 e alla calibrazione per settore direzionale.")


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
