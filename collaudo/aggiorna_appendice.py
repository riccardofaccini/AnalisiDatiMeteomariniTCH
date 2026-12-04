"""Rigenera l'appendice "13. Riferimento dei campi" della guida dal catalogo aiuti.py.
Uso: python aggiorna_appendice.py   (da lanciare dopo ogni modifica a aiuti.py o ai predefiniti)"""
import os
from _comune import nuova_app, QUI
import aiuti

GUIDA = os.path.join(os.path.dirname(QUI), 'docs', 'Guida_uso_Validazione_ISPRA_Estremi.md')


def separa(testo):
    """(testo prima dell'appendice, appendice attuale)"""
    i = testo.find(aiuti.TITOLO_APPENDICE)
    return (testo, '') if i < 0 else (testo[:i], testo[i:])


def appendice_attesa():
    return aiuti.appendice_markdown(nuova_app().predefinito)


if __name__ == "__main__":
    prima, _ = separa(open(GUIDA, encoding='utf-8').read())
    open(GUIDA, 'w', encoding='utf-8').write(prima.rstrip() + '\n\n' + appendice_attesa())
    print("Appendice aggiornata in", GUIDA)
