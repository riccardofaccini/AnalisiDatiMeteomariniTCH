"""Sostituto minimo di tkinter: permette di eseguire main_gui.py senza finestra.
Serve solo ai collaudi automatici; non usarlo per lavorare.

Qualsiasi widget o metodo non previsto esplicitamente diventa un'operazione
vuota: i collaudi verificano i calcoli e i valori dei campi, non l'aspetto."""
import sys, types


class _W:
    def __init__(self, *a, **k): self._t = ''; self.k = k
    def pack(self, *a, **k): pass
    def grid(self, *a, **k): pass
    def config(self, *a, **k): self.k.update(k)
    configure = config
    def insert(self, i, t): self._t = self._t + str(t) if i != 0 else str(t) + self._t
    def delete(self, *a): self._t = ''
    def get(self, *a): return self._t
    def set(self, v): self._t = str(v)
    def winfo_children(self): return []
    def __getitem__(self, k): return self.k.get(k, '')
    def __getattr__(self, nome):            # metodi non previsti: nessun effetto
        if nome.startswith('__'):
            raise AttributeError(nome)
        return lambda *a, **k: None


class _Var:
    def __init__(self, value=None): self.v = value
    def get(self): return self.v
    def set(self, v): self.v = v


def _modulo(nome):
    m = types.ModuleType(nome)
    m.__getattr__ = lambda n: _W            # widget non previsti (PEP 562)
    return m


tk = _modulo('tkinter')
tk.IntVar = _Var; tk.StringVar = _Var; tk.END = 'end'
ttk = _modulo('tkinter.ttk')
st = _modulo('tkinter.scrolledtext')
font = _modulo('tkinter.font')
font.nametofont = lambda *a, **k: _W()
mb = types.ModuleType('tkinter.messagebox')
mb.showerror = lambda t, m: print("[ERRORE BOX]", t, m)
mb.showinfo = lambda t, m: print("[INFO BOX]", t, m[:200])
fd = types.ModuleType('tkinter.filedialog')
tk.ttk = ttk; tk.scrolledtext = st; tk.messagebox = mb; tk.filedialog = fd; tk.font = font
sys.modules.update({'tkinter': tk, 'tkinter.ttk': ttk, 'tkinter.scrolledtext': st,
                    'tkinter.messagebox': mb, 'tkinter.filedialog': fd, 'tkinter.font': font})
