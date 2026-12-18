# Generates the flucart*.pd patches. Usage: python3 tools/build_patches.py [output-dir]  (default: the folder above tools/)
# Edits made in plugdata are overwritten when you re-run this.
import sys
from pdb import Canvas  # tiny Pd patch writer (tools/pdb.py)
import os
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
os.makedirs(OUT, exist_ok=True)

NAMES = "Index File Start Duration Loudness TruePeak Pitch PitchConf Centroid Spread Skewness Kurtosis Rolloff Flatness Crest".split()
NCOLS = len(NAMES)

def loop(p, x, y):
    """counting loop: float N into returned inlet -> outputs 0..N-1 from returned outlet"""
    t = p.obj(x, y, "t f b"); z = p.msg(x+60, y+25, "0")
    u = p.obj(x, y+50, "until"); f = p.obj(x, y+75, "f"); inc = p.obj(x+45, y+75, "+ 1")
    p.c(t,1,z); p.c(z,0,f,1); p.c(t,0,u); p.chain(u,f,inc); p.c(inc,0,f,1)
    return t, f

def params(p, x, y, names):
    for i,n in enumerate(names):
        p.c(p.obj(x, y+i*25, f"r {n}"), 0, p.obj(x+150, y+i*25, f"v {n}"))

# ---------------------------------------------------------------- data
d = Canvas(700, 500)
d.declare("-path FluidCorpusManipulation -lib fluid_libmanipulation")
d.text(10, 10, "All shared corpus data lives here. Everything is addressed by name.")
d.obj(10, 40, "clone fluid.multiarray 8 fc_audio")
d.obj(10, 65, "text define fc_files")
d.text(200, 65, "one line per sound file: path samplerate channels startframe endframe")
for i,a in enumerate(["fc_seg_start","fc_seg_end","fc_seg_file"]):
    d.obj(10, 95+i*25, f"array define {a} 100000")
d.text(250, 95, "segment start/end (frames in fc_audio) and file index")
d.obj(10, 180, f"array define fc_point {NCOLS}")
d.obj(10, 205, "array define fc_query 2")
d.obj(200, 205, f"array define fc_plot_row {NCOLS}")
d.obj(200, 180, f"array define fc_plot_sel {NCOLS}")
d.text(380, 180, "raw descriptors of the selected segment (shown in the plot)")
for i,(nm,n) in enumerate([("fc_idx",1),("fc_gate",2),("fc_ld",2),("fc_lds",2),("fc_pt",2),("fc_pts",2),("fc_sh",7),("fc_shs",7)]):
    d.obj(10, 240+i*25, f"clone fluid.multiarray {n} {nm} 1")
d.text(280, 240, "scratch buffers for slicing / descriptors / stats")
for i,ds in enumerate(["fc_descr","fc_norm","fc_xy","fc_xy2"]):
    d.c(d.obj(380, 300+i*30, f"r {ds}_m"), 0, d.obj(470, 300+i*30, f"fluid.dataset {ds}"))
d.c(d.obj(380, 420, "r fc_labels_m"), 0, d.obj(470, 420, "fluid.labelset fc_labels"))
d.obj(380, 450, f"clone fluid.multiarray {NCOLS} fc_plot 1")
d.text(380, 270, "raw descriptors / normalised / 2D for the kdtree")
d.save(f"{OUT}/flucart.data.pd")

# ---------------------------------------------------------------- analysis
# Non-blocking: every fluid.buf* job that takes time runs with -blocking 0 (own thread);
# the work is stepped file by file / segment by segment, each step started by the
# previous job's completion bang, with [delay 1] in between so Pd stays responsive.
a = Canvas(900, 640)
a.declare("-path FluidCorpusManipulation -lib fluid_libmanipulation")
a.text(10, 5, "Segmentation + descriptor analysis (replaces camu.analysis / pipo). Runs in the background: FluCoMa jobs use -blocking 0.", 100)
inl = a.obj(10, 40, "inlet"); rc = a.obj(80, 40, "r fc_analysis")
rt = a.obj(10, 70, "route load analyse")
a.c(inl,0,rt); a.c(rc,0,rt)
tl = a.obj(10, 120, "t l b"); a.c(rt,0,a.obj(10, 95, "list")); a.c(a.n-1,0,tl)
a.c(tl,1,a.msg(250, 95, "; fc_cancel bang; fc_status symbol loading"))
cat = a.obj(10, 150, "fluid.concataudiofiles fc_audio fc_files")
a.c(tl,0,cat)
ta = a.obj(160, 120, "t b b"); a.c(rt,1,ta)
a.c(ta,1,a.msg(250, 125, "; fc_cancel bang"))
start = a.obj(10, 190, "t b b b")
a.c(ta,0,start)
vr = a.obj(10, 165, "v fc_restoring"); a.c(cat,0,a.obj(330, 150, "t b")); a.c(a.n-1,0,vr)
sr_ = a.obj(400, 165, "sel 1"); a.c(vr,0,sr_)
a.c(sr_,0,a.msg(400, 190, "; fc_restoring 0; fc_restore_audio_done bang"))
a.c(sr_,1,start)
a.text(560, 165, "restoring a saved corpus: skip the analysis", 24)
a.c(start,2,a.msg(250, 220, "; fc_seg_start resize 100000; fc_seg_end resize 100000; fc_seg_file resize 100000; fc_descr_m clear; fc_norm_m clear; fc_labels_m clear; fc_nseg_reset 0; fc_busy 1; fc_status symbol segmenting; fc_progress 0"))
a.c(a.obj(250, 290, "r fc_nseg_reset"), 0, a.obj(250, 315, "v fc_nseg"))
a.c(start,1,a.msg(100, 250, "0")); a.c(a.n-1,0,a.obj(100, 275, "v fcseg_i"))
a.c(start,0,a.obj(10, 300, "s fcseg_step"))

# --- segmentation, one file per step
s = Canvas(1200, 1060, name="segment")
s.text(10, 10, "one step per file: set fcseg_s/e/fi/sr, run the chosen segmenter, then 'fcseg_filedone' moves on", 100)
st_ = s.obj(10, 40, "r fcseg_step")
tbb = s.obj(10, 65, "t b b"); s.c(st_,0,tbb)
s.c(tbb,1,s.obj(100, 90, "text size fc_files")); s.c(s.n-1,0,s.obj(100, 115, "v fcseg_n"))
s.c(tbb,0,s.obj(10, 140, "expr fcseg_i < fcseg_n; fcseg_i*100/max(1, fcseg_n)"))
ex = s.n-1
s.c(ex,1,s.obj(300, 165, "s fc_progress"))
sl1 = s.obj(10, 165, "sel 1"); s.c(ex,0,sl1)
s.c(sl1,1,s.obj(80, 190, "t b")); s.c(s.n-1,0,s.obj(80, 215, "s fcd_start"))
vi = s.obj(10, 215, "v fcseg_i"); s.c(sl1,0,vi)
tf = s.obj(10, 240, "t f f"); s.c(vi,0,tf)
s.c(tf,1,s.obj(160, 265, "v fcseg_fi"))
tg = s.obj(10, 265, "text get fc_files"); s.c(tf,0,tg)
tbl = s.obj(10, 290, "t b l"); s.c(tg,0,tbl)
ls1 = s.obj(80, 315, "list split 1"); s.c(tbl,1,ls1)
up = s.obj(80, 340, "unpack f f f f"); s.c(ls1,1,up)
s.c(up,0,s.obj(80, 365, "v fcseg_sr")); s.c(up,2,s.obj(200, 365, "v fcseg_s")); s.c(up,3,s.obj(290, 365, "v fcseg_e"))
mode = s.obj(10, 395, "v fc_segmode"); s.c(tbl,0,mode)
sel = s.obj(10, 420, "sel 0 1 2 3"); s.c(mode,0,sel)
fdone = s.obj(10, 1020, "s fcseg_filedone")
# none
s.text(10, 450, "none")
t0 = s.obj(10, 470, "t b b"); s.c(sel,0,t0)
e0 = s.obj(40, 495, "expr fcseg_s; fcseg_e; fcseg_fi"); s.c(t0,1,e0)
p0 = s.obj(40, 520, "pack f f f")
for k in range(3): s.c(e0,k,p0,k)
s.c(p0,0,s.obj(40, 545, "s fcseg_add"))
s.c(t0,0,fdone)
# chop
s.text(260, 450, "chop")
t1 = s.obj(260, 470, "t b b"); s.c(sel,1,t1)
e1 = s.obj(290, 495, "expr ceil((fcseg_e-fcseg_s)/max(64, fc_chopms*fcseg_sr/1000))"); s.c(t1,1,e1)
lt1, lf1 = loop(s, 290, 520); s.c(e1,0,lt1)
e1b = s.obj(290, 625, "expr fcseg_s+$f1*max(64, fc_chopms*fcseg_sr/1000); min(fcseg_s+($f1+1)*max(64, fc_chopms*fcseg_sr/1000), fcseg_e); fcseg_fi")
s.c(lf1,0,e1b)
p1 = s.obj(290, 650, "pack f f f")
for k in range(3): s.c(e1b,k,p1,k)
s.c(p1,0,s.obj(290, 675, "s fcseg_add"))
s.c(t1,0,fdone)
# onset (threaded)
s.text(600, 450, "onset (spectral novelty) - threaded")
t2 = s.obj(600, 470, "t b b"); s.c(sel,2,t2)
s.c(t2,1,s.obj(700, 495, "expr fcseg_s")); s.c(s.n-1,0,s.obj(700, 520, "v fcseg_prev"))
e2 = s.obj(600, 545, "expr fcseg_s; fcseg_e-fcseg_s"); s.c(t2,0,e2)
p2 = s.obj(600, 570, "pack f f"); s.c(e2,0,p2); s.c(e2,1,p2,1)
m2 = s.msg(600, 595, "startframe $1, numframes $2, bang"); s.c(p2,0,m2)
th = s.msg(880, 595, "threshold $1"); s.c(s.obj(880, 570, "r fc_onsetthresh"),0,th)
sl = s.obj(600, 625, "fluid.bufonsetslice -source fc_audio -indices fc_idx -metric 9 -threshold 0.5 -minslicelength 4 -blocking 0")
s.c(m2,0,sl); s.c(th,0,sl)
t2b = s.obj(600, 655, "t b b b"); s.c(sl,0,t2b)
sz2 = s.obj(660, 680, "array size fc_idx-0"); s.c(t2b,2,sz2)
lt2, lf2 = loop(s, 660, 705); s.c(sz2,0,lt2)
tr2 = s.obj(660, 810, "tabread fc_idx-0"); s.c(lf2,0,tr2)
tff = s.obj(660, 835, "t f f"); s.c(tr2,0,tff)
cond = s.obj(740, 860, "expr ($f1 > fcseg_prev+64) && ($f1 < fcseg_e-64)"); s.c(tff,1,cond)
sp = s.obj(660, 885, "spigot"); s.c(tff,0,sp); s.c(cond,0,sp,1)
tff2 = s.obj(660, 910, "t f f"); s.c(sp,0,tff2)
e2c = s.obj(720, 935, "expr fcseg_prev; $f1; fcseg_fi"); s.c(tff2,1,e2c)
p2c = s.obj(720, 960, "pack f f f")
for k in range(3): s.c(e2c,k,p2c,k)
s.c(p2c,0,s.obj(720, 985, "s fcseg_add"))
s.c(tff2,0,s.obj(660, 985, "v fcseg_prev"))
e2d = s.obj(950, 680, "expr fcseg_prev; fcseg_e; fcseg_fi"); s.c(t2b,1,e2d)
p2d = s.obj(950, 705, "pack f f f")
for k in range(3): s.c(e2d,k,p2d,k)
s.c(p2d,0,s.obj(950, 730, "s fcseg_add"))
s.c(t2b,0,fdone)
# gate (threaded)
s.text(10, 700, "amplitude gate - threaded")
e3 = s.obj(10, 720, "expr fcseg_s; fcseg_e-fcseg_s"); s.c(sel,3,e3)
p3 = s.obj(10, 745, "pack f f"); s.c(e3,0,p3); s.c(e3,1,p3,1)
m3 = s.msg(10, 770, "startframe $1, numframes $2, bang"); s.c(p3,0,m3)
g_on = s.msg(260, 745, "onthreshold $1"); s.c(s.obj(260, 720, "r fc_gateon"),0,g_on)
g_off = s.msg(380, 745, "offthreshold $1"); s.c(s.obj(380, 720, "r fc_gateoff"),0,g_off)
ag = s.obj(10, 800, "fluid.bufampgate -source fc_audio -indices fc_gate -rampup 441 -rampdown 2205 -onthreshold -30 -offthreshold -40 -minslicelength 2205 -blocking 0")
s.c(m3,0,ag); s.c(g_on,0,ag); s.c(g_off,0,ag)
t3 = s.obj(10, 830, "t b b"); s.c(ag,0,t3)
sz3 = s.obj(60, 855, "array size fc_gate-0"); s.c(t3,1,sz3)
lt3, lf3 = loop(s, 60, 880); s.c(sz3,0,lt3)
t3b = s.obj(60, 985, "t f f b"); s.c(lf3,0,t3b)
p3b = s.obj(60, 1065, "pack f f f")
s.c(t3b,2,s.obj(250, 1010, "v fcseg_fi")); s.c(s.n-1,0,p3b,2)
s.c(t3b,1,s.obj(155, 1010, "tabread fc_gate-1")); s.c(s.n-1,0,s.obj(155, 1035, "expr min($f1, fcseg_e)")); s.c(s.n-1,0,p3b,1)
s.c(t3b,0,s.obj(60, 1035, "tabread fc_gate-0")); s.c(s.n-1,0,p3b,0)
s.c(p3b,0,s.obj(60, 1090, "s fcseg_add"))
s.c(t3,0,fdone)
# file done -> next file on the next scheduler tick
s.text(600, 40, "file done: next file (after [delay 1] so Pd can breathe)")
fd = s.obj(600, 65, "r fcseg_filedone")
tfd = s.obj(600, 90, "t b b"); s.c(fd,0,tfd)
s.c(tfd,1,s.obj(680, 115, "v fcseg_i")); s.c(s.n-1,0,s.obj(680, 140, "+ 1")); s.c(s.n-1,0,s.obj(680, 165, "v fcseg_i"))
dl = s.obj(600, 190, "delay 1"); s.c(tfd,0,dl)
s.c(dl,0,s.obj(600, 215, "s fcseg_step"))
cn = s.msg(780, 215, "stop"); s.c(s.obj(780, 190, "r fc_cancel"),0,cn); s.c(cn,0,dl)
cc = s.msg(880, 215, "cancel"); s.c(s.obj(880, 190, "r fc_cancel"),0,cc); s.c(cc,0,sl); s.c(cc,0,ag)
# addseg
s.text(600, 260, "add one segment (a b fileindex) if it is long enough and inside the current file")
ra = s.obj(600, 285, "r fcseg_add")
tll = s.obj(600, 310, "t l l"); s.c(ra,0,tll)
ok = s.obj(680, 335, "expr ($f2-$f1 >= 64) && ($f1 >= fcseg_s) && ($f2 <= fcseg_e)"); s.c(tll,1,ok)
sp4 = s.obj(600, 360, "spigot"); s.c(tll,0,sp4); s.c(ok,0,sp4,1)
tblb = s.obj(600, 385, "t b l b"); s.c(sp4,0,tblb)
vn = s.obj(800, 410, "v fc_nseg"); s.c(tblb,2,vn)
upk = s.obj(600, 435, "unpack f f f"); s.c(tblb,1,upk)
for k,nm in enumerate(["fc_seg_start","fc_seg_end","fc_seg_file"]):
    tw = s.obj(600+k*150, 465, f"tabwrite {nm}"); s.c(upk,k,tw); s.c(vn,0,tw,1)
vn2 = s.obj(600, 500, "v fc_nseg"); s.c(tblb,0,vn2)
s.c(vn2,0,s.obj(600, 525, "+ 1")); s.c(s.n-1,0,s.obj(600, 550, "v fc_nseg"))
a.sub(10, 340, s, "segment")

# --- descriptors: whole-corpus feature extraction (3 threaded jobs), then per-segment stats in batches
HOP = 512
dd = Canvas(1150, 960, name="describe")
dd.text(10, 10, f"1) loudness / pitch / spectral shape over the whole corpus, each in its own thread (hop {HOP}). 2) per segment: bufstats mean over that segment's frames -> one dataset point. Segments are done in batches of 20 with [delay 1] in between so Pd stays responsive.", 110)
ds_ = dd.obj(10, 60, "r fcd_start")
cancel = dd.msg(900, 60, "cancel"); dd.c(dd.obj(900, 35, "r fc_cancel"),0,cancel)
prev = dd.obj(10, 85, "t b"); dd.c(ds_,0,prev); prev_out = 0
analyzers = [("fluid.bufloudness","fc_ld","fc_lds","loudness"),
             ("fluid.bufpitch -unit 1","fc_pt","fc_pts","pitch"),
             ("fluid.bufspectralshape -unit 1","fc_sh","fc_shs","spectral-shape")]
stats = []
for i,(o,f,st,nm) in enumerate(analyzers):
    yy = 115 + i*70
    m = dd.msg(10, yy, f"; fc_status symbol {nm}"); dd.c(prev,prev_out,m)
    run = dd.msg(250, yy, "startframe 0, numframes -1, bang"); dd.c(prev,prev_out,run)
    ob = dd.obj(250, yy+25, f"{o} -source fc_audio -numchans 1 -features {f} -blocking 0")
    dd.c(run,0,ob); dd.c(cancel,0,ob)
    prev = dd.obj(250, yy+50, "t b"); dd.c(ob,0,prev); prev_out = 0
dd.text(720, 140, "pitch / centroid / spread / rolloff as MIDI note numbers (-unit 1)", 30)
t0 = dd.obj(10, 330, "t b b"); dd.c(prev,0,t0)
dd.c(t0,1,dd.msg(100, 355, "0, ; fc_status symbol describing")); dd.c(dd.n-1,0,dd.obj(100, 380, "v fcd_k"))
dd.c(t0,0,dd.obj(10, 405, "s fcd_step"))
# batch step
stp = dd.obj(10, 440, "r fcd_step")
dd.c(stp,0,dd.obj(10, 465, "expr min(20, fc_nseg-fcd_k); fcd_k*100/max(1, fc_nseg)")); eb = dd.n-1
dd.c(eb,1,dd.obj(300, 490, "s fc_progress"))
tb = dd.obj(10, 490, "t f f"); dd.c(eb,0,tb)
mo = dd.obj(120, 515, "moses 1"); dd.c(tb,1,mo)
dd.c(mo,0,dd.obj(120, 540, "t b")); dd.c(dd.n-1,0,dd.obj(120, 565, "s fcd_finish"))
dd.c(mo,1,dd.obj(200, 540, "delay 1")); dl = dd.n-1
dd.c(dl,0,dd.obj(200, 565, "s fcd_step"))
dd.c(dd.obj(300, 515, "r fc_cancel"),0,dd.msg(300, 540, "stop")); dd.c(dd.n-1,0,dl)
lt, lf = loop(dd, 10, 600); dd.c(tb,0,lt)
vk = dd.obj(10, 705, "v fcd_k"); dd.c(lf,0,dd.obj(60, 690, "t b")); dd.c(dd.n-1,0,vk)
seg = dd.obj(10, 730, "t b f f f"); dd.c(vk,0,seg)
# o3: file info
ef = dd.obj(560, 755, "expr fc_seg_file[$f1]"); dd.c(seg,3,ef)
tgf = dd.obj(560, 780, "text get fc_files"); dd.c(ef,0,tgf)
lsf = dd.obj(560, 805, "list split 1"); dd.c(tgf,0,lsf)
upf = dd.obj(560, 830, "unpack f f f f"); dd.c(lsf,1,upf)
dd.c(upf,0,dd.obj(560, 855, "v fcd_sr")); dd.c(upf,2,dd.obj(670, 855, "v fcd_fstart"))
# o2: stats over this segment's feature frames
ex = dd.obj(330, 755, f"expr floor(fc_seg_start[$f1]/{HOP}); max(1, ceil(fc_seg_end[$f1]/{HOP}) - floor(fc_seg_start[$f1]/{HOP}))"); dd.c(seg,2,ex)
pk = dd.obj(330, 780, "pack f f"); dd.c(ex,0,pk); dd.c(ex,1,pk,1)
sm = dd.msg(330, 805, "startframe $1, numframes $2, bang"); dd.c(pk,0,sm)
for i,(o,f,st,nm) in enumerate(analyzers):
    dd.c(sm,0,dd.obj(330, 835+i*25, f"fluid.bufstats -source {f} -stats {st} -select mean"))
# o1: write the point
t6 = dd.obj(10, 760, "t f b"); dd.c(seg,1,t6)
e6 = dd.obj(10, 790, "expr $f1; fc_seg_file[$f1]; (fc_seg_start[$f1]-fcd_fstart)*1000/fcd_sr; (fc_seg_end[$f1]-fc_seg_start[$f1])*1000/fcd_sr")
dd.c(t6,0,e6)
spt = dd.obj(10, 1150, "s fc_point")
for k in range(4):
    dd.c(e6,k,dd.obj(10+k*70, 820, f"list prepend {k}")); dd.c(dd.n-1,0,spt)
srcs = [("fc_lds",0),("fc_lds",1),("fc_pts",0),("fc_pts",1)] + [("fc_shs",k) for k in range(7)]
tbn = dd.obj(120, 850, "t " + " ".join(["b"]*len(srcs))); dd.c(t6,1,tbn)
for k,(st,ch) in enumerate(srcs):
    yy = 930 + k*18
    g = dd.obj(10, yy, f"array get {st}-{ch} 0 1"); dd.c(tbn,k,g)
    cl = dd.obj(180, yy, "expr if($f1 == $f1, min(max($f1, -200), 1e+06), 0)"); dd.c(g,0,cl)
    dd.c(cl,0,dd.obj(520, yy, f"list prepend {4+k}")); dd.c(dd.n-1,0,spt)
dd.text(600, 930, "NaN -> 0 and -inf -> -200 so normalisation stays sane", 30)
# o0: add point, k++
tz = dd.obj(800, 730, "t b b"); dd.c(seg,0,tz)
dd.c(tz,1,dd.obj(860, 755, "v fcd_k")); dd.c(dd.n-1,0,dd.obj(860, 780, "makefilename %d"))
dd.c(dd.n-1,0,dd.msg(860, 805, "addpoint $1 fc_point")); dd.c(dd.n-1,0,dd.obj(860, 830, "s fc_descr_m"))
dd.c(tz,0,dd.obj(800, 860, "v fcd_k")); dd.c(dd.n-1,0,dd.obj(800, 885, "+ 1")); dd.c(dd.n-1,0,dd.obj(800, 910, "v fcd_k"))
a.sub(10, 370, dd, "describe")

# --- finish
fz = Canvas(1050, 680, name="finish")
fi_ = fz.obj(10, 10, "r fcd_finish")
tf4 = fz.obj(10, 40, "t b b b b"); fz.c(fi_,0,tf4)
vn5 = fz.obj(200, 70, "v fc_nseg"); fz.c(tf4,3,vn5)
fz.c(vn5,0,fz.obj(300, 70, "print flucart segments"))
sl0 = fz.obj(200, 95, "sel 0"); fz.c(vn5,0,sl0)
tnz = fz.obj(260, 120, "t b b"); fz.c(sl0,1,tnz)
fz.c(tnz,1,fz.msg(320, 150, "fittransform fc_descr fc_norm")); fz.c(fz.n-1,0,fz.obj(320, 175, "fluid.normalize"))
# fc_plot-<col>[k] = normalised descriptor <col> of segment k. Written point by point rather
# than with 'tobuffer', which follows the dataset's internal order: after reading a saved
# .json that is string order (0 1 10 100 ...), so the plot would highlight the wrong point.
fz.c(tnz,0,fz.obj(460, 210, "v fc_nseg")); tpn = fz.c(fz.n-1,0,fz.obj(460, 235, "t f f"))
fz.c(tpn,1,fz.msg(600, 260, "; " + "; ".join(f"fc_plot-{c} resize $1" for c in range(NCOLS))))
lpt, lpf = loop(fz, 460, 290); fz.c(tpn,0,lpt)
tk_ = fz.obj(460, 395, "t f f"); fz.c(lpf,0,tk_)
fz.c(tk_,1,fz.obj(600, 420, "makefilename %d")); fz.c(fz.n-1,0,fz.msg(600, 445, "getpoint $1 fc_plot_row")); fz.c(fz.n-1,0,fz.obj(600, 470, "s fc_norm_m"))
tbk = fz.obj(460, 495, "t b f"); fz.c(tk_,0,tbk)
erow = fz.obj(460, 520, "expr " + "; ".join(f"fc_plot_row[{c}]" for c in range(NCOLS))); fz.c(tbk,0,erow)
for c in range(NCOLS):
    tw = fz.obj(300+(c%5)*140, 560+(c//5)*25, f"tabwrite fc_plot-{c}"); fz.c(erow,c,tw); fz.c(tbk,1,tw,1)
fz.c(tf4,2,fz.msg(140, 250, "; fc_status symbol ready; fc_progress 100"))
fz.c(tf4,1,fz.msg(80, 280, "; fc_busy 0"))
fz.c(tf4,0,fz.obj(10, 320, "outlet")); fz.c(tf4,0,fz.obj(80, 320, "s fc_analysed"))
fin = a.sub(10, 400, fz, "finish")
a.c(fin,0,a.obj(10, 430, "outlet"))
params(a, 500, 340, ["fc_segmode","fc_chopms","fc_restoring"])
a.save(f"{OUT}/flucart.analysis.pd")

# ---------------------------------------------------------------- space
sp_ = Canvas(820, 560)
sp_.declare("-path FluidCorpusManipulation -lib fluid_libmanipulation")
sp_.text(10, 5, "2D space for selection: (x y) descriptor columns -> kdtree (replaces mubu.knn / camu.select)")
refin = sp_.obj(10, 40, "expr if(fc_busy, 0, fc_nseg)")
sp_.c(sp_.obj(10, 15, "r fc_analysed"), 0, refin)
refsel = sp_.obj(10, 65, "sel 0"); sp_.c(refin,0,refsel)
ref = sp_.obj(60, 90, "t b b b"); sp_.c(refsel,1,ref)
for i,n in enumerate(["fc_xcol","fc_ycol"]):
    r = sp_.obj(200+i*150, 15, f"r {n}"); tb = sp_.obj(200+i*150, 40, "t b f")
    sp_.c(r,0,tb); sp_.c(tb,1,sp_.obj(250+i*150, 65, f"v {n}")); sp_.c(tb,0,refin)
sp_.c(ref,2,sp_.obj(10, 115, "expr fc_xcol")); sp_.c(sp_.n-1,0,sp_.msg(10, 140, "clear, addcolumn $1, transform fc_norm fc_xy"))
sp_.c(sp_.n-1,0,sp_.obj(10, 165, "fluid.datasetquery"))
sp_.c(ref,1,sp_.obj(250, 165, "expr fc_ycol")); sp_.c(sp_.n-1,0,sp_.msg(250, 190, "clear, addcolumn $1, transformjoin fc_norm fc_xy fc_xy2"))
sp_.c(sp_.n-1,0,sp_.obj(250, 215, "fluid.datasetquery"))
kd = sp_.obj(10, 330, "fluid.kdtree -numneighbours 1")
sp_.c(ref,0,sp_.msg(10, 250, "fit fc_xy2")); sp_.c(sp_.n-1,0,kd)
sp_.c(sp_.obj(400, 250, "r fc_k"),0,sp_.obj(400, 275, "max 1")); sp_.c(sp_.n-1,0,sp_.msg(400, 300, "numneighbours $1")); sp_.c(sp_.n-1,0,kd)
sp_.c(sp_.obj(550, 250, "r fc_radius"),0,sp_.msg(550, 300, "radius $1")); sp_.c(sp_.n-1,0,kd)
qi = sp_.obj(150, 250, "inlet")
sp_.text(205, 250, "x y")
gq = sp_.obj(150, 262, "spigot 1"); sp_.c(qi,0,gq)
sp_.c(sp_.obj(700, 15, "r fc_busy"),0,sp_.obj(700, 40, "t f f")); tbz = sp_.n-1
sp_.c(tbz,1,sp_.obj(760, 65, "v fc_busy")); sp_.c(tbz,0,sp_.obj(700, 65, "expr $f1 == 0 && fc_nseg > 0")); sp_.c(sp_.n-1,0,gq,1)
tq = sp_.obj(150, 287, "t b l"); sp_.c(gq,0,tq)
sp_.c(tq,1,sp_.obj(190, 300, "list prepend 0")); sp_.c(sp_.n-1,0,sp_.obj(190, 325, "s fc_query"))
sp_.c(tq,0,sp_.msg(150, 300, "knearest fc_query")) ; sp_.c(sp_.n-1,0,kd)
rk = sp_.obj(10, 360, "route knearest"); sp_.c(kd,0,rk)
rb = sp_.obj(10, 385, "route bang"); sp_.c(rk,0,sp_.obj(120, 360, "list")); sp_.c(sp_.n-1,0,rb)
sp_.text(100, 385, "nothing inside the radius -> -1")
none = sp_.msg(10, 410, "-1"); sp_.c(rb,0,none)
tl = sp_.obj(150, 410, "t l l"); sp_.c(rb,1,tl)
sp_.c(tl,1,sp_.obj(250, 435, "list length")); ri = sp_.c(sp_.n-1,0,sp_.obj(250, 460, "expr random(0, $f1)"))
lsp = sp_.obj(150, 485, "list split"); sp_.c(tl,0,lsp); sp_.c(ri,0,lsp,1)
sp_.text(330, 445, "k > 1: pick one of the k nearest at random (as CataRT does)", 30)
ls1b = sp_.obj(150, 510, "list split 1"); sp_.c(lsp,1,ls1b)
s2a = sp_.obj(150, 535, "else/symbol2any"); sp_.c(ls1b,0,s2a)
chg = sp_.obj(10, 565, "change -1"); sp_.c(none,0,chg); sp_.c(s2a,0,chg)
sp_.c(sp_.obj(400, 15, "r fc_cancel"),0,sp_.msg(400, 40, "-1")); sp_.c(sp_.n-1,0,chg)
tem = sp_.obj(560, 115, "t b b"); sp_.c(refsel,0,tem)
sp_.c(tem,1,sp_.msg(600, 140, "clear")); sp_.c(sp_.n-1,0,kd)
sp_.c(tem,0,sp_.msg(560, 140, "-1")); sp_.c(sp_.n-1,0,chg)
sp_.text(650, 115, "empty corpus: empty the kdtree, deselect", 20)
sp_.c(chg,0,sp_.obj(10, 590, "v fc_sel")); sp_.c(chg,0,sp_.obj(100, 590, "s fc_select"))
sp_.save(f"{OUT}/flucart.space.pd")

# ---------------------------------------------------------------- voice
v = Canvas(700, 520)
v.text(10, 5, "one grain voice (cloned): start nch freq q | posend dur | amp att rel relstart")
vi = v.obj(10, 30, "inlet")
l4 = v.obj(10, 55, "list split 4"); v.c(vi,0,l4)
u4 = v.obj(10, 80, "unpack f f f f"); v.c(l4,0,u4)
l2 = v.obj(300, 80, "list split 2"); v.c(l4,1,l2)
mpos = v.msg(300, 105, "0, $1 $2"); v.c(l2,0,mpos)
menv = v.msg(420, 105, "0, $1 $2, 0 $3 $4"); v.c(l2,1,menv)
vpos = v.obj(300, 135, "vline~"); v.c(mpos,0,vpos)
venv = v.obj(420, 135, "vline~"); v.c(menv,0,venv)
sel1 = v.obj(110, 105, "sel 1"); v.c(u4,1,sel1)
setL = v.msg(110, 130, "set fc_audio-0"); setR = v.msg(220, 130, "set fc_audio-1")
v.c(sel1,0,setL); v.c(sel1,1,setR)
tL = v.obj(300, 175, "tabread4~ fc_audio-0"); tR = v.obj(450, 175, "tabread4~ fc_audio-1")
v.c(vpos,0,tL); v.c(vpos,0,tR); v.c(u4,0,tL,1); v.c(u4,0,tR,1); v.c(setL,0,tR); v.c(setR,0,tR)
v.text(10, 155, "mono file: both channels read ch 0", 18)
eL = v.obj(300, 205, "*~"); eR = v.obj(450, 205, "*~")
v.c(tL,0,eL); v.c(tR,0,eR); v.c(venv,0,eL,1); v.c(venv,0,eR,1)
fL = v.obj(300, 240, "else/svfilter~ 1000 0.3"); fR = v.obj(470, 240, "else/svfilter~ 1000 0.3")
v.c(eL,0,fL); v.c(eR,0,fR)
for f in (fL,fR): v.c(u4,2,f,1); v.c(u4,3,f,2)
xL = v.obj(300, 290, "else/xselect~ 5 5 1"); xR = v.obj(470, 290, "else/xselect~ 5 5 1")
v.c(eL,0,xL,0); v.c(eR,0,xR,0)
for k in range(4): v.c(fL,k,xL,k+1); v.c(fR,k,xR,k+1)
v.c(v.obj(10, 260, "r fc_fmode"),0,v.obj(10, 285, "+ 1"))
v.c(v.n-1,0,xL); v.c(v.n-1,0,xR)
v.text(10, 310, "filter: 0 off 1 lowpass 2 highpass 3 bandpass 4 notch", 22)
v.c(xL,0,v.obj(300, 330, "throw~ fc_L")); v.c(xR,0,v.obj(470, 330, "throw~ fc_R"))
v.save(f"{OUT}/flucart.voice~.pd")

# ---------------------------------------------------------------- synth
y = Canvas(980, 560)
y.text(10, 5, "grain triggering (replaces mubu.concat~): metro and/or new selection -> one grain of the selected segment")
ply = y.obj(10, 40, "r fc_play"); met = y.obj(10, 90, "metro 100")
y.c(ply,0,met)
y.c(y.obj(90, 40, "r fc_period"),0,y.obj(90, 65, "max 5")); y.c(y.n-1,0,met,1)
rs = y.obj(200, 40, "r fc_select"); spg = y.obj(200, 90, "spigot")
y.c(rs,0,y.obj(200, 65, "t b")); y.c(y.n-1,0,spg)
y.c(y.obj(260, 65, "r fc_trigsel"),0,spg,1)
trig = y.obj(10, 130, "t b b"); y.c(met,0,trig); y.c(spg,0,trig)
y.c(trig,1,y.obj(100, 155, "samplerate~")); y.c(y.n-1,0,y.obj(100, 180, "v fc_pdsr"))
vs = y.obj(10, 205, "v fc_sel"); y.c(trig,0,vs)
mo = y.obj(10, 230, "moses 0"); y.c(vs,0,mo)
tk = y.obj(60, 255, "t f f f"); y.c(mo,1,tk)
# file info
y.c(tk,2,y.obj(400, 280, "expr fc_seg_file[$f1]")); y.c(y.n-1,0,y.obj(400, 305, "text get fc_files"))
y.c(y.n-1,0,y.obj(400, 330, "list split 1")); y.c(y.n-1,1,y.obj(400, 355, "unpack f f"))
up2 = y.n-1
y.c(up2,0,y.obj(400, 380, "v fcs_sr")); y.c(up2,1,y.obj(490, 380, "v fcs_nch"))
RND = "(random(0, 20001)/10000-1)"
y.c(tk,1,y.obj(200, 410, f"expr max(5, if(fc_dur > 0, fc_dur, (fc_seg_end[$f1]-fc_seg_start[$f1])*1000/fcs_sr) + {RND}*fc_durvar); pow(2, (fc_resamp + {RND}*fc_resampvar)/1200)"))
ed = y.n-1
y.c(ed,0,y.obj(200, 435, "v fcs_dur")); y.c(ed,1,y.obj(300, 435, "v fcs_tr"))
exprs = [
 f"fc_seg_start[$f1] + max(0, fc_offset + {RND}*fc_posvar)*fcs_sr/1000",
 "fcs_nch",
 f"min(20000, max(20, fc_ffreq*pow(2, {RND}*fc_ffreqvar/1200)))",
 f"min(1, max(0, fc_fq + {RND}*fc_fqvar))",
 "fcs_tr*fcs_sr*fcs_dur/1000",
 "fcs_dur",
 f"pow(10, (fc_level + {RND}*fc_levelvar)/20)",
 "min(fc_att, fcs_dur/2)",
 "min(fc_rel, fcs_dur/2)",
 "fcs_dur - min(fc_rel, fcs_dur/2)"]
eg = y.obj(60, 470, "expr " + "; ".join(exprs)); y.c(tk,0,eg)
pk = y.obj(60, 500, "pack " + " ".join(["f"]*len(exprs)))
for k in range(len(exprs)): y.c(eg,k,pk,k)
y.c(pk,0,y.obj(60, 525, "list prepend next")); y.c(y.n-1,0,y.obj(60, 550, "list trim"))
y.c(y.n-1,0,y.obj(60, 575, "clone flucart.voice~ 32"))
y.text(250, 575, "32 voices, round robin ('next')")
# front panel shown on the parent through graph-on-parent: volume, meters, dsp, recording
y.gop(1000, 0, 560, 40)
y.cnv(1000, 0, 560, 40, color="#e8e8e8")
cL = y.obj(1000, 100, "catch~ fc_L"); cR = y.obj(1100, 100, "catch~ fc_R")
y.hsl(1010, 18, 130, 14, snd="fc_vol", rcv="fc_vol_gui", label="volume")
y.hsl(1160, 17, 110, 6, rcv="fc_meterL", label="level", fg="#3c9a5f")
y.hsl(1160, 27, 110, 6, rcv="fc_meterR", fg="#3c9a5f")
dspt = y.tgl(1290, 18, rcv="fc_dsp_set", label="dsp")
rec = y.bng(1360, 18, label="record...")
stp = y.bng(1470, 18, label="stop")
# gain: quadratic taper, smoothed
g = y.obj(1000, 140, "r fc_vol"); y.c(g,0,y.obj(1000, 165, "expr $f1*$f1")); y.c(y.n-1,0,y.msg(1000, 190, "$1 30"))
ln = y.c(y.n-1,0,y.obj(1000, 215, "line~"))
mL = y.obj(1000, 245, "*~"); mR = y.obj(1100, 245, "*~")
y.c(cL,0,mL); y.c(cR,0,mR); y.c(ln,0,mL,1); y.c(ln,0,mR,1)
dac = y.obj(1000, 280, "dac~ 1 2"); y.c(mL,0,dac,0); y.c(mR,0,dac,1)
for k,(sig,nm) in enumerate([(mL,"fc_meterL"),(mR,"fc_meterR")]):
    e = y.obj(1200+k*200, 280, "env~ 2048"); y.c(sig,0,e)
    y.c(e,0,y.obj(1200+k*200, 305, "expr min(1, max(0, ($f1-40)/60))")); y.c(y.n-1,0,y.obj(1200+k*200, 330, f"s {nm}"))
# dsp toggle follows the real DSP state
y.c(dspt,0,y.msg(1290, 360, "; pd dsp $1"))
y.c(y.obj(1290, 400, "r pd-dsp-started"),0,y.msg(1290, 425, "set 1")); y.c(y.n-1,0,dspt)
y.c(y.obj(1420, 400, "r pd-dsp-stopped"),0,y.msg(1420, 425, "set 0")); y.c(y.n-1,0,dspt)
# recording (pre-fader)
sv = y.obj(1360, 140, "savepanel"); om = y.msg(1360, 165, "open -bytes 3 $1, start")
sm = y.msg(1470, 165, "stop"); wr = y.obj(1360, 200, "writesf~ 2")
y.chain(rec, sv, om, wr); y.chain(stp, sm, wr)
y.c(cL,0,wr,0); y.c(cR,0,wr,1)
y.text(1000, 470, "records a 24-bit wav of the grain output (before the volume slider)")
params(y, 650, 30, ["fc_trigsel","fc_dur","fc_durvar","fc_att","fc_rel","fc_offset","fc_posvar","fc_level","fc_levelvar","fc_resamp","fc_resampvar","fc_ffreq","fc_ffreqvar","fc_fq","fc_fqvar"])
y.save(f"{OUT}/flucart.synth~.pd")
print("built")

# ---------------------------------------------------------------- engine (all plumbing)
E = Canvas(1000, 640)
E.declare("-path FluidCorpusManipulation -lib fluid_libmanipulation")
E.text(10, 10, "Everything that is not a control. The abstractions talk to each other and to the front panel through send/receive names starting with fc_")
E.obj(10, 50, "flucart.data"); E.text(120, 50, "arrays + datasets")
E.c(E.obj(10, 90, "r fc_reanalyse"),0,E.msg(10, 115, "analyse")); E.c(E.n-1,0,E.obj(10, 140, "flucart.analysis"))
E.text(140, 140, "segmentation + descriptors (FluCoMa)")
E.c(E.obj(10, 180, "r fc_xy_in"),0,E.obj(10, 205, "flucart.space"))
E.text(120, 205, "2D kdtree selection (FluCoMa)")

L = Canvas(900, 560, name="load")
L.text(10, 10, "keep the list of sound files and re-analyse whenever it changes")
st = L.obj(10, 440, "list store")
L.c(st,0,L.obj(10, 465, "list prepend load")); L.c(L.n-1,0,L.obj(10, 490, "list trim")); L.c(L.n-1,0,L.obj(10, 515, "s fc_analysis"))
glob = L.obj(250, 360, "file glob")
gs = L.obj(250, 385, "list split 1"); L.c(glob,0,gs)
app = L.msg(250, 410, "append $1"); L.c(gs,0,app); L.c(app,0,st)
tf = L.obj(10, 90, "t b s"); L.c(L.obj(10, 40, "r fc_addfolder"),0,L.obj(10, 65, "openpanel 1")); L.c(L.n-1,0,tf)
L.c(tf,0,st)
t4 = L.obj(60, 115, "t s s s s"); L.c(tf,1,t4)
for i,ext in enumerate(["wav","WAV","aif","aiff"]):
    L.c(t4,3-i,L.msg(60+i*110, 140, f"symbol $1/*.{ext}")); L.c(L.n-1,0,glob)
tf2 = L.obj(500, 90, "t b s"); L.c(L.obj(500, 40, "r fc_addfile"),0,L.obj(500, 65, "openpanel")); L.c(L.n-1,0,tf2)
L.c(tf2,0,st); L.c(tf2,1,app)
td = L.obj(300, 190, "t b b"); L.c(L.obj(300, 170, "r fc_demo"),0,td)
L.c(td,0,st)
L.c(td,1,L.msg(330, 215, "symbol fluid.dataset-help.pd")); fw = L.c(L.n-1,0,L.obj(330, 240, "file which"))
fsp = L.c(fw,0,L.obj(330, 265, "file split"))
tll = L.c(fsp,0,L.obj(330, 290, "t l l"))
ll = L.c(tll,1,L.obj(450, 290, "list length")); L.c(ll,0,L.obj(450, 315, "- 1"))
lsp = L.obj(330, 315, "list split"); L.c(tll,0,lsp); L.c(L.n-2,0,lsp,1)
fj = L.c(lsp,0,L.obj(330, 340, "file join"))
L.c(fj,0,L.msg(450, 340, "symbol $1/media/*.wav")); L.c(L.n-1,0,glob)
L.c(L.obj(700, 40, "r fc_clear"),0,L.obj(700, 65, "t b b"))
tc = L.n-1
L.c(tc,1,L.msg(760, 90, "list")); L.c(L.n-1,0,st,1)
L.c(tc,0,L.msg(700, 120, "; fc_cancel bang; fc_files clear; fc_descr_m clear; fc_norm_m clear; fc_labels_m clear; fc_nseg_reset 0; fc_restoring 0; fc_busy 0; fc_status symbol empty; fc_progress 0; fc_analysed bang"))
L.text(800, 120, "resets the corpus without re-analysing", 14)
L.c(L.obj(700, 200, "r fc_paths_clear"),0,L.msg(700, 225, "list")); L.c(L.n-1,0,st,1)
L.c(L.obj(700, 260, "r fc_paths_append"),0,app)
L.c(L.obj(700, 300, "r fc_paths_reload"),0,st)

I = Canvas(700, 360, name="info")
mo_ = I.obj(10, 40, "moses 0"); I.c(I.obj(10, 15, "r fc_select"),0,mo_)
tff = I.obj(60, 65, "t f f f"); I.c(mo_,1,tff)
I.c(tff,2,I.obj(500, 90, "makefilename %d")); I.c(I.n-1,0,I.msg(500, 115, "getpoint $1 fc_plot_sel")); I.c(I.n-1,0,I.obj(500, 140, "s fc_descr_m"))
I.c(tff,1,I.obj(200, 90, "expr fc_seg_file[$f1]")); I.c(I.n-1,0,I.obj(200, 115, "text get fc_files"))
ls = I.c(I.n-1,0,I.obj(200, 140, "list split 1"))
I.c(ls,1,I.obj(330, 165, "unpack f f f f")); up = I.n-1
I.c(up,0,I.obj(330, 190, "v fci_sr")); I.c(up,2,I.obj(420, 190, "v fci_fstart"))
I.c(ls,0,I.obj(200, 165, "file splitname")); I.c(I.n-1,0,I.obj(200, 190, "list split 1")); I.c(I.n-1,1,I.obj(200, 215, "s fc_info_file")); fn_ = I.n-2
I.c(fn_,1,I.obj(330, 240, "list prepend selinfo")); I.c(I.n-1,0,I.obj(330, 265, "list trim")); I.c(I.n-1,0,I.obj(330, 290, "s fc_plot_m"))
ex = I.c(tff,0,I.obj(10, 250, "expr $f1; (fc_seg_start[$f1]-fci_fstart)*1000/fci_sr; (fc_seg_end[$f1]-fc_seg_start[$f1])*1000/fci_sr"))
for k,nm in enumerate(["fc_info_index","fc_info_start","fc_info_dur"]):
    I.c(ex,k,I.obj(10+k*150, 280, f"s {nm}"))

P = Canvas(760, 360, name="plot-control")
P.text(10, 330, "[flucart.plot] listens on fc_plot_m and sends the mouse position to fc_xy_in")
spm = P.obj(10, 300, "s fc_plot_m")
for i,(r,msg_) in enumerate([("fc_xcol","xcol $1"),("fc_ycol","ycol $1"),("fc_ccol","ccol $1"),("fc_scol","scol $1"),
                              ("fc_clickmode","clickmode $1"),("fc_radius","radius $1"),("fc_select","select $1"),("fc_view","view $1")]):
    P.c(P.obj(10+i*90, 20, f"r {r}"),0,P.msg(10+i*90, 50, msg_)); P.c(P.n-1,0,spm)
P.c(P.obj(10, 100, "r fc_analysed"),0,P.obj(10, 125, "v fc_nseg")); P.c(P.n-1,0,P.msg(10, 150, "refresh $1")); P.c(P.n-1,0,spm)
P.c(P.obj(200, 100, "loadbang"),0,P.msg(200, 150, "names " + " ".join(NAMES))); P.c(P.n-1,0,spm)
P.text(10, 190, "descriptor names shown next to the axis number boxes")
for i,r in enumerate(["fc_xcol","fc_ycol","fc_ccol","fc_scol"]):
    xx = 10+i*170
    rr = P.obj(xx, 210, f"r {r}"); mo2 = P.obj(xx, 235, "moses 0"); P.c(rr,0,mo2)
    P.c(mo2,0,P.msg(xx, 260, "symbol off")); off = P.n-1
    P.c(mo2,1,P.msg(xx+50, 260, "get $1 1")); gm = P.n-1
    ls_ = P.obj(xx+50, 285, "list store " + " ".join(NAMES)); P.c(gm,0,ls_)
    snd = P.obj(xx, 310, f"s {r}_name"); P.c(off,0,snd); P.c(ls_,0,snd)

D = Canvas(700, 300, name="defaults")
defaults = dict(fc_segmode=2, fc_chopms=250, fc_onsetthresh=0.5, fc_gateon=-30, fc_gateoff=-40,
    fc_xcol=8, fc_ycol=7, fc_ccol=6, fc_scol=-1, fc_clickmode=0, fc_k=1, fc_radius=0,
    fc_play=0, fc_period=100, fc_trigsel=1, fc_dur=0, fc_durvar=0, fc_att=5, fc_rel=50,
    fc_offset=0, fc_posvar=0, fc_level=0, fc_levelvar=0, fc_resamp=0, fc_resampvar=0,
    fc_fmode=0, fc_ffreq=1000, fc_ffreqvar=0, fc_fq=0.3, fc_fqvar=0)
defaults["fc_vol"] = 0.8
defaults["fc_view"] = 0
D.c(D.obj(10, 10, "loadbang"),0,D.msg(10, 40, "; " + "; ".join(f"{k}_gui {v}" for k,v in defaults.items())))
D.text(10, 250, "x = Centroid, y = PitchConf (periodicity), colour = Pitch: the CataRT defaults")
S = Canvas(1000, 640, name="store")
S.text(10, 10, "save corpus: <name>.flucart (segments) + <name>.flucart.files.txt (sound files) + <name>.flucart.descr.json (fluid.dataset). load corpus: reads the audio back and restores the analysis without recomputing it", 110)
# save
sv = S.obj(10, 60, "savepanel"); S.c(S.obj(10, 40, "r fc_save"),0,sv)
t4s = S.obj(10, 85, "t s s s"); S.c(sv,0,t4s)
S.c(S.obj(120, 40, "r fc_save_to"),0,S.obj(120, 62, "symbol")); S.c(S.n-1,0,t4s)
tsb = S.obj(200, 110, "t s b"); S.c(t4s,1,tsb)
ql = S.obj(200, 330, "qlist")
tbq = S.obj(260, 135, "t b b"); S.c(tsb,1,tbq)
S.c(tbq,1,S.msg(330, 160, "clear")); S.c(S.n-1,0,ql)
vns = S.obj(260, 160, "v fc_nseg"); S.c(tbq,0,vns)
lts, lfs = loop(S, 260, 185); S.c(vns,0,lts)
S.c(lfs,0,S.obj(260, 290, "expr floor(fc_seg_start[$f1]/65536); fmod(fc_seg_start[$f1], 65536); floor(fc_seg_end[$f1]/65536); fmod(fc_seg_end[$f1], 65536); fc_seg_file[$f1]")); es = S.n-1
ps = S.obj(260, 315, "pack f f f f f")
for k in range(5): S.c(es,k,ps,k)
S.text(560, 290, "frames saved as hi lo (frame = hi*65536 + lo): Pd only writes 6 significant digits", 30)
S.c(ps,0,S.obj(450, 315, "list prepend add")); S.c(S.n-1,0,S.obj(450, 340, "list trim")); S.c(S.n-1,0,ql)
S.c(tsb,0,S.msg(200, 360, "write $1.flucart")); S.c(S.n-1,0,ql)
S.c(t4s,2,S.msg(500, 110, "; fc_status symbol saving"))
S.c(t4s,0,S.msg(10, 400, "; fc_files write $1.flucart.files.txt; fc_descr_m write $1.flucart.descr.json; fc_status symbol saved"))
# load
op = S.obj(600, 60, "openpanel"); S.c(S.obj(600, 40, "r fc_loadcorpus"),0,op)
S.obj(800, 90, "text define fc_files_in"); S.obj(800, 115, "text define fc_segs_in")
base = S.obj(600, 470, "symbol")
tl2 = S.obj(600, 85, "t s s"); S.c(op,0,tl2); S.c(tl2,1,base,1)
S.c(S.obj(720, 40, "r fc_load_from"),0,S.obj(720, 62, "symbol")); S.c(S.n-1,0,tl2)
S.text(330, 40, "scripting: fc_save_to <path> / fc_load_from <path.flucart>", 30)
tl3 = S.obj(600, 110, "t b b s"); S.c(tl2,0,tl3)
S.c(tl3,2,S.msg(600, 135, "read $1.files.txt")); S.c(S.n-1,0,S.obj(600, 160, "s fc_files_in"))
S.c(tl3,1,S.msg(700, 185, "; fc_cancel bang; fc_paths_clear bang; fc_status symbol restoring"))
fs_ = S.obj(600, 210, "text size fc_files_in"); S.c(tl3,0,S.obj(600, 185, "t b b")); tb2 = S.n-1
S.c(tb2,1,fs_)
ltl, lfl = loop(S, 600, 235); S.c(fs_,0,ltl)
S.c(lfl,0,S.obj(600, 340, "text get fc_files_in")); S.c(S.n-1,0,S.obj(600, 365, "list split 1"))
S.c(S.n-1,0,S.obj(600, 390, "s fc_paths_append"))
S.c(tb2,0,S.msg(760, 390, "; fc_restoring 1; fc_paths_reload bang"))
# after the audio is back: segments + dataset
ra = S.obj(10, 450, "r fc_restore_audio_done")
tr = S.obj(10, 475, "t b b b"); S.c(ra,0,tr)
S.c(tr,2,S.msg(150, 500, "; fc_seg_start resize 100000; fc_seg_end resize 100000; fc_seg_file resize 100000; fc_descr_m clear; fc_norm_m clear; fc_labels_m clear; fc_busy 1"))
S.c(tr,1,base); tsr = S.obj(600, 495, "t b s"); S.c(base,0,tsr)
S.c(tsr,1,S.msg(700, 520, "read $1")); S.c(S.n-1,0,S.obj(700, 545, "s fc_segs_in"))
sz = S.obj(600, 545, "text size fc_segs_in"); S.c(tsr,0,sz)
tsz = S.obj(600, 570, "t f f"); S.c(sz,0,tsz)
S.c(tsz,1,S.obj(720, 595, "v fc_nseg"))
ltr, lfr = loop(S, 600, 600); S.c(tsz,0,ltr)
tk = S.obj(600, 705, "t f f"); S.c(lfr,0,tk)
up3 = S.obj(600, 760, "expr $f1*65536+$f2; $f3*65536+$f4; $f5")
S.c(tk,0,S.obj(600, 730, "text get fc_segs_in")); S.c(S.n-1,0,up3)
for k,nm in enumerate(["fc_seg_start","fc_seg_end","fc_seg_file"]):
    tw = S.obj(600+k*140, 785, f"tabwrite {nm}"); S.c(up3,k,tw); S.c(tk,1,tw,1)
tj = S.obj(10, 560, "symbol"); S.c(tr,0,tj); S.c(tl2,1,tj,1)
S.c(tj,0,S.msg(10, 600, "; fc_descr_m read $1.descr.json; fcd_finish bang"))
for i,(cv,nm) in enumerate([(L,"load"),(I,"info"),(P,"plot-control"),(D,"defaults"),(S,"store")]):
    E.sub(10+i*120, 260, cv, nm)
E.save(f"{OUT}/flucart.engine.pd")

# ---------------------------------------------------------------- main front panel
m = Canvas(1180, 860, x=40, y=40)
W = 540; X0 = 20; COLS = [X0+10, X0+142, X0+274, X0+406]
m.text(X0, 8, "flucart - CataRT for Pd (an AI port)")
m.text(X0, 30, "An AI-made port of CataRT (catart-mubu-simple by Diemo Schwarz, IRCAM) to plugdata with FluCoMa, ELSE and pdlua. See README.md", 76)

def section(y, h, title):
    m.cnv(X0, y, W, h, label=title, color="#ececec", fs=13, ly=13, lc="#202020")

def nb(col, y, name, label, lo=-1e37, hi=1e37, w=6, dx=0):
    return m.nbx(COLS[col]+dx, y, snd=name, rcv=name+"_gui", label=label, lo=lo, hi=hi, w=w)

y0 = 70
section(y0, 88, "1 corpus")
m.symbolatom(COLS[1], y0+5, 12, rcv="fc_status", pos=0)
m.floatatom(COLS[2]+30, y0+5, 4, rcv="fc_progress", label="%", pos=1)
m.text(COLS[3], y0+3, "wav / aiff")
for col,(s_,l) in zip([0,1,2,3], [("fc_addfolder","add folder"),("fc_addfile","add file"),("fc_demo","demo sounds"),("fc_clear","clear")]):
    m.bng(COLS[col], y0+35, snd=s_, label=l)
m.bng(COLS[0], y0+62, snd="fc_save", label="save corpus...")
m.bng(COLS[1], y0+62, snd="fc_loadcorpus", label="load corpus...")
m.text(COLS[2], y0+59, "save / reload the analysis", 30)

y0 = 168
section(y0, 98, "2 segmentation")
m.hradio(COLS[0], y0+32, 4, snd="fc_segmode", rcv="fc_segmode_gui")
m.text(COLS[0]+66, y0+29, "none / chop / onset / gate")
m.bng(COLS[3], y0+32, snd="fc_reanalyse", label="re-analyse")
nb(0, y0+72, "fc_chopms", "chop ms", 10, 10000)
nb(1, y0+72, "fc_onsetthresh", "onset threshold", 0, 10)
nb(2, y0+72, "fc_gateon", "gate on dB", -100, 0)
nb(3, y0+72, "fc_gateoff", "gate off dB", -100, 0)

y0 = 276
section(y0, 100, "3 timbre space")
m.tgl(COLS[2], y0+8, snd="fc_view", rcv="fc_view_gui", label="robust view (2-98 %)")
for col,(nm,l,lo) in enumerate([("fc_xcol","x axis",0),("fc_ycol","y axis",0),("fc_ccol","colour",-1),("fc_scol","size",-1)]):
    nb(col, y0+40, nm, l, lo, NCOLS-1, 3)
    m.symbolatom(COLS[col]+38, y0+40, 10, rcv=nm+"_name", pos=0)
m.text(COLS[0]-2, y0+60, "  ".join(f"{i} {n}" for i,n in enumerate(NAMES)) + "   (-1 = off)", 74)

y0 = 386
section(y0, 100, "4 selection")
nb(0, y0+40, "fc_k", "k nearest", 1, 50, 4)
nb(1, y0+40, "fc_radius", "radius (0 = off)", 0, 1, 4)
m.tgl(COLS[2], y0+40, snd="fc_clickmode", rcv="fc_clickmode_gui", label="only while clicked")
m.symbolatom(COLS[0], y0+78, 22, rcv="fc_info_file", label="file")
m.floatatom(COLS[2], y0+78, 6, rcv="fc_info_index", label="index")
m.floatatom(COLS[2]+65, y0+78, 7, rcv="fc_info_start", label="start ms")
m.floatatom(COLS[3]+20, y0+78, 6, rcv="fc_info_dur", label="duration ms")

y0 = 496
section(y0, 250, "5 synthesis")
m.tgl(COLS[0], y0+40, snd="fc_play", rcv="fc_play_gui", label="play")
nb(1, y0+40, "fc_period", "period ms", 5, 10000)
m.tgl(COLS[2], y0+40, snd="fc_trigsel", rcv="fc_trigsel_gui", label="trigger on selection")
grid = [[("fc_dur","duration (0 = seg)"),("fc_durvar","± ms"),("fc_att","attack ms"),("fc_rel","release ms")],
        [("fc_offset","offset ms"),("fc_posvar","± ms"),("fc_level","level dB"),("fc_levelvar","± dB")],
        [("fc_resamp","resample cents"),("fc_resampvar","± cents"),None,None]]
for r,row in enumerate(grid):
    for c,it in enumerate(row):
        if it: nb(c, y0+80+r*38, it[0], it[1])
m.hradio(COLS[0], y0+196, 5, snd="fc_fmode", rcv="fc_fmode_gui", label="per-grain filter")
m.text(COLS[0]+82, y0+193, "off / lp / hp / bp / notch")
nb(0, y0+234, "fc_ffreq", "freq Hz", 20, 20000)
nb(1, y0+234, "fc_ffreqvar", "± cents", 0, 4800)
nb(2, y0+234, "fc_fq", "Q 0-1", 0, 1)
nb(3, y0+234, "fc_fqvar", "± Q", 0, 1)

y0 = 756
section(y0, 70, "6 output")
m.obj(X0, y0+26, "flucart.synth~")

m.obj(580, 70, "flucart.plot 580 680 fc_plot fc_plot_m fc_xy_in")
m.text(580, 760, "move the mouse over the plot to select and play. axes / colour / size: section 3", 72)
m.obj(580, 800, "flucart.engine")
m.text(690, 800, "<- all the plumbing (open it to see how it works)")
m.save(f"{OUT}/flucart.pd")
print("main built")
