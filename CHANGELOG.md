# Registro delle versioni

## 2.1 – 28 settembre 2026

- Eliminati tutti i valori legati a un sito: stagione energetica, soglie di calma e di mare formato, soglia POT, tolleranze e griglie diagnostiche sono ricavati dai dati.
- Hs massima ammessa portata da 12 a 25 m.
- Soglia POT automatica secondo il criterio di stabilità di ξ, in tre gradi dichiarati.
- Collaudo di generalità su un caso oceanico australe sintetico.

8 ottobre 2026 – prova in cloud senza modifiche al codice: collaudi sintetico e oceanico superati con pandas 3; finestra Tkinter reale aperta e usata su display virtuale. Repo impostata con istruzioni (`CLAUDE.md`) e collaudi automatici.

## 2

- Completezza come tempo coperto, con passo di campionamento locale.
- Quantile mapping con coda ancorata all'ultimo quantile (calibrazione monotona).
- Lacune interpolate solo dove manca ogni record.
- Flag per parametro, verifica dei tratti di boa a terra sul modello, controllo V9, sensibilità alla calibrazione.

## 1

- Prima architettura a tre moduli con validazione ISPRA/RON.
