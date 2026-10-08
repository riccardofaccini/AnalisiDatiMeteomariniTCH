"""
validazione_ispra.py  -  versione 2
-----------------------------------
Controllo di qualita' e validazione di serie ondametriche secondo:

  - ISPRA, "Linee guida per la validazione dei dati mareografici":
    par. 3.1.3 (metadati), 3.2.1 (livelli di qualita'), tab. 3.3 (flag ESEAS),
    3.2.2.1 (spike), 3.2.2.3 (blocco), 3.2.2.4 (dati mancanti),
    3.2.2.5 (dati privi di significato fisico), livello 2 (confronto con
    stazioni confrontabili, elaborazioni statistiche);
  - metodologia RON, sequenza 1.1.1 - 1.1.5: formattazione, boa a terra,
    tabelle a doppia entrata, spike residui, misure ripetute.

Principi:
  * il livello 0 non viene mai modificato;
  * i flag sono PER PARAMETRO (Hs, Tp, Tm, Dir): un'anomalia sulla direzione
    non invalida l'altezza d'onda;
  * fra i flag che escludono il dato vale il primo assegnato, cosi' la
    causa registrata e' quella individuata per prima nella sequenza;
  * durate e lacune sono misurate in tempo, sul passo di campionamento
    locale, perche' una serie puo' cambiare frequenza di acquisizione;
  * i candidati spike sono marcati dubbi, non eliminati;
  * ogni esecuzione e' tracciata con data e operatore.
"""

from dataclasses import dataclass, field, asdict
from datetime import datetime
import numpy as np
import pandas as pd

G = 9.80665

QC_FLAGS = {
    0: "nessun controllo di qualita'",
    1: "valore corretto",
    2: "valore interpolato",
    3: "valore dubbio",
    4: "spike isolato o valore errato",
    5: "valore estremo ma corretto",
    6: "rilevato cambio di riferimento",
    7: "valore costante oltre l'intervallo definito",
    8: "fuori range",
    9: "valore mancante",
}
FLAG_ESCLUSIVI = {4, 7, 8, 9}               # il dato e' certamente da scartare
_GRAVITA = {0: -1, 1: 0, 5: 1, 2: 2, 6: 3, 3: 3}
FLAG_VALIDI_DEFAULT = (1, 2, 5)
PARAMETRI = ('hs', 'tp', 'tm', 'dir')


@dataclass
class ParametriValidazione:
    # --- metadati (ISPRA par. 3.1.3) ---
    stazione: str = ""
    operatore: str = ""
    tipo_serie: str = "strumento"           # 'strumento' | 'modello'
    lat: float = np.nan
    lon: float = np.nan
    profondita_m: float = np.nan
    gamma_frangimento: float = 0.55

    # --- V2 range fisico ---
    hs_min: float = 0.05
    hs_max: float = 25.0                    # limite fisico globale (record mondiali ~20 m)
    tp_min: float = 1.0
    tp_max: float = 25.0
    tm_min: float = 1.0
    tm_max: float = 20.0

    # --- V3 boa a terra ---
    soglia_boa_terra: float = 0.20
    durata_boa_terra_h: float = 48.0

    # --- V4 blocco ---
    n_costanti_blocco: int = 4
    blocco_hs_min: float = 0.30

    # --- V5 spike ---
    spike_hs: float = 1.0
    spike_tp: float = 15.0
    spike_tm: float = 10.0
    finestra_mobile_h: float = 12.0
    n_sigma_mobile: float = 3.5
    scarto_min_rel: float = 0.25            # scarto minimo, frazione della mediana locale

    # --- V7 doppia entrata ---
    ripidita_max: float = 0.0625
    settore_terra_da: float = np.nan
    settore_terra_a: float = np.nan
    classe_hs: float = 0.5
    classe_dir: float = 22.5
    classe_t: float = 1.0

    # --- V8 lacune ---
    integra_lacune: bool = True
    n_max_interp: int = 1                   # RON: si interpola un solo dato mancante

    # --- V9 confronto con serie di riferimento (livello 2) ---
    usa_riferimento: bool = True
    # V3: un tratto e' una calma reale se la Hs ATTESA alla boa (riferimento x
    # rapporto tipico misura/riferimento, stimato sui dati) e' inferiore a
    # fattore_calma x soglia_boa_terra. hs_calma_rif, se indicata, sostituisce
    # il criterio con una soglia assoluta sul riferimento.
    fattore_calma: float = 2.0
    hs_calma_rif: float = np.nan
    # V9 e tolleranza: NaN = dai dati (75 percentile del riferimento, meta' passo)
    hs_rif_min: float = np.nan              # V9: riferimento sopra questo -> mare formato
    durata_rif_h: float = 6.0
    tolleranza_rif_min: float = np.nan

    # --- copertura ---
    completezza_min_anno: float = 0.70
    # vuoto = i sei mesi con Hs media piu' alta, ricavati dai dati: vale in
    # entrambi gli emisferi e per climi con stagionalita' diversa
    mesi_invernali: tuple = ()

    flag_validi: tuple = FLAG_VALIDI_DEFAULT

    def to_dict(self):
        d = asdict(self)
        d['flag_validi'] = list(self.flag_validi)
        d['mesi_invernali'] = list(self.mesi_invernali)
        return d


@dataclass
class EsitoValidazione:
    livello0: pd.DataFrame = None
    livello1: pd.DataFrame = None
    livello2: pd.DataFrame = None
    registro: list = field(default_factory=list)
    conteggi: dict = field(default_factory=dict)
    tabelle: dict = field(default_factory=dict)
    metriche: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# utilita'
# ---------------------------------------------------------------------------

def _parse_date(serie):
    s = serie.astype(str).str.strip()
    out = pd.to_datetime(s, format='ISO8601', errors='coerce')
    if out.isna().mean() > 0.5:
        out = pd.to_datetime(s, dayfirst=True, errors='coerce')
    else:
        m = out.isna()
        if m.any():
            out.loc[m] = pd.to_datetime(s[m], dayfirst=True, errors='coerce')
    return out


def _num(serie):
    return pd.to_numeric(serie.astype(str).str.replace(',', '.', regex=False), errors='coerce')


def _fcol(p):
    return 'qc_flag' if p == 'hs' else f'qc_{p}'


def _set_flag(df, mask, flag, nota, param='hs'):
    """
    Assegna un flag al parametro indicato.
    - Un dato gia' marcato con un flag esclusivo (4,7,8,9) non viene
      riclassificato: la causa resta quella rilevata per prima.
    - Fra i flag non esclusivi prevale il piu' grave.
    La nota viene aggiunta a tutti i record della maschera, anche a quelli
    gia' esclusi, per tracciare ogni test non superato.
    """
    col = _fcol(param)
    if col not in df.columns:
        return 0
    mask = pd.Series(mask, index=df.index).fillna(False).astype(bool)
    cur = df[col]
    libero = ~cur.isin(FLAG_ESCLUSIVI)
    if flag in FLAG_ESCLUSIVI:
        scrivi = mask & libero
    else:
        scrivi = mask & libero & (cur.map(_GRAVITA).fillna(-1) < _GRAVITA.get(flag, 0))
    df.loc[scrivi, col] = flag
    etichetta = f"[{param}] {nota}"
    df.loc[mask, 'qc_note'] = df.loc[mask, 'qc_note'].apply(
        lambda x: (x + '; ' + etichetta) if x else etichetta)
    return int(mask.sum())


def _flag_tutti(df, mask, flag, nota, cols):
    """Anomalia che riguarda l'intero record (data illeggibile, orario ripetuto)."""
    n = _set_flag(df, mask, flag, nota, 'hs')
    for p in ('tp', 'tm', 'dir'):
        if cols.get(p):
            _set_flag(df, mask, flag, nota, p)
    return n


def passo_locale(tempi, finestra=25):
    """
    Passo di campionamento locale (in secondi), come mediana mobile delle
    differenze fra istanti consecutivi. A differenza di un passo unico,
    segue i cambi di frequenza di acquisizione e non e' influenzato dalle
    lacune isolate.
    """
    t = pd.Series(pd.to_datetime(tempi)).reset_index(drop=True)
    d = t.diff().dt.total_seconds()
    loc = d.rolling(finestra, center=True, min_periods=3).median()
    return loc.bfill().ffill().fillna(3600.0).values


def _serie_ordinata(df, time_col, escludi_flag=(9,)):
    v = df[df[time_col].notna() & ~df['qc_flag'].isin(escludi_flag)]
    return v.sort_values(time_col)


def _allinea_riferimento(tempi, rif, tolleranza_min):
    """Valore del riferimento all'istante di ciascun record (nearest)."""
    a = pd.DataFrame({'t': pd.to_datetime(tempi).values, '_i': np.arange(len(tempi))})
    b = rif.rename(columns={rif.columns[0]: 't', rif.columns[1]: 'rif'}).sort_values('t')
    b['t'] = pd.to_datetime(b['t'])
    m = pd.merge_asof(a.sort_values('t'), b, on='t', direction='nearest',
                      tolerance=pd.Timedelta(minutes=tolleranza_min))
    return m.sort_values('_i')['rif'].values


def _runs(mask_bool):
    """Estremi (i0, i1) dei tratti consecutivi True."""
    m = np.asarray(mask_bool, dtype=bool)
    if not m.any():
        return []
    d = np.diff(np.concatenate(([0], m.astype(int), [0])))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0] - 1))


# ---------------------------------------------------------------------------
# V0 metadati
# ---------------------------------------------------------------------------

def v0_metadati(par, df, time_col):
    reg, ok = [], True
    if np.isnan(par.lat) or np.isnan(par.lon):
        reg.append("V0 METADATI - AVVISO: coordinate non dichiarate. La norma ISO 19115 "
                   "richiamata da ISPRA le prevede come metadato obbligatorio")
        ok = False
    else:
        if not -90 <= par.lat <= 90:
            reg.append("V0 METADATI - latitudine fuori dall'intervallo [-90, +90]"); ok = False
        if not -180 <= par.lon <= 180:
            reg.append("V0 METADATI - longitudine fuori dall'intervallo [-180, +180]"); ok = False
    if not par.stazione:
        reg.append("V0 METADATI - AVVISO: codice/nome stazione non dichiarato")
    if not par.operatore:
        reg.append("V0 METADATI - AVVISO: operatore non dichiarato: la linea guida richiede "
                   "di identificare chi esegue la validazione")
    t = df[time_col].dropna()
    if len(t):
        anno_ora = datetime.now().year
        if t.dt.year.min() < 1900 or t.dt.year.max() > anno_ora + 1:
            reg.append(f"V0 METADATI - anni fuori intervallo [1900, {anno_ora + 1}]"); ok = False
        if t.dt.tz is not None:
            reg.append(f"V0 METADATI - fuso orario dichiarato nei dati: {t.dt.tz}")
    if ok:
        reg.append("V0 METADATI - superato: coordinate e riferimenti temporali coerenti")
    reg.append("           nota: il software assume che misure e modello siano nello stesso "
               "riferimento orario (UTC per ERA5)")
    return reg


# ---------------------------------------------------------------------------
# V1 formattazione (RON 1.1.1)
# ---------------------------------------------------------------------------

def v1_formattazione(df, cols, par):
    reg = []
    tc, hc = cols['time'], cols['hs']
    n = _flag_tutti(df, df[tc].isna(), 9, "V1 data/ora non interpretabile", cols)
    if n:
        reg.append(f"V1 FORMATTAZIONE - {n} record con data/ora non interpretabile")
    for p in PARAMETRI:
        c = cols.get(p)
        if c and c in df.columns:
            n = _set_flag(df, df[c].isna(), 9, "V1 valore non numerico o assente", p)
            if n:
                reg.append(f"V1 FORMATTAZIONE - {c}: {n} valori non numerici o assenti")
    dup = df[tc].duplicated(keep='first') & df[tc].notna()
    n = _flag_tutti(df, dup, 9, "V1 orario ripetuto", cols)
    if n:
        reg.append(f"V1 FORMATTAZIONE - {n} registrazioni ad orario ripetuto: scartate "
                   "(si conserva la prima)")

    v = df[df[tc].notna() & ~dup].sort_values(tc)
    d = v[tc].diff().dropna()
    passi = d.value_counts()
    passi = passi[passi >= max(3, 0.01 * len(d))]
    if len(passi) > 1:
        reg.append("V1 FORMATTAZIONE - piu' regimi di campionamento: "
                   + ", ".join(f"{k} ({c} volte)" for k, c in passi.items()))
        reg.append("                   gestiti con il passo LOCALE in tutti i test successivi")
    griglia = passi.index.min() if len(passi) else pd.Timedelta(hours=1)
    off = (v[tc] - v[tc].iloc[0]) % griglia
    ns = off != pd.Timedelta(0)
    if ns.any():
        n = _flag_tutti(df, df.index.isin(v.index[ns]), 3, "V1 orario non standard", cols)
        reg.append(f"V1 FORMATTAZIONE - {n} record fuori dalla griglia di {griglia}: dubbi")
    reg.append(f"V1 FORMATTAZIONE - griglia di riferimento {griglia}")
    return reg, griglia


# ---------------------------------------------------------------------------
# V2 range fisico (ISPRA 3.2.2.5)
# ---------------------------------------------------------------------------

def v2_range_fisico(df, cols, par):
    reg = []
    hc = cols['hs']
    hs_max = par.hs_max
    if not np.isnan(par.profondita_m) and par.profondita_m > 0:
        hf = par.gamma_frangimento * par.profondita_m
        hs_max = min(hs_max, hf)
        reg.append(f"V2 RANGE - limite di frangimento: {par.gamma_frangimento:.2f} x "
                   f"{par.profondita_m:.1f} m = {hf:.2f} m")
    f = ((df[hc] < par.hs_min) | (df[hc] > hs_max)).fillna(False)
    gia = int((f & df['qc_flag'].isin(FLAG_ESCLUSIVI)).sum())
    n = _set_flag(df, f, 8, f"V2 fuori range [{par.hs_min}, {hs_max:.2f}] m", 'hs')
    reg.append(f"V2 RANGE - Hs fuori da [{par.hs_min}, {hs_max:.2f}] m: {n} valori, di cui "
               f"{gia} gia' esclusi da V3 (resta registrata la causa rilevata per prima)")
    for p, lo, hi in (('tp', par.tp_min, par.tp_max), ('tm', par.tm_min, par.tm_max),
                      ('dir', 0.0, 360.0)):
        c = cols.get(p)
        if c and c in df.columns:
            n = _set_flag(df, (df[c] < lo) | (df[c] > hi), 8,
                          f"V2 fuori range [{lo}, {hi}]", p)
            reg.append(f"V2 RANGE - {c} fuori da [{lo}, {hi}]: {n} valori "
                       "(flag sul solo parametro)")
    return reg


# ---------------------------------------------------------------------------
# V3 boa a terra (RON 1.1.2) + conferma col riferimento
# ---------------------------------------------------------------------------

def v3_boa_a_terra(df, cols, par, rif=None):
    """
    Tratti con Hs < soglia protratti per almeno durata_boa_terra_h, misurati
    in TEMPO. Se e' disponibile una serie di riferimento validata, ogni tratto
    viene verificato: se anche il riferimento indica mare calmo, il tratto e'
    una calma reale e non viene scartato (nel Mediterraneo estivo calme di
    piu' giorni sono normali).
    """
    reg = []
    tc, hc = cols['time'], cols['hs']
    v = _serie_ordinata(df, tc)
    t = v[tc].values
    basso = ((v[hc] < par.soglia_boa_terra) | v[hc].isna()).values
    step = passo_locale(v[tc])
    candidati = []
    for i0, i1 in _runs(basso):
        durata_h = ((t[i1] - t[i0]) / np.timedelta64(1, 's') + step[i1]) / 3600
        if durata_h >= par.durata_boa_terra_h:
            candidati.append((i0, i1, durata_h))

    # rapporto tipico misura/riferimento, stimato FUORI dai tratti sospetti
    rapporto = np.nan
    if rif is not None:
        sosp = np.zeros(len(v), bool)
        for i0, i1, _ in candidati:
            sosp[i0:i1 + 1] = True
        r_all = _allinea_riferimento(v[tc], rif, par.tolleranza_rif_min if
                                     not np.isnan(par.tolleranza_rif_min) else 30.0)
        ok = ~sosp & ~np.isnan(r_all) & (v[hc].values >= par.soglia_boa_terra)
        if ok.sum() >= 50:
            rapporto = float(np.median(v[hc].values[ok]) / np.median(r_all[ok]))

    periodi = []
    for i0, i1, durata_h in candidati:
        esito, med_rif, attesa = 'non verificato', np.nan, np.nan
        if rif is not None:
            r = rif[(rif.iloc[:, 0] >= t[i0]) & (rif.iloc[:, 0] <= t[i1])].iloc[:, 1]
            if len(r):
                med_rif = float(r.median())
                if not np.isnan(par.hs_calma_rif):
                    calma = med_rif < par.hs_calma_rif
                elif not np.isnan(rapporto):
                    attesa = med_rif * rapporto
                    calma = attesa < par.fattore_calma * par.soglia_boa_terra
                else:
                    calma = None
                if calma is not None:
                    esito = 'calma reale' if calma else 'guasto confermato'
        periodi.append({'inizio': pd.Timestamp(t[i0]), 'fine': pd.Timestamp(t[i1]),
                        'n': int(i1 - i0 + 1), 'durata_h': durata_h,
                        'mediana_rif': med_rif, 'hs_attesa': attesa, 'esito': esito,
                        'idx': v.index[i0:i1 + 1]})

    reg.append(f"V3 BOA A TERRA - criterio: Hs < {par.soglia_boa_terra} m per almeno "
               f"{par.durata_boa_terra_h:.0f} h (durata misurata in tempo)")
    if rif is not None:
        if not np.isnan(par.hs_calma_rif):
            reg.append(f"                 verifica: riferimento con mediana < {par.hs_calma_rif} m "
                       "=> calma reale (soglia assoluta impostata dall'operatore)")
        else:
            reg.append(f"                 verifica: Hs attesa alla boa = riferimento x rapporto tipico "
                       f"misura/riferimento ({rapporto:.2f}, stimato fuori dai tratti sospetti)")
            reg.append(f"                 attesa < {par.fattore_calma:g} x {par.soglia_boa_terra} m "
                       "=> calma reale, altrimenti guasto confermato")
    n_tot = 0
    for p in periodi:
        if p['esito'] == 'calma reale':
            _set_flag(df, df.index.isin(p['idx']), 1,
                      "V3 calma reale confermata dal riferimento", 'hs')
        else:
            n_tot += _set_flag(df, df.index.isin(p['idx']), 4,
                               f"V3 boa a terra ({p['esito']})", 'hs')
    reg.append(f"V3 BOA A TERRA - {len(periodi)} tratti individuati, {n_tot} record esclusi")
    for p in periodi[:25]:
        rtxt = f", riferimento mediana {p['mediana_rif']:.2f} m" if not np.isnan(p['mediana_rif']) else ""
        if not np.isnan(p['hs_attesa']):
            rtxt += f", attesa alla boa {p['hs_attesa']:.2f} m"
        reg.append(f"                 {p['inizio']:%Y-%m-%d %H:%M} -> {p['fine']:%Y-%m-%d %H:%M}"
                   f"  {p['durata_h']:.0f} h{rtxt}  => {p['esito'].upper()}")
    if rif is None and periodi:
        reg.append("                 senza serie di riferimento i tratti non possono essere "
                   "verificati: una calma estiva reale verrebbe scartata")
    return reg, periodi


# ---------------------------------------------------------------------------
# V4 blocco (ISPRA 3.2.2.3)
# ---------------------------------------------------------------------------

def v4_blocco(df, cols, par):
    """
    Il test si applica a Hs e Tm, che sono grandezze continue (Tm deriva dai
    momenti spettrali). NON si applica a Tp: nelle boe spettrali Tp e' il
    periodo della banda di frequenza di picco, quindi assume valori discreti
    e resta identico per ore in presenza di mare lungo stabile. Ne' alla
    direzione, spesso arrotondata al grado e stabile con swell persistente.
    """
    reg = []
    tc = cols['time']
    for p in ('hs', 'tm'):
        c = cols.get(p)
        if not c or c not in df.columns:
            continue
        v = _serie_ordinata(df, tc)
        x = v[c].values
        uguale = np.concatenate(([False], np.diff(x) == 0))
        idx, nb = [], 0
        grp = np.cumsum(~uguale)
        for g in np.unique(grp):
            sel = np.where(grp == g)[0]
            if len(sel) >= par.n_costanti_blocco and \
               (p != 'hs' or x[sel[0]] >= par.blocco_hs_min):
                idx.extend(v.index[sel]); nb += 1
        n = _set_flag(df, df.index.isin(idx), 7,
                      f"V4 costante per >= {par.n_costanti_blocco} osservazioni", p)
        extra = f" (solo per Hs >= {par.blocco_hs_min} m)" if p == 'hs' else ""
        reg.append(f"V4 BLOCCO - {c}: {nb} blocchi, {n} record{extra}")
    reg.insert(0, f"V4 BLOCCO - criterio IOC 1992: valore invariato per "
                  f"{par.n_costanti_blocco} osservazioni successive (su Hs e Tm; Tp e "
                  "direzione esclusi perche' discreti)")
    return reg


# ---------------------------------------------------------------------------
# V5 spike (RON 1.1.4 + ISPRA 3.2.2.1)
# ---------------------------------------------------------------------------

def v5_spike(df, cols, par):
    reg = []
    tc, hc = cols['time'], cols['hs']
    v = _serie_ordinata(df, tc)
    step = passo_locale(v[tc])
    dt_prec = v[tc].diff().dt.total_seconds().values
    dt_succ = -v[tc].diff(-1).dt.total_seconds().values
    contigui = (dt_prec <= 2 * step) & (dt_succ <= 2 * step)

    for p, soglia in (('hs', par.spike_hs), ('tp', par.spike_tp), ('tm', par.spike_tm)):
        c = cols.get(p)
        if not c or c not in df.columns:
            continue
        x = v[c]
        dp, ds = x.diff(), x.diff(-1)
        # La soglia RON (1 m) e' tarata sui mari italiani. Con Hs oceaniche di
        # 10 m la sola variabilita' di stima supera il metro: il salto deve
        # quindi superare anche scarto_min_rel del livello locale.
        loc = pd.Series(x.values, index=pd.DatetimeIndex(v[tc].values)).rolling(
            f"{par.finestra_mobile_h}h", center=True, min_periods=3).median().values
        soglia_eff = np.maximum(soglia, par.scarto_min_rel * np.abs(loc))
        picco = ((dp.abs().values > soglia_eff) & (ds.abs().values > soglia_eff) &
                 (np.sign(dp) == np.sign(ds)).values)
        picco = np.nan_to_num(picco).astype(bool) & contigui
        n = _set_flag(df, df.index.isin(v.index[picco]), 3,
                      f"V5 spike RON (salto > {soglia} su entrambi i lati)", p)
        reg.append(f"V5 SPIKE (RON) - {c}: soglia {soglia} o {par.scarto_min_rel:.0%} del livello "
                   f"locale se maggiore, {n} candidati (solo campioni contigui)")

    s = pd.Series(v[hc].values, index=pd.DatetimeIndex(v[tc].values))
    w = f"{par.finestra_mobile_h}h"
    mp = 3
    med = s.rolling(w, center=True, min_periods=mp).median()
    res = s - med
    mad = res.abs().rolling(w, center=True, min_periods=mp).median()
    scala = (1.4826 * mad).where(1.4826 * mad > 1e-6)
    z = (res / scala).abs()
    vicini_ok = np.maximum(z.shift(1).fillna(0), z.shift(-1).fillna(0)) < par.n_sigma_mobile / 2
    # Soglia fisica: la stima di Hs su un record di 20-30 minuti ha una
    # variabilita' campionaria dell'ordine del 10%. Scarti inferiori a
    # scarto_min_rel della mediana locale sono rumore di stima, non spike,
    # anche quando la MAD della finestra e' piccola e li fa sembrare anomali.
    rilevante = res.abs() > par.scarto_min_rel * med.abs()
    fuori = ((z > par.n_sigma_mobile) & vicini_ok & rilevante).fillna(False).values
    n_tot = int((z > par.n_sigma_mobile).fillna(False).sum())
    n = _set_flag(df, df.index.isin(v.index[fuori]), 3,
                  f"V5 spike isolato (> {par.n_sigma_mobile} sigma locali)", 'hs')
    reg.append(f"V5 SPIKE (mediana mobile) - finestra {par.finestra_mobile_h:.0f} h in tempo, "
               f"scala locale MAD, scarto minimo {par.scarto_min_rel:.0%} della mediana locale")
    reg.append(f"          {n_tot} punti oltre {par.n_sigma_mobile} sigma; {n} isolati e con "
               f"scarto rilevante, segnalati; gli altri sono colmi reali o rumore di stima")
    reg.append("V5 SPIKE - i candidati sono dubbi (flag 3): la linea guida prescrive una "
               "verifica soggettiva prima della rimozione")
    return reg


# ---------------------------------------------------------------------------
# V6 misure ripetute (RON 1.1.5)
# ---------------------------------------------------------------------------

def v6_misure_ripetute(df, cols, par):
    reg = []
    tc = cols['time']
    chiavi = [cols[p] for p in PARAMETRI if cols.get(p) and cols[p] in df.columns]
    if len(chiavi) < 3:
        reg.append("V6 MISURE RIPETUTE - NON ESEGUITO: la RON confronta la quaterna "
                   f"(Hm0, Tp, Tm, D); disponibili solo {', '.join(chiavi)}.")
        reg.append("                     Con meno di tre parametri le coincidenze fortuite "
                   "renderebbero il test privo di valore.")
        return reg
    v = df[df[tc].notna() & ~df['qc_flag'].isin((9,))].copy()
    v['_ora'] = v[tc].dt.time
    sub = v[['_ora'] + chiavi].dropna()
    dup = sub.duplicated(keep='first')
    n = _flag_tutti(df, df.index.isin(sub.index[dup]), 3, "V6 misura ripetuta", cols)
    reg.append(f"V6 MISURE RIPETUTE - chiavi: ora + {', '.join(chiavi)}; {n} ripetizioni")
    return reg


# ---------------------------------------------------------------------------
# V7 tabelle a doppia entrata (RON 1.1.3)
# ---------------------------------------------------------------------------

def v7_doppia_entrata(df, cols, par):
    reg, tab = [], {}
    hc = cols['hs']
    v = df[~df['qc_flag'].isin(FLAG_ESCLUSIVI)]
    if not v[hc].notna().any():
        return ["V7 DOPPIA ENTRATA - nessun dato"], tab
    cls_h = np.arange(0, np.ceil(v[hc].max() / par.classe_hs + 1) * par.classe_hs, par.classe_hs)

    cd = cols.get('dir')
    if cd and cd in df.columns and v[cd].notna().any():
        tab['Hs-Dir'] = pd.crosstab(pd.cut(v[hc], cls_h),
                                    pd.cut(v[cd], np.arange(0, 360 + par.classe_dir, par.classe_dir)))
        if not (np.isnan(par.settore_terra_da) or np.isnan(par.settore_terra_a)):
            a, b = par.settore_terra_da, par.settore_terra_a
            d = df[cd]
            da_terra = ((d >= a) & (d <= b)) if a <= b else ((d >= a) | (d <= b))
            da_terra &= df[hc] > par.soglia_boa_terra
            n = _set_flag(df, da_terra, 3, f"V7 direzione dal settore di terra {a:.0f}-{b:.0f}",
                          'dir')
            reg.append(f"V7 DOPPIA ENTRATA - settore di terra {a:.0f}-{b:.0f} gradi N: "
                       f"{n} direzioni dubbie (Hs non toccata)")
            reg.append("                    RON: recuperabili ruotando D di 180 gradi, "
                       "previa verifica soggettiva")

    ct = cols.get('tp')
    if ct and ct in df.columns and v[ct].notna().any():
        tab['Hs-Tp'] = pd.crosstab(pd.cut(v[hc], cls_h),
                                   pd.cut(v[ct], np.arange(0, np.ceil(v[ct].max()) + par.classe_t,
                                                           par.classe_t)))
        rip = 2 * np.pi * df[hc] / (G * df[ct] ** 2)
        f = rip > par.ripidita_max
        n = _set_flag(df, f, 3, f"V7 ripidita' > {par.ripidita_max}", 'tp')
        if par.tipo_serie == 'strumento':
            # su una boa non si sa quale dei due sia errato; su un modello la Hs
            # e' la grandezza integrale piu' robusta e il dubbio cade sul Tp
            _set_flag(df, f, 3, f"V7 ripidita' > {par.ripidita_max}", 'hs')
        chi = "Hs e Tp" if par.tipo_serie == 'strumento' else "solo Tp (serie di modello)"
        reg.append(f"V7 DOPPIA ENTRATA - ripidita' 2*pi*Hs/(g*Tp^2) > {par.ripidita_max}: "
                   f"{n} coppie dubbie, flag su {chi}")

    cm = cols.get('tm')
    if cm and cm in df.columns and v[cm].notna().any():
        tab['Hs-Tm'] = pd.crosstab(pd.cut(v[hc], cls_h),
                                   pd.cut(v[cm], np.arange(0, np.ceil(v[cm].max()) + par.classe_t,
                                                           par.classe_t)))
    if not tab:
        reg.append("V7 DOPPIA ENTRATA - non eseguibile: serve almeno uno fra direzione, Tp, Tm")
    else:
        reg.append(f"V7 DOPPIA ENTRATA - tabelle esportate per l'ispezione: {', '.join(tab)}")
    return reg, tab


# ---------------------------------------------------------------------------
# V8 lacune e integrazione (ISPRA 3.2.2.4)
# ---------------------------------------------------------------------------

def v8_lacune(df, cols, par):
    """
    Lacune = istanti in cui NON esiste alcun record, misurate rispetto al
    passo LOCALE. Un record presente ma scartato o dubbio non e' una lacuna:
    interpolare sopra di esso vorrebbe dire sostituire d'ufficio un dato
    sospetto, cosa che la linea guida esclude.

    Con integra_lacune attivo si interpolano linearmente solo i buchi di al
    massimo n_max_interp campioni (RON: un solo dato mancante) e solo se
    entrambi i valori adiacenti sono validi. Flag 2. Solo Hs viene
    interpolata; gli altri parametri restano mancanti.
    """
    reg = []
    tc, hc = cols['time'], cols['hs']
    tutti = df[df[tc].notna() & ~df['qc_note'].str.contains('orario ripetuto', regex=False)]
    tutti = tutti.sort_values(tc)
    if len(tutti) < 3:
        return reg, df
    step = passo_locale(tutti[tc])
    dt = tutti[tc].diff().dt.total_seconds().values
    mancanti = np.rint(dt / step) - 1
    lac = np.where(mancanti >= 1)[0]
    brevi = [i for i in lac if mancanti[i] <= par.n_max_interp]
    lunghe = [i for i in lac if mancanti[i] > par.n_max_interp]
    ore_lunghe = sum(dt[i] for i in lunghe) / 3600
    reg.append("V8 LACUNE - istanti privi di qualsiasi record (i dati scartati dai test "
               "precedenti NON sono lacune e non vengono sostituiti)")
    reg.append(f"V8 LACUNE - {len(lac)} interruzioni: {len(brevi)} brevi "
               f"(<= {par.n_max_interp} dati mancanti), {len(lunghe)} lunghe "
               f"({ore_lunghe / 24:.1f} giorni complessivi)")
    for i in sorted(lunghe, key=lambda k: -dt[k])[:5]:
        reg.append(f"            dal {tutti[tc].iloc[i-1]:%Y-%m-%d %H:%M}: buco di {dt[i]/3600:.1f} h")

    nuovi, saltate = [], 0
    if par.integra_lacune and brevi:
        tv, hv = tutti[tc].values, tutti[hc].values
        fv = tutti['qc_flag'].values
        for i in brevi:
            if fv[i - 1] not in par.flag_validi or fv[i] not in par.flag_validi:
                saltate += 1
                continue
            k = int(mancanti[i])
            for j in range(1, k + 1):
                f = j / (k + 1)
                r = {c: np.nan for c in df.columns}
                r[tc] = tv[i - 1] + (tv[i] - tv[i - 1]) * f
                r[hc] = hv[i - 1] + (hv[i] - hv[i - 1]) * f
                r['qc_flag'] = 2
                for p in ('tp', 'tm', 'dir'):
                    if cols.get(p):
                        r[_fcol(p)] = 9
                r['qc_note'] = "[hs] V8 interpolato linearmente"
                nuovi.append(r)
        if nuovi:
            df = pd.concat([df, pd.DataFrame(nuovi)], ignore_index=True)
        reg.append(f"V8 LACUNE - {len(nuovi)} valori di Hs integrati per interpolazione lineare "
                   f"(flag 2); {saltate} lacune brevi non integrate perche' adiacenti a dati "
                   "non validi; le lacune lunghe NON sono mai interpolate")
    else:
        reg.append("V8 LACUNE - nessuna integrazione eseguita")
    return reg, df


# ---------------------------------------------------------------------------
# V9 confronto con la serie di riferimento (ISPRA livello 2)
# ---------------------------------------------------------------------------

def v9_riferimento(df, cols, par, rif):
    """
    Livello 2 ISPRA: confronto con dati di stazioni confrontabili. Qui il
    riferimento e' la serie di modello validata. Si segnalano i tratti in cui
    la misura resta sotto la soglia di boa a terra mentre il riferimento
    indica mare formato per almeno durata_rif_h: guasti brevi che V3 non
    vede perche' troppo corti. Il confronto non e' una prova: il flag e' 3.
    """
    reg = []
    tc, hc = cols['time'], cols['hs']
    v = df[df[tc].notna() & ~df['qc_flag'].isin(FLAG_ESCLUSIVI)].sort_values(tc)
    r = _allinea_riferimento(v[tc], rif, par.tolleranza_rif_min)
    ok = ~np.isnan(r)
    if ok.sum() < 50:
        reg.append("V9 RIFERIMENTO - sovrapposizione insufficiente: controllo non eseguito")
        return reg
    x, y = v[hc].values[ok], r[ok]
    rr = np.corrcoef(x, y)[0, 1]
    reg.append(f"V9 RIFERIMENTO - {ok.sum()} coppie sincrone: r = {rr:.3f}, "
               f"bias medio {np.mean(x - y):+.2f} m, rapporto delle mediane "
               f"{np.median(x) / np.median(y):.2f}")
    incoer = (v[hc].values < par.soglia_boa_terra) & (np.nan_to_num(r) >= par.hs_rif_min)
    t = v[tc].values
    step = passo_locale(v[tc])
    idx, nper = [], 0
    for i0, i1 in _runs(incoer):
        dur = ((t[i1] - t[i0]) / np.timedelta64(1, 's') + step[i1]) / 3600
        if dur >= par.durata_rif_h:
            idx.extend(v.index[i0:i1 + 1]); nper += 1
    n = _set_flag(df, df.index.isin(idx), 3,
                  f"V9 misura < {par.soglia_boa_terra} m con riferimento >= {par.hs_rif_min} m", 'hs')
    reg.append(f"V9 RIFERIMENTO - {nper} tratti incoerenti (misura < {par.soglia_boa_terra} m "
               f"mentre il riferimento >= {par.hs_rif_min} m per >= {par.durata_rif_h:.0f} h): "
               f"{n} record dubbi")
    if rr < 0.6:
        reg.append("V9 RIFERIMENTO - AVVISO: correlazione bassa. Verificare coordinate, fuso "
                   "orario e rappresentativita' del punto di modello")
    return reg


# ---------------------------------------------------------------------------
# copertura e statistiche di livello 2
# ---------------------------------------------------------------------------

def copertura(df, cols, par):
    """
    Completezza come TEMPO coperto da dato valido sul tempo di calendario.
    Ogni record rappresenta il proprio passo locale, quindi la misura non
    dipende dalla frequenza di campionamento. Oltre all'anno si riporta la
    copertura dei mesi invernali, che sono quelli che contano per gli estremi.
    """
    tc = cols['time']
    v = df[df[tc].notna() & df['qc_flag'].isin(par.flag_validi)].sort_values(tc)
    if v.empty:
        return pd.DataFrame(), pd.DataFrame(), 0.0
    ore = np.minimum(passo_locale(v[tc]), 6 * 3600) / 3600
    v = v.assign(_ore=ore, _anno=v[tc].dt.year, _mese=v[tc].dt.month)
    t0, t1 = v[tc].min(), v[tc].max()

    righe = []
    for a, g in v.groupby('_anno'):
        cal = (pd.Timestamp(a + 1, 1, 1) - pd.Timestamp(a, 1, 1)).total_seconds() / 3600
        inv = g[g['_mese'].isin(par.mesi_invernali)]
        cal_inv = sum(pd.Timestamp(a, m, 1).days_in_month * 24 for m in par.mesi_invernali) or np.nan
        parziale = (a == t0.year and t0 > pd.Timestamp(a, 1, 15)) or \
                   (a == t1.year and t1 < pd.Timestamp(a, 12, 15))
        righe.append({'anno': a, 'ore_valide': round(g['_ore'].sum(), 1),
                      'completezza': round(g['_ore'].sum() / cal, 3),
                      'completezza_inverno': round(inv['_ore'].sum() / cal_inv, 3),
                      'parziale': parziale})
    ann = pd.DataFrame(righe).set_index('anno')
    ann['utilizzabile'] = ann['completezza'] >= par.completezza_min_anno

    mens = v.groupby([v['_anno'], v['_mese']]).agg(
        n=(cols['hs'], 'size'), ore=('_ore', 'sum'), media=(cols['hs'], 'mean'),
        massimo=(cols['hs'], 'max'), p95=(cols['hs'], lambda s: s.quantile(0.95)))
    mens['completezza'] = [round(o / (pd.Timestamp(a, m, 1).days_in_month * 24), 3)
                           for (a, m), o in mens['ore'].items()]
    mens = mens.round(3)
    mens.index.names = ['anno', 'mese']
    anni_eff = float(v['_ore'].sum() / 8766.0)
    return ann, mens, anni_eff


# ---------------------------------------------------------------------------
# parametri ricavati dai dati
# ---------------------------------------------------------------------------

def mesi_energetici(tempi, hs, n=6):
    """I sei mesi con Hs media piu' alta. Serve almeno un anno completo."""
    s = pd.Series(np.asarray(hs, float), index=pd.DatetimeIndex(pd.to_datetime(tempi)))
    m = s.groupby(s.index.month).mean()
    if len(m) < 12:
        return None
    return tuple(sorted(int(k) for k in m.nlargest(n).index))


def risolvi_automatici(par, rif, reg):
    """Sostituisce i parametri lasciati vuoti con valori ricavati dai dati."""
    from dataclasses import replace
    righe = []
    if rif is not None and len(rif):
        q75 = float(rif['rif'].quantile(0.75))
        passo = rif['t'].diff().dropna().mode()
        passo_min = passo.iloc[0].total_seconds() / 60 if len(passo) else 60.0
        if np.isnan(par.hs_rif_min):
            par = replace(par, hs_rif_min=round(q75, 3))
            righe.append(f"V9 soglia di mare formato = 75 percentile del riferimento = {q75:.2f} m")
        if np.isnan(par.tolleranza_rif_min):
            par = replace(par, tolleranza_rif_min=passo_min / 2)
            righe.append(f"tolleranza di appaiamento = meta' del passo del riferimento = "
                         f"{passo_min / 2:.0f} min")
        if not par.mesi_invernali:
            m = mesi_energetici(rif['t'], rif['rif'])
            if m:
                par = replace(par, mesi_invernali=m)
                righe.append(f"mesi di maggiore energia (dal riferimento) = {', '.join(map(str, m))}")
    if righe:
        reg.append("PARAMETRI RICAVATI DAI DATI")
        reg += ["   " + r for r in righe]
        reg.append("")
    return par


# ---------------------------------------------------------------------------
# procedura completa
# ---------------------------------------------------------------------------

def valida(df_grezzo, cols, par, riferimento=None):
    """
    cols: {'time','hs'} + opzionali {'tp','tm','dir'}.
    riferimento: DataFrame [tempo, Hs] di una serie gia' validata (livello 2),
    usata per V3 (conferma dei tratti di boa a terra) e V9.
    """
    t_esec = datetime.now()
    tc, hc = cols['time'], cols['hs']
    es = EsitoValidazione(livello0=df_grezzo.copy())
    rif = None
    if riferimento is not None and par.usa_riferimento and par.tipo_serie == 'strumento':
        rif = riferimento.iloc[:, :2].copy()
        rif.columns = ['t', 'rif']
        rif['t'] = pd.to_datetime(rif['t'])
        rif = rif.dropna().sort_values('t')

    reg = ["=" * 78, "VALIDAZIONE DATI ONDAMETRICI",
           "Procedura: linee guida ISPRA par. 3.2 - metodologia RON 1.1.1/1.1.5", "=" * 78,
           f"Stazione   : {par.stazione or '(non dichiarata)'}",
           f"Tipo serie : {par.tipo_serie}",
           f"Operatore  : {par.operatore or '(non dichiarato)'}",
           f"Esecuzione : {t_esec:%Y-%m-%d %H:%M:%S}",
           f"Coordinate : lat {par.lat}, lon {par.lon}"]
    if not np.isnan(par.profondita_m):
        reg.append(f"Fondale    : {par.profondita_m:.1f} m")
    reg.append(f"Parametri  : {', '.join(f'{k}={v}' for k, v in cols.items())}")
    reg.append(f"Riferimento: {'serie di modello validata' if rif is not None else 'nessuno'}")
    reg += [f"Record di livello 0 (conservati integri): {len(df_grezzo)}", ""]
    par = risolvi_automatici(par, rif, reg)

    df = df_grezzo.copy()
    df[tc] = _parse_date(df[tc])
    for p in PARAMETRI:
        c = cols.get(p)
        if c and c in df.columns:
            df[c] = _num(df[c])
    df['qc_flag'] = 0
    for p in ('tp', 'tm', 'dir'):
        if cols.get(p) and cols[p] in df.columns:
            df[_fcol(p)] = 0
    df['qc_note'] = ''

    reg += v0_metadati(par, df, tc) + [""]
    r, griglia = v1_formattazione(df, cols, par); reg += r + [""]
    periodi = []
    if par.tipo_serie == 'strumento':
        r, periodi = v3_boa_a_terra(df, cols, par, rif); reg += r
    else:
        reg.append("V3 BOA A TERRA - non applicabile a una serie di modello")
    reg.append("")
    reg += v2_range_fisico(df, cols, par) + [""]
    if par.tipo_serie == 'strumento':
        reg += v4_blocco(df, cols, par)
    else:
        reg.append("V4 BLOCCO - non applicabile a una serie di modello")
    reg.append("")
    if par.tipo_serie == 'strumento':
        reg += v5_spike(df, cols, par)
    else:
        reg.append("V5 SPIKE - non applicabile a una serie di modello: un modello numerico non "
                   "produce errori di sensore o di trasmissione, e i suoi colmi rapidi sono fisici")
    reg.append("")
    reg += v6_misure_ripetute(df, cols, par) + [""]
    r, tab = v7_doppia_entrata(df, cols, par); reg += r + [""]
    if rif is not None:
        reg += v9_riferimento(df, cols, par, rif) + [""]
    else:
        reg += ["V9 RIFERIMENTO - non eseguito (nessuna serie di riferimento o serie di "
                "modello)", ""]

    for p in PARAMETRI:
        col = _fcol(p)
        if col in df.columns:
            df.loc[df[col] == 0, col] = 1

    r, df = v8_lacune(df, cols, par); reg += r + [""]
    df = df.sort_values(tc, kind='stable').reset_index(drop=True)

    reg.append("RIEPILOGO QUALITY FLAG (ESEAS - ISPRA tab. 3.3)")
    for p in PARAMETRI:
        col = _fcol(p)
        if col not in df.columns:
            continue
        reg.append(f"  parametro {cols[p]}:")
        for f, n in df[col].value_counts().sort_index().items():
            reg.append(f"     flag {int(f)} - {QC_FLAGS.get(int(f), '?'):<44} {n:>8}  "
                       f"({100 * n / len(df):5.1f}%)")
    es.conteggi = {int(k): int(v) for k, v in df['qc_flag'].value_counts().items()}

    l2 = df[df[tc].notna() & df['qc_flag'].isin(par.flag_validi)].copy()
    for p in ('tp', 'tm', 'dir'):
        col = _fcol(p)
        if col in l2.columns:
            l2.loc[~l2[col].isin(par.flag_validi), cols[p]] = np.nan
    l2 = l2.drop_duplicates(subset=[tc]).reset_index(drop=True)

    if not par.mesi_invernali:
        from dataclasses import replace
        v_ok = df[df[tc].notna() & df['qc_flag'].isin(par.flag_validi)]
        m = mesi_energetici(v_ok[tc], v_ok[hc])
        par = replace(par, mesi_invernali=m or ())
        reg.append(f"Mesi di maggiore energia ricavati dalla serie stessa: "
                   f"{', '.join(map(str, m))}" if m else
                   "Mesi di maggiore energia non ricavabili (serie inferiore a un anno e "
                   "nessun riferimento): la copertura stagionale non viene calcolata")
    ann, mens, anni_eff = copertura(df, cols, par)
    es.livello1, es.livello2 = df, l2
    es.tabelle = dict(tab, copertura=ann, mensile=mens)
    es.metriche = {'griglia': griglia, 'anni_effettivi': anni_eff, 'periodi_fermo': periodi,
                   'n_livello0': len(df_grezzo), 'n_livello2': len(l2),
                   'hs_max': float(l2[hc].max()) if len(l2) else np.nan,
                   'inizio': l2[tc].min() if len(l2) else None,
                   'fine': l2[tc].max() if len(l2) else None,
                   'riferimento': rif is not None}

    reg += ["", "COPERTURA DELLA SERIE DI LIVELLO 2",
            f"   flag ammessi su Hs: {', '.join(str(f) for f in par.flag_validi)}",
            f"   record: {len(l2)} ({100 * len(l2) / max(1, len(df_grezzo)):.1f}% del livello 0)"]
    if len(l2):
        reg += [f"   periodo: {l2[tc].min():%Y-%m-%d} -> {l2[tc].max():%Y-%m-%d}",
                f"   durata effettiva (tempo coperto da dato valido): {anni_eff:.2f} anni",
                f"   Hs massima validata: {l2[hc].max():.2f} m", "",
                "   anno   ore valide  completezza  inverno  parziale  utilizzabile"]
        for a, r_ in ann.iterrows():
            reg.append(f"   {a}   {r_.ore_valide:>9.0f}  {r_.completezza:>11.3f}  "
                       f"{r_.completezza_inverno:>7.3f}  {'si' if r_.parziale else 'no':>8}  "
                       f"{'si' if r_.utilizzabile else 'NO':>12}")
        reg.append("   completezza = ore coperte da dato valido / ore dell'anno solare")
        reg.append(f"   stagione energetica = mesi {', '.join(str(m) for m in par.mesi_invernali) or 'non determinata'}, "
                   "quelli che forniscono i colmi di mareggiata")
    reg += ["", "=" * 78,
            "ESITO: serie di livello 2 disponibile. Il livello 0 e' conservato integro.",
            "=" * 78]
    es.registro = reg
    return es


def salva_esito(es, cartella, prefisso="validazione", salva_livello0=True):
    """
    salva_livello0: copia del grezzo accanto ai prodotti validati. Il file di
    ingresso non viene mai modificato e costituisce gia' il livello 0; la
    copia serve a tenere insieme l'intero pacchetto di validazione.
    """
    import os, json
    os.makedirs(cartella, exist_ok=True)
    p = lambda n: os.path.join(cartella, f"{prefisso}_{n}")
    files = []
    with open(p("registro.txt"), 'w', encoding='utf-8') as f:
        f.write('\n'.join(es.registro)); files.append(p("registro.txt"))
    if salva_livello0:
        es.livello0.to_csv(p("livello0_grezzo.csv"), sep=';', decimal=',', index=False)
        files.append(p("livello0_grezzo.csv"))
    es.livello1.to_csv(p("livello1_flaggato.csv"), sep=';', decimal=',', index=False)
    es.livello2.to_csv(p("livello2_validato.csv"), sep=';', decimal=',', index=False)
    files += [p("livello1_flaggato.csv"), p("livello2_validato.csv")]
    for nome, t in es.tabelle.items():
        if isinstance(t, pd.DataFrame) and not t.empty:
            fn = p(f"tabella_{nome.replace('-', '_')}.csv")
            t.to_csv(fn, sep=';', decimal=','); files.append(fn)
    periodi = [{k: (str(v) if k in ('inizio', 'fine') else v) for k, v in d.items() if k != 'idx'}
               for d in es.metriche.get('periodi_fermo', [])]
    if periodi:
        pd.DataFrame(periodi).to_csv(p("tratti_boa_a_terra.csv"), sep=';', decimal=',', index=False)
        files.append(p("tratti_boa_a_terra.csv"))
    return files
