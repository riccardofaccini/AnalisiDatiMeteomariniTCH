"""Sostituto minimo di tkinter: permette di eseguire main_gui.py senza finestra.
Serve solo ai collaudi automatici; non usarlo per lavorare."""
import sys, types
class _W:
    def __init__(self,*a,**k): self._t=''; self.k=k
    def pack(self,*a,**k): pass
    def grid(self,*a,**k): pass
    def config(self,**k): self.k.update(k)
    configure=config
    def insert(self,i,t): self._t=self._t+str(t) if i!=0 else str(t)+self._t
    def delete(self,*a): self._t=''
    def get(self,*a): return self._t
    def see(self,*a): pass
    def add(self,*a,**k): pass
    def title(self,*a): pass
    def geometry(self,*a): pass
    def update(self): pass
class _Var:
    def __init__(self,value=None): self.v=value
    def get(self): return self.v
    def set(self,v): self.v=v
tk=types.ModuleType('tkinter')
for n in ('Tk','Frame','Label','Button','Entry','LabelFrame','Checkbutton','Toplevel'): setattr(tk,n,_W)
tk.IntVar=_Var; tk.StringVar=_Var; tk.END='end'
ttk=types.ModuleType('tkinter.ttk'); ttk.Notebook=_W; ttk.Frame=_W; ttk.Combobox=_W
st=types.ModuleType('tkinter.scrolledtext'); st.ScrolledText=_W
mb=types.ModuleType('tkinter.messagebox')
mb.showerror=lambda t,m: print("[ERRORE BOX]",t,m); mb.showinfo=lambda t,m: print("[INFO BOX]",t,m[:200])
fd=types.ModuleType('tkinter.filedialog')
tk.ttk=ttk; tk.scrolledtext=st; tk.messagebox=mb; tk.filedialog=fd
sys.modules.update({'tkinter':tk,'tkinter.ttk':ttk,'tkinter.scrolledtext':st,'tkinter.messagebox':mb,'tkinter.filedialog':fd})
