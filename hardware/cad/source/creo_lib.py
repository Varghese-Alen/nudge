"""Small feature library that drives Creo Parametric 13 through its own Creo.JS engine.
Every call makes a normal, editable Creo feature (sketch, extrude, revolve, round, shell).
Outlines go in as DXF, Creo dimensions them, then the two location dimensions are set exactly.
Needs creo_bridge/server.py running and Creo started with that page as its home page."""
import json, math, os, sys, time, glob
sys.path.insert(0, os.environ.get('NUDGE_BRIDGE', os.path.join(os.path.dirname(__file__), 'creo_bridge')))
from c import run
WD = os.environ['NUDGE_CREO_DIR']
D = '`main_dlg_cur`'
def js(c, to=20):
    r = json.loads(run(c, to))
    if not r.get('ok'): raise RuntimeError(r)
    return r['r']
_tf = None
def trail():
    global _tf
    if _tf is None: _tf = max(glob.glob(os.path.join(WD, 'trail.txt.*')), key=os.path.getmtime)
    with open(_tf, encoding='utf-8', errors='replace') as f: return f.read()
def mac(*a, until=None, w=.25, to=12):
    n = trail().count(until) if until else 0
    js('G.s.RunMacro(%s);return 1' % json.dumps(''.join(x + ';' for x in a)))
    if until:
        t = time.time()
        while trail().count(until) <= n:
            if time.time() - t > to: raise RuntimeError('no %r after %s\n%s' % (until, a, '\n'.join(trail().splitlines()[-12:])))
            time.sleep(.08)
    time.sleep(w)
START, END = '!ODUI session started.', '!ODUI session finished.'
DONE = '~ Activate %s `dashInst0.Done`' % D
INIT = '''G.s=pfcGetCurrentSession(); var s=G.s;
G.sel=function(i){var b=s.CurrentSelectionBuffer;b.Clear();i.forEach(q=>b.AddSelection(pfcCreateModelItemSelection(q,null)));return i.length};
G.m=()=>s.CurrentModel; G.f=i=>G.m().GetFeatureById(i);
G.pl=i=>G.f(i).ListSubItems(pfcModelItemType.ITEM_SURFACE)[0];
G.dims=i=>G.f(i).ListSubItems(pfcModelItemType.ITEM_DIMENSION);
G.p=q=>[q.x,q.y,q.z];
G.live=()=>{var o={};G.m().ListItems(pfcModelItemType.ITEM_SURFACE).forEach(f=>{try{f.ListContours().forEach(c=>c.ListElements().forEach(e=>{o[e.Id]=e}))}catch(x){}});return Object.keys(o).map(k=>o[k])};   // ListItems(EDGE) also returns replaced edges
 return 1'''
class Part:
    def __init__(s, name):
        s.name = name; js(INIT)
        if trail().rfind(START) > trail().rfind(END):        # a failed run left a tool open
            for c in ('~ Activate `UI Message Dialog` `cancel`', '~ Activate `UI Message Dialog` `no`', '~ Command `ProCmdSketQuit`', '~ Activate `UI Message Dialog` `yes`', '~ Activate `Odui_Dlg_00` `stdbtn_2`',
                      '~ Activate %s `dashInst0.Quit`' % D, '~ Activate `UI Message Dialog` `yes`'): mac(c, w=.4)
            js('G.s.ListModels().forEach(m=>{try{if(m.FileName.indexOf("tpl")<0)m.EraseWithDependencies()}catch(x){}});return 1'); time.sleep(.5)
        js('var a=G.s.GetModel("nudge_assembly.asm",pfcModelType.MDL_ASSEMBLY);if(a)a.Erase();return 1'); time.sleep(.3)      # an open assembly locks its parts
        for e in glob.glob(os.path.join(WD, name + '.prt*')): os.remove(e)
        js('''var o=G.s.GetModel("%s.prt",pfcModelType.MDL_PART); if(o){o.EraseWithDependencies()} return 1''' % name)
        js('''var s=G.s;var t=s.GetModel("tpl_part.prt",pfcModelType.MDL_PART)||s.RetrieveModel(pfcModelDescriptor.CreateFromFileName("tpl_part.prt"));
        var m=t.CopyAndRetrieve("%s.prt",null);m.Display();s.GetModelWindow(m).Activate();return 1''' % name); time.sleep(.6)
        for k in range(20):       # first window after a start can take a while to become current
            if js('var m=G.m();return m?m.InstanceName.toLowerCase():""') == name.lower(): break
            js('var m=G.s.GetModel("%s.prt",pfcModelType.MDL_PART);m.Display();G.s.GetModelWindow(m).Activate();return 1' % name); time.sleep(.5)
        else: raise RuntimeError('new part never became current')
        time.sleep(.3)
        s.planes = {'RIGHT': 1, 'TOP': 3, 'FRONT': 5}; s.base = {1: 1, 3: 3, 5: 5}; s.n = 4; s.axes = {}; s.log = []
    def last(s): return js('var f=G.m().ListFeaturesByType(false,null);return f[f.length-1].Id')
    def zaxis(s):
        js('return G.sel([G.pl(1),G.pl(3)])'); time.sleep(.15)
        mac('~ Command `ProCmdDatumAxis`', until=END)
        s.axes['Z'] = s.n; s.n += 1
    def key_axis(s, name, pid, quad, depth, a3, b3):
        """datum axis on one edge of a small key block; a3 and b3 are the ends of that edge in model space.
        The block sits where a later cut or solid swallows it."""
        s.extrude('axis_key_' + name, pid, quad, depth)
        t = json.dumps([a3, b3])
        n = js('var t=%s,d=(p,q)=>Math.hypot(p[0]-q[0],p[1]-q[1],p[2]-q[2]);return G.sel(G.live().filter(e=>{var a=G.p(e.Eval3DData(0).Point),b=G.p(e.Eval3DData(1).Point);return Math.min(d(a,t[0])+d(b,t[1]),d(a,t[1])+d(b,t[0]))<.02}))' % t)
        if n != 1: raise RuntimeError('axis edge: found %d' % n)
        time.sleep(.15); n = trail().count(END); mac('~ Command `ProCmdDatumAxis`', until=START, w=.6)
        if trail().count(END) == n: mac('~ Activate `Odui_Dlg_00` `stdbtn_1`', until=END)
        s.axes[name] = s.n; s.n += 1
    def plane(s, z, base=5):
        """plane parallel to FRONT (base 5) or RIGHT (base 1)"""
        k = ('Z%g' if base == 5 else 'X%g') % z
        if z == 0: return base
        if k in s.planes: return s.planes[k]
        js('return G.sel([G.pl(%d)])' % base); time.sleep(.15)
        mac('~ Command `ProCmdDatumPlane`', until=START)
        mac('~ Update `Odui_Dlg_00` `t1.constr_dim1` `%g`' % abs(z), '~ Activate `Odui_Dlg_00` `t1.constr_dim1`', '~ Activate `Odui_Dlg_00` `stdbtn_1`', until=END)
        i = s.last(); ax = 2 if base == 5 else 0
        at = lambda: js('return G.p(G.pl(%d).GetXYZExtents().get(0))[%d]' % (i, ax))
        if abs(at() - z) > 1e-4:                  # Creo remembers the side of the last plane, so turn it over when needed
            js('var d=G.dims(%d)[0];d.DimValue=-d.DimValue;G.m().Regenerate(null);return 1' % i)
        if abs(at() - z) > 1e-4: raise RuntimeError('plane %s landed at %s' % (k, at()))
        s.planes[k] = i; s.base[i] = base; s.n += 1; return i
    def sketch(s, pid, ents, tol=.02):
        """ents: ('L',x1,y1,x2,y2) ('C',x,y,r) ('A',cx,cy,r,a0,a1) in sketch axes. RIGHT plane: u=-Y, v=-Z."""
        from dxf_out import dxf; dxf(os.path.join(WD, 'sk.dxf'), ents)
        js('return G.sel([G.pl(%d)])' % pid); time.sleep(.15)
        mac('~ Command `ProCmdDatumSketCurve`', until='!Command ProCmdEditOneByOne', w=.3)
        mac('~ Command `ProCmdViewRefit`', w=.3)      # keep the zoom sane, or the paste lands so far away that the solver fails
        mac('~ Command `ProCmdSketImport`', '~ Update `file_open` `Inputname` `sk.dxf`', '~ Activate `file_open` `Inputname`', until='@ sketcher_paste_dragging')
        mac('~ LButtonArm %s `proe_win` 9 600 350 0 1 1584 745 1920 1080 1100' % D, '~ LButtonDisarm %s `proe_win` 9 600 350 0 256 1584 745 1920 1080 1200' % D, until='@ sel view 0')
        mac('~ Update %s `maindashInst0.ScaleInput` `1`' % D, '~ Activate %s `maindashInst0.ScaleInput`' % D, '~ Activate %s `dashInst0.DonePushDB`' % D, until='`dashInst0.DonePushDB`', w=.3)
        mac('~ Command `ProCmdSketDone`', until=END, w=.3)
        i = s.last(); s.n += 1; s.locate(i, pid, ents, tol); return i
    def geom(s, i):
        return js('''return {c:G.f(%d).ListSubItems(pfcModelItemType.ITEM_CURVE).map(c=>{var r=[];for(var t of [0,.25,.5,.75,1]){try{r.push(G.p(c.Eval3DData(t).Point))}catch(e){}}return r}),d:G.dims(%d).map(d=>[d.Id,d.DimValue])}''' % (i, i))
    def uv(s, pid, p): pid = s.base[pid]; return (-p[1], -p[2]) if pid == 1 else (p[0], -p[2]) if pid == 3 else (p[0], p[1])
    def locate(s, i, pid, ents, tol):
        from dxf_out import box
        def bb():
            g = s.geom(i); P, CC = [], []
            for c in g['c']:
                if math.dist(c[0], c[4]) < 1e-6 and any(e is not c and math.dist(c[0], e[k]) < 1e-5 for e in g['c'] for k in (0, 4)): continue   # whole loop listed as one curve
                q, m = arc_points([s.uv(pid, p) for p in c]); P += q; CC += m
            s.cc = CC
            return g, (min(p[0] for p in P), min(p[1] for p in P), max(p[0] for p in P), max(p[1] for p in P)), P
        want = box(ents)
        for k in range(3):
            g, b, P = bb(); dx, dy = want[0] - b[0], want[1] - b[1]
            if s.base[pid] == 5:
                z = [float(k[1:]) for k, v in s.planes.items() if v == pid and k[0] == 'Z'] or [0.]
                if abs(g['c'][0][0][2] - z[0]) > 1e-6: raise RuntimeError('plane is at %s, not %s' % (g['c'][0][0][2], z[0]))
            if abs(want[2]-want[0]-(b[2]-b[0])) > .1 or abs(want[3]-want[1]-(b[3]-b[1])) > .1:
                raise RuntimeError('size changed: want %s got %s dims %s' % (want, b, g['d']))
            if abs(dx) < tol and abs(dy) < tol: return
            cand = [(p[0], 0) for p in P] + [(p[1], 1) for p in P] + [(c, a) for m in s.cc for a, c in enumerate(m)]
            for di, v in g['d']:
                hit = {a for c, a in cand if abs(abs(c) - v) < 1e-5 and v > 1e-6}
                if len(hit) != 1: continue
                a = hit.pop(); c = [c for c, q in cand if q == a and abs(abs(c) - v) < 1e-5][0]
                nv = (c + (dx, dy)[a]) * (1 if c > 0 else -1)
                if abs(nv - v) < 1e-6: continue
                js('G.dims(%d).filter(d=>d.Id==%d)[0].DimValue=%r;return 1' % (i, di, nv))
            js('G.m().Regenerate(null);return 1')
        g, b, P = bb(); raise RuntimeError('not placed: want %s got %s dims %s' % (want, b, g['d']))
    def _finish(s, tag, dims, sk=False):
        i = s.last(); s.n += 3 if sk else 1          # tree rows: a sketch and its extrude take four numbers together
        if dims: js('var v=%s;var d=G.dims(%d);for(var k in v){d.filter(q=>Math.abs(q.DimValue-k)<1e-4).forEach(q=>{q.DimValue=v[k]})}G.m().Regenerate(null);return 1' % (json.dumps(dims), i))
        try: js('G.f(%d).SetName(%s);return 1' % (i, json.dumps(tag.upper())))
        except RuntimeError: pass
        st = js('return String(G.f(%d).Status)' % i); s.log.append((tag, i, st))
        if st != 'FEAT_ACTIVE': raise RuntimeError('%s is %s' % (tag, st))
        return i
    def extrude(s, tag, pid, ents, depth, cut=False, sym=False, flip=False, taper=None):
        if taper and flip: taper = -taper          # Creo widens on a positive angle when the direction is flipped
        k = s.sketch(pid, ents); js('return G.sel([G.f(%d)])' % k); time.sleep(.15)
        mac('~ Command `ProCmdFtExtrude`', until=START, w=.3)
        if len(s.log): mac('~ Activate %s `maindashInst0.remove_material_cb` %d' % (D, cut))
        if sym: mac('~ Activate %s `maindashInst0.Symmetric` 1' % D)
        if flip: mac('~ Activate %s `maindashInst0.flip_pb`' % D)
        if taper: mac('~ Activate %s `chkbn.extrev_2_options.0` 1' % D, '~ Activate `extrev_2_options.0.0` `PH.draft_cb` 1', '~ Update `extrev_2_options.0.0` `PH.draft_ip` `%g`' % math.copysign(.0213, taper), '~ Activate `extrev_2_options.0.0` `PH.draft_ip`')
        mac(DONE, until=END); i = s._finish(tag, None, True)
        # Creo numbers the depth dimension first, before the copied sketch dimensions
        js('var d=G.dims(%d).slice().sort((a,b)=>Number(a.Symbol.slice(1))-Number(b.Symbol.slice(1)))[0];d.DimValue=%r;G.m().Regenerate(null);return 1' % (i, float(depth)))
        if taper:      # start with a shallow taper, or the default depth closes the cone and Creo fails
            n = js('var d=G.dims(%d).filter(q=>Math.abs(Math.abs(q.DimValue)-0.0213)<1e-6);d.forEach(q=>{q.DimValue=q.DimValue>0?%r:-%r});G.m().Regenerate(null);return d.length' % (i, abs(taper), abs(taper)))      # Creo may store a negative angle as a positive one on the other side
            if n != 1: raise RuntimeError('taper dimension not found')
        return i
    def many(s, tag, pid, loops, depth, per=8, **k):
        """several separate shapes, a few per sketch. If Creo's sketch solver gives up on a group, split it and go on."""
        for i in range(0, len(loops), per):
            g = loops[i:i+per]
            try: s.extrude('%s_%d' % (tag, i + 1), pid, sum(g, []), depth, **k)
            except RuntimeError:
                if len(g) == 1 or 'solve failed' not in trail()[-1500:]: raise
                for c in ('~ Activate `UI Message Dialog` `no`', '~ Command `ProCmdSketQuit`', '~ Activate `UI Message Dialog` `yes`'): mac(c, w=.4)
                s.many('%s_%d' % (tag, i + 1), pid, g, depth, per=(len(g) + 1)//2, **k)
    def revolve(s, tag, pid, ents, axis='Z', cut=False):
        k = s.sketch(pid, ents); js('return G.sel([G.f(%d)])' % k); time.sleep(.15)
        mac('~ Command `ProCmdFtRevolve`', until=START, w=.3)
        mac('~ Select %s `PHTLeft.AssyTree` 1 `T3 %d`' % (D, s.axes[axis]), w=.3)
        if len(s.log): mac('~ Activate %s `maindashInst0.remove_material_cb` %d' % (D, cut))
        mac(DONE, until=END); return s._finish(tag, None, True)
    def edges(s, cond):
        """select edges by a JS condition on a (start), b (middle), c (end): arrays [x,y,z]"""
        return js('''return G.sel(G.live().filter(q=>{var a=G.p(q.Eval3DData(0).Point),b=G.p(q.Eval3DData(.5).Point),c=G.p(q.Eval3DData(1).Point);return %s}))''' % cond)
    def round(s, tag, cond, r):
        n = s.edges(cond)
        if not n: raise RuntimeError('no edges for ' + tag)
        time.sleep(.15); mac('~ Command `ProCmdRound`', until=START); mac(DONE, until=END); i = s._finish(tag, None)
        js('G.dims(%d).forEach(d=>{d.DimValue=%g});G.m().Regenerate(null);return 1' % (i, r)); return n
    def shell(s, tag, cond, t):
        """hollow the part; cond picks the open faces, p = a point on the face, n = its normal"""
        n = js("""return G.sel(G.m().ListItems(pfcModelItemType.ITEM_SURFACE).filter(q=>{try{var e=q.Eval3DData(q.EvalParameters(q.ListContours()[0].ListElements()[0].Eval3DData(.5).Point));var p=G.p(e.Point),n=G.p(e.Normal);return %s}catch(x){return false}}))""" % cond)
        if not n: raise RuntimeError('no faces for ' + tag)
        time.sleep(.15); mac('~ Command `ProCmdShell`', until=START); mac(DONE, until=END); i = s._finish(tag, None)
        js('G.dims(%d).forEach(d=>{d.DimValue=%g});G.m().Regenerate(null);return 1' % (i, t)); return n
    def info(s):
        return js('''var m=G.m();var q=m.GetMassPropertyWithDensity(null,pfcMPDensityUse.MP_DENSITY_USE_ALWAYS,1);var o=m.GeomOutline;return {vol:q.Volume,cg:G.p(q.GravityCenter),lo:G.p(o.get(0)),hi:G.p(o.get(1)),bad:m.ListFailedFeatures().length,n:m.ListFeaturesByType(false,null).length}''')
    def save(s): js('G.m().Save();return 1')
    def export(s, out):
        """native Creo file and STEP go to the project folder"""
        import shutil
        for e in glob.glob(os.path.join(WD, s.name + '.stp*')): os.remove(e)
        js('G.m().Export("%s.stp",pfcSTEP3DExportInstructions.Create(pfcAssemblyConfiguration.EXPORT_ASM_SINGLE_FILE,pfcGeometryFlags.Create()));return 1' % s.name, 40)
        f = glob.glob(os.path.join(WD, s.name + '.stp*'))[0]; shutil.copy(f, os.path.join(out, 'step', s.name + '.stp'))
        n = max(glob.glob(os.path.join(WD, s.name + '.prt.*')), key=lambda q: int(q.rsplit('.', 1)[1])); shutil.copy(n, os.path.join(out, 'creo', s.name + '.prt'))
def arc_points(q):
    """sampled curve -> its points plus the extreme points of the arc, and the arc centre (none for a line)"""
    full = math.dist(q[0], q[4]) < 1e-6          # closed circle in one piece
    (x1, y1), (x2, y2), (x3, y3) = (q[0], q[1], q[3]) if full else (q[0], q[2], q[4])
    L = math.hypot(x3-x1, y3-y1)
    h = abs((x2-x1)*(y3-y1) - (y2-y1)*(x3-x1)) / max(L, 1e-9)
    if h < 1e-4 and L > 1e-6: return list(q), []
    # shift to the first point for accuracy
    ax, ay, bx, by = x2-x1, y2-y1, x3-x1, y3-y1; d = 2*(ax*by - ay*bx)
    ux = (by*(ax*ax+ay*ay) - ay*(bx*bx+by*by))/d; uy = (ax*(bx*bx+by*by) - bx*(ax*ax+ay*ay))/d
    cx, cy, r = x1+ux, y1+uy, math.hypot(ux, uy); A = lambda p: math.degrees(math.atan2(p[1]-cy, p[0]-cx)) % 360
    if any(abs(math.dist(p, (cx, cy)) - r) > 1e-3 for p in q): return list(q), []      # Creo also lists the whole loop as one curve
    a0, am, a1 = A(q[0]), A(q[2]), A(q[4]); inside = lambda a: (a-a0) % 360 <= (a1-a0) % 360
    if not inside(am): a0, a1 = a1, a0
    return list(q) + [(cx + r*math.cos(math.radians(k)), cy + r*math.sin(math.radians(k))) for k in (0, 90, 180, 270) if full or (k-a0) % 360 <= (a1-a0) % 360], [(cx, cy)]
