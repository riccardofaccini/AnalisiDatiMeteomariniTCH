"""Costruisce l'applicazione autonoma (nessun Python richiesto sul PC di destinazione).

Uso, dalla radice della repo:
    python -m pip install -r distribuzione/requisiti_build.txt
    python distribuzione/costruisci_exe.py

Produce dist/AnalisiMeteomarina/ (cartella con AnalisiMeteomarina.exe) e lo zip
dist/AnalisiMeteomarina_<versione>_<sistema>.zip. Su GitHub la costruzione per
Windows avviene in .github/workflows/applicazione.yml.
"""
import os, re, sys, shutil, platform, subprocess

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOME = "AnalisiMeteomarina"
SEP = ';' if os.name == 'nt' else ':'


def versione():
    t = open(os.path.join(RADICE, 'main_gui.py'), encoding='utf-8').read()
    return re.search(r'^VERSIONE = "([^"]+)"', t, re.M).group(1)


def main():
    os.chdir(RADICE)
    v = versione()
    cmd = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean', '--windowed',
           '--name', NOME,
           # sorgente del modulo ERA5: serve al pulsante "Script ERA5"
           '--add-data', f'era5.py{SEP}.',
           # guida d'uso: mostrata dalla finestra Guida (F1)
           '--add-data', f'docs/Guida_uso_Validazione_ISPRA_Estremi.md{SEP}docs',
           # librerie caricate in modo dinamico
           '--hidden-import', 'netCDF4', '--hidden-import', 'cftime',
           '--collect-submodules', 'xarray.backends',
           '--collect-all', 'cdsapi',
           '--collect-data', 'sv_ttk',
           '--copy-metadata', 'xarray', '--copy-metadata', 'netCDF4',
           '--hidden-import', 'matplotlib.backends.backend_tkagg',
           '--hidden-import', 'openpyxl',
           '--exclude-module', 'collaudo',
           'main_gui.py']
    for pacchetto in ('ecmwf-datastores-client', 'cads-api-client', 'datapi'):
        try:
            from importlib.metadata import distribution
            distribution(pacchetto)
            cmd += ['--copy-metadata', pacchetto, '--collect-all', pacchetto.replace('-', '_')]
        except Exception:
            pass
    print(' '.join(cmd))
    subprocess.run(cmd, check=True)

    cart = os.path.join('dist', NOME)
    shutil.copy('distribuzione/LEGGIMI_APPLICAZIONE.txt', os.path.join(cart, 'LEGGIMI.txt'))
    shutil.copy('docs/Guida_uso_Validazione_ISPRA_Estremi.md', cart)
    shutil.copy('CHANGELOG.md', cart)
    sistema = {'Windows': 'windows', 'Linux': 'linux', 'Darwin': 'macos'}.get(platform.system(), 'altro')
    zip_base = os.path.join('dist', f"{NOME}_{v}_{sistema}")
    shutil.make_archive(zip_base, 'zip', 'dist', NOME)
    print(f"Creato {zip_base}.zip")


if __name__ == "__main__":
    main()
