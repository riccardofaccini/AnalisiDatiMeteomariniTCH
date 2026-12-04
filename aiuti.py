"""
aiuti.py
--------
Catalogo delle descrizioni di ogni campo, pulsante e passo dell'interfaccia.

E' l'unica fonte dei testi di aiuto: da qui nascono le descrizioni che
compaiono al passaggio del mouse e l'appendice "Riferimento dei campi" della
guida d'uso (collaudo/aggiorna_appendice.py). Il collaudo collaudo_gui.py
verifica che ogni voce dell'interfaccia abbia una descrizione, che ogni
paragrafo citato esista nella guida e che l'appendice sia allineata.

Ogni voce: (titolo, testo, paragrafo della guida, riferimento normativo).
Il valore predefinito non si scrive qui: lo ricava l'interfaccia.
"""
import re

AIUTI = {
    # ---------------- Dati e stazione ----------------
    'file_m': ("Misure della boa",
               "Serie misurata: CSV (separatore ; o , e decimale , o .), XLSX o NetCDF, con date ISO o "
               "gg/mm/aaaa. Tempo e Hs sono obbligatori; Tp, Tm e direzione attivano controlli in piu'. "
               "Il file non viene mai modificato (livello 0) e i risultati sono scritti nella sua cartella.",
               "Formati e colonne", "ISPRA 3.2.1"),
    'file_h': ("Hindcast / modello",
               "Serie di modello nel punto di griglia, per esempio ERA5 scaricato dalla pagina Scarica ERA5. "
               "Viene validata per prima e usata come riferimento: senza, V3 non distingue un guasto da una "
               "calma reale, e V9 e la calibrazione non si eseguono.",
               "Preparazione dei dati in ingresso", ""),
    'stazione': ("Nome o codice della stazione",
                 "Compare nel registro e nei grafici. Se manca, V0 lo segnala: la tracciabilita' e' richiesta "
                 "dalle linee guida.", "Pagina Dati e stazione", "ISPRA 3.1.3"),
    'operatore': ("Operatore",
                  "Chi esegue la validazione. La linea guida chiede di identificarlo; se manca, V0 lo segnala "
                  "nel registro.", "Pagina Dati e stazione", "ISPRA 3.1.3"),
    'tipo_m': ("Tipo di serie",
               "strumento = boa o altro sensore: si applicano tutti i controlli. modello = serie numerica: "
               "V3, V4 e V5 vengono saltati, perche' un modello non ha errori di sensore.",
               "Pagina Dati e stazione", ""),
    'lat': ("Latitudine della stazione",
            "Gradi decimali WGS84, negativi a sud. Metadato obbligatorio (ISO 19115): V0 ne verifica la "
            "plausibilita'.", "Pagina Dati e stazione", "ISPRA 3.1.3"),
    'lon': ("Longitudine della stazione",
            "Gradi decimali WGS84, negativi a ovest. Metadato obbligatorio (ISO 19115): V0 ne verifica la "
            "plausibilita'.", "Pagina Dati e stazione", "ISPRA 3.1.3"),
    'profondita': ("Fondale",
                   "Profondita' alla boa in metri. Se indicata, Hs non puo' superare gamma x fondale "
                   "(frangimento). Lasciare vuoto in acque profonde: un valore sbagliato taglierebbe proprio "
                   "le mareggiate piu' forti.", "V2 – Range fisico", "ISPRA 3.2.2.5"),
    'lat_h': ("Latitudine del nodo hindcast",
              "Punto di griglia del modello, usato per scaricare ERA5. Dopo il download inserire la latitudine "
              "del nodo effettivamente usato, riportata nel registro.", "Download dell'hindcast ERA5", ""),
    'lon_h': ("Longitudine del nodo hindcast",
              "Punto di griglia del modello, usato per scaricare ERA5. Dopo il download inserire la longitudine "
              "del nodo effettivamente usato, riportata nel registro.", "Download dell'hindcast ERA5", ""),
    'gamma_fr': ("Gamma di frangimento",
                 "Rapporto fra Hs e fondale al frangimento, di norma 0,5-0,6. Usato solo se e' indicato il "
                 "fondale.", "V2 – Range fisico", "ISPRA 3.2.2.5"),

    # ---------------- Validazione ----------------
    'flag_1': ("Flag 1 - valore corretto",
               "Valori che hanno superato tutti i controlli. Normalmente sempre ammessi al livello 2.",
               "I quality flag", "ISPRA tab. 3.3"),
    'flag_2': ("Flag 2 - valore interpolato",
               "Singoli dati mancanti ricostruiti per interpolazione lineare (V8). Ammessi di default.",
               "I quality flag", "ISPRA tab. 3.3"),
    'flag_3': ("Flag 3 - valore dubbio",
               "Candidati spike, incoerenze con il riferimento, orari non standard. Esclusi di default: "
               "ammetterli solo dopo averli verificati sulla serie (livello1_flaggato.csv, colonna qc_note).",
               "Come trattare i dubbi", "ISPRA tab. 3.3"),
    'flag_5': ("Flag 5 - valore estremo ma corretto",
               "Mai assegnato in automatico: previsto per la revisione manuale dei dubbi.",
               "I quality flag", "ISPRA tab. 3.3"),
    'hs_min': ("Hs minima",
               "V2: sotto questo valore il dato riceve il flag 8 (fuori range).", "V2 – Range fisico",
               "ISPRA 3.2.2.5"),
    'hs_max': ("Hs massima",
               "V2: limite contro gli errori grossolani (flag 8). Tenerlo ben sopra l'estremo plausibile del "
               "sito: avvicinarlo alla Hs attesa taglierebbe le mareggiate da stimare.",
               "V2 – Range fisico", "ISPRA 3.2.2.5"),
    'tp_min': ("Tp minimo", "V2: periodo di picco minimo; il flag 8 colpisce solo il Tp, non la Hs.",
               "V2 – Range fisico", "ISPRA 3.2.2.5"),
    'tp_max': ("Tp massimo", "V2: periodo di picco massimo; il flag 8 colpisce solo il Tp, non la Hs.",
               "V2 – Range fisico", "ISPRA 3.2.2.5"),
    'tm_min': ("Tm minimo", "V2: periodo medio minimo; il flag 8 colpisce solo il Tm, non la Hs.",
               "V2 – Range fisico", "ISPRA 3.2.2.5"),
    'tm_max': ("Tm massimo", "V2: periodo medio massimo; il flag 8 colpisce solo il Tm, non la Hs.",
               "V2 – Range fisico", "ISPRA 3.2.2.5"),
    'soglia_terra': ("Soglia di boa a terra",
                     "V3: Hs sotto cui una boa e' sospetta di essere ferma o a terra. Conta la persistenza, "
                     "non il singolo valore.", "V3 – Boa a terra", "RON 1.1.2"),
    'durata_terra': ("Durata minima del tratto",
                     "V3: durata, misurata in tempo, oltre cui un tratto sotto soglia e' sospetto. Senza "
                     "riferimento e con calme estive lunghe conviene 72-96 h.", "V3 – Boa a terra", "RON 1.1.2"),
    'hs_calma': ("Calma secondo il riferimento",
                 "V3: soglia assoluta sul riferimento per riconoscere una calma reale. Vuoto (consigliato) = "
                 "si confronta la Hs attesa alla boa (modello x rapporto tipico misura/modello) con il doppio "
                 "della soglia di boa a terra.", "V3 – Boa a terra", "RON 1.1.2"),
    'n_blocco': ("Valori uguali consecutivi",
                 "V4: numero di osservazioni identiche che indicano uno strumento bloccato (IOC: 3). Si "
                 "applica a Hs e Tm, non a Tp e direzione, che sono discreti.", "V4 – Blocco a valore costante",
                 "ISPRA 3.2.2.3"),
    'blocco_hs_min': ("Hs minima per il blocco",
                      "V4 si applica solo sopra questa Hs: in mare calmo una Hs arrotondata al centimetro resta "
                      "ferma in modo normale.", "V4 – Blocco a valore costante", "ISPRA 3.2.2.3"),
    'spike_hs': ("Salto minimo su Hs",
                 "V5 RON: scarto dal valore precedente e dal successivo, nello stesso verso, oltre cui il dato "
                 "e' un candidato spike. Deve superare anche lo scarto minimo relativo.", "V5 – Spike", "RON 1.1.4"),
    'spike_tp': ("Salto minimo su Tp", "V5 RON: come per Hs, sul periodo di picco.", "V5 – Spike", "RON 1.1.4"),
    'spike_tm': ("Salto minimo su Tm", "V5 RON: come per Hs, sul periodo medio.", "V5 – Spike", "RON 1.1.4"),
    'finestra_h': ("Finestra della mediana mobile",
                   "V5: ampiezza in ore della mediana mobile con cui si riconoscono i punti isolati. I colmi di "
                   "mareggiata hanno vicini elevati e non vengono segnalati.", "V5 – Spike", "ISPRA 3.2.2.1"),
    'n_sigma': ("Soglia in deviazioni robuste",
                "V5: quante deviazioni robuste (MAD della finestra) dalla mediana locale servono per un "
                "candidato spike.", "V5 – Spike", "ISPRA 3.2.2.1"),
    'scarto_rel': ("Scarto minimo relativo",
                   "V5: scarto minimo come frazione del livello locale. Sotto il 25% le oscillazioni sono "
                   "variabilita' di stima di Hs, non spike.", "V5 – Spike", ""),
    'ripidita': ("Ripidita' massima",
                 "V7: limite di 2*pi*Hs/(g*Tp^2), 0,0625 = 1/16. Oltre, la coppia Hs-Tp e' dubbia (su una "
                 "serie di modello solo il Tp).", "V7 – Tabelle a doppia entrata", "RON 1.1.3"),
    'sett_da': ("Settore di terra: inizio",
                "V7: gradi da nord in senso orario. Le direzioni di provenienza nel settore diventano dubbie "
                "(solo la direzione, non la Hs). Vuoto = controllo non eseguito.",
                "V7 – Tabelle a doppia entrata", "RON 1.1.3"),
    'sett_a': ("Settore di terra: fine",
               "V7: gradi da nord in senso orario; il settore puo' attraversare il nord (es. da 300 a 30).",
               "V7 – Tabelle a doppia entrata", "RON 1.1.3"),
    'integra': ("Integra le lacune brevi",
                "V8: interpola linearmente i buchi brevi fra due dati validi (flag 2). Le lacune lunghe e i "
                "dati scartati non vengono mai sostituiti.", "V8 – Lacune", "ISPRA 3.2.2.4"),
    'n_interp': ("Dati interpolabili al massimo",
                 "V8: numero massimo di dati consecutivi mancanti che si possono interpolare (RON: 1).",
                 "V8 – Lacune", "ISPRA 3.2.2.4"),
    'usa_rif': ("Usa il riferimento",
                "Usa l'hindcast validato come riferimento per V3 (calma o guasto) e V9 (confronto). "
                "Consigliato.", "V9 – Confronto con il riferimento", "ISPRA livello 2"),
    'hs_rif_min': ("Mare formato secondo il riferimento",
                   "V9: Hs del riferimento oltre cui il mare e' formato. Vuoto = 75 percentile del riferimento, "
                   "dichiarato nel registro.", "V9 – Confronto con il riferimento", "ISPRA livello 2"),
    'durata_rif': ("Durata minima dell'incoerenza",
                   "V9: ore in cui la boa resta sotto la soglia di boa a terra mentre il riferimento indica mare "
                   "formato, perche' il tratto sia segnalato (flag 3).", "V9 – Confronto con il riferimento",
                   "ISPRA livello 2"),
    'toll_rif': ("Tolleranza di appaiamento",
                 "Minuti entro cui una misura si appaia al valore del riferimento. Vuoto = meta' del passo del "
                 "riferimento.", "V9 – Confronto con il riferimento", ""),
    'compl_min': ("Completezza minima",
                  "Frazione dell'anno coperta da dato valido perche' l'anno sia utilizzabile nella tabella di "
                  "copertura.", "Copertura temporale", "ISPRA 3.2.1"),
    'mesi_inv': ("Stagione energetica",
                 "Mesi separati da virgola (es. 11,12,1,2,3,4). Vuoto = i sei mesi con Hs media piu' alta, "
                 "ricavati dai dati: vale in entrambi gli emisferi.", "Copertura temporale", ""),

    # ---------------- Soglia ----------------
    'soglia_u': ("Soglia u",
                 "Soglia POT in metri. Vuoto (consigliato) = scelta automatica sulla serie calibrata con il "
                 "criterio di stabilita' di xi, dichiarata nel registro.", "La scelta della soglia", ""),
    'separazione': ("Separazione fra mareggiate",
                    "Due superamenti piu' vicini di questo intervallo sono la stessa mareggiata e se ne tiene il "
                    "colmo. Se il numero di colmi cambia molto fra 24 e 72 h, aumentarla.",
                    "POT e declustering", ""),
    'lam_min': ("Colmi all'anno: minimo",
                "Limite inferiore raccomandato del tasso di colmi; fuori, il registro avvisa.",
                "La scelta della soglia", ""),
    'lam_max': ("Colmi all'anno: massimo",
                "Limite superiore raccomandato del tasso di colmi; fuori, il registro avvisa.",
                "La scelta della soglia", ""),
    'xi_min': ("xi minimo atteso", "Limite inferiore plausibile della forma della GPD per Hs; fuori, il registro "
               "avvisa.", "La distribuzione di Pareto generalizzata", ""),
    'xi_max': ("xi massimo atteso", "Limite superiore plausibile della forma della GPD per Hs; fuori, il "
               "registro avvisa.", "La distribuzione di Pareto generalizzata", ""),
    'anni_min': ("Anni minimi",
                 "Sotto questa durata della serie il registro avverte che i tempi di ritorno lunghi sono poco "
                 "vincolati.", "L'incertezza", ""),

    # ---------------- Estremi ----------------
    'tempi_ritorno': ("Tempi di ritorno",
                      "Anni separati da virgola. Valori piu' brevi dell'intervallo medio fra due colmi restano "
                      "vuoti.", "L'analisi degli estremi: i concetti essenziali", ""),
    'metodo': ("Calibrazione dell'hindcast",
               "qmap = quantile mapping (consigliato); picchi = regressione sui colmi appaiati; lineare = "
               "regressione su tutte le coppie (solo per confronto: sottostima gli estremi); nessuna = serie "
               "piu' lunga senza calibrazione.", "I metodi disponibili", ""),
    'q_tail': ("Quantile di partenza della coda",
               "Quantile da cui si stima la pendenza della coda del quantile mapping oltre il massimo "
               "osservato.", "I metodi disponibili", ""),
    'tolleranza': ("Tolleranza di appaiamento",
                   "Minuti per appaiare misura e hindcast nella calibrazione. Vuoto = meta' del passo "
                   "dell'hindcast.", "La calibrazione dell'hindcast", ""),
    'finestra_picchi': ("Finestra per appaiare i colmi",
                        "Ore entro cui si cerca il colmo misurato corrispondente a ogni colmo dell'hindcast.",
                        "I controlli di affidabilità", ""),
    'u_cal': ("Soglia dei colmi appaiati",
              "Metri. Vuoto = 95 percentile dell'hindcast nella sovrapposizione.",
              "I controlli di affidabilità", ""),
    'q_sens': ("q_tail confrontati",
               "Valori di q_tail ripetuti nella tabella di sensibilita' dei livelli di ritorno.",
               "I controlli di affidabilità", ""),
    'tr_sens': ("Tempi di ritorno confrontati",
                "Tempi di ritorno riportati nella tabella di sensibilita' alla calibrazione; l'ultimo e' "
                "confrontato con l'intervallo bootstrap.", "I controlli di affidabilità", ""),
    'n_boot': ("Ricampionamenti bootstrap", "Numero di repliche per gli intervalli di confidenza.",
               "L'incertezza", ""),
    'conf': ("Livello di confidenza", "Livello degli intervalli: 0,95 = 95%.", "L'incertezza", ""),
    'seme': ("Seme casuale", "Con lo stesso seme il bootstrap da' risultati identici.", "L'incertezza", ""),

    # ---------------- ERA5 ----------------
    'era5_anno0': ("Anno iniziale", "Primo anno da scaricare. Per stime a 100 anni servono 20-30 anni di "
                   "hindcast.", "Download dell'hindcast ERA5", ""),
    'era5_anno1': ("Anno finale", "Ultimo anno da scaricare: deve coprire tutto il periodo di misura, "
                   "altrimenti calibrazione, V3 e V9 sono impossibili.", "Download dell'hindcast ERA5", ""),
    'era5_cartella': ("Cartella di destinazione",
                      "Dove salvare i file scaricati e il CSV. Vuoto = cartella del file di misura.",
                      "Download dell'hindcast ERA5", ""),
    'cds_key': ("Token Copernicus CDS",
                "Token personale dalla pagina del profilo CDS. Facoltativo: vuoto = file .cdsapirc della "
                "cartella utente. Non viene mai salvato nella configurazione.", "Download dell'hindcast ERA5", ""),
    'era5_raggio': ("Semi-lato del riquadro",
                    "Gradi attorno al punto da scaricare. Il riquadro deve contenere almeno un nodo con dati "
                    "d'onda: sulla terraferma sono vuoti.", "Download dell'hindcast ERA5", ""),

    # ---------------- pulsanti ----------------
    'btn_valida': ("Valida i dati",
                   "Esegue i controlli V0-V9: prima l'hindcast, poi le misure con l'hindcast come riferimento. "
                   "Scrive registro, grafico e livelli 0, 1 e 2 nella cartella delle misure.",
                   "I controlli uno per uno", "ISPRA 3.2"),
    'btn_diag': ("Esegui la diagnostica",
                 "Tabella di stabilita' di xi e sigma* al variare della soglia, soglia suggerita e sensibilita' "
                 "alla separazione, sulla serie validata piu' lunga.", "Procedura consigliata per l'analisi", ""),
    'btn_an': ("Esegui l'analisi",
               "POT e GPD sulla serie calibrata: livelli di ritorno, intervalli bootstrap, controlli sulla "
               "calibrazione e tabella di sensibilita'.", "Procedura consigliata per l'analisi", ""),
    'btn_era5': ("Scarica ERA5",
                 "Scarica da Copernicus i trimestri mancanti e crea il CSV nel nodo con dati d'onda; al termine "
                 "imposta file e colonne dell'hindcast.", "Download dell'hindcast ERA5", ""),
    'btn_stop': ("Interrompi", "Ferma il download alla fine del trimestre in corso; rilanciando si riprende "
                 "da li'.", "Download dell'hindcast ERA5", ""),
    'btn_script': ("Script Python",
                   "Salva download_era5.py: lo stesso download come script, per chi usa Python.",
                   "Download dell'hindcast ERA5", ""),
    'btn_avanzate': ("Impostazioni avanzate",
                     "Apre le soglie di dettaglio di questo passo. Accanto e' indicato quanti valori sono "
                     "diversi dai predefiniti.", "La finestra", ""),
    'btn_colonne': ("Colonne", "Mostra e corregge le colonne proposte per ciascun file.", "Formati e colonne", ""),
    'btn_ripristina': ("Ripristina predefiniti", "Riporta tutte le voci di questa finestra ai valori "
                       "predefiniti.", "La finestra", ""),
    'btn_apri_config': ("Apri config", "Carica una configurazione salvata: file, colonne, metadati e tutte le "
                        "soglie.", "La finestra", ""),
    'btn_salva_config': ("Salva config", "Salva in un file JSON tutti i campi tranne il token, per ripetere "
                         "un'analisi identica anche a distanza di mesi.", "La finestra", ""),
    'btn_guida': ("Guida", "Apre questa guida. F1 la apre al paragrafo della voce sotto il mouse.",
                  "La finestra", ""),
    'btn_cartella': ("Apri cartella risultati", "Apre la cartella in cui sono stati scritti i risultati.",
                     "I file prodotti", ""),
    'sfoglia': ("Sfoglia", "Sceglie il file dal disco; le colonne vengono proposte leggendo l'intestazione.",
                "Formati e colonne", ""),

    # ---------------- passi ----------------
    'passo_dati': ("Passo 1 - Dati", "File, colonne e metadati della stazione.", "Pagina Dati e stazione", ""),
    'passo_validazione': ("Passo 2 - Validazione", "Controlli V0-V9 e flag ammessi al livello 2.",
                          "La validazione secondo ISPRA: i concetti", ""),
    'passo_soglia': ("Passo 3 - Soglia", "Scelta della soglia POT. Si attiva dopo la validazione.",
                     "La scelta della soglia", ""),
    'passo_estremi': ("Passo 4 - Estremi", "Livelli di ritorno e incertezza. Si attiva dopo la validazione.",
                      "Procedura consigliata per l'analisi", ""),
    'passo_era5': ("Scarica ERA5", "Facoltativo: hindcast di onde da Copernicus.", "Download dell'hindcast ERA5", ""),
}

_PARAMETRI = {'time': "del tempo", 'hs': "dell'altezza significativa Hs (o Hm0)", 'tp': "del periodo di picco Tp",
              'tm': "del periodo medio Tm", 'dir': "della direzione di provenienza"}
_BREVE = {'time': "tempo", 'hs': "Hs", 'tp': "Tp", 'tm': "Tm", 'dir': "direzione"}
for _p, _f in (('m', "delle misure"), ('h', "dell'hindcast")):
    for _k, _d in _PARAMETRI.items():
        _obbl = "Obbligatoria." if _k in ('time', 'hs') else "Vuoto = parametro assente: i controlli su di esso sono saltati."
        AIUTI[f'col_{_p}_{_k}'] = (f"Colonna {_BREVE[_k]} {_f}",
                                   f"Nome della colonna {_d} nel file {_f}. Proposto leggendo l'intestazione del "
                                   f"file. {_obbl}", "Formati e colonne", "")

# pagine (F1 senza una voce sotto il mouse) e ordine dell'appendice
PAGINA = {'dati': "Pagina Dati e stazione", 'validazione': "La validazione secondo ISPRA: i concetti",
          'soglia': "La scelta della soglia", 'estremi': "Procedura consigliata per l'analisi",
          'era5': "Download dell'hindcast ERA5"}

GRUPPI = [
    ("Pagina Dati e stazione", ['file_m', 'file_h', 'stazione', 'operatore', 'tipo_m', 'lat', 'lon', 'profondita',
                                'lat_h', 'lon_h', 'gamma_fr']
     + [f'col_{p}_{k}' for p in 'mh' for k in _PARAMETRI]),
    ("Pagina Validazione", ['flag_1', 'flag_2', 'flag_3', 'flag_5', 'hs_min', 'hs_max', 'tp_min', 'tp_max', 'tm_min',
                            'tm_max', 'soglia_terra', 'durata_terra', 'hs_calma', 'n_blocco', 'blocco_hs_min',
                            'spike_hs', 'spike_tp', 'spike_tm', 'finestra_h', 'n_sigma', 'scarto_rel', 'ripidita',
                            'sett_da', 'sett_a', 'integra', 'n_interp', 'usa_rif', 'hs_rif_min', 'durata_rif',
                            'toll_rif', 'compl_min', 'mesi_inv']),
    ("Pagina Soglia", ['soglia_u', 'separazione', 'lam_min', 'lam_max', 'xi_min', 'xi_max', 'anni_min']),
    ("Pagina Estremi", ['tempi_ritorno', 'metodo', 'q_tail', 'tolleranza', 'finestra_picchi', 'u_cal', 'q_sens',
                        'tr_sens', 'n_boot', 'conf', 'seme']),
    ("Pagina Scarica ERA5", ['era5_anno0', 'era5_anno1', 'era5_cartella', 'cds_key', 'era5_raggio']),
    ("Pulsanti e passi", ['btn_valida', 'btn_diag', 'btn_an', 'btn_era5', 'btn_stop', 'btn_script', 'btn_avanzate',
                          'btn_colonne', 'btn_ripristina', 'btn_apri_config', 'btn_salva_config', 'btn_guida',
                          'btn_cartella', 'sfoglia', 'passo_dati', 'passo_validazione', 'passo_soglia',
                          'passo_estremi', 'passo_era5']),
]

TITOLO_APPENDICE = "## 13. Riferimento dei campi"

# Campi che, lasciati vuoti, sono ricavati dai dati (o da un'altra voce): cosa si usa al loro posto.
VUOTO = {'hs_calma': "automatico (Hs attesa alla boa)", 'hs_rif_min': "automatico (75 percentile)",
         'toll_rif': "automatico (meta' passo)", 'mesi_inv': "automatico (6 mesi piu' energetici)",
         'soglia_u': "automatica (stabilita' di xi)", 'tolleranza': "automatico (meta' passo)",
         'u_cal': "automatico (95 percentile)", 'era5_cartella': "cartella delle misure",
         'sett_da': "nessun settore", 'sett_a': "nessun settore", 'profondita': "acque profonde",
         'cds_key': "file .cdsapirc"}

_ACUTE = re.compile(r"\b(perche|poiche|finche|affinche|nonche|benche|ne|se)'(?![A-Za-z])", re.I)
_GRAVE = re.compile(r"([AaEeIiOoUu])'(?![A-Za-z])")
_MAPPA = dict(zip("aeiouAEIOU", "àèìòùÀÈÌÒÙ"))


def accenta(testo):
    """Da apostrofi (convenzione del codice) a lettere accentate, per i testi mostrati.
    Lascia intatti gli apostrofi seguiti da una lettera (l'altezza, dell'hindcast)."""
    testo = _ACUTE.sub(lambda m: m.group(1)[:-1] + ('é' if m.group(1)[-1] == 'e' else 'É'), testo)
    return _GRAVE.sub(lambda m: _MAPPA[m.group(1)], testo)


def voce(chiave):
    titolo, testo, paragrafo, rif = AIUTI[chiave]
    return accenta(titolo), accenta(testo), paragrafo, rif


def appendice_markdown(predefinito):
    """Testo dell'appendice della guida, dal catalogo e dai predefiniti dell'interfaccia
    (predefinito: funzione chiave -> testo, fornita dall'interfaccia)."""
    righe = [TITOLO_APPENDICE, "",
             "Questa appendice è generata dal catalogo degli aiuti dell'applicazione (`aiuti.py`): gli stessi "
             "testi compaiono passando il mouse sulle voci. \"Automatico\" indica un valore ricavato dai dati e "
             "dichiarato nel registro.", ""]
    for titolo, chiavi in GRUPPI:
        righe += [f"### {titolo}", "", "| Voce | Predefinito | Descrizione | Riferimento |", "| --- | --- | --- | --- |"]
        for k in chiavi:
            t, testo, _, rif = voce(k)
            p = predefinito(k) or "–"
            righe.append(f"| {t} | {p} | {testo.replace('|', '/')} | {rif or '–'} |")
        righe.append("")
    return '\n'.join(righe).rstrip() + '\n'
