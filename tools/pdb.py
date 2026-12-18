# tiny Pd patch builder
import re
def esc(t):
    t=re.sub(r'(?<!\\),', r' \\,', t)
    t=re.sub(r'(?<!\\);', r' \;', t)
    t=re.sub(r'(?<!\\)\$', r'\\$', t)
    return re.sub(r'  +',' ',t).strip()
def lab(t):
    return t if t in ('empty','-') else t.replace(' ', '\\ ')
class Canvas:
    def __init__(self, w=800, h=600, x=0, y=0, name=None, fs=12):
        self.lines=[]; self.n=0; self.conns=[]
        self.head=f"#N canvas {x} {y} {w} {h} {name if name else fs};"
    def _add(self, line):
        self.lines.append(line); i=self.n; self.n+=1; return i
    def obj(self, x, y, text): return self._add(f"#X obj {x} {y} {esc(text)};")
    def msg(self, x, y, text): return self._add(f"#X msg {x} {y} {esc(text)};")
    def text(self, x, y, text, width=None):
        return self._add(f"#X text {x} {y} {esc(text)}" + (f", f {width};" if width else ";"))
    def declare(self, text): self.lines.append(f"#X declare {text};")
    def floatatom(self, x, y, w=5, lo=0, hi=0, label='-', rcv='-', snd='-', pos=2):
        return self._add(f"#X floatatom {x} {y} {w} {lo} {hi} {pos} {lab(label)} {rcv} {snd} 0;")
    def symbolatom(self, x, y, w=10, label='-', rcv='-', snd='-', pos=2):
        return self._add(f"#X symbolatom {x} {y} {w} 0 0 {pos} {lab(label)} {rcv} {snd} 0;")
    def hsl(self, x, y, w, h, snd='empty', rcv='empty', label='empty', lo=0, hi=1, fg='#000000'):
        return self._add(f"#X obj {x} {y} hsl {w} {h} {lo:g} {hi:g} 0 0 {snd} {rcv} {lab(label)} 0 -8 0 11 #ffffff {fg} #404040 0 1;")
    # IEM GUIs ------------------------------------------------------------
    def nbx(self, x, y, snd='empty', rcv='empty', label='empty', lo=-1e37, hi=1e37, w=5, val=0):
        return self._add(f"#X obj {x} {y} nbx {w} 14 {lo:g} {hi:g} 0 0 {snd} {rcv} {lab(label)} 0 -9 0 11 #ffffff #000000 #404040 {val:g} 256;")
    def tgl(self, x, y, snd='empty', rcv='empty', label='empty'):
        return self._add(f"#X obj {x} {y} tgl 15 0 {snd} {rcv} {lab(label)} 19 8 0 11 #ffffff #000000 #404040 0 1;")
    def bng(self, x, y, snd='empty', rcv='empty', label='empty'):
        return self._add(f"#X obj {x} {y} bng 15 250 50 0 {snd} {rcv} {lab(label)} 19 8 0 11 #ffffff #000000 #404040;")
    def hradio(self, x, y, n, snd='empty', rcv='empty', label='empty'):
        return self._add(f"#X obj {x} {y} hradio 15 1 0 {n} {snd} {rcv} {lab(label)} 0 -9 0 11 #ffffff #000000 #404040 0;")
    def cnv(self, x, y, w, h, label='empty', color='#e0e0e0', fs=14, ly=12, lx=8, lc='#404040'):
        return self._add(f"#X obj {x} {y} cnv 15 {w} {h} empty empty {lab(label)} {lx} {ly} 0 {fs} {color} {lc} 0;")
    def raw(self, line): return self._add(line)
    def gop(self, x, y, w, h, hide=True):
        self.coords = f"#X coords 0 -1 1 1 {w} {h} {2 if hide else 1} {x} {y};"
    def sub(self, x, y, canvas, label):
        body=[canvas.head]+canvas.lines+[f"#X connect {a} {o} {b} {i};" for a,o,b,i in canvas.conns]
        body.append(f"#X restore {x} {y} pd {label};")
        self.lines.append("\n".join(body)); i=self.n; self.n+=1; return i
    def c(self, a, o, b, i=0): self.conns.append((a,o,b,i)); return b
    def chain(self, *ids):
        for a,b in zip(ids, ids[1:]): self.c(a,0,b,0)
        return ids[-1]
    def render(self):
        tail = [self.coords] if getattr(self, 'coords', None) else []
        return "\n".join([self.head]+self.lines+[f"#X connect {a} {o} {b} {i};" for a,o,b,i in self.conns]+tail)+"\n"
    def save(self, path): open(path,'w').write(self.render())
