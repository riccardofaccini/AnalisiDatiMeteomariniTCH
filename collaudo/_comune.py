"""Funzioni comuni ai collaudi: avvia l'interfaccia reale con widget simulati."""
import os, sys
QUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, QUI)                     # mock_tk
sys.path.insert(0, os.path.dirname(QUI))    # i tre moduli del software
import mock_tk                              # noqa: F401  (deve precedere main_gui)
import matplotlib; matplotlib.use('Agg')
import main_gui as mg

FALLITI = []

def nuova_app():
    return mg.App(mg.tk.Tk())

def imposta(app, k, v):
    app.w[k].delete(0); app.w[k].insert(0, str(v))

def verifica(cond, testo):
    print(("  OK    " if cond else "  FALLITO ") + testo)
    if not cond:
        FALLITI.append(testo)

def esito():
    print("\n" + ("COLLAUDO SUPERATO" if not FALLITI else f"COLLAUDO FALLITO: {len(FALLITI)} controlli"))
    sys.exit(1 if FALLITI else 0)
