"""
analisi_estremi.py
------------------
Analisi degli estremi di moto ondoso con metodo Peak Over Threshold e
distribuzione generalizzata di Pareto, con integrazione opzionale di una
serie hindcast calibrata sulle misure.

Opera esclusivamente su serie di LIVELLO 2, cioe' gia' validate dal modulo
validazione_ispra. Nessun controllo di qualita' viene ripetuto qui.

Tutte le condizioni al contorno sono parametri della dataclass
ParametriAnalisi: nessuna soglia e' cablata nel codice.
"""

from dataclasses import dataclass, field, asdict
import numpy as np
import pandas as pd
from scipy.stats import genpareto, linregress


@dataclass
class ParametriAnalisi:
    # --- selezione dei picchi ---
    soglia_u: float = np.nan            # m; NaN = scelta automatica sulla serie di analisi
    separazione_h: float = 48.0         # indipendenza fra tempeste
    # --- calibrazione hindcast ---
    metodo_calibrazione: str = 'qmap'   # 'qmap' | 'lineare' | 'picchi' | 'nessuna'
    q_tail: float = 0.95                # quantile da cui parte il fit di coda
    tolleranza_merge_min: float = np.nan  # NaN = meta' del passo dell'hindcast
    finestra_picchi_h: float = 12.0     # per la calibrazione sui picchi appaiati
    u_calibrazione: float = np.nan      # NaN = 95 percentile dell'hindcast nella sovrapposizione
    # --- stima ---
    tempi_ritorno: tuple = (1, 2, 5, 10, 20, 50, 100, 200)
    n_bootstrap: int = 1000
    livello_confidenza: float = 0.95
    seme: int = 42
    # --- controlli ---
    lambda_min: float = 2.0             # eventi/anno attesi
    lambda_max: float = 12.0
    xi_min_atteso: float = -0.30
    xi_max_atteso: float = 0.20
    anni_min: float = 5.0               # sotto: estrapolazione sconsigliata
    q_tail_sensibilita: tuple = (0.80, 0.90, 0.95)
    tr_sensibilita: tuple = (50, 100)
    gap_max_giorni: float = 1.0         # per la durata effettiva

    def to_dict(self):
        d = asdict(self)
        d['tempi_ritorno'] = list(self.tempi_ritorno)
        d['q_tail_sensibilita'] = list(self.q_tail_sensibilita)
        d['tr_sensibilita'] = list(self.tr_sensibilita)
        return d


# ---------------------------------------------------------------------------
# durata effettiva
# ---------------------------------------------------------------------------

def anni_effettivi(tempi, gap_max_giorni=1.0):
    """
    Somma degli intervalli fra campioni consecutivi, troncando le lacune.
    Usare (fine - inizio) sovrastima la durata quando la serie ha buchi e
    falsa direttamente il tasso di occorrenza lambda.
    """
    t = pd.to_datetime(pd.Series(tempi)).sort_values().values
    if len(t) < 2:
        return 0.0
    dt = np.diff(t) / np.timedelta64(1, 'D')
    return float(np.clip(dt, 0, gap_max_giorni).sum() / 365.25)


# ---------------------------------------------------------------------------
# declustering
# ---------------------------------------------------------------------------

def decluster(tempi, valori, u, separazione_h):
    """
    Declustering "runs": due superamenti appartengono alla stessa mareggiata
    se distano meno di separazione_h. Di ogni gruppo si tiene il colmo.
    """
    t = np.asarray(pd.to_datetime(pd.Series(tempi)).values)
    v = np.asarray(valori, dtype=float)
    idx = np.where(v > u)[0]
    if idx.size == 0:
        return np.array([], dtype='datetime64[ns]'), np.array([])
    sep = np.timedelta64(int(separazione_h * 60), 'm')
    pt, pv, start = [], [], 0
    for k in range(1, idx.size + 1):
        if k == idx.size or (t[idx[k]] - t[idx[k - 1]]) > sep:
            seg = idx[start:k]
            j = seg[np.argmax(v[seg])]
            pt.append(t[j]); pv.append(v[j]); start = k
    return np.array(pt), np.array(pv)


# ---------------------------------------------------------------------------
# calibrazione
# ---------------------------------------------------------------------------

def quantile_mapping(h_ov, m_ov, h_full, q_tail=0.95, n_q=99):
    qs = np.linspace(0.01, 0.99, n_q)
    hq = np.maximum.accumulate(np.quantile(h_ov, qs))
    mq = np.maximum.accumulate(np.quantile(m_ov, qs))
    cal = np.interp(h_full, hq, mq)
    # La pendenza della coda si stima sui quantili superiori, ma la retta
    # viene ANCORATA all'ultimo quantile empirico. Una retta di regressione
    # libera non passa per quel punto: si crea un gradino e la calibrazione
    # smette di essere monotona (un'onda piu' alta diventa una Hs piu' bassa).
    k = qs >= q_tail
    sl, _ = np.polyfit(hq[k], mq[k], 1)
    sl = max(float(sl), 0.0)
    hi = h_full > hq[-1]
    cal[hi] = mq[-1] + sl * (h_full[hi] - hq[-1])
    ic = float(mq[-1] - sl * hq[-1])
    lo = h_full < hq[0]
    if hq[0] > 0:
        cal[lo] = h_full[lo] * (mq[0] / hq[0])
    return np.maximum(cal, 0.0), float(sl), ic, float(hq[-1])


def calibrazione_lineare(h_ov, m_ov, h_full):
    r = linregress(h_ov, m_ov)
    return (np.maximum(r.slope * h_full + r.intercept, 0.0),
            float(r.slope), float(r.intercept), float(r.rvalue ** 2))


def sensibilita_coda(h_ov, m_ov, h_max, q_list=(0.80, 0.90, 0.95, 0.98), n_q=99):
    """
    Quanto cambia l'estrapolazione al variare del quantile di partenza.
    Se il risultato balla, la coda non e' vincolata dai dati e il numero
    finale dipende dall'operatore, non dalla misura.
    """
    qs = np.linspace(0.01, 0.99, n_q)
    hq = np.maximum.accumulate(np.quantile(h_ov, qs))
    mq = np.maximum.accumulate(np.quantile(m_ov, qs))
    out = {}
    for qt in q_list:
        k = qs >= qt
        sl, _ = np.polyfit(hq[k], mq[k], 1)
        sl = max(float(sl), 0.0)
        ic = float(mq[-1] - sl * hq[-1])
        out[qt] = (sl, ic, float(mq[-1] + sl * (h_max - hq[-1])))
    return out


def calibrazione_picchi(t_ov, h_ov, df_m_ov, tcol, hcol, u_cal,
                        separazione_h=48.0, finestra_h=12.0):
    """
    Appaiamento dei colmi di mareggiata. E' il confronto che conta in
    un'analisi di estremi: se qui l'R2 e' basso, fra i due punti non esiste
    una relazione scalare e nessuna calibrazione globale puo' rimediare.
    """
    pt, pv = decluster(t_ov, h_ov, u_cal, separazione_h)
    idx = df_m_ov.set_index(tcol)[hcol]
    w = pd.Timedelta(hours=finestra_h)
    X, Y = [], []
    for t, v in zip(pt, pv):
        seg = idx.loc[pd.Timestamp(t) - w: pd.Timestamp(t) + w]
        if len(seg):
            X.append(v); Y.append(float(seg.max()))
    X, Y = np.array(X), np.array(Y)
    if X.size < 8:
        return None
    r = linregress(X, Y)
    rap = Y / X
    return {'n': int(X.size), 'slope': float(r.slope), 'intercept': float(r.intercept),
            'r2': float(r.rvalue ** 2), 'rapporto_mediano': float(np.median(rap)),
            'n_attenuate': int((rap < 0.75).sum()),
            'n_non_attenuate': int((rap >= 0.75).sum()), 'X': X, 'Y': Y}


# ---------------------------------------------------------------------------
# GPD
# ---------------------------------------------------------------------------

def fit_gpd(picchi, u):
    y = np.asarray(picchi, dtype=float) - u
    y = y[y > 1e-9]
    if y.size < 10:
        raise ValueError(f"Solo {y.size} eccessi non nulli sopra u = {u}: "
                         "campione insufficiente per il fit GPD. Abbassare la soglia.")
    xi, _, sigma = genpareto.fit(y, floc=0)
    return float(xi), float(sigma), y


def livello_ritorno(u, xi, sigma, lam, Tr):
    """
    z_T = u + sigma/xi * [(lambda*T)^xi - 1]   (xi != 0)
    z_T = u + sigma * ln(lambda*T)             (xi = 0)
    Definito solo per lambda*T >= 1: un tempo di ritorno piu' breve
    dell'intervallo medio fra due colmi non ha significato nel modello POT
    e darebbe un livello inferiore alla soglia. In quel caso: NaN.
    """
    Tr = np.atleast_1d(np.asarray(Tr, dtype=float))
    m = lam * Tr
    with np.errstate(invalid='ignore', divide='ignore'):
        if abs(xi) < 1e-6:
            z = u + sigma * np.log(m)
        else:
            z = u + (sigma / xi) * (m ** xi - 1.0)
    return np.where(m >= 1.0, z, np.nan)


def intervalli_bootstrap(picchi, u, anni, Tr, n_boot=1000, alfa=0.05, seme=42):
    """
    Bootstrap non parametrico. Il numero di colmi di ogni replica e' estratto
    da una Poisson di media N: cosi' si propaga anche l'incertezza sul tasso
    lambda, non solo quella sui parametri della GPD.
    Non include l'incertezza della calibrazione, che va valutata a parte.
    """
    rng = np.random.default_rng(seme)
    p = np.asarray(picchi, dtype=float)
    out = np.full((n_boot, len(np.atleast_1d(Tr))), np.nan)
    for b in range(n_boot):
        try:
            nb = max(10, rng.poisson(p.size))
            s = rng.choice(p, size=nb, replace=True)
            xi, sg, _ = fit_gpd(s, u)
            out[b] = livello_ritorno(u, xi, sg, nb / anni, Tr)
        except Exception:
            continue
    return (np.nanpercentile(out, 100 * alfa / 2, axis=0),
            np.nanpercentile(out, 100 * (1 - alfa / 2), axis=0))


def diagnostica_soglia(tempi, valori, griglia_u, separazione_h=48.0, anni=None,
                       n_min_picchi=15):
    """Tabella per la scelta motivata della soglia."""
    if anni is None:
        anni = anni_effettivi(tempi)
    righe = []
    for u in griglia_u:
        pt, pv = decluster(tempi, valori, u, separazione_h)
        if pv.size < n_min_picchi:
            continue
        try:
            xi, sg, y = fit_gpd(pv, u)
        except Exception:
            continue
        lam = pv.size / anni
        righe.append({'u': round(float(u), 3), 'N': int(pv.size),
                      'lambda': round(lam, 3), 'MRL': round(float(y.mean()), 4),
                      'xi': round(xi, 4), 'sigma': round(sg, 4),
                      'sigma_mod': round(sg - xi * u, 4),
                      'Hs_100': round(float(livello_ritorno(u, xi, sg, lam, 100)[0]), 3)})
    return pd.DataFrame(righe)


def griglia_soglie(valori, n=25, q=(0.95, 0.999)):
    """Soglie candidate fra due quantili della serie: scala con il clima del sito."""
    a, b = np.nanquantile(np.asarray(valori, float), q)
    return np.round(np.linspace(a, b, n), 3)


def soglia_automatica(tempi, valori, separazione_h, anni, lam_min, lam_max):
    """
    Scelta della soglia in tre gradi, dal piu' al meno affidabile:
      1. soglia stabile (criterio di soglia_suggerita) con lambda nell'intervallo ammesso;
      2. soglia stabile con lambda fino a 1 evento/anno, fuori dall'intervallo raccomandato;
      3. nessuna soglia stabile: si prende il tasso piu' vicino alla media geometrica
         dell'intervallo, dichiarando che la GPD non descrive la coda in modo coerente.
    Restituisce (u, diagnostica, criterio, affidabile).
    """
    d = diagnostica_soglia(tempi, valori, griglia_soglie(valori), separazione_h, anni)
    if d.empty:
        return None, d, "nessuna soglia con colmi sufficienti", False
    u = soglia_suggerita(d, lam_min, lam_max)
    if u is not None:
        return u, d, "criterio di stabilita' di xi", True
    u = soglia_suggerita(d, min(1.0, lam_min), lam_max)
    if u is not None:
        return u, d, ("criterio di stabilita' di xi, ma con tasso sotto il minimo "
                      "raccomandato"), True
    obiettivo = np.sqrt(lam_min * lam_max)
    j = int(np.argmin(np.abs(np.log(d['lambda'] / obiettivo))))
    return (float(d['u'].iloc[j]), d,
            f"ripiego sul tasso piu' vicino a {obiettivo:.1f} eventi/anno: NESSUNA soglia stabile",
            False)


def soglia_suggerita(diag, lam_min=2.0, lam_max=12.0, z=1.96):
    """
    Soglia piu' bassa, con tasso nell'intervallo ammesso, oltre la quale la
    stima di xi resta coerente con quelle a tutte le soglie superiori: xi(u_i)
    deve cadere nell'intervallo xi(u_j) +/- z*se(u_j) per ogni u_j > u_i.
    Errore standard asintotico della stima di massima verosimiglianza della
    GPD: se(xi) ~ (1 + xi) / sqrt(N).
    E' la traduzione numerica della lettura grafica del parameter stability
    plot: se la GPD vale sopra u, vale con lo stesso xi sopra ogni soglia
    piu' alta.
    """
    d = diag.reset_index(drop=True)
    if len(d) < 3:
        return None
    se = (1 + d['xi']).clip(lower=0.1) / np.sqrt(d['N'])
    for i in range(len(d) - 2):
        if not (lam_min <= d['lambda'].iloc[i] <= lam_max):
            continue
        xi_i = d['xi'].iloc[i]
        dopo = range(i + 1, len(d))
        if all(abs(xi_i - d['xi'].iloc[j]) <= z * se.iloc[j] for j in dopo):
            return float(d['u'].iloc[i])
    return None


def sensibilita_separazione(tempi, valori, u, anni, separazioni=(24, 48, 72, 96), Tr=100):
    """Numero di colmi e livello di ritorno al variare della separazione."""
    righe = []
    for sep in separazioni:
        pt, pv = decluster(tempi, valori, u, sep)
        try:
            xi, sg, _ = fit_gpd(pv, u)
            z = float(livello_ritorno(u, xi, sg, pv.size / anni, Tr)[0])
        except Exception:
            xi, z = np.nan, np.nan
        righe.append({'separazione_h': sep, 'N': int(pv.size),
                      'lambda': round(pv.size / anni, 2), 'xi': round(xi, 3),
                      f'Hs_{Tr}': round(z, 2)})
    return pd.DataFrame(righe)


def u_calibrazione(par, mg):
    """Soglia per appaiare i colmi: 95 percentile dell'hindcast nella sovrapposizione."""
    if not np.isnan(par.u_calibrazione):
        return par.u_calibrazione
    return float(np.quantile(mg['hs_h'], 0.95))


def serie_ricostruita(df_m, df_h, tcol, hcol, hs_cal):
    """Hindcast calibrato prima dell'inizio delle misure, misure dopo."""
    dh = df_h[[tcol]].copy()
    dh[hcol] = hs_cal
    passato = dh[dh[tcol] < df_m[tcol].min()]
    s = pd.concat([passato, df_m[[tcol, hcol]]], ignore_index=True)
    return s.sort_values(tcol).reset_index(drop=True)


def sensibilita_calibrazione(df_m, df_h, mg, tcol, hcol, par):
    """
    Ripete l'intera catena POT/GPD per diverse scelte di calibrazione, a
    parita' di soglia e separazione. Il bootstrap misura l'incertezza
    statistica del campione di colmi; questa tabella misura quanto il
    risultato dipende da una scelta metodologica che i dati di sovrapposizione
    non riescono a vincolare. Se la dispersione fra le righe supera
    l'ampiezza dell'intervallo bootstrap, e' la calibrazione la fonte
    d'incertezza dominante.
    """
    h = df_h[hcol].values
    varianti = [('hindcast non calibrato', h.copy())]
    for qt in par.q_tail_sensibilita:
        cal, *_ = quantile_mapping(mg['hs_h'].values, mg['hs_m'].values, h, qt)
        varianti.append((f'quantile mapping q_tail={qt:.2f}', cal))
    u_c = u_calibrazione(par, mg)
    pp = calibrazione_picchi(mg[tcol], mg['hs_h'].values, mg.rename(columns={'hs_m': hcol}),
                             tcol, hcol, u_c, par.separazione_h, par.finestra_picchi_h)
    if pp:
        varianti.append(('colmi appaiati (lineare)',
                         np.maximum(pp['slope'] * h + pp['intercept'], 0.0)))
    righe = []
    for nome, cal in varianti:
        serie = serie_ricostruita(df_m, df_h, tcol, hcol, cal)
        anni = anni_effettivi(serie[tcol], par.gap_max_giorni)
        pt, pv = decluster(serie[tcol], serie[hcol], par.soglia_u, par.separazione_h)
        try:
            xi, sg, _ = fit_gpd(pv, par.soglia_u)
        except Exception:
            r = {'variante': nome + ' (non stimabile: troppo pochi colmi sopra u)',
                 'N': int(pv.size), 'lambda': round(pv.size / anni, 2), 'xi': np.nan}
            for t_ in par.tr_sensibilita:
                r[f'Hs_{int(t_)}'] = np.nan
            righe.append(r)
            continue
        hr = livello_ritorno(par.soglia_u, xi, sg, pv.size / anni, par.tr_sensibilita)
        r = {'variante': nome, 'N': int(pv.size), 'lambda': round(pv.size / anni, 2),
             'xi': round(xi, 3)}
        for t_, z in zip(par.tr_sensibilita, hr):
            r[f'Hs_{int(t_)}'] = round(float(z), 2)
        righe.append(r)
    return pd.DataFrame(righe)


# ---------------------------------------------------------------------------
# procedura completa
# ---------------------------------------------------------------------------

def analizza(df_m, df_h, tcol, hcol, par, etichetta_m="misure", etichetta_h="hindcast"):
    """
    df_m, df_h: serie di LIVELLO 2 gia' validate (df_h puo' essere None).
    Restituisce un dizionario con log, risultati, diagnostica e dati dei grafici.
    """
    from dataclasses import replace
    log = []
    Tr = np.array(par.tempi_ritorno, dtype=float)
    automatici = []
    if np.isnan(par.tolleranza_merge_min):
        tol = 30.0
        if df_h is not None and len(df_h) > 2:
            m = pd.to_datetime(df_h[tcol]).sort_values().diff().dropna().mode()
            if len(m):
                tol = m.iloc[0].total_seconds() / 120
        par = replace(par, tolleranza_merge_min=tol)
        automatici.append(f"tolleranza di appaiamento = meta' del passo dell'hindcast = {tol:.0f} min")
    alfa = 1 - par.livello_confidenza
    out = {'calibrazione': None, 'merged': None, 'picchi_appaiati': None, 'giunzione': None}

    anni_m = anni_effettivi(df_m[tcol], par.gap_max_giorni)
    log.append(f"SERIE {etichetta_m.upper()}: {len(df_m)} record, "
               f"{df_m[tcol].min():%Y-%m-%d} -> {df_m[tcol].max():%Y-%m-%d}, "
               f"{anni_m:.2f} anni effettivi, Hs max {df_m[hcol].max():.2f} m")

    df_analisi = df_m[[tcol, hcol]].copy()

    if df_h is not None and len(df_h) and par.metodo_calibrazione != 'nessuna':
        anni_h = anni_effettivi(df_h[tcol], par.gap_max_giorni)
        log.append(f"SERIE {etichetta_h.upper()}: {len(df_h)} record, "
                   f"{df_h[tcol].min():%Y-%m-%d} -> {df_h[tcol].max():%Y-%m-%d}, "
                   f"{anni_h:.2f} anni effettivi, Hs max {df_h[hcol].max():.2f} m")

        t0 = max(df_m[tcol].min(), df_h[tcol].min())
        t1 = min(df_m[tcol].max(), df_h[tcol].max())

        if t1 <= t0:
            log.append("")
            log.append("*** NESSUNA SOVRAPPOSIZIONE TEMPORALE. Calibrazione impossibile. ***")
            log.append("    Estendere il download dell'hindcast fino a coprire il periodo")
            log.append("    di misura validato. Analisi proseguita sulla serie piu' lunga,")
            log.append("    NON calibrata.")
            df_analisi = (df_h if anni_h > anni_m else df_m)[[tcol, hcol]].copy()
        else:
            a = df_m[(df_m[tcol] >= t0) & (df_m[tcol] <= t1)][[tcol, hcol]].rename(
                columns={hcol: 'hs_m'})
            b = df_h[(df_h[tcol] >= t0) & (df_h[tcol] <= t1)][[tcol, hcol]].rename(
                columns={hcol: 'hs_h'})
            mg = pd.merge_asof(a.sort_values(tcol), b.sort_values(tcol), on=tcol,
                               direction='nearest',
                               tolerance=pd.Timedelta(minutes=par.tolleranza_merge_min)
                               ).dropna().reset_index(drop=True)
            out['merged'] = mg
            anni_ov = anni_effettivi(mg[tcol], par.gap_max_giorni)
            log.append(f"        sovrapposizione {t0:%Y-%m-%d} -> {t1:%Y-%m-%d}: "
                       f"{len(mg)} coppie sincrone ({anni_ov:.2f} anni)")
            if anni_ov < 1.0:
                log.append("        ATTENZIONE: meno di un anno di sovrapposizione, "
                           "il ciclo stagionale non e' coperto per intero")

            if len(mg) < 50:
                log.append("        coppie insufficienti (<50): calibrazione non eseguita")
            else:
                hmax = float(df_h[hcol].max())
                if par.metodo_calibrazione == 'qmap':
                    cal, sl, ic, qmax = quantile_mapping(
                        mg['hs_h'].values, mg['hs_m'].values, df_h[hcol].values, par.q_tail)
                    testo = (f"quantile mapping su {len(mg)} coppie; coda da q={par.q_tail:.2f}: "
                             f"Hs_m = {sl:.3f}*Hs_h {ic:+.3f} oltre Hs_h = {qmax:.2f} m")
                    n_ex = int((df_h[hcol] > qmax).sum())
                    out['giunzione'] = float(sl * qmax + ic)
                    log.append(f"        {n_ex} valori hindcast oltre il range di "
                               f"calibrazione ({qmax:.2f} m): estrapolati")
                    log.append(f"        giunzione fra quantili osservati ed estrapolazione: "
                               f"Hs calibrata = {out['giunzione']:.2f} m")
                elif par.metodo_calibrazione == 'picchi':
                    u_c = u_calibrazione(par, mg)
                    pp = calibrazione_picchi(mg[tcol], mg['hs_h'].values,
                                             mg.rename(columns={'hs_m': hcol}), tcol, hcol,
                                             u_c, par.separazione_h, par.finestra_picchi_h)
                    if pp is None:
                        log.append("        picchi appaiati insufficienti: uso quantile mapping")
                        cal, sl, ic, qmax = quantile_mapping(
                            mg['hs_h'].values, mg['hs_m'].values, df_h[hcol].values, par.q_tail)
                        testo = f"quantile mapping (ripiego); Hs_m = {sl:.3f}*Hs_h {ic:+.3f}"
                    else:
                        sl, ic = pp['slope'], pp['intercept']
                        cal = np.maximum(sl * df_h[hcol].values + ic, 0.0)
                        testo = (f"picchi appaiati (n={pp['n']}, u_cal={u_c:.2f} m): "
                                 f"Hs_m = {sl:.3f}*Hs_h {ic:+.3f}, R2 = {pp['r2']:.3f}")
                else:
                    cal, sl, ic, r2 = calibrazione_lineare(
                        mg['hs_h'].values, mg['hs_m'].values, df_h[hcol].values)
                    testo = f"regressione lineare: Hs_m = {sl:.3f}*Hs_h {ic:+.3f}, R2 = {r2:.3f}"

                log.append(f"        calibrazione: {testo}")
                out['calibrazione'] = testo

                # ---- controlli di affidabilita' ----
                log.append("")
                log.append("CONTROLLI SULLA CALIBRAZIONE")
                r = np.corrcoef(mg['hs_h'], mg['hs_m'])[0, 1]
                rmse = float(np.sqrt(((mg['hs_m'] - mg['hs_h']) ** 2).mean()))
                bias = float((mg['hs_m'] - mg['hs_h']).mean())
                log.append(f"  coppie sincrone: r = {r:.3f}, RMSE = {rmse:.2f} m, "
                           f"bias = {bias:+.2f} m")

                sens = sensibilita_coda(mg['hs_h'].values, mg['hs_m'].values, hmax)
                log.append(f"  sensibilita' dell'estrapolazione (Hs_h max = {hmax:.2f} m):")
                for qt, (s_, i_, v_) in sens.items():
                    log.append(f"     da q={qt:.2f}: {s_:.3f}*Hs_h {i_:+.3f}  ->  {v_:.2f} m")
                disp = max(v[2] for v in sens.values()) - min(v[2] for v in sens.values())
                if disp > 0.10 * hmax:
                    log.append(f"  ATTENZIONE: {disp:.2f} m di escursione ({100*disp/hmax:.0f}% di "
                               "Hs max) a seconda del quantile")
                    log.append("     di partenza: la coda non e' vincolata dai dati.")

                u_c = u_calibrazione(par, mg)
                pp = calibrazione_picchi(mg[tcol], mg['hs_h'].values,
                                         mg.rename(columns={'hs_m': hcol}), tcol, hcol,
                                         u_c, par.separazione_h, par.finestra_picchi_h)
                out['picchi_appaiati'] = pp
                if pp:
                    log.append(f"  colmi di mareggiata appaiati (n={pp['n']}, "
                               f"u_cal = {u_c:.2f} m): R2 = {pp['r2']:.3f}, "
                               f"rapporto mediano {pp['rapporto_mediano']:.2f}")
                    log.append(f"     {pp['n_attenuate']} mareggiate attenuate al punto di "
                               f"misura, {pp['n_non_attenuate']} no")
                    if pp['r2'] < 0.5:
                        log.append("  ATTENZIONE: R2 < 0.5 sui colmi. Fra i due punti non")
                        log.append("     esiste una relazione scalare: la risposta dipende")
                        log.append("     dalla direzione. Serve calibrazione per settore.")

                dh = df_h.copy()
                dh['hs_cal'] = cal
                tmin = df_m[tcol].min()
                passato = dh[dh[tcol] < tmin][[tcol, 'hs_cal']].rename(
                    columns={'hs_cal': hcol})
                df_analisi = pd.concat([passato, df_m[[tcol, hcol]]], ignore_index=True)
                df_analisi = df_analisi.sort_values(tcol).reset_index(drop=True)

    # ---------------- POT / GPD ----------------
    anni = anni_effettivi(df_analisi[tcol], par.gap_max_giorni)
    log.append("")
    log.append(f"SERIE DI ANALISI: {len(df_analisi)} record, "
               f"{df_analisi[tcol].min():%Y-%m-%d} -> {df_analisi[tcol].max():%Y-%m-%d}")
    log.append(f"                  durata effettiva {anni:.2f} anni")
    if anni < par.anni_min:
        log.append(f"ATTENZIONE: meno di {par.anni_min:.0f} anni. L'estrapolazione ai tempi")
        log.append("            di ritorno lunghi e' formalmente possibile ma priva di")
        log.append("            significato pratico.")

    if np.isnan(par.soglia_u):
        u_auto, _, criterio, affidabile = soglia_automatica(
            df_analisi[tcol], df_analisi[hcol], par.separazione_h, anni,
            par.lambda_min, par.lambda_max)
        if not affidabile:
            automatici.append("ATTENZIONE: nessuna soglia rende stabile xi. La GPD non descrive "
                              "la coda in modo coerente")
            automatici.append("   (tipico di una coda che mescola popolazioni diverse). Il "
                              "risultato non e' affidabile: esaminare la diagnostica.")
        if u_auto is None:
            raise ValueError("Impossibile scegliere una soglia automatica: serie troppo breve.")
        par = replace(par, soglia_u=round(u_auto, 2))
        automatici.append(f"soglia u = {par.soglia_u:.2f} m, scelta sulla serie di analisi "
                          f"(calibrata) con il {criterio}")
    if automatici:
        log.append("")
        log.append("PARAMETRI RICAVATI DAI DATI")
        log += ["   " + a for a in automatici]
        if out['calibrazione'] is not None and np.isnan(par.u_calibrazione):
            log.append("   soglia per i colmi appaiati = 95 percentile dell'hindcast "
                       "nella sovrapposizione")

    pt, pv = decluster(df_analisi[tcol], df_analisi[hcol], par.soglia_u, par.separazione_h)
    if pv.size == 0:
        raise ValueError(f"Nessun valore supera la soglia u = {par.soglia_u} m.")
    lam = pv.size / anni
    xi, sigma, _ = fit_gpd(pv, par.soglia_u)
    hr = livello_ritorno(par.soglia_u, xi, sigma, lam, Tr)
    lo, hi = intervalli_bootstrap(pv, par.soglia_u, anni, Tr,
                                  par.n_bootstrap, alfa, par.seme)

    log.append("")
    log.append(f"POT: u = {par.soglia_u:.2f} m, separazione {par.separazione_h:.0f} h")
    log.append(f"     {pv.size} colmi indipendenti, lambda = {lam:.2f} eventi/anno")
    log.append(f"     Hs massima nella serie di analisi = {pv.max():.2f} m")
    log.append(f"GPD: xi = {xi:+.4f}, sigma = {sigma:.4f}")

    g = out.get('giunzione')
    if g is not None and par.soglia_u < g:
        log.append(f"     ATTENZIONE: la soglia ({par.soglia_u:.2f} m) e' sotto la giunzione del")
        log.append(f"     quantile mapping ({g:.2f} m). I colmi sotto e sopra quel valore hanno")
        log.append("     subito trasformazioni diverse: un salto di xi vicino alla giunzione")
        log.append("     nel pannello di stabilita' e' un artefatto della calibrazione.")
    if not (par.lambda_min <= lam <= par.lambda_max):
        log.append(f"     ATTENZIONE: lambda fuori dall'intervallo atteso "
                   f"[{par.lambda_min}, {par.lambda_max}] ev/anno")
    if not (par.xi_min_atteso <= xi <= par.xi_max_atteso):
        log.append(f"     ATTENZIONE: xi fuori dall'intervallo atteso per Hs "
                   f"[{par.xi_min_atteso}, {par.xi_max_atteso}]")

    if out['calibrazione'] is not None:
        tcut = df_m[tcol].min()
        is_mis = pd.Series(pt) >= tcut
        frazione = anni_m / anni
        top = np.argsort(pv)[::-1][:10]
        n_top = int(is_mis.values[top].sum())
        # probabilita' che un tratto che copre la frazione f della serie fornisca
        # per caso almeno n_top dei 10 colmi maggiori (binomiale)
        from scipy.stats import binom
        p_caso = float(binom.sf(n_top - 1, min(10, pv.size), frazione)) if n_top else 1.0
        log.append(f"     il tratto misurato copre il {100*frazione:.1f}% della serie e "
                   f"fornisce {n_top}/10 dei colmi maggiori (probabilita' per caso: {p_caso:.3f})")
        if p_caso < 0.05:
            log.append("     ATTENZIONE: sproporzione improbabile. La calibrazione sta")
            log.append("     comprimendo verso il basso gli estremi dell'hindcast.")

    sens = None
    if out['calibrazione'] is not None and out['merged'] is not None:
        sens = sensibilita_calibrazione(df_m, df_h, out['merged'], tcol, hcol, par)
        if len(sens):
            log.append("")
            log.append("SENSIBILITA' DEI LIVELLI DI RITORNO ALLA CALIBRAZIONE "
                       f"(u = {par.soglia_u:.2f} m per tutte le varianti)")
            for ln in sens.to_string(index=False).split('\n'):
                log.append("   " + ln)
            t_ref = int(par.tr_sensibilita[-1])
            col = f'Hs_{t_ref}'
            if col in sens.columns and t_ref in Tr.astype(int):
                esc = float(sens[col].max() - sens[col].min())  # NaN ignorati
                j = int(np.where(Tr.astype(int) == t_ref)[0][0])
                amp = float(hi[j] - lo[j])
                log.append(f"   escursione fra le varianti su Hs_{t_ref}: {esc:.2f} m; "
                           f"ampiezza dell'intervallo bootstrap: {amp:.2f} m")
                if esc > amp:
                    log.append("   ATTENZIONE: la scelta della calibrazione pesa piu' "
                               "dell'incertezza statistica. L'intervallo bootstrap da solo")
                    log.append("   sottostima l'incertezza reale del risultato.")
    out['sensibilita'] = sens

    ris = pd.DataFrame({'Tr_anni': Tr.astype(int), 'Hs_m': np.round(hr, 3),
                        f'inf_{par.livello_confidenza:.0%}': np.round(lo, 3),
                        f'sup_{par.livello_confidenza:.0%}': np.round(hi, 3)})
    log.append("")
    log.append(f"LIVELLI DI RITORNO (intervalli al {par.livello_confidenza:.0%}, "
               f"{par.n_bootstrap} ricampionamenti)")
    log.append(f"{'Tr [anni]':>10} {'Hs [m]':>9}   intervallo")
    for _, r_ in ris.iterrows():
        log.append(f"{int(r_.Tr_anni):>10} {r_.Hs_m:>9.2f}   "
                   f"[{r_.iloc[2]:.2f} - {r_.iloc[3]:.2f}]")

    qa, qb = np.nanquantile(df_analisi[hcol].values, [0.95, 0.999])
    u_grid = np.round(np.linspace(min(qa, 0.8 * par.soglia_u), max(qb, 1.2 * par.soglia_u), 20), 3)
    diag = diagnostica_soglia(df_analisi[tcol], df_analisi[hcol], u_grid,
                              par.separazione_h, anni)

    out.update({'par': par, 'log': '\n'.join(log), 'risultati': ris, 'diagnostica': diag,
                'df_analisi': df_analisi, 'picchi_t': pt, 'picchi_v': pv,
                'xi': xi, 'sigma': sigma, 'lambda': lam, 'anni': anni,
                'Tr': Tr, 'hr': hr, 'ci_lo': lo, 'ci_hi': hi})
    return out
