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
import re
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
from tkinter import font as tkfont

import validazione_ispra as vi
import analisi_estremi as ae
import era5
import aiuti

VERSIONE = "2.4a2"   # anteprima: interfaccia nuova, fase 2 di 3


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
# aspetto
# ---------------------------------------------------------------------------

try:
    import sv_ttk                       # tema Windows 11 (facoltativo)
except Exception:
    sv_ttk = None

CARATTERE = 'Segoe UI' if os.name == 'nt' else 'Inter'
COLORE = {'accento': '#005fb8', 'grigio': '#5f6b7a', 'verde': '#0f7b0f', 'giallo': '#9d5d00',
          'neutro': '#8a8a8a', 'avviso_sf': '#fff4ce', 'avviso_tx': '#5c3c00',
          'errore_sf': '#fde7e9', 'errore_tx': '#8a1b26'}
SEGNI = {'fatto': ('✓', COLORE['verde']), 'avviso': ('!', COLORE['giallo']),
         'errore': ('×', '#c42b1c'), 'da fare': ('○', COLORE['neutro'])}

# Impostazioni di dettaglio, raggruppate per finestra e sezione:
# (chiave, etichetta, valore predefinito). Una chiave che inizia con '?'
# e' una casella di spunta (chiave senza '?', predefinito True/False).
AVANZATE = {
    'dati': ("Impostazioni avanzate - Dati e stazione", [
        ("Frangimento", "ISPRA 3.2.2.5", [
            ('gamma_fr', "gamma di frangimento (Hs max = gamma x fondale)", "0.55")]),
    ]),
    'validazione': ("Impostazioni avanzate - Validazione", [
        ("V2  Range fisico", "ISPRA 3.2.2.5", [
            ('hs_min', "Hs minima (m)", "0.05"), ('hs_max', "Hs massima (m)", "25.0"),
            ('tp_min', "Tp minimo (s)", "1.0"), ('tp_max', "Tp massimo (s)", "25.0"),
            ('tm_min', "Tm minimo (s)", "1.0"), ('tm_max', "Tm massimo (s)", "20.0")]),
        ("V3  Boa a terra", "RON 1.1.2", [
            ('soglia_terra', "Hs sotto cui la boa e' sospetta (m)", "0.20"),
            ('durata_terra', "Durata minima del tratto (h)", "48"),
            ('hs_calma', "Calma se il riferimento e' sotto (m) - vuoto = Hs attesa alla boa", "")]),
        ("V4  Blocco", "ISPRA 3.2.2.3", [
            ('n_blocco', "Valori uguali consecutivi", "4"),
            ('blocco_hs_min', "Applicato solo se Hs >= (m)", "0.30")]),
        ("V5  Spike", "RON 1.1.4 - ISPRA 3.2.2.1", [
            ('spike_hs', "Salto minimo su Hs (m)", "1.0"), ('spike_tp', "Salto minimo su Tp (s)", "15.0"),
            ('spike_tm', "Salto minimo su Tm (s)", "10.0"),
            ('finestra_h', "Finestra della mediana mobile (h)", "12"),
            ('n_sigma', "Soglia in deviazioni robuste", "3.5"),
            ('scarto_rel', "Scarto minimo (frazione del livello locale)", "0.25")]),
        ("V7  Doppia entrata", "RON 1.1.3", [
            ('ripidita', "Ripidita' massima Hs/L", "0.0625"),
            ('sett_da', "Settore di terra da (gradi N)", ""), ('sett_a', "Settore di terra a (gradi N)", "")]),
        ("V8  Lacune", "ISPRA 3.2.2.4", [
            ('?integra', "Integra le lacune brevi (flag 2)", True),
            ('n_interp', "Dati mancanti interpolabili al massimo", "1")]),
        ("V9  Riferimento", "ISPRA livello 2", [
            ('?usa_rif', "Usa l'hindcast validato come riferimento (V3 e V9)", True),
            ('hs_rif_min', "Mare formato se il riferimento e' sopra (m) - vuoto = 75 percentile", ""),
            ('durata_rif', "Durata minima dell'incoerenza (h)", "6"),
            ('toll_rif', "Tolleranza di appaiamento (min) - vuoto = meta' passo", "")]),
        ("Copertura", "ISPRA 3.2.1", [
            ('compl_min', "Completezza minima di un anno utilizzabile", "0.70"),
            ('mesi_inv', "Stagione energetica (mesi) - vuoto = i 6 mesi con Hs media piu' alta", "")]),
    ]),
    'soglia': ("Impostazioni avanzate - Soglia e colmi", [
        ("Limiti di plausibilita' (solo avvisi)", "", [
            ('lam_min', "Colmi all'anno, minimo raccomandato", "2.0"),
            ('lam_max', "Colmi all'anno, massimo raccomandato", "12.0"),
            ('xi_min', "xi minimo atteso", "-0.30"), ('xi_max', "xi massimo atteso", "0.20"),
            ('anni_min', "Anni minimi per estrapolare", "5")]),
    ]),
    'estremi': ("Impostazioni avanzate - Analisi degli estremi", [
        ("Calibrazione dell'hindcast", "", [
            ('q_tail', "Quantile di partenza della coda (q_tail)", "0.95"),
            ('tolleranza', "Tolleranza di appaiamento (min) - vuoto = meta' passo", ""),
            ('finestra_picchi', "Finestra per appaiare i colmi (h)", "12"),
            ('u_cal', "Soglia dei colmi appaiati (m) - vuoto = 95 percentile", "")]),
        ("Sensibilita'", "", [
            ('q_sens', "q_tail confrontati", "0.80,0.90,0.95"),
            ('tr_sens', "Tempi di ritorno confrontati (anni)", "50,100")]),
        ("Incertezza", "", [
            ('n_boot', "Ricampionamenti bootstrap", "1000"),
            ('conf', "Livello di confidenza", "0.95"), ('seme', "Seme casuale", "42")]),
    ]),
    'era5': ("Impostazioni avanzate - ERA5", [
        ("Area di download", "", [
            ('era5_raggio', "Semi-lato del riquadro attorno al punto (gradi)", "0.5")]),
    ]),
}

PASSI = (('dati', "1.  Dati"), ('validazione', "2.  Validazione"), ('soglia', "3.  Soglia"),
         ('estremi', "4.  Estremi"))


def num(x, cifre=2):
    """Numero per l'interfaccia, con la virgola decimale."""
    try:
        if np.isnan(x):
            return "-"
    except TypeError:
        pass
    return f"{x:.{cifre}f}".replace('.', ',')


def colonne_file(path):
    """Nomi delle colonne di un file, leggendo solo l'intestazione quando possibile."""
    ext = os.path.splitext(path)[1].lower()
    if ext == '.csv':
        for kw in ({'sep': ';'}, {'sep': ','}, {'sep': None, 'engine': 'python'}):
            try:
                df = pd.read_csv(path, nrows=5, **kw)
                if df.shape[1] >= 2:
                    return [str(c).strip() for c in df.columns]
            except Exception:
                continue
        return []
    return list(carica_grezzo(path).columns)


SINONIMI = {
    'time': ('valid_time', 'datetime', 'timestamp', 'date', 'time', 'data', 'ora'),
    'hs': ('hm0', 'swh', 'significant_height', 'wave_height', 'hs'),
    'tp': ('pp1d', 'peak_period', 'tp'),
    'tm': ('mwp', 'mean_period', 'mean_wave_period', 'tm', 'tm02', 'tm01'),
    'dir': ('mwd', 'wave_direction', 'dirm', 'direzione', 'dir'),
}


def riconosci_colonne(nomi):
    """Associa i parametri ai nomi di colonna: prima per nome identico, poi per
    nome che inizia con un sinonimo. Restituisce {parametro: colonna}."""
    out, usate = {}, set()
    for regola in ('uguale', 'inizia'):
        for k, sin in SINONIMI.items():
            if k in out:
                continue
            for c in nomi:
                if c in usate:
                    continue
                cl = c.lower().strip()
                if (cl in sin) if regola == 'uguale' else any(cl.startswith(s) for s in sin if len(s) >= 3):
                    out[k] = c; usate.add(c)
                    break
    return out


# ---------------------------------------------------------------------------
# aiuti: descrizioni al passaggio del mouse e guida interna
# ---------------------------------------------------------------------------

def percorso_guida():
    """La guida d'uso: dentro l'eseguibile, accanto a esso o nella repo."""
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    for c in (os.path.join(base, 'docs', 'Guida_uso_Validazione_ISPRA_Estremi.md'),
              os.path.join(os.path.dirname(sys.executable), 'Guida_uso_Validazione_ISPRA_Estremi.md')):
        if os.path.exists(c):
            return c
    return None


class Suggerimento:
    """Riquadro con la descrizione di una voce, dopo mezzo secondo sul widget."""
    RITARDO_MS = 500

    def __init__(self, widget, chiave, app):
        self.widget, self.chiave, self.app = widget, chiave, app
        self._attesa = self._finestra = None
        widget.bind('<Enter>', self._entra, add='+')
        widget.bind('<Leave>', self._esci, add='+')
        widget.bind('<ButtonPress>', self._esci, add='+')

    def _entra(self, _ev=None):
        self.app._sotto_mouse = self.chiave
        self._annulla()
        self._attesa = self.widget.after(self.RITARDO_MS, self._mostra)

    def _esci(self, _ev=None):
        if self.app._sotto_mouse == self.chiave:
            self.app._sotto_mouse = None
        self._annulla()
        if getattr(self.app, '_suggerimento_attivo', None) is self:
            self.app._suggerimento_attivo = None
        if self._finestra is not None:
            self._finestra.destroy(); self._finestra = None

    def _annulla(self):
        if self._attesa is not None:
            self.widget.after_cancel(self._attesa); self._attesa = None

    def _mostra(self):
        self._attesa = None
        prec = getattr(self.app, '_suggerimento_attivo', None)
        if prec is not None and prec is not self:
            prec._esci()                       # una sola descrizione aperta alla volta
        self.app._suggerimento_attivo = self
        titolo, testo, _, rif = aiuti.voce(self.chiave)
        predef = self.app.predefinito(self.chiave)
        piede = "  ·  ".join(x for x in (f"Predefinito: {predef}" if predef else "",
                                        f"Riferimento: {rif}" if rif else "") if x)
        t = self._finestra = tk.Toplevel(self.widget)
        t.wm_overrideredirect(True)
        try:
            t.attributes('-topmost', True)
        except Exception:
            pass
        sf = '#2b2b2b'
        fr = tk.Frame(t, bg=sf, padx=12, pady=9); fr.pack()
        tk.Label(fr, text=titolo, bg=sf, fg='white', font=(CARATTERE, 10, 'bold'),
                 justify='left').pack(anchor='w')
        tk.Label(fr, text=testo, bg=sf, fg='#e6e6e6', font=(CARATTERE, 9), justify='left',
                 wraplength=380).pack(anchor='w', pady=(3, 0))
        if piede:
            tk.Label(fr, text=piede, bg=sf, fg='#c8c8c8', font=(CARATTERE, 9),
                     justify='left', wraplength=380).pack(anchor='w', pady=(4, 0))
        tk.Label(fr, text="F1: apri la guida a questo paragrafo", bg=sf, fg='#9ccfff',
                 font=(CARATTERE, 9)).pack(anchor='w', pady=(6, 0))
        t.update_idletasks()
        x = self.widget.winfo_rootx()
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        sw, sh = t.winfo_screenwidth(), t.winfo_screenheight()
        w, h = t.winfo_reqwidth(), t.winfo_reqheight()
        if x + w > sw - 8:
            x = max(8, sw - w - 8)
        if y + h > sh - 8:
            y = max(8, self.widget.winfo_rooty() - h - 6)
        t.wm_geometry(f"+{x}+{y}")


class FinestraGuida:
    """Visualizzatore della guida d'uso (Markdown) con indice, ricerca e collegamenti."""

    def _caratteri_riga(self):
        """Caratteri a spaziatura fissa che entrano in una riga del testo."""
        try:
            px = self.testo.winfo_width()
            px = px if px > 200 else 700
            car = tkfont.Font(font=('Consolas', 9)).measure('0') or 7
            return int((px - 60) / car) - 4
        except Exception:
            return 96

    def __init__(self, root):
        self.w = tk.Toplevel(root)
        self.w.title("Guida - Analisi Meteomarina")
        self.w.geometry("1080x720")
        self.w.protocol("WM_DELETE_WINDOW", self.w.withdraw)
        barra = ttk.Frame(self.w, padding=(14, 10)); barra.pack(fill='x')
        ttk.Label(barra, text="Guida all'uso", style="Sezione.TLabel").pack(side='left')
        self.esito = ttk.Label(barra, text="", style="Nota.TLabel"); self.esito.pack(side='right', padx=(8, 0))
        ttk.Button(barra, text="Successivo", command=self.successivo).pack(side='right', padx=(6, 0))
        self.cerca = ttk.Entry(barra, width=30); self.cerca.pack(side='right')
        self.cerca.bind('<Return>', lambda e: self.trova())
        ttk.Label(barra, text="Cerca  ").pack(side='right')
        pan = ttk.PanedWindow(self.w, orient='horizontal'); pan.pack(fill='both', expand=True, padx=14, pady=(0, 14))
        sx = ttk.Frame(pan); pan.add(sx, weight=1)
        self.indice = ttk.Treeview(sx, show='tree', selectmode='browse')
        self.indice.column('#0', width=300)
        self.indice.pack(fill='both', expand=True)
        self.indice.bind('<<TreeviewSelect>>', self._da_indice)
        dx = ttk.Frame(pan); pan.add(dx, weight=3)
        self._larghezza = 0
        self.testo = tk.Text(dx, wrap='word', font=(CARATTERE, 10), relief='flat', padx=20, pady=12,
                             spacing1=2, spacing3=4, cursor='arrow')
        sb = ttk.Scrollbar(dx, command=self.testo.yview); sb.pack(side='right', fill='y')
        self.testo.configure(yscrollcommand=sb.set); self.testo.pack(fill='both', expand=True)
        t = self.testo
        t.tag_configure('h1', font=(CARATTERE, 18, 'bold'), spacing1=6, spacing3=10)
        t.tag_configure('h2', font=(CARATTERE, 15, 'bold'), spacing1=16, spacing3=8)
        t.tag_configure('h3', font=(CARATTERE, 12, 'bold'), spacing1=12, spacing3=4)
        t.tag_configure('b', font=(CARATTERE, 10, 'bold'))
        t.tag_configure('i', font=(CARATTERE, 10, 'italic'))
        t.tag_configure('code', font=('Consolas', 9), background='#f3f3f3')
        t.tag_configure('blocco', font=('Consolas', 9), background='#f6f6f6', lmargin1=12, lmargin2=12)
        t.tag_configure('punto', lmargin1=14, lmargin2=30)
        t.tag_configure('tab_testa', font=('Consolas', 9, 'bold'), lmargin1=6, lmargin2=6, wrap='none')
        t.tag_configure('tab', font=('Consolas', 9), lmargin1=6, lmargin2=6, wrap='none')
        t.tag_configure('trovato', background='#fff1a8')
        t.tag_configure('attuale', background='#ffb84d')
        t.tag_configure('paragrafo', background='#e8f1fb')
        self.titoli = []          # (testo del titolo, indice nel testo, id nell'indice)
        self._risultati, self._pos = [], -1
        self.w.update_idletasks()
        self.carica()
        self._larghezza = self.testo.winfo_width()
        self.testo.bind('<Configure>', self._ridimensionata)

    def _ridimensionata(self, ev):
        # le tabelle si reimpaginano se la larghezza cambia di molto; paragrafo
        # selezionato e posizione di lettura restano quelli di prima
        if abs(ev.width - self._larghezza) > 80:
            self._larghezza = ev.width
            vista = self.testo.yview()[0]
            sel = self.selezionato()
            self.carica()
            for tit, pos, iid in self.titoli:
                if tit == sel:
                    self.indice.see(iid); self.indice.selection_set(iid)
                    self.testo.tag_add('paragrafo', pos, f"{pos} lineend")
                    break
            self.testo.yview_moveto(vista)

    def selezionato(self):
        """Titolo del paragrafo selezionato nell'indice ('' se nessuno)."""
        s = self.indice.selection()
        return self.indice.item(s[0], 'text') if s else ''

    # ---- rendering ----

    def _inline(self, riga, tag_base=()):
        pezzi = re.split(r'(\*\*.+?\*\*|`[^`]+`|\*[^*\s][^*]*\*)', riga)
        for p in pezzi:
            if not p:
                continue
            if p.startswith('**') and p.endswith('**'):
                self.testo.insert('end', p[2:-2], tag_base + ('b',))
            elif p.startswith('`') and p.endswith('`'):
                self.testo.insert('end', p[1:-1], tag_base + ('code',))
            elif p.startswith('*') and p.endswith('*') and len(p) > 2:
                self.testo.insert('end', p[1:-1], tag_base + ('i',))
            else:
                self.testo.insert('end', p, tag_base)

    def _tabella(self, righe):
        celle = [[c.strip().replace('**', '').replace('`', '') for c in r.strip().strip('|').split('|')]
                 for r in righe if not re.match(r'^\s*\|?\s*:?-{3,}', r)]
        n = max(len(r) for r in celle)
        larg = [max(len(r[j]) if j < len(r) else 0 for r in celle) for j in range(n)]
        # ripartizione "a livello d'acqua": le colonne corte restano intere, lo spazio
        # residuo e' diviso in parti uguali fra quelle lunghe
        disponibili = max(40, self._caratteri_riga() - 2 * (n - 1))
        if sum(larg) > disponibili:
            restanti, spazio = sorted(range(n), key=lambda j: larg[j]), disponibili
            while restanti:
                quota = spazio // len(restanti)
                j = restanti[0]
                if larg[j] <= quota:
                    spazio -= larg[j]; restanti.pop(0)
                else:                       # peso ~ radice della lunghezza dei testi
                    peso = {j: larg[j] ** 0.5 for j in restanti}
                    tot = sum(peso.values())
                    for j in restanti:
                        parola = max((len(x) for r in celle if j < len(r) for x in r[j].split()), default=6)
                        larg[j] = max(min(parola, 18), int(spazio * peso[j] / tot))
                    break
        import textwrap
        for i, r in enumerate(celle):
            col = [textwrap.wrap(r[j] if j < len(r) else '', larg[j]) or [''] for j in range(n)]
            for k in range(max(len(c) for c in col)):
                linea = '  '.join((c[k] if k < len(c) else '').ljust(larg[j]) for j, c in enumerate(col))
                self.testo.insert('end', linea.rstrip() + '\n', ('tab_testa',) if i == 0 else ('tab',))
            if i == 0:
                self.testo.insert('end', '  '.join('-' * l for l in larg) + '\n', ('tab',))
        self.testo.insert('end', '\n')

    def carica(self):
        t = self.testo
        t.configure(state='normal'); t.delete('1.0', 'end')
        for it in self.indice.get_children():
            self.indice.delete(it)
        self.titoli = []
        p = percorso_guida()
        if p is None:
            t.insert('end', "Guida non trovata accanto all'applicazione.")
            t.configure(state='disabled'); return
        righe = open(p, encoding='utf-8').read().split('\n')
        padre, i, tab, blocco = '', 0, [], None
        while i < len(righe):
            r = righe[i]
            if blocco is not None:
                if r.startswith('```'):
                    t.insert('end', '\n'); blocco = None
                else:
                    t.insert('end', r + '\n', ('blocco',))
                i += 1; continue
            if r.startswith('```'):
                blocco = r[3:]; i += 1; continue
            if r.lstrip().startswith('|'):
                tab.append(r); i += 1
                if i >= len(righe) or not righe[i].lstrip().startswith('|'):
                    self._tabella(tab); tab = []
                continue
            m = re.match(r'^(#{1,3}) (.+)$', r)
            if m:
                liv, tit = len(m.group(1)), m.group(2).strip()
                pos = t.index('end-1c')
                t.insert('end', tit + '\n', (f'h{liv}',))
                if liv == 2:
                    padre = self.indice.insert('', 'end', text=tit)
                    self.titoli.append((tit, pos, padre))
                elif liv == 3:
                    iid = self.indice.insert(padre, 'end', text=tit)
                    self.titoli.append((tit, pos, iid))
            elif re.match(r'^\s*([-*]|\d+\.)\s+', r):
                m = re.match(r'^\s*([-*]|\d+\.)\s+(.*)$', r)
                segno = '•' if m.group(1) in '-*' else m.group(1)
                t.insert('end', f"{segno}  ", ('punto',)); self._inline(m.group(2), ('punto',))
                t.insert('end', '\n', ('punto',))
            elif r.startswith('>'):
                self._inline(r.lstrip('> '), ('i',)); t.insert('end', '\n')
            elif r.strip():
                self._inline(r); t.insert('end', '\n')
            else:
                t.insert('end', '\n')
            i += 1
        t.configure(state='disabled')

    # ---- navigazione ----

    def vai(self, paragrafo):
        """Mostra il paragrafo il cui titolo contiene il testo indicato."""
        cerca = (paragrafo or '').lower()
        for tit, pos, iid in self.titoli:
            if cerca and cerca in tit.lower():
                self.testo.tag_remove('paragrafo', '1.0', 'end')
                self.testo.tag_add('paragrafo', pos, f"{pos} lineend")
                self.testo.see('end'); self.testo.see(pos)
                self.indice.see(iid)
                self.indice.selection_set(iid)
                return True
        return False

    def _da_indice(self, _ev=None):
        sel = self.indice.selection()
        for tit, pos, iid in self.titoli:
            if sel and iid == sel[0]:
                self.testo.see('end'); self.testo.see(pos)
                return

    def trova(self):
        t, parola = self.testo, self.cerca.get().strip()
        t.tag_remove('trovato', '1.0', 'end'); t.tag_remove('attuale', '1.0', 'end')
        self._risultati, self._pos = [], -1
        if not parola:
            self.esito.config(text=""); return
        i = '1.0'
        while True:
            i = t.search(parola, i, 'end', nocase=True)
            if not i:
                break
            fine = f"{i}+{len(parola)}c"
            t.tag_add('trovato', i, fine); self._risultati.append((i, fine)); i = fine
        self.esito.config(text=f"{len(self._risultati)} risultati" if self._risultati else "nessun risultato")
        self.successivo()

    def successivo(self):
        if not self._risultati:
            return
        self.testo.tag_remove('attuale', '1.0', 'end')
        self._pos = (self._pos + 1) % len(self._risultati)
        a, b = self._risultati[self._pos]
        self.testo.tag_add('attuale', a, b); self.testo.see(a)
        self.esito.config(text=f"{self._pos + 1} di {len(self._risultati)}")

    def mostra(self, paragrafo=None):
        self.w.deiconify(); self.w.lift()
        if paragrafo:
            self.vai(paragrafo)

# ---------------------------------------------------------------------------
# GUI
# ---------------------------------------------------------------------------

class App:
    def __init__(self, root):
        self.root = root
        root.title(f"Analisi Meteomarina {VERSIONE} - validazione ISPRA e analisi degli estremi")
        root.geometry("1240x860")
        try:
            root.minsize(1060, 720)
        except Exception:
            pass
        self.esito = self.esito_h = None
        self.w, self.chk, self.predef = {}, {}, {}
        self._stop_era5, self._coda_era5 = None, None
        self.finestre, self.badge, self.pagine, self.btn_passo, self.stato_passo = {}, {}, {}, {}, {}
        self.registrati, self._sotto_mouse, self._guida = {}, None, None
        self._stile()

        self._intestazione()
        corpo = ttk.Frame(root); corpo.pack(fill='both', expand=True)
        self._barra_passi(corpo)
        ttk.Separator(corpo, orient='vertical').pack(side='left', fill='y')
        destra = ttk.Frame(corpo); destra.pack(side='left', fill='both', expand=True)
        self.area = ttk.Frame(destra, padding=(22, 14)); self.area.pack(fill='both', expand=True)

        for chiave, costruttore in (('dati', self._pagina_dati), ('validazione', self._pagina_validazione),
                                    ('soglia', self._pagina_soglia), ('estremi', self._pagina_estremi),
                                    ('era5', self._pagina_era5)):
            p = ttk.Frame(self.area)
            self.pagine[chiave] = p
            costruttore(p)
        for chiave in AVANZATE:
            self._finestra_avanzate(chiave)

        reg = ttk.LabelFrame(destra, text="  Registro  ", padding=(6, 4))
        reg.pack(fill='both', padx=16, pady=(0, 12))
        self.txt = scrolledtext.ScrolledText(reg, height=11, font=('Consolas', 9), relief='flat')
        self.txt.pack(fill='both', expand=True)
        self.log("Selezionare i file nella pagina Dati e premere 'Valida i dati'.\n\n"
                 "Soglia ed Estremi restano disabilitati finche' la validazione non e' stata\n"
                 "eseguita: ISPRA par. 3.2.1 prescrive che il livello 2 si ottenga solo a valle\n"
                 "dei controlli di livello 1, mai direttamente dal dato grezzo.\n")
        self.mostra('dati')
        self._aggiorna_badge()
        try:
            root.bind_all('<F1>', self.f1)
        except Exception:
            pass

    # ---------------- stile e cornice ----------------

    def _stile(self):
        if sv_ttk is not None:
            try:
                sv_ttk.set_theme("light")
            except Exception:
                pass
        try:
            for nome in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
                tkfont.nametofont(nome).configure(family=CARATTERE, size=10)
        except Exception:
            pass
        st = ttk.Style()
        st.configure("Titolo.TLabel", font=(CARATTERE, 17, "bold"))
        st.configure("Pagina.TLabel", font=(CARATTERE, 16, "bold"))
        st.configure("Sotto.TLabel", font=(CARATTERE, 10), foreground=COLORE['grigio'])
        st.configure("Nota.TLabel", font=(CARATTERE, 9), foreground=COLORE['grigio'])
        st.configure("Sezione.TLabel", font=(CARATTERE, 11, "bold"))
        st.configure("Grande.TLabel", font=(CARATTERE, 28, "bold"), foreground=COLORE['accento'])
        st.configure("Modificato.TLabel", font=(CARATTERE, 9), foreground=COLORE['giallo'])
        st.configure("Info.TLabel", font=(CARATTERE, 10), foreground=COLORE['accento'])
        try:
            self.sfondo = st.lookup('TFrame', 'background') or None
        except Exception:
            self.sfondo = None

    def _intestazione(self):
        t = ttk.Frame(self.root, padding=(18, 10)); t.pack(fill='x')
        ttk.Label(t, text="Analisi Meteomarina", style="Titolo.TLabel").pack(side='left')
        self.lbl_sotto = ttk.Label(t, text=f"   versione {VERSIONE}", style="Sotto.TLabel")
        self.lbl_sotto.pack(side='left', pady=(6, 0))
        for testo, cmd, k in (("Guida  (F1)", lambda: self.apri_guida(aiuti.PAGINA.get(self.passo_attivo.get())), 'btn_guida'),
                              ("Salva config", self.salva_config, 'btn_salva_config'),
                              ("Apri config", self.carica_config, 'btn_apri_config')):
            b = ttk.Button(t, text=testo, command=cmd); b.pack(side='right', padx=4)
            self._aiuto(k, b)
        ttk.Separator(self.root).pack(fill='x')

    def _barra_passi(self, corpo):
        lato = ttk.Frame(corpo, padding=(12, 14), width=240)
        lato.pack(side='left', fill='y')
        try:
            lato.pack_propagate(False)
        except Exception:
            pass
        self.passo_attivo = tk.StringVar(value='dati')
        ttk.Label(lato, text="PERCORSO", style="Nota.TLabel").pack(anchor='w', padx=4, pady=(0, 6))
        for chiave, testo in PASSI:
            self._riga_passo(lato, chiave, testo)
        ttk.Separator(lato).pack(fill='x', pady=12)
        ttk.Label(lato, text="FACOLTATIVO", style="Nota.TLabel").pack(anchor='w', padx=4, pady=(0, 6))
        self._riga_passo(lato, 'era5', "Scarica ERA5")

    def _riga_passo(self, lato, chiave, testo):
        f = ttk.Frame(lato, padding=(4, 4)); f.pack(fill='x', pady=(2, 0))
        segno = tk.Label(f, text=SEGNI['da fare'][0], fg=SEGNI['da fare'][1], width=2,
                         font=(CARATTERE, 10, 'bold'), bg=self.sfondo)
        segno.pack(side='left', padx=(0, 10))
        b = ttk.Radiobutton(f, text=testo, variable=self.passo_attivo, value=chiave,
                            style="Toggle.TButton", command=lambda k=chiave: self.mostra(k))
        b.pack(side='left', fill='x', expand=True)
        self._aiuto('passo_' + chiave, b)
        nota = ttk.Label(lato, text="", style="Nota.TLabel", wraplength=180)
        nota.pack(anchor='w', padx=(40, 0))
        self.btn_passo[chiave] = b
        self.stato_passo[chiave] = (segno, nota)
        if chiave in ('soglia', 'estremi'):
            b.config(state='disabled')

    def imposta_passo(self, chiave, stato, nota=""):
        segno, lbl = self.stato_passo[chiave]
        s, col = SEGNI[stato]
        if stato == 'da fare':
            segno.config(text=s, fg=col, bg=self.sfondo)
        else:
            segno.config(text=s, fg='white', bg=col)
        lbl.config(text=nota)

    def mostra(self, chiave):
        for p in self.pagine.values():
            p.pack_forget()
        self.pagine[chiave].pack(fill='both', expand=True)
        self.passo_attivo.set(chiave)

    # ---------------- mattoni ----------------

    def _aiuto(self, chiave, *widgets):
        """Collega la descrizione del catalogo ai widget indicati."""
        if chiave not in aiuti.AIUTI:
            raise KeyError(f"voce senza descrizione nel catalogo aiuti: {chiave}")
        self.registrati.setdefault(chiave, [])
        for w in widgets:
            if w is None:
                continue
            self.registrati[chiave].append(w)
            Suggerimento(w, chiave, self)
        return widgets[0] if widgets else None

    def _icona(self, parent, chiave):
        """Icona i: al clic apre la guida al paragrafo della voce."""
        i = ttk.Label(parent, text=" \u24d8", style="Info.TLabel", cursor='hand2')
        i.bind('<Button-1>', lambda e: self.apri_guida(aiuti.AIUTI[chiave][2]))
        return i

    def predefinito(self, chiave):
        """Valore predefinito da mostrare (descrizioni e appendice della guida); '' se non ha senso."""
        if chiave in aiuti.VUOTO and self.predef.get(chiave, "") == "":
            return aiuti.accenta("vuoto = " + aiuti.VUOTO[chiave])
        if self.predef.get(chiave):
            return '; '.join(x.strip().replace('.', ',') for x in str(self.predef[chiave]).split(','))
        if ('?' + chiave) in self.predef:
            return "sì" if self.predef['?' + chiave] else "no"
        return {'tipo_m': "strumento", 'metodo': "qmap", 'flag_1': "ammesso", 'flag_2': "ammesso",
                'flag_3': "escluso", 'flag_5': "ammesso", 'era5_anno1': "anno in corso"}.get(chiave, "")

    def f1(self, _ev=None):
        """Guida al paragrafo della voce sotto il mouse, o di quella attiva, o della pagina."""
        chiave = self._sotto_mouse
        if chiave is None:
            try:
                fuoco = self.root.focus_get()
                chiave = next((k for k, ws in self.registrati.items() if fuoco in ws), None)
            except Exception:
                chiave = None
        par = aiuti.AIUTI[chiave][2] if chiave else aiuti.PAGINA.get(self.passo_attivo.get())
        self.apri_guida(par)
        return 'break'

    def _titolo(self, p, titolo, sotto):
        ttk.Label(p, text=titolo, style="Pagina.TLabel").pack(anchor='w')
        ttk.Label(p, text=sotto, style="Sotto.TLabel").pack(anchor='w', pady=(0, 10))

    def _riquadro(self, p, titolo, **pack):
        f = ttk.LabelFrame(p, text=f"  {titolo}  ", padding=(14, 8))
        f.pack(**({'fill': 'x', 'pady': (0, 10)} | pack))
        return f

    def _campo(self, parent, chiave, etichetta, default, r, c, larghezza=14, valori=None):
        """Etichetta sopra la casella. Restituisce la casella."""
        f = ttk.Frame(parent); f.grid(row=r, column=c, sticky='w', padx=(0, 24), pady=4)
        testa = ttk.Frame(f); testa.pack(anchor='w')
        lab = ttk.Label(testa, text=etichetta); lab.pack(side='left')
        ic = self._icona(testa, chiave); ic.pack(side='left')
        e = (ttk.Combobox(f, width=larghezza, values=valori) if valori is not None
             else ttk.Entry(f, width=larghezza))
        e.insert(0, str(default))
        e.pack(anchor='w', pady=(2, 0))
        self._aiuto(chiave, lab, e, ic)
        self.w[chiave] = e
        self.predef[chiave] = str(default)
        return e

    def _spunta(self, parent, chiave, etichetta, default, r, c, span=2):
        v = tk.IntVar(value=1 if default else 0)
        cb = ttk.Checkbutton(parent, text=etichetta, variable=v)
        cb.grid(row=r, column=c, columnspan=span, sticky='w', pady=4)
        self._aiuto(chiave, cb)
        self.chk[chiave] = v
        self.predef['?' + chiave] = 1 if default else 0

    def _piede(self, p, chiave_avanzate, testo_primario, comando, stato='normal', aiuto=None):
        f = ttk.Frame(p); f.pack(fill='x', side='bottom', pady=(8, 0))
        b = ttk.Button(f, text=testo_primario, style="Accent.TButton", command=comando, state=stato)
        b.pack(side='right')
        if aiuto:
            self._aiuto(aiuto, b)
        if chiave_avanzate:
            ba = ttk.Button(f, text="Impostazioni avanzate...",
                            command=lambda: self.apri_avanzate(chiave_avanzate))
            ba.pack(side='left')
            self._aiuto('btn_avanzate', ba)
            self.badge[chiave_avanzate] = ttk.Label(f, text="", style="Nota.TLabel")
            self.badge[chiave_avanzate].pack(side='left', padx=10)
        return f, b

    def _riquadro_esito(self, p, titolo):
        r = self._riquadro(p, titolo)
        corpo = ttk.Label(r, text="Nessun risultato: eseguire il passo.", style="Sotto.TLabel",
                          justify='left')
        corpo.pack(anchor='w')
        avv = tk.Label(r, text="", bg=COLORE['avviso_sf'], fg=COLORE['avviso_tx'],
                       font=(CARATTERE, 9), padx=8, pady=5, justify='left', wraplength=760)
        return r, corpo, avv

    @staticmethod
    def _mostra_avvisi(etichetta, righe, colore='avviso'):
        if not righe:
            etichetta.pack_forget(); return
        testo = f"{len(righe)} avvis{'o' if len(righe) == 1 else 'i'} nel registro:\n" + \
                '\n'.join("\u2022 " + r.replace('ATTENZIONE:', '').replace('AVVISO:', '').strip()
                          for r in righe[:4]) + \
                (f"\n\u2022 ... altri {len(righe) - 4} nel registro" if len(righe) > 4 else "")
        etichetta.config(text=testo, bg=COLORE[f'{colore}_sf'], fg=COLORE[f'{colore}_tx'])
        etichetta.config(anchor='w')
        etichetta.pack(anchor='w', pady=(10, 0), fill='x')

    # ---------------- pagine ----------------

    def _pagina_dati(self, p):
        self._titolo(p, "Dati e stazione",
                     "Le serie da validare e le informazioni che il software non puo' ricavare dai dati.")
        r = self._riquadro(p, "File")
        for i, (k, etic) in enumerate((('file_m', "Misure della boa (obbligatorio)"),
                                        ('file_h', "Hindcast / modello (consigliato: abilita V3, V9 e la calibrazione)"))):
            e = self._campo(r, k, etic, "", i, 0, 74)
            e.bind('<FocusOut>', lambda ev, k=k: self.riconosci(k))
            e.bind('<Return>', lambda ev, k=k: self.riconosci(k))
            b = ttk.Button(r, text="Sfoglia...", command=lambda k=k: self.sfoglia_file(k))
            b.grid(row=i, column=1, sticky='sw', pady=4)
            self._aiuto('sfoglia', b)
        f = ttk.Frame(r); f.grid(row=2, column=0, columnspan=2, sticky='we', pady=(6, 0))
        self.lbl_colonne = ttk.Label(f, text="", style="Nota.TLabel", justify='left')
        self.lbl_colonne.pack(side='left')
        b = ttk.Button(f, text="Colonne...", command=lambda: self.apri_avanzate('colonne')); b.pack(side='right')
        self._aiuto('btn_colonne', b)

        r = self._riquadro(p, "Stazione di misura")
        self._campo(r, 'stazione', "Nome o codice", "", 0, 0, 24)
        self._campo(r, 'operatore', "Operatore", "", 0, 1, 24)
        f = ttk.Frame(r); f.grid(row=0, column=2, sticky='w', pady=4)
        testa = ttk.Frame(f); testa.pack(anchor='w')
        lab = ttk.Label(testa, text="Tipo di serie"); lab.pack(side='left')
        ic = self._icona(testa, 'tipo_m'); ic.pack(side='left')
        self.tipo_m = tk.StringVar(value='strumento')
        cb = ttk.Combobox(f, textvariable=self.tipo_m, width=14, state='readonly', values=('strumento', 'modello'))
        cb.pack(anchor='w', pady=(2, 0))
        self._aiuto('tipo_m', lab, cb, ic)
        self._campo(r, 'lat', "Latitudine (gradi N)", "", 1, 0, 12)
        self._campo(r, 'lon', "Longitudine (gradi E)", "", 1, 1, 12)
        self._campo(r, 'profondita', "Fondale (m) - vuoto in acque profonde", "", 1, 2, 12)

        r = self._riquadro(p, "Punto di griglia dell'hindcast")
        self._campo(r, 'lat_h', "Latitudine (gradi N)", "", 0, 0, 12)
        self._campo(r, 'lon_h', "Longitudine (gradi E)", "", 0, 1, 12)
        ttk.Label(r, text="Usato per scaricare ERA5. Il limite di frangimento non si applica al modello,\n"
                  "che rappresenta il largo.", style="Nota.TLabel", justify='left').grid(
            row=0, column=2, sticky='w', padx=(10, 0))
        self._finestra_colonne()
        self._piede(p, 'dati', "Valida i dati  →", self.esegui_validazione, aiuto='btn_valida')

    def _finestra_colonne(self):
        """Nomi delle colonne: proposti leggendo l'intestazione dei file."""
        w = self._toplevel('colonne', "Colonne dei file")
        ttk.Label(w.corpo, text="Colonne dei file", style="Sezione.TLabel").grid(row=0, column=0, columnspan=6, sticky='w')
        ttk.Label(w.corpo, text="Proposte leggendo l'intestazione di ogni file. Vuoto = parametro assente.",
                  style="Nota.TLabel").grid(row=1, column=0, columnspan=6, sticky='w', pady=(0, 10))
        for j, lab in enumerate(("Tempo", "Hs / Hm0", "Tp", "Tm", "Direzione")):
            ttk.Label(w.corpo, text=lab, style="Nota.TLabel").grid(row=2, column=j + 1, sticky='w', padx=4)
        for i, (pref, nome, dflt) in enumerate((('m', 'Misure', ("DATA", "Hs", "", "", "")),
                                                ('h', 'Hindcast', ("DATA", "Hs", "Tp", "Tm", "Dir")))):
            ttk.Label(w.corpo, text=nome).grid(row=i + 3, column=0, sticky='w', padx=(0, 10), pady=4)
            for j, (k, d) in enumerate(zip(('time', 'hs', 'tp', 'tm', 'dir'), dflt)):
                e = ttk.Combobox(w.corpo, width=13, values=[])
                e.insert(0, d); e.grid(row=i + 3, column=j + 1, padx=4, pady=4)
                self._aiuto(f'col_{pref}_{k}', e)
                self.w[f'col_{pref}_{k}'] = e
                self.predef[f'col_{pref}_{k}'] = d

    def _pagina_validazione(self, p):
        self._titolo(p, "Validazione ISPRA/RON",
                     "Controlli V0-V9 sulle misure, con l'hindcast validato come riferimento. "
                     "Produce i livelli 0, 1 e 2.")
        r = self._riquadro(p, "Livello 2")
        ttk.Label(r, text="Quality flag ammessi alla serie validata:").grid(row=0, column=0, sticky='w')
        f = ttk.Frame(r); f.grid(row=1, column=0, sticky='w', pady=(4, 0))
        self.flag_vars = {}
        for fl in (1, 2, 3, 5):
            v = tk.IntVar(value=1 if fl in (1, 2, 5) else 0)
            cb = ttk.Checkbutton(f, text=f"{fl}  {vi.QC_FLAGS[fl]}", variable=v)
            cb.pack(side='left', padx=(0, 16))
            self._aiuto(f'flag_{fl}', cb)
            self.flag_vars[fl] = v
        ttk.Label(r, text="Il flag 3 (dubbio) va ammesso solo dopo aver verificato i candidati sulla serie.",
                  style="Nota.TLabel").grid(row=2, column=0, sticky='w', pady=(6, 0))
        _, self.esito_val_corpo, self.esito_val_avvisi = self._riquadro_esito(p, "Esito")
        self._piede(p, 'validazione', "Valida i dati  →", self.esegui_validazione, aiuto='btn_valida')

    def _pagina_soglia(self, p):
        self._titolo(p, "Soglia e colmi",
                     "Scelta della soglia POT sulla serie validata: stabilita' di xi e sigma*, "
                     "sensibilita' alla separazione.")
        r = self._riquadro(p, "Selezione dei colmi")
        self._campo(r, 'soglia_u', "Soglia u (m) - vuoto = automatica", "", 0, 0, 12)
        self._campo(r, 'separazione', "Separazione fra mareggiate (h)", "48", 0, 1, 12)
        ttk.Label(r, text="Con la soglia vuota l'analisi la sceglie da se' sulla serie calibrata,\n"
                  "con il criterio di stabilita' di xi, e la dichiara nel registro.",
                  style="Nota.TLabel", justify='left').grid(row=0, column=2, sticky='w')
        _, self.esito_soglia_corpo, self.esito_soglia_avvisi = self._riquadro_esito(p, "Diagnostica")
        _, self.btn_diag = self._piede(p, 'soglia', "Esegui la diagnostica  →",
                                       self.esegui_diagnostica, 'disabled', aiuto='btn_diag')

    def _pagina_estremi(self, p):
        self._titolo(p, "Analisi degli estremi",
                     "POT e distribuzione di Pareto generalizzata sulla serie validata, "
                     "con l'hindcast calibrato.")
        riga = ttk.Frame(p); riga.pack(fill='x')
        r = ttk.LabelFrame(riga, text="  Impostazioni  ", padding=(14, 8)); r.pack(side='left', fill='y', padx=(0, 10))
        self._campo(r, 'tempi_ritorno', "Tempi di ritorno (anni)", "1,2,5,10,20,50,100,200", 0, 0, 26)
        f = ttk.Frame(r); f.grid(row=1, column=0, sticky='w', pady=4)
        testa = ttk.Frame(f); testa.pack(anchor='w')
        lab = ttk.Label(testa, text="Calibrazione dell'hindcast"); lab.pack(side='left')
        ic = self._icona(testa, 'metodo'); ic.pack(side='left')
        self.metodo = tk.StringVar(value='qmap')
        cb = ttk.Combobox(f, textvariable=self.metodo, width=14, state='readonly',
                          values=('qmap', 'picchi', 'lineare', 'nessuna'))
        cb.pack(anchor='w', pady=(2, 0))
        self._aiuto('metodo', lab, cb, ic)
        ttk.Label(r, text="qmap = quantile mapping (consigliato)\nsoglia u e separazione: pagina Soglia",
                  style="Nota.TLabel", justify='left').grid(row=2, column=0, sticky='w')
        ris = ttk.LabelFrame(riga, text="  Risultato  ", padding=(18, 8)); ris.pack(side='left', fill='both', expand=True)
        self.ris_titolo = ttk.Label(ris, text="Nessun risultato: eseguire l'analisi.", style="Sotto.TLabel")
        self.ris_titolo.pack(anchor='w')
        self.ris_valore = ttk.Label(ris, text="", style="Grande.TLabel"); self.ris_valore.pack(anchor='w')
        self.ris_dettagli = ttk.Label(ris, text="", justify='left'); self.ris_dettagli.pack(anchor='w')
        self.ris_metodo = ttk.Label(ris, text="", style="Nota.TLabel", justify='left', wraplength=560)
        self.ris_metodo.pack(anchor='w', pady=(6, 0))
        self.ris_avvisi = tk.Label(ris, text="", bg=COLORE['avviso_sf'], fg=COLORE['avviso_tx'],
                                   font=(CARATTERE, 9), padx=8, pady=5, justify='left', wraplength=560)
        self.riquadro_livelli = self._riquadro(p, "Livelli di ritorno", pady=(10, 0))
        ttk.Label(self.riquadro_livelli, text="-", style="Nota.TLabel").grid(row=0, column=0)
        f, self.btn_an = self._piede(p, 'estremi', "Esegui l'analisi  →", self.esegui_analisi, 'disabled',
                                     aiuto='btn_an')
        b = ttk.Button(f, text="Apri cartella risultati", command=self.apri_cartella); b.pack(side='right', padx=8)
        self._aiuto('btn_cartella', b)

    def _pagina_era5(self, p):
        self._titolo(p, "Scarica ERA5 (facoltativo)",
                     "Hindcast di onde (Hs, direzione, Tm, Tp) da Copernicus nel punto di griglia "
                     "della pagina Dati.")
        r = self._riquadro(p, "Periodo e destinazione")
        self._campo(r, 'era5_anno0', "Anno iniziale", "1990", 0, 0, 10)
        self._campo(r, 'era5_anno1', "Anno finale", str(pd.Timestamp.today().year), 0, 1, 10)
        self._campo(r, 'era5_cartella', "Cartella di destinazione - vuoto = cartella del file di misura", "", 1, 0, 60)
        self.predef.pop('era5_anno1', None)          # dipende dalla data: non conta come modifica
        b = ttk.Button(r, text="Sfoglia...", command=self.sfoglia_cartella_era5)
        b.grid(row=1, column=1, sticky='sw', pady=4)
        self._aiuto('era5_cartella', b)
        r = self._riquadro(p, "Copernicus CDS")
        f = ttk.Frame(r); f.grid(row=0, column=0, sticky='w', pady=4)
        testa = ttk.Frame(f); testa.pack(anchor='w')
        lab = ttk.Label(testa, text="Token personale CDS - facoltativo, mai salvato nella configurazione")
        lab.pack(side='left')
        ic = self._icona(testa, 'cds_key'); ic.pack(side='left')
        e = ttk.Entry(f, width=60, show='*'); e.pack(anchor='w', pady=(2, 0))
        self._aiuto('cds_key', lab, e, ic)
        self.w['cds_key'] = e
        ttk.Label(r, text="Vuoto = si usa il file .cdsapirc della cartella utente. Prima del primo download "
                  "accettare la licenza del dataset ERA5 single levels sul sito Copernicus.",
                  style="Nota.TLabel", wraplength=760, justify='left').grid(row=1, column=0, sticky='w')
        f, self.btn_era5 = self._piede(p, 'era5', "Scarica ERA5  →", self.scarica_era5, aiuto='btn_era5')
        self.btn_era5_stop = ttk.Button(f, text="Interrompi", state='disabled', command=self.interrompi_era5)
        self.btn_era5_stop.pack(side='right', padx=8)
        b = ttk.Button(f, text="Script Python...", command=self.genera_script_era5); b.pack(side='right')
        self._aiuto('btn_stop', self.btn_era5_stop); self._aiuto('btn_script', b)

    # ---------------- finestre di dettaglio ----------------

    def _toplevel(self, chiave, titolo):
        w = tk.Toplevel(self.root)
        w.title(titolo)
        w.corpo = ttk.Frame(w, padding=(18, 14)); w.corpo.pack(fill='both', expand=True)
        piede = ttk.Frame(w, padding=(18, 10)); piede.pack(fill='x', side='bottom')
        w.piede = piede
        ttk.Button(piede, text="Chiudi", style="Accent.TButton",
                   command=lambda: self.chiudi_avanzate(chiave)).pack(side='right')
        w.protocol("WM_DELETE_WINDOW", lambda: self.chiudi_avanzate(chiave))
        w.withdraw()
        self.finestre[chiave] = w
        return w

    def _finestra_avanzate(self, chiave):
        titolo, sezioni = AVANZATE[chiave]
        w = self._toplevel(chiave, titolo)
        ttk.Label(w.corpo, text=titolo, style="Sezione.TLabel").pack(anchor='w')
        ttk.Label(w.corpo, text="I predefiniti valgono per qualsiasi sito. Le caselle vuote sono ricavate "
                  "dai dati e il valore usato e' scritto nel registro.", style="Nota.TLabel").pack(anchor='w', pady=(0, 10))
        corpo = ttk.Frame(w.corpo); corpo.pack(fill='both', expand=True)
        w.sezioni = {}
        sel = w.sel = tk.StringVar(value=sezioni[0][0])
        if len(sezioni) > 1:
            elenco = ttk.Frame(corpo); elenco.pack(side='left', fill='y', padx=(0, 18))
        pagine = ttk.Frame(corpo); pagine.pack(side='left', fill='both', expand=True)
        for nome, rif, campi in sezioni:
            pg = ttk.Frame(pagine)
            w.sezioni[nome] = pg
            ttk.Label(pg, text=nome.replace('  ', ' - ') + (f"   ({rif})" if rif else ""),
                      style="Sezione.TLabel").grid(row=0, column=0, columnspan=4, sticky='w', pady=(0, 8))
            for i, (k, etic, d) in enumerate(campi, 1):
                if k.startswith('?'):
                    self._spunta(pg, k[1:], etic, d, i, 0, 4)
                    continue
                lab = ttk.Label(pg, text=etic); lab.grid(row=i, column=0, sticky='w', pady=4, padx=(0, 4))
                ic = self._icona(pg, k); ic.grid(row=i, column=1, sticky='w', padx=(0, 10))
                e = ttk.Entry(pg, width=12); e.insert(0, d); e.grid(row=i, column=2, sticky='w')
                e.bind('<KeyRelease>', lambda ev: self._aggiorna_badge())
                self._aiuto(k, lab, e, ic)
                self.w[k] = e; self.predef[k] = d
                ttk.Label(pg, text=f"predefinito: {d or 'automatico'}", style="Nota.TLabel").grid(
                    row=i, column=3, sticky='w', padx=12)
            if len(sezioni) > 1:
                ttk.Radiobutton(elenco, text=nome, variable=sel, value=nome, style="Toggle.TButton",
                                width=24, command=lambda w=w, n=nome: self._sezione(w, n)).pack(fill='x', pady=2)
        self._sezione(w, sezioni[0][0])
        b = ttk.Button(w.piede, text="Ripristina predefiniti", command=lambda: self.ripristina(chiave))
        b.pack(side='left')
        self._aiuto('btn_ripristina', b)
        w.lbl_mod = ttk.Label(w.piede, text="", style="Modificato.TLabel"); w.lbl_mod.pack(side='left', padx=10)

    @staticmethod
    def _sezione(w, nome):
        for n, pg in w.sezioni.items():
            pg.pack_forget()
        w.sezioni[nome].pack(fill='both', expand=True, anchor='n')
        w.sel.set(nome)

    def _chiavi_avanzate(self, chiave):
        return [k for _, _, campi in AVANZATE[chiave][1] for k, _, _ in campi]

    def _modificate(self, chiave):
        out = []
        for k in self._chiavi_avanzate(chiave):
            if k.startswith('?'):
                if self.chk[k[1:]].get() != self.predef[k]:
                    out.append(k[1:])
            elif self.w[k].get().strip() != self.predef[k]:
                out.append(k)
        return out

    def _aggiorna_badge(self):
        for chiave in AVANZATE:
            n = len(self._modificate(chiave))
            testo = ("nessun valore modificato" if n == 0 else
                     f"{n} valor{'e' if n == 1 else 'i'} modificat{'o' if n == 1 else 'i'}")
            if chiave in self.badge:
                self.badge[chiave].config(text=testo, style="Nota.TLabel" if n == 0 else "Modificato.TLabel")
            self.finestre[chiave].lbl_mod.config(text="" if n == 0 else testo)

    def apri_avanzate(self, chiave):
        w = self.finestre[chiave]
        w.deiconify(); w.lift()
        try:
            w.transient(self.root); w.focus_set()
        except Exception:
            pass

    def chiudi_avanzate(self, chiave):
        self.finestre[chiave].withdraw()
        self._aggiorna_badge()
        if chiave == 'colonne':
            self._riepilogo_colonne()

    def ripristina(self, chiave):
        for k in self._chiavi_avanzate(chiave):
            if k.startswith('?'):
                self.chk[k[1:]].set(self.predef[k])
            else:
                self.w[k].delete(0, tk.END); self.w[k].insert(0, self.predef[k])
        self._aggiorna_badge()

    # ---------------- colonne ----------------

    def sfoglia_file(self, chiave):
        fn = filedialog.askopenfilename(filetypes=[("Dati", "*.csv *.xlsx *.xls *.nc"), ("Tutti", "*.*")])
        if fn:
            self.w[chiave].delete(0, tk.END); self.w[chiave].insert(0, fn)
            self.riconosci(chiave)

    def riconosci(self, chiave):
        """Propone le colonne leggendo l'intestazione del file. Non sovrascrive
        una colonna gia' indicata che esiste nel file."""
        path = self.w[chiave].get().strip()
        pref = 'm' if chiave == 'file_m' else 'h'
        if not path or not os.path.exists(path):
            self._riepilogo_colonne(); return
        try:
            nomi = colonne_file(path)
        except Exception as e:
            self._accoda(f"Colonne di {os.path.basename(path)} non leggibili: {e}"); return
        trovate = riconosci_colonne(nomi)
        scelte = []
        for k in ('time', 'hs', 'tp', 'tm', 'dir'):
            cb = self.w[f'col_{pref}_{k}']
            try:
                cb.config(values=[''] + nomi)
            except Exception:
                pass
            attuale = cb.get().strip()
            if attuale in nomi:
                continue
            nuova = trovate.get(k, '')
            cb.delete(0, tk.END); cb.insert(0, nuova)
            if nuova:
                scelte.append(f"{k}={nuova}")
        if scelte:
            self._accoda(f"Colonne proposte per {os.path.basename(path)} (dall'intestazione): "
                         + ", ".join(scelte) + ". Verificabili con il pulsante Colonne...")
        self._riepilogo_colonne()

    def _riepilogo_colonne(self):
        nomi = {'time': 'tempo', 'hs': 'Hs', 'tp': 'Tp', 'tm': 'Tm', 'dir': 'Dir'}
        righe = []
        for pref, et in (('m', 'misure'), ('h', 'hindcast')):
            c = {k: self.w[f'col_{pref}_{k}'].get().strip() for k in nomi}
            if not (self.w['file_m' if pref == 'm' else 'file_h'].get().strip()):
                continue
            mancano = [nomi[k] for k in ('time', 'hs') if not c[k]]
            pres = "  ".join(f"{nomi[k]}: {v}" for k, v in c.items() if v)
            righe.append(f"Colonne {et}:  {pres}" + (f"   ATTENZIONE: manca {', '.join(mancano)}" if mancano else ""))
        self.lbl_colonne.config(text='\n'.join(righe) or "Colonne: si propongono leggendo il file scelto.")

    # ---------------- riepiloghi dopo ogni passo ----------------

    @staticmethod
    def _avvisi(righe):
        """Avvisi del registro, ciascuno con le righe di continuazione rientrate."""
        # Una riga successiva e' la continuazione dell'avviso solo se l'avviso e'
        # rimasto a meta' frase e la riga riprende in minuscolo o con '('.
        finali = ('.', ']', ')', 'ev/anno', 'intero', 'obbligatorio', 'modello')
        out, aperto = [], False
        for r in righe:
            s = r.strip()
            if 'AVVISO' in r or 'ATTENZIONE' in r:
                out.append(s); aperto = not s.endswith(finali)
            elif (aperto and s and (s[0].islower() or s[0] == '(') and not s.startswith('nota:')
                  and len(out[-1]) < 400):
                out[-1] = out[-1] + ' ' + s; aperto = not s.endswith(finali)
            else:
                aperto = False
        return [' '.join(x.split()) for x in out]

    def _dopo_validazione(self):
        es, m = self.esito, self.esito.metriche
        n0, n2 = m['n_livello0'], m['n_livello2']
        dubbi = int(es.conteggi.get(3, 0))
        guasti = sum(1 for p in m['periodi_fermo'] if p['esito'] != 'calma reale')
        testo = (f"Record letti {n0}  ·  validi al livello 2 {n2} ({num(100 * n2 / max(1, n0), 1)}%)\n"
                 f"Hs massima validata {num(m['hs_max'])} m  ·  durata effettiva {num(m['anni_effettivi'])} anni\n"
                 f"Tratti di boa a terra esclusi: {guasti}  ·  valori dubbi (flag 3): {dubbi}")
        if self.esito_h is not None:
            testo += f"\nHindcast validato: {self.esito_h.metriche['n_livello2']} record"
        self.esito_val_corpo.config(text=testo, style="TLabel")
        avv = self._avvisi(es.registro)
        self._mostra_avvisi(self.esito_val_avvisi, avv)
        self.imposta_passo('dati', 'fatto', "file letti")
        self.imposta_passo('validazione', 'avviso' if (avv or dubbi) else 'fatto',
                           f"{num(100 * n2 / max(1, n0), 1)}% validi · {dubbi} dubbi")
        for k in ('soglia', 'estremi'):
            self.btn_passo[k].config(state='normal')
        st = self.w['stazione'].get().strip()
        self.lbl_sotto.config(text=f"   {st + '  ·  ' if st else ''}versione {VERSIONE}")
        self.mostra('validazione')

    def _dopo_diagnostica(self, sug, nome, anni):
        if sug:
            testo = (f"Soglia suggerita dal criterio di stabilita': u = {num(sug)} m\n"
                     f"serie {nome} validata, {num(anni, 1)} anni. Tabella completa nel registro.")
            self.imposta_passo('soglia', 'fatto', f"u suggerita {num(sug)} m")
        else:
            testo = (f"Nessuna soglia stabile nell'intervallo di tasso ammesso (serie {nome}, {num(anni, 1)} anni).\n"
                     "Esaminare la tabella nel registro.")
            self.imposta_passo('soglia', 'avviso', "nessuna soglia stabile")
        if nome == "hindcast":
            testo += ("\n\nNota: la diagnostica e' sull'hindcast NON calibrato. Con la soglia vuota l'analisi\n"
                      "la sceglie da se' sulla serie calibrata, quindi il valore usato puo' essere diverso.")
        self.esito_soglia_corpo.config(text=testo, style="TLabel")

    def _dopo_analisi(self, res):
        par, ris = res['par'], res['risultati']
        tr_ref = 100 if 100 in ris['Tr_anni'].values else int(ris['Tr_anni'].max())
        riga = ris.set_index('Tr_anni').loc[tr_ref]
        self.ris_titolo.config(text=f"Hs con tempo di ritorno {tr_ref} anni")
        self.ris_valore.config(text=f"{num(riga['Hs_m'])} m")
        det = f"intervallo al {par.livello_confidenza:.0%}: {num(riga.iloc[1])} - {num(riga.iloc[2])} m"
        sens = res.get('sensibilita')
        col = f'Hs_{tr_ref}'
        if sens is not None and col in sens.columns and sens[col].notna().any():
            det += f"\nsensibilita' alla calibrazione: {num(sens[col].min())} - {num(sens[col].max())} m"
        self.ris_dettagli.config(text=det)
        self.ris_metodo.config(text=f"u = {num(par.soglia_u)} m  ·  separazione {par.separazione_h:.0f} h  ·  "
                               f"lambda = {num(res['lambda'])} colmi/anno  ·  xi = {num(res['xi'], 3)}  ·  "
                               f"calibrazione {par.metodo_calibrazione}  ·  {num(res['anni'], 1)} anni")
        avv = self._avvisi(res['log'].split('\n'))
        self._mostra_avvisi(self.ris_avvisi, avv)
        for wdg in self.riquadro_livelli.winfo_children():
            wdg.destroy()
        ttk.Label(self.riquadro_livelli, text="Tr (anni)", style="Nota.TLabel").grid(row=0, column=0, sticky='w', padx=(0, 18))
        ttk.Label(self.riquadro_livelli, text="Hs (m)").grid(row=1, column=0, sticky='w', padx=(0, 18), pady=3)
        ttk.Label(self.riquadro_livelli, text=f"intervallo {par.livello_confidenza:.0%}",
                  style="Nota.TLabel").grid(row=2, column=0, sticky='w', padx=(0, 18))
        for j, (_, r_) in enumerate(ris.iterrows(), 1):
            ev = int(r_['Tr_anni']) == tr_ref
            vuoto = np.isnan(r_['Hs_m'])
            ttk.Label(self.riquadro_livelli, text=str(int(r_['Tr_anni'])), style="Nota.TLabel").grid(row=0, column=j, padx=12)
            ttk.Label(self.riquadro_livelli, text="-" if vuoto else num(r_['Hs_m']),
                      style="Sezione.TLabel" if ev else "TLabel").grid(row=1, column=j, padx=12)
            ttk.Label(self.riquadro_livelli, text="" if vuoto else f"{num(r_.iloc[2])}-{num(r_.iloc[3])}",
                      style="Nota.TLabel").grid(row=2, column=j, padx=12)
        self.imposta_passo('estremi', 'avviso' if avv else 'fatto', f"Hs a {tr_ref} anni = {num(riga['Hs_m'])} m")
        self.mostra('estremi')

    # ---------------- varie ----------------

    def apri_cartella(self):
        c = self._cartella()
        try:
            if os.name == 'nt':
                os.startfile(c)
            else:
                import subprocess
                subprocess.Popen(['xdg-open', c])
        except Exception as e:
            messagebox.showerror("Cartella", str(e))

    def apri_guida(self, paragrafo=None):
        """Guida interna, aperta al paragrafo indicato."""
        try:
            if self._guida is None:
                self._guida = FinestraGuida(self.root)
            self._guida.mostra(paragrafo)
        except Exception as ex:
            messagebox.showerror("Guida", f"Impossibile aprire la guida: {ex}")

    # ---------------- lettura parametri ----------------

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
            self._dopo_validazione()
            plt.show()
        except Exception as e:
            self.imposta_passo('validazione', 'errore', "errore: vedi registro")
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
            self._dopo_diagnostica(sug, nome, anni)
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
            self._dopo_analisi(res)
            plt.show()
        except Exception as e:
            self.imposta_passo('estremi', 'errore', "errore: vedi registro")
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
        self._aggiorna_badge(); self._riepilogo_colonne()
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
        a = App(r2 := tk.Tk()); r2.withdraw()
        a.apri_guida("V5 – Spike"); r2.update()
        g = a._guida
        assert g is not None and len(g.titoli) > 40, "guida non caricata"
        assert g.selezionato() == "V5 – Spike", f"paragrafo selezionato: {g.selezionato()!r}"
        g._ridimensionata(type('ev', (), {'width': g._larghezza + 200})())
        assert g.selezionato() == "V5 – Spike", "paragrafo perso dopo il ridimensionamento"
        mancano = [k for k in aiuti.AIUTI if not a.registrati.get(k)]
        assert not mancano, f"voci senza descrizione collegata: {mancano}"
        righe.append(f"guida interna: {len(g.titoli)} paragrafi; descrizioni collegate: {len(a.registrati)}")
        r2.destroy()
        righe.append(f"finestra creata, tema {'sv-ttk' if sv_ttk is not None else 'standard'}")
        if sv_ttk is None:
            raise RuntimeError("tema sv-ttk non incluso nell'eseguibile")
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
