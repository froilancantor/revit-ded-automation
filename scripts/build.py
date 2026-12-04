# -*- coding: utf-8 -*-
# Builds the 20-sheet DED set for the walk-in tunnel model.
import math, traceback, sys, os, importlib
from pyrevit.api import DB
import dedlib, dedtb, dedtext
for m in (dedlib, dedtb, dedtext):
    importlib.reload(m)
from dedlib import *
from dedtext import *

LOGS = []
ERR = []
MAP_PNG = os.path.abspath(os.path.join(os.path.dirname(dedlib.__file__), '..', 'location_map.png'))
DATE = '12/04/2026'
PREPARED = 'Froilan Roi DG. Cantor'

SHEETS = [
    ('A000', 'COVER SHEET'),
    ('A101', 'PERSPECTIVE VIEW, PROJECT DETAILS & TABLE OF CONTENTS'),
    ('A102', 'LOCATION MAP & SITE DEVELOPMENT PLAN'),
    ('A103', 'FLOOR PLAN'),
    ('A104', 'FRONT ELEVATION'),
    ('A105', 'FRONT FRAMING DETAILS'),
    ('A106', 'REAR ELEVATION'),
    ('A107', 'REAR FRAMING DETAILS'),
    ('A108', 'RIGHT SIDE ELEVATION'),
    ('A109', 'RIGHT SIDE FRAMING DETAILS'),
    ('A110', 'LEFT SIDE ELEVATION'),
    ('A111', 'LEFT SIDE FRAMING DETAILS'),
    ('A112', 'CROSS SECTION "H" DETAILS'),
    ('A113', '1 1/4" \u00d8 G.I. ROUND PIPE ARCH DETAILS'),
    ('A114', 'DOOR SCHEDULE & DETAILS'),
    ('A115', 'GUTTER & GUTTER FRAME DETAILS'),
    ('A116', 'BILLBOARD & PROJECT MARKER'),
    ('S117', 'FOUNDATION PLAN & PEDESTAL LAYOUT PLAN'),
    ('S118', 'FOUNDATION DETAILS'),
    ('A119', 'GENERAL NOTES'),
]
NUMS = [s[0] for s in SHEETS]
c = None


def tx(name):
    t = DB.Transaction(doc, name)
    t.Start()
    return t


def step(name):
    def deco(fn):
        def run(*a, **k):
            t = tx(name)
            try:
                r = fn(*a, **k)
                t.Commit()
                LOGS.append('ok  ' + name)
                return r
            except Exception:
                ERR.append(name + ': ' + traceback.format_exc()[-1500:])
                if t.HasStarted() and not t.HasEnded():
                    t.RollBack()
        return run
    return deco


def el(i):
    return doc.GetElement(DB.ElementId(i))


def view_by_name(n):
    for v in DB.FilteredElementCollector(doc).OfClass(DB.View):
        if not v.IsTemplate and v.Name == n:
            return v


def dup(v, name, detailing=True):
    nid = v.Duplicate(DB.ViewDuplicateOption.WithDetailing if detailing else DB.ViewDuplicateOption.Duplicate)
    nv = doc.GetElement(nid)
    nv.Name = name
    return nv


def hide_cats(v, cats):
    for cn in cats:
        cid = DB.ElementId(getattr(DB.BuiltInCategory, cn))
        try:
            if v.CanCategoryBeHidden(cid):
                v.SetCategoryHidden(cid, True)
        except Exception:
            pass


def setup(v, scale, hlr=True):
    v.Scale = scale
    v.DetailLevel = DB.ViewDetailLevel.Fine
    if hlr:
        v.DisplayStyle = DB.DisplayStyle.HLR
    try:
        v.get_Parameter(DB.BuiltInParameter.VIEWER_ANNOTATION_CROP_ACTIVE).Set(0)
    except Exception:
        pass


def lvl(name):
    return [l for l in DB.FilteredElementCollector(doc).OfClass(DB.Level) if l.Name == name][0]


def grid(name):
    return [g for g in DB.FilteredElementCollector(doc).OfClass(DB.Grid) if g.Name == name][0]


X = DB.XYZ.BasisX
Y = DB.XYZ.BasisY
Z = DB.XYZ.BasisZ
GX = ['1', '2', '3', '4', '5', '6', '7']
GY = list('ABCDEFGHIJKLMNO')
FILM, NET, DOORS, MARKER, FRAME, PEDS, BEDS, GRASS = 313517, 313518, 313519, 313520, 313513, 313514, 313515, 313516

# elevation helpers: u measured from the left edge of each elevation
SIDES = {
    'S': dict(L=36000.0, P=lambda u, z: P(u, 0, z), grids=GX),
    'N': dict(L=36000.0, P=lambda u, z: P(36000 - u, 28000, z), grids=list(reversed(GX))),
    'E': dict(L=28000.0, P=lambda u, z: P(36000, u, z), grids=GY),
    'W': dict(L=28000.0, P=lambda u, z: P(0, 28000 - u, z), grids=list(reversed(GY))),
}


def along(side):
    return {'S': X, 'N': X.Negate(), 'E': Y, 'W': Y.Negate()}[side]


# ---------------------------------------------------------------- cleanup
@step('Cleanup previous DED output')
def cleanup():
    for s in list(DB.FilteredElementCollector(doc).OfClass(DB.ViewSheet)):
        if s.SheetNumber in ('A100', 'A101', 'A102', 'A103') and s.Name.startswith('DED '):
            s.SheetNumber = 'OLD-' + s.SheetNumber
            s.get_Parameter(DB.BuiltInParameter.SHEET_SCHEDULED).Set(0)
    for s in list(DB.FilteredElementCollector(doc).OfClass(DB.ViewSheet)):
        if s.SheetNumber in NUMS:
            doc.Delete(s.Id)
    dels = [v.Id for v in DB.FilteredElementCollector(doc).OfClass(DB.View) if not v.IsTemplate and v.Name.startswith('DED - ')]
    for i in dels:
        if doc.GetElement(i) is not None:
            try:
                doc.Delete(i)
            except Exception:
                pass
    for it in list(DB.FilteredElementCollector(doc).OfClass(DB.ImageType)):
        if nm(it).lower().startswith('location_map'):
            doc.Delete(it.Id)
    ren = {'Level 0': 'NGL', 'Tunnel CL +2100': 'CL', 'Tunnel RL +3000': 'RL', 'Tunnel BOF -900': 'BOF'}
    for l in DB.FilteredElementCollector(doc).OfClass(DB.Level):
        if l.Name in ren:
            l.Name = ren[l.Name]
    m = [x for x in DB.FilteredElementCollector(doc).OfClass(DB.Material) if nm(x) == 'Tunnel - Pedestal Concrete'][0]
    m.CutForegroundPatternId = DB.ElementId(442)
    m.CutForegroundPatternColor = DB.Color(110, 110, 110)


# ---------------------------------------------------------------- sheets + title strip
SH = {}


@step('Create sheets')
def make_sheets(tbs):
    total = len(SHEETS)
    for i, (num, name) in enumerate(SHEETS):
        tb = tbs['cover'] if num == 'A000' else tbs['main']
        s = DB.ViewSheet.Create(doc, tb.Id)
        s.SheetNumber = num
        s.Name = name
        SH[num] = s
        s.get_Parameter(DB.BuiltInParameter.SHEET_CHECKED_BY).Set('%02d' % (i + 1))
        if num == 'A000':
            continue
        s_text(c, s, 156.2, 34.5, name, 2.2, True, 'L', width=47)
        s_text(c, s, 400.0, 34.0, num, 6.0, True, 'C')
        s_text(c, s, 400.0, 19.5, '%d OF %d' % (i + 1, total), 2.2, False, 'C')
        s_text(c, s, 418.5, 8.0, 'DATE: ' + DATE, 1.5, False, 'L', rot=math.pi / 2)


def scale_text(num, txt):
    s = SH[num]
    s_text(c, s, 395.5, 10.8, txt, 1.6, False, 'L')


def vp_type():
    best = None
    for t in DB.FilteredElementCollector(doc).OfClass(DB.ElementType):
        try:
            if t.FamilyName == 'Viewport':
                if best is None or 'Title w Line' in nm(t):
                    best = t
        except Exception:
            pass
    return best.Id if best else None


VPT = None


def put(num, view, cx, cy, title, n=1):
    vp = place(c, SH[num], view, cx, cy, title, n, VPT)
    return vp


# ---------------------------------------------------------------- views
V = {}


@step('Create model views')
def make_views():
    fp = view_by_name('Tunnel - Floor Plan')
    # floor plan
    v = dup(fp, 'DED - Floor Plan'); setup(v, 200)
    hide_cats(v, ['OST_Elev', 'OST_Sections', 'OST_Callouts'])
    set_crop(v, P(-8800, -5200), P(38800, 31800)); V['plan'] = v
    v = dup(fp, 'DED - Gutter System Plan'); setup(v, 250)
    hide_cats(v, ['OST_Elev', 'OST_Sections', 'OST_Callouts'])
    set_crop(v, P(-8500, -3800), P(38500, 31800)); V['gutterplan'] = v
    site = view_by_name('Site')
    v = dup(site, 'DED - Site Development Plan'); setup(v, 400)
    hide_cats(v, ['OST_Elev', 'OST_Sections', 'OST_Callouts', 'OST_Grids'])
    v.HideElements(ids([el(FILM), el(NET)]))
    set_crop(v, P(-6500, -6000), P(42500, 34000)); V['site'] = v
    # foundation plan
    vft = DB.ElementId(86222)
    v = DB.ViewPlan.Create(doc, vft, lvl('NGL').Id)
    v.Name = 'DED - Foundation & Pedestal Layout Plan'
    vr = v.GetViewRange()
    vr.SetOffset(DB.PlanViewPlane.TopClipPlane, mm(0)); vr.SetOffset(DB.PlanViewPlane.CutPlane, mm(-450))
    vr.SetOffset(DB.PlanViewPlane.BottomClipPlane, mm(-1000)); vr.SetOffset(DB.PlanViewPlane.ViewDepthPlane, mm(-1000))
    v.SetViewRange(vr)
    setup(v, 200)
    hide_cats(v, ['OST_Elev', 'OST_Sections'])
    v.HideElements(ids([el(BEDS), el(GRASS), el(FILM), el(NET), el(DOORS), el(MARKER)]))
    set_crop(v, P(-8800, -4600), P(38800, 31800)); V['found'] = v
    # elevations
    L1 = lvl('Level 1')
    for key, src, name in (('S', 'South', 'Front'), ('N', 'North', 'Rear'), ('E', 'East', 'Right Side'), ('W', 'West', 'Left Side')):
        base = view_by_name(src)
        sd = SIDES[key]
        sc = 125 if key in 'SN' else 100
        for kind in ('Elevation', 'Framing'):
            v = dup(base, 'DED - %s %s' % (name, kind)); setup(v, sc)
            hide_cats(v, ['OST_Sections', 'OST_Elev', 'OST_Callouts'])
            hid = [L1, lvl('BOF')]
            if kind == 'Framing':
                hid += [el(FILM), el(NET)]
            v.HideElements(ids(hid))
            set_crop(v, sd['P'](-4600, -1500), sd['P'](sd['L'] + 2600, 4700))
            V[key + kind[0]] = v
        if key in 'SW':
            v = dup(base, 'DED - zz %s callout parent' % name); setup(v, 100)
            v.HideElements(ids([L1]))
            V[key + 'P'] = v
    # 3D
    p3 = view_by_name('Tunnel - Presentation 3D')
    for k, nmn in (('3dA', 'DED - Perspective'), ('3dC', 'DED - Cover Perspective')):
        nid = p3.Duplicate(DB.ViewDuplicateOption.Duplicate)
        v = doc.GetElement(nid); v.Name = nmn
        V[k] = v
    v = dup(view_by_name('South'), 'DED - Front View (Shaded)', False); setup(v, 300, False)
    v.DisplayStyle = DB.DisplayStyle.Realistic
    hide_cats(v, ['OST_Sections', 'OST_Elev', 'OST_Callouts', 'OST_Grids', 'OST_Levels'])
    set_crop(v, P(-1500, 0, -700), P(37500, 0, 3600)); V['front3'] = v


def section(name, origin, right, umin, umax, vmin, vmax, depth, scale):
    up = Z
    bz = right.CrossProduct(up)
    tr = DB.Transform.Identity
    tr.Origin = origin; tr.BasisX = right; tr.BasisY = up; tr.BasisZ = bz
    bb = DB.BoundingBoxXYZ()
    bb.Transform = tr
    bb.Min = DB.XYZ(mm(umin), mm(vmin), -mm(depth))
    bb.Max = DB.XYZ(mm(umax), mm(vmax), 0)
    v = DB.ViewSection.CreateSection(doc, DB.ElementId(86224), bb)
    v.Name = name
    setup(v, scale)
    return v


def callout(parent, name, p1, p2, scale):
    v = DB.ViewSection.CreateCallout(doc, parent.Id, DB.ElementId(86225), onplane(parent, p1), onplane(parent, p2))
    v.Name = name
    setup(v, scale)
    return v


@step('Create sections and callouts')
def make_details():
    L1 = lvl('Level 1')
    v = section('DED - Cross Section H', P(0, 14200, 0), X.Negate(), -38600, 4600, -1400, 4300, 250, 125)
    v.HideElements(ids([L1])); hide_cats(v, ['OST_Elev']); V['secH'] = v
    doc.Regenerate()
    V['arch1'] = callout(v, 'DED - Side Arch Detail', P(-900, 13950, 1650), P(6900, 13950, 3350), 50)
    V['arch2'] = callout(v, 'DED - Middle Arch Detail', P(11100, 13950, 1650), P(18900, 13950, 3350), 50)
    v = section('DED - Door Section', P(8550, 0, 0), Y.Negate(), -400, 600, -250, 2300, 200, 20)
    v.HideElements(ids([L1])); V['doorsec'] = v
    v = section('DED - Pedestal Section', P(0, 60, 0), X.Negate(), -2280, -1720, -1150, 650, 120, 10)
    v.HideElements(ids([L1])); V['pedsec'] = v
    doc.Regenerate()
    V['door'] = callout(V['SP'], 'DED - Door Elevation D101', P(7650, 0, -300), P(10350, 0, 2300), 20)
    V['mkF'] = callout(V['SP'], 'DED - Project Marker Front', P(-350, 0, -250), P(2950, 0, 2950), 20)
    V['mkS'] = callout(V['WP'], 'DED - Project Marker Side', P(0, -1900, -250), P(0, -550, 2950), 20)
    V['ped1'] = callout(V['found'], 'DED - Pedestal Plan Detail', P(1790, -210), P(2210, 210), 5)
    for k in ('door', 'mkF', 'mkS', 'arch1', 'arch2'):
        V[k].HideElements(ids([L1])) if L1.CanBeHidden(V[k]) else None
    # drafting views
    vft = [t for t in DB.FilteredElementCollector(doc).OfClass(DB.ViewFamilyType) if t.ViewFamily == DB.ViewFamily.Drafting][0]
    for k, n, sc in (('gSide', 'DED - Side Gutter Profile', 4), ('gMid', 'DED - Middle Gutter Profile', 3)):
        v = DB.ViewDrafting.Create(doc, vft.Id); v.Name = n; v.Scale = sc; V[k] = v


def _span(v):
    cb = v.CropBox; t = cb.Transform; R = v.RightDirection
    s = [t.OfPoint(DB.XYZ(x, y, 0)).DotProduct(R) for x in (cb.Min.X, cb.Max.X) for y in (cb.Min.Y, cb.Max.Y)]
    return R, min(s), max(s)


def _reline(datum, v, lo_mm, hi_mm, bubble_left=True):
    """Re-extent a datum in view v from crop-left + lo_mm (paper) to crop-right - hi_mm; bubble at one end."""
    R, a, b = _span(v)
    k = v.Scale / 304.8
    cv = list(datum.GetCurvesInView(DB.DatumExtentType.ViewSpecific, v))[0]
    p0 = cv.GetEndPoint(0); p1 = cv.GetEndPoint(1)
    base = p0 - R.Multiply(p0.DotProduct(R))
    L = base + R.Multiply(a + lo_mm * k); Rt = base + R.Multiply(b - hi_mm * k)
    fwd = (p1 - p0).DotProduct(R) > 0
    for e in (DB.DatumEnds.End0, DB.DatumEnds.End1):
        datum.SetDatumExtentType(e, v, DB.DatumExtentType.ViewSpecific)
    datum.SetCurveInView(DB.DatumExtentType.ViewSpecific, v, DB.Line.CreateBound(L, Rt) if fwd else DB.Line.CreateBound(Rt, L))
    left = DB.DatumEnds.End0 if fwd else DB.DatumEnds.End1
    right = DB.DatumEnds.End1 if fwd else DB.DatumEnds.End0
    on, off = (left, right) if bubble_left else (right, left)
    datum.ShowBubbleInView(on, v); datum.HideBubbleInView(off, v)


@step('Arrange level heads and grid bubbles')
def datums():
    bad = []
    for k in ('SE', 'SF', 'NE', 'NF', 'EE', 'EF', 'WE', 'WF', 'secH'):
        v = V[k]
        for n in ('RL', 'CL', 'NGL', 'BOF'):
            try:
                _reline(lvl(n), v, 3.0 if n == 'RL' else 17.0, 3.0)
            except Exception as ex:
                bad.append('%s/%s: %s' % (k, n, ex))
    for k in ('plan', 'found', 'gutterplan'):
        v = V[k]
        for i, g in enumerate(GY):
            try:
                _reline(grid(g), v, 9.0 if i % 2 == 0 else 19.0, 3.0)
            except Exception as ex:
                bad.append('%s/%s: %s' % (k, g, ex))
    return bad


# ---------------------------------------------------------------- annotation per view
def elev_dims(v, side, levels=('NGL', 'CL', 'RL')):
    sd = SIDES[side]
    refs = [DB.Reference(grid(g)) for g in sd['grids']]
    dim_refs(c, v, refs, along(side), sd['P'](0, -900))
    dim_refs(c, v, [refs[0], refs[-1]], along(side), sd['P'](0, -1500 if side in 'SN' else -1400))
    lr = [DB.Reference(lvl(n)) for n in levels]
    dim_refs(c, v, lr, Z, sd['P'](sd['L'] + 1300, 0))
    dim_refs(c, v, [lr[0], lr[-1]], Z, sd['P'](sd['L'] + 2000, 0))


@step('Annotate floor plan')
def ann_plan():
    v = V['plan']
    refs = [DB.Reference(grid(g)) for g in GX]
    dim_refs(c, v, refs, X, P(0, -3300)); dim_refs(c, v, [refs[0], refs[-1]], X, P(0, -4500))
    dim_pts(c, v, [P(0, 0), P(0, 2000), P(0, 27000), P(0, 28000)], Y, P(-2900, 0))
    dim_pts(c, v, [P(0, 0), P(0, 28000)], Y, P(-4100, 0))
    for i in range(6):
        v_text(c, v, P(3000 + 6000 * i, 14700), 'BAY %d' % (i + 1), 2.5, bold=True, align='C')
    v_text(c, v, P(18000, 1350), 'FRONT SERVICE CORRIDOR', 1.8, align='C')
    v_text(c, v, P(18000, 27900), 'REAR PATH', 1.8, align='C')
    for d, x in (('D101', 9000), ('D102', 27000)):
        o = DB.TextNoteOptions(c.tt(2.0, False, True).Id); o.HorizontalAlignment = DB.HorizontalTextAlignment.Center
        DB.TextNote.Create(doc, v.Id, P(x, -1200, 0), d, o)
    notes = [
        ('20 RAISED SOIL BEDS PER UNIT, EACH 1,000 MM (W) x 25,000 MM (L)', P(35190, 22000), 26500),
        ('760 MM WORKING PATH BETWEEN BEDS', P(33810, 18000), 21500),
        ('750 MM SIDE PATH, BED TO SIDEWALL', P(35600, 12000), 17000),
        ('1.0 M REAR PATH, BED TO REAR WALL', P(31000, 27500), 30500),
        ('2.0 M FRONT CORRIDOR WITH SLIDING DOORS D101 & D102 (SEE A114)', P(33000, 1000), 6500),
    ]
    for t, a, y in notes:
        v_text(c, v, P(40200, y), t, 1.8, width=62, leader=a)


@step('Annotate elevations')
def ann_elev():
    for side in 'SNEW':
        sd = SIDES[side]; L = sd['L']; Pp = sd['P']
        for kind in 'EF':
            v = V[side + kind]
            elev_dims(v, side)
            if kind == 'E':
                v_text(c, v, Pp(L * 0.08, 8200 if side in 'SN' else 7200),
                       '200-MICRON UV-STABILIZED PE FILM CLADDING, FIXED TO FRAME WITH ALUMINUM C-CHANNELS & PVC-COATED WIGGLE WIRES (ALL BAYS)',
                       1.8, width=85, leader=Pp(L * 0.42, 2750))
                v_text(c, v, Pp(L * 0.02, -2600),
                       '32-MESH UV-TREATED INSECT NET FIXED TO INTERMEDIATE & BOTTOM RAILS, BOTTOM HEM BURIED 100 MM BELOW NGL',
                       1.8, width=80, leader=Pp(L * 0.12, 900))
                if side == 'S':
                    v_text(c, v, Pp(L * 0.55, -2600), 'D101 / D102: 1,800 x 2,000 MM SLIDING DOORS WITH INSECT NET @ BAYS 2-3 & 5-6 (SEE A114)',
                           1.8, width=80, leader=Pp(27000, 1100))
                if side in 'EW':
                    v_text(c, v, Pp(L * 0.55, -2600), 'FABRICATED 0.50 MM G.I. SIDE GUTTER ON CONTINUOUS C-CHANNEL & GIRT @ +2100',
                           1.8, width=80, leader=Pp(L * 0.7, 2150))
            else:
                if side in 'SN':
                    items = [
                        ('1" \u00d8 G.I. PIPE (SCH. 20) DIAGONAL X-BRACING, ENDS FLATTENED & BOLTED TO POSTS', Pp(3000, 1050), Pp(-1800, 8400)),
                        ('1 1/4" \u00d8 G.I. PIPE (SCH. 20) HORIZONTAL TIE CHORD / DOOR HEADER @ +2100', Pp(13500, 2100), Pp(9000, 8400)),
                        ('1 1/4" \u00d8 G.I. PIPE (SCH. 20) MECHANICALLY BENT ARCH RAFTER', Pp(21000, 2980), Pp(20000, 8400)),
                    ]
                    low = [
                        ('1 1/4" \u00d8 G.I. PIPE (SCH. 20) BASE SILL / BOTTOM RUNNER TIED TO PEDESTALS', Pp(10500, 30), Pp(1000, -2600)),
                        ('COLUMNS: 1 1/4" \u00d8 G.I. PIPE (SCH. 20) @ GRIDS, EMBEDDED 450 MM MIN. INTO 150 x 150 MM R.C. PEDESTALS W/ SHEAR PIN', Pp(24000, 700), Pp(19000, -2600)),
                    ]
                else:
                    items = [
                        ('LONGITUDINAL PURLINS: 1" \u00d8 G.I. PIPE (SCH. 20), CONTINUOUS', Pp(L * 0.2, 2600), Pp(-1800, 7600)),
                        ('FABRICATED G.I. SIDE GUTTER, 0.50 MM (GA. 26) PLAIN SHEET', Pp(L * 0.45, 2170), Pp(L * 0.3, 7600)),
                        ('1 1/4" \u00d8 G.I. PIPE (SCH. 20) INTERMEDIATE GIRT W/ ALUMINUM C-CHANNEL @ +2100', Pp(L * 0.75, 2080), Pp(L * 0.62, 7600)),
                    ]
                    low = [
                        ('SIDEWALL X-BRACING: 1" \u00d8 G.I. PIPE (SCH. 20), ENDS FLATTENED & THROUGH-BOLTED', Pp(3000, 1050), Pp(1000, -2600)),
                        ('COLUMNS: 1 1/4" \u00d8 G.I. PIPE (SCH. 20) @ 2.0 M O.C., EMBEDDED 450 MM MIN. INTO R.C. PEDESTALS', Pp(L * 0.64, 700), Pp(L * 0.52, -2600)),
                    ]
                for t, a, p in items + low:
                    v_text(c, v, p, t, 1.8, width=62, leader=a)


@step('Annotate cross section')
def ann_sec():
    v = V['secH']
    refs = [DB.Reference(grid(g)) for g in GX]
    sideP = lambda u, z: P(u, 13950, z)
    dim_refs(c, v, refs, X, sideP(0, -1150)); dim_refs(c, v, [refs[0], refs[-1]], X, sideP(0, -1750))
    lr = [DB.Reference(lvl(n)) for n in ('BOF', 'NGL', 'CL', 'RL')]
    dim_refs(c, v, lr, Z, sideP(-1500, 0)); dim_refs(c, v, [lr[1], lr[-1]], Z, sideP(-2200, 0))
    items = [
        ('200-MICRON UV-TREATED PE FILM ON ARCHES, FIXED WITH C-CHANNELS & WIGGLE WIRES (ALL BAYS)', sideP(9000, 2990), sideP(1000, 8600)),
        ('1 1/4" \u00d8 G.I. PIPE (SCH. 20) MECHANICALLY BENT ARCH RAFTERS', sideP(15000, 2990), sideP(11000, 8600)),
        ('FABRICATED G.I. SIDE & VALLEY GUTTERS, 0.50 MM (GA. 26), AT GRIDS 1 TO 7 (SEE A115)', sideP(24000, 2150), sideP(21500, 8600)),
        ('150 x 150 MM R.C. PEDESTALS TO BOF -900 W/ 10 MM \u00d8 SHEAR PIN (SEE S118)', sideP(6000, -500), sideP(1000, -2600)),
        ('COLUMNS: 1 1/4" \u00d8 G.I. PIPE (SCH. 20) @ GRIDS 1 TO 7, EMBEDDED 450 MM MIN.', sideP(24000, 1000), sideP(19000, -2600)),
    ]
    for t, a, p in items:
        v_text(c, v, p, t, 1.8, width=62, leader=a)
    for k, x0 in (('arch1', 0), ('arch2', 12000)):
        av = V[k]
        sp = lambda u, z: P(u, 13950, z)
        n = [
            ('1 1/4" \u00d8 G.I. PIPE (SCH. 20) MECHANICALLY BENT ROOF ARCH RAFTER', sp(x0 + 1300, 2700), sp(x0 - 700, 4300)),
            ('1" \u00d8 G.I. PIPE (SCH. 20) CONTINUOUS PURLINS, CLAMPED / WELDED TO UNDERSIDE OF RAFTERS', sp(x0 + 3000, 2990), sp(x0 + 3600, 4300)),
            ('1 1/4" \u00d8 G.I. PIPE (SCH. 20) TIE CHORD / BOTTOM STRUT W/ DUAL ALUMINUM C-CHANNEL @ +2100', sp(x0 + 4200, 2100), sp(x0 + 800, 1250)),
            ('0.50 MM G.I. %s GUTTER ON SADDLE BRACKETS (SEE A115)' % ('SIDE' if x0 == 0 else 'VALLEY'), sp(x0 + 6000, 2130), sp(x0 + 6600, 1250)),
        ]
        for t, a, p in n:
            v_text(c, av, p, t, 1.8, width=58, leader=a)
        dim_refs(c, av, [DB.Reference(lvl('CL')), DB.Reference(lvl('RL'))], Z, sp(x0 + 6600, 0))
        dim_refs(c, av, [DB.Reference(grid(GX[x0 // 6000])), DB.Reference(grid(GX[x0 // 6000 + 1]))], X, sp(0, 1800))


@step('Annotate door, marker and pedestal details')
def ann_details():
    v = V['door']
    dim_pts(c, v, [P(8100, 0, 0), P(9000, 0, 0), P(9900, 0, 0)], X, P(0, 0, -150))
    dim_pts(c, v, [P(8100, 0, 0), P(9900, 0, 0)], X, P(0, 0, -260))
    dim_pts(c, v, [P(0, 0, 0), P(0, 0, 2000)], Z, P(10150, 0, 0))
    v_text(c, v, P(10500, 0, 2250), '1" x 2" G.I. TUBULAR FRAME, 1.35 MM THK., ALL AROUND', 1.8, width=48, leader=P(9880, 0, 1700))
    v_text(c, v, P(10500, 0, 1650), '32-MESH UV-TREATED INSECT NET INFILL LOCKED WITH ALUMINUM C-CHANNEL & WIGGLE WIRE', 1.8, width=48, leader=P(9450, 0, 1400))
    v_text(c, v, P(10500, 0, 1000), 'MID-RAIL, 1" x 2" G.I. TUBULAR', 1.8, width=48, leader=P(9600, 0, 1010))
    v_text(c, v, P(10500, 0, 550), 'TWO 900 MM SLIDING LEAVES, TOP-HUNG ON ENCLOSED OVERHEAD TRACK WITH ROLLER GUIDES', 1.8, width=48, leader=P(9300, 0, 1985))
    v = V['doorsec']
    dim_pts(c, v, [P(8550, 0, 0), P(8550, 0, 2000)], Z, P(8550, -400, 0))
    dim_pts(c, v, [P(8550, -60, 0), P(8550, -20, 0)], Y, P(8550, 0, 2200))
    v_text(c, v, P(8550, 450, 1500), 'FRAME 1" x 2" G.I. TUBULAR, 1.35 MM THK.', 1.8, width=38, leader=P(8550, -40, 1300), side='R')
    # marker
    v = V['mkF']
    dim_pts(c, v, [P(200, 0, 0), P(2600, 0, 0)], X, P(0, 0, 2870))
    dim_pts(c, v, [P(0, 0, 0), P(0, 0, 1500), P(0, 0, 2700)], Z, P(-180, 0, 0))
    v_text(c, v, P(3050, 0, 2400), '3/4" THK. PHENOLIC BOARD, 1,200 x 2,400 MM (4\' x 8\'), PAINTED / TARPAULIN-FACED', 1.8, width=50, leader=P(1900, 0, 2100))
    v_text(c, v, P(3050, 0, 900), 'POSTS: 2" x 2" COCO LUMBER OR 1 1/4" \u00d8 G.I. PIPE (SCH. 20), 2 PCS', 1.8, width=50, leader=P(2550, 0, 700))
    v_text(c, v, P(3050, 0, 1550), 'HORIZONTAL BOARD SUPPORT @ +1,500', 1.8, width=50, leader=P(2400, 0, 1500))
    v = V['mkS']
    dim_pts(c, v, [P(0, -1490, 0), P(0, -856, 0)], Y, P(0, 0, -150))
    dim_pts(c, v, [P(0, 0, 0), P(0, 0, 1500), P(0, 0, 2700)], Z, P(0, -1750, 0))
    v_text(c, v, P(0, -2100, 2300), 'DIAGONAL BRACE: 2" x 2" COCO LUMBER OR 1 1/4" \u00d8 G.I. PIPE', 1.8, width=32, leader=P(0, -1100, 1300), side='L')
    v_text(c, v, P(0, -2100, 900), 'EMBED POSTS & BRACES 450 MM IN CONCRETE FOOTING', 1.8, width=32, leader=P(0, -1450, 60), side='L')
    # pedestal plan detail
    v = V['ped1']
    dim_pts(c, v, [P(1925, 0), P(2075, 0)], X, P(0, -150))
    dim_pts(c, v, [P(0, -75), P(0, 75)], Y, P(1840, 0))
    v_text(c, v, P(2140, 190), '1 1/4" \u00d8 G.I. PIPE COLUMN, SCH. 20 (EMBEDDED 450 MM MIN.)', 1.6, width=42, leader=P(2016, 10))
    v_text(c, v, P(2140, 60), '150 x 150 MM R.C. PEDESTAL, CLASS "A" CONCRETE', 1.6, width=42, leader=P(2060, -50))
    v = V['pedsec']
    dim_pts(c, v, [P(1925, 0, 0), P(2075, 0, 0)], X, P(0, 0, -1050))
    dim_pts(c, v, [P(0, 0, -450), P(0, 0, 0)], Z, P(2160, 0, 0))
    dim_refs(c, v, [DB.Reference(lvl('BOF')), DB.Reference(lvl('NGL'))], Z, P(1840, 0, 0))
    v_text(c, v, P(2300, 0, 450), '1 1/4" \u00d8 G.I. PIPE COLUMN (SCH. 20), EMBEDDED d = 450 MM MIN.', 1.8, width=45, leader=P(2016, 0, 150))
    v_text(c, v, P(2300, 0, -250), '10 MM \u00d8 DEFORMED BAR SHEAR PIN THROUGH PIPE AT EMBEDDED BASE', 1.8, width=45, leader=P(2000, 0, -420))
    v_text(c, v, P(2300, 0, -700), '150 x 150 MM PEDESTAL, CLASS "A" CONCRETE (f\'c = 20.7 MPa), CAST-IN-PLACE TO BOF -900', 1.8, width=45, leader=P(2050, 0, -700))


@step('Draw gutter profiles')
def gutters():
    v = V['gSide']
    pts = [(-38, 79), (-38, 92), (-25, 92), (0, 0), (100, 0), (100, 112), (137, 149)]
    v_poly(c, v, [P(x, y) for x, y in pts], '<Wide Lines>')
    dim_pts(c, v, [P(0, 0), P(100, 0)], X, P(0, -30))
    dim_pts(c, v, [P(0, 0), P(0, 112)], Y, P(130, 0))
    dim_pts(c, v, [P(0, 0), P(0, 92)], Y, P(-65, 0))
    v_text(c, v, P(150, 190), '0.50 MM THK. G.I. PLAIN SHEET (GA. 26)', 1.8, width=40, leader=P(118, 130))
    v_text(c, v, P(-120, 175), '13 MM RETURN LIP & HEM', 1.6, width=28, leader=P(-34, 92))
    v_text(c, v, P(150, 110), '52 MM FLANGE @ 45\u00b0', 1.6, width=30, leader=P(128, 140))
    v = V['gMid']
    pts = [(-36, 141), (0, 105), (0, 0), (160, 0), (160, 101), (197.5, 138.5)]
    v_poly(c, v, [P(x, y) for x, y in pts], '<Wide Lines>')
    dim_pts(c, v, [P(0, 0), P(160, 0)], X, P(0, -20))
    dim_pts(c, v, [P(0, 0), P(0, 105)], Y, P(-30, 0))
    dim_pts(c, v, [P(0, 0), P(0, 101)], Y, P(185, 0))
    v_text(c, v, P(215, 120), '0.50 MM THK. G.I. PLAIN SHEET (GA. 26)', 1.8, width=40, leader=P(160, 60))
    v_text(c, v, P(215, 160), '51 / 53 MM FLANGES @ 45\u00b0 RESTING ON SADDLE BRACKETS', 1.6, width=40, leader=P(185, 128))
    # gutter plan
    v = V['gutterplan']
    for x in (0, 36000):
        v_line(c, v, P(x, 0), P(x, 28000), '<Wide Lines>')
    for x in (6000, 12000, 18000, 24000, 30000):
        v_line(c, v, P(x, 0), P(x, 28000), '<Wide Lines>')
    for x in (0, 6000, 12000, 18000, 24000, 30000, 36000):
        for y in (0, 28000):
            v_circle(c, v, P(x, y), 200, '<Medium Lines>')
    refs = [DB.Reference(grid(g)) for g in GX]
    dim_refs(c, v, [refs[0], refs[-1]], X, P(0, -3000))
    gr = [DB.Reference(grid(g)) for g in GY]
    dim_refs(c, v, [gr[0], gr[-1]], Y, P(-2400, 0))
    v_text(c, v, P(39200, 20000), 'SIDE GUTTER, 0.50 MM G.I. PLAIN SHEET @ GRIDS 1 & 7', 1.8, width=36, leader=P(36000, 18000))
    v_text(c, v, P(39200, 12000), 'MIDDLE (VALLEY) GUTTER, 0.50 MM G.I. PLAIN SHEET @ GRIDS 2 TO 6', 1.8, width=36, leader=P(30000, 10000))
    v_text(c, v, P(39200, 4000), 'DS: DOWNSPOUT AT BOTH GABLE ENDS; SLOPE 0.5% MIN. FROM MID-LENGTH TO EACH END', 1.8, width=36, leader=P(36000, 0))


@step('Annotate foundation plan')
def ann_found():
    v = V['found']
    refs = [DB.Reference(grid(g)) for g in GX]
    dim_refs(c, v, refs, X, P(0, -3000)); dim_refs(c, v, [refs[0], refs[-1]], X, P(0, -4200))
    gr = [DB.Reference(grid(g)) for g in GY]
    dim_refs(c, v, gr, Y, P(-3000, 0)); dim_refs(c, v, [gr[0], gr[-1]], Y, P(-4200, 0))
    for i in range(6):
        v_text(c, v, P(3000 + 6000 * i, 29700), 'BAY %d' % (i + 1), 2.2, bold=True, align='C')
    cnt = {'P-1': 0, 'P-2': 0}
    e = el(PEDS)
    for o in e.get_Geometry(DB.Options()):
        if not isinstance(o, DB.Solid) or o.Volume <= 0:
            continue
        b = o.GetBoundingBox(); tr = b.Transform
        cpt = tr.OfPoint((b.Min + b.Max) * 0.5)
        x, y = cpt.X * FT, cpt.Y * FT
        per = abs(x) < 10 or abs(x - 36000) < 10 or abs(y) < 10 or abs(y - 28000) < 10
        tag = 'P-1' if per else 'P-2'
        cnt[tag] += 1
        o2 = DB.TextNoteOptions(c.tt(1.4).Id)
        DB.TextNote.Create(doc, v.Id, P(x + 160, y - 120, 0), tag, o2)
    return cnt


PED_COUNT = {}


# ---------------------------------------------------------------- 3D fitting
def fit3d(v, w, h, ext_min, ext_max):
    cb = v.CropBox
    inv = cb.Transform.Inverse
    pts = []
    for x in (ext_min.X, ext_max.X):
        for y in (ext_min.Y, ext_max.Y):
            for z in (ext_min.Z, ext_max.Z):
                pts.append(inv.OfPoint(DB.XYZ(x, y, z)))
    u0 = min(p.X for p in pts); u1 = max(p.X for p in pts)
    v0 = min(p.Y for p in pts); v1 = max(p.Y for p in pts)
    eu = (u1 - u0) * FT; ev = (v1 - v0) * FT
    need = max(eu / w, ev / h)
    sc = [s for s in (50, 75, 100, 125, 150, 200, 250, 300, 400, 500) if s >= need][0]
    nb = DB.BoundingBoxXYZ(); nb.Transform = cb.Transform
    nb.Min = DB.XYZ(u0, v0, cb.Min.Z); nb.Max = DB.XYZ(u1, v1, cb.Max.Z)
    v.CropBoxActive = True; v.CropBoxVisible = False
    v.CropBox = nb
    v.Scale = sc
    return sc


# ---------------------------------------------------------------- sheet composition
def title_mark(sheet, x, y, n, title, scale_txt):
    s_text(c, sheet, x + 4, y + 0.5, title, 5.0, False, 'L', valign='B')
    s_line(c, sheet, x, y - 0.5, x + 4 + len(title) * 3.3, y - 0.5, '<Medium Lines>')
    if scale_txt:
        s_text(c, sheet, x + 4.5, y - 1.5, scale_txt, 2.5)
    ctr = P(x, y - 0.5)
    for a0, a1 in ((0.0, math.pi), (math.pi, 2 * math.pi)):
        arc = DB.Arc.Create(ctr, mm(4.0), a0, a1, X, Y)
        l = doc.Create.NewDetailCurve(sheet, arc); l.LineStyle = c.style('<Medium Lines>')
    s_text(c, sheet, x, y + 1.4, str(n), 3.5, False, 'C')


@step('Compose sheets A000-A103')
def compose_a():
    # cover
    s = SH['A000']
    s_text(c, s, 210, 281, 'DETAILED ENGINEERING DESIGN (DED) PLANS', 4.0, False, 'C')
    s_text(c, s, 210, 272, 'DESIGN & CONSTRUCTION OF ELEVEN (11) UNITS\nWALK-IN TUNNEL', 9.0, True, 'C', width=380)
    s_text(c, s, 210, 241, 'BRGY. LUBLUB & GALINTUJA, ALFONSO CASTA\u00d1EDA, NUEVA VIZCAYA', 4.5, False, 'C', width=380)
    s_line(c, s, 60, 233, 360, 233, '<Wide Lines>')
    sc = fit3d(V['3dC'], 330, 150, P(-2500, -2500, -300), P(38500, 30500, 3200))
    put('A000', V['3dC'], 210, 145, 'PERSPECTIVE VIEW', 1)
    s_line(c, s, 60, 58, 360, 58, '<Wide Lines>')
    s_text(c, s, 210, 52, "PROPONENT:  ALFONSO CASTA\u00d1EDA VEGETABLE GROWERS' ASSOCIATION (ALCAVEGA)", 3.0, True, 'C', width=380)
    s_text(c, s, 210, 44, 'FUNDING SOURCE:  DEPARTMENT OF AGRICULTURE - HIGH VALUE CROPS DEVELOPMENT PROGRAM (HVCDP)', 2.5, False, 'C', width=380)
    s_text(c, s, 210, 37, '11 UNITS x 1,008 SQM = 11,088 SQM  |  DURATION: 180 CALENDAR DAYS', 2.5, False, 'C', width=380)
    s_text(c, s, 210, 24, 'PREPARED BY:  ' + PREPARED.upper() + '          DATE:  DECEMBER 2026', 2.5, False, 'C', width=380)
    # A101
    s = SH['A101']
    put('A101', V['front3'], 95, 262, 'FRONT VIEW', 1)
    fit3d(V['3dA'], 215, 140, P(-2500, -2500, -300), P(38500, 30500, 3200))
    put('A101', V['3dA'], 125, 150, 'PERSPECTIVE VIEW', 2)
    rows = [['NAME', 'DESCRIPTION'],
            ['PROJECT', 'DESIGN & CONSTRUCTION OF ELEVEN (11) UNITS WALK-IN TUNNEL'],
            ['PROPONENT', "ALFONSO CASTA\u00d1EDA VEGETABLE GROWERS' ASSOCIATION"],
            ['FUNDING SOURCE', 'DA - HIGH VALUE CROPS DEVELOPMENT PROGRAM (HVCDP)'],
            ['LOCATION', 'BRGY. LUBLUB & GALINTUJA, ALFONSO CASTA\u00d1EDA, NUEVA VIZCAYA'],
            ['QUANTITY', 'ELEVEN (11) UNITS'],
            ['UNIT SIZE', '36.0 M (6 BAYS x 6.0 M) x 28.0 M, RIDGE +3.00 M'],
            ['AREA PER UNIT', '1,008 SQM'],
            ['TOTAL AREA', '11,088 SQM'],
            ['DURATION', '180 CALENDAR DAYS']]
    s_table(c, s, 238, 287, [38, 136], rows, 4.6, 1.8, True, 'PROJECT DETAILS', 4.0)
    sl = DB.ViewSchedule.CreateSheetList(doc)
    sl.Name = 'DED - Sheet List'
    d = sl.Definition
    for f in d.GetSchedulableFields():
        if f.ParameterId in (DB.ElementId(DB.BuiltInParameter.SHEET_NUMBER), DB.ElementId(DB.BuiltInParameter.SHEET_NAME)):
            pass
    flds = {f.ParameterId.IntegerValue: f for f in d.GetSchedulableFields()}
    fa = d.AddField(flds[int(DB.BuiltInParameter.SHEET_NUMBER)])
    fb = d.AddField(flds[int(DB.BuiltInParameter.SHEET_NAME)])
    fa.ColumnHeading = 'SHEET NO.'; fb.ColumnHeading = 'SHEET NAME'
    fa.GridColumnWidth = mm(24); fb.GridColumnWidth = mm(150)
    fo = d.AddField(flds[int(DB.BuiltInParameter.SHEET_CHECKED_BY)])
    fo.IsHidden = True
    d.AddSortGroupField(DB.ScheduleSortGroupField(fo.FieldId))
    d.ShowGridLines = True
    DB.ScheduleSheetInstance.Create(doc, s.Id, sl.Id, P(238, 220))
    V['sheetlist'] = sl
    # A102
    s = SH['A102']
    if MAP_PNG and os.path.exists(MAP_PNG):
        it = DB.ImageType.Create(doc, DB.ImageTypeOptions(MAP_PNG, False, DB.ImageTypeSource.Import))
        ii = DB.ImageInstance.Create(doc, s, it.Id, DB.ImagePlacementOptions(P(140, 183), DB.BoxPlacement.Center))
        ii.Width = mm(262)
        s_line(c, s, 9, 183 + 81.6, 271, 183 + 81.6); s_line(c, s, 9, 183 - 81.6, 271, 183 - 81.6)
        s_line(c, s, 9, 183 - 81.6, 9, 183 + 81.6); s_line(c, s, 271, 183 - 81.6, 271, 183 + 81.6)
    title_mark(s, 70, 86, 1, 'LOCATION MAP', 'NOT TO SCALE')
    s_text(c, s, 12, 72, 'ELEVEN (11) SITE DEVELOPMENT AREAS (SITE DEV 1 TO 11) ALONG BRGY. LUBLUB AND BRGY. GALINTUJA. '
           'EACH SITE RECEIVES ONE (1) 36 x 28 M WALK-IN TUNNEL. EXACT FOOTPRINT TO BE STAKED ON SITE WITH THE PROJECT ENGINEER.', 2.0, width=255)
    put('A102', V['site'], 345, 220, 'SITE DEV. PLAN (TYPICAL)', 2)
    rows = [['SITE', 'UNITS', 'AREA (SQM)']] + [['SITE DEV %d' % i, '1', '1,008'] for i in range(1, 12)] + [['TOTAL', '11', '11,088']]
    s_table(c, s, 285, 148, [50, 30, 45], rows, 3.9, 1.7, True, 'SITE SCHEDULE', 3.0)
    # A103
    put('A103', V['plan'], 143, 160, 'FLOOR PLAN', 1)
    s_text(c, SH['A103'], 318, 286, FLOOR_DETAILS, 1.9, width=92)
    scale_text('A103', '1 : 200'); scale_text('A101', 'AS INDICATED'); scale_text('A102', 'AS INDICATED')


@step('Compose sheets A104-A113')
def compose_b():
    spec = [('A104', 'SE', 'FRONT ELEVATION', 150), ('A105', 'SF', 'FRONT FRAMING DETAILS', 140),
            ('A106', 'NE', 'REAR ELEVATION', 150), ('A107', 'NF', 'REAR FRAMING DETAILS', 140),
            ('A108', 'EE', 'RIGHT SIDE ELEVATION', 150), ('A109', 'EF', 'RIGHT SIDE FRAMING DETAILS', 140),
            ('A110', 'WE', 'LEFT SIDE ELEVATION', 150), ('A111', 'WF', 'LEFT SIDE FRAMING DETAILS', 140)]
    XC = {'S': 215, 'N': 203, 'E': 215, 'W': 203}
    for num, key, title, cy in spec:
        put(num, V[key], XC[key[0]], cy, title, 1)
        if key[1] == 'F':
            s_text(c, SH[num], 228, 287, ADDITIONAL_NOTES, 1.7, width=183)
        scale_text(num, '1 : %d' % V[key].Scale)
    put('A112', V['secH'], 215, 140, 'CROSS SECTION "H"', 1)
    s_text(c, SH['A112'], 228, 287, ADDITIONAL_NOTES, 1.7, width=183)
    scale_text('A112', '1 : 125')
    put('A113', V['arch1'], 115, 228, 'SIDE ARCH DETAIL', 1)
    put('A113', V['arch2'], 250, 112, 'MIDDLE (VALLEY) ARCH DETAIL', 2)
    s_text(c, SH['A113'], 228, 287, ADDITIONAL_NOTES, 1.7, width=183)
    scale_text('A113', '1 : 50')


@step('Compose sheets A114-A119')
def compose_c():
    s = SH['A114']
    put('A114', V['door'], 110, 160, 'DOOR ELEVATION - D101 / D102', 1)
    put('A114', V['doorsec'], 330, 150, 'DOOR SECTION', 2)
    rows = [['MARK', 'TYPE', 'SIZE (W x H)', 'FRAME', 'INFILL', 'QTY'],
            ['D101', 'DOUBLE SLIDING', '1,800 x 2,000', '1"x2" G.I. TUB.', '32-MESH NET', '1'],
            ['D102', 'DOUBLE SLIDING', '1,800 x 2,000', '1"x2" G.I. TUB.', '32-MESH NET', '1']]
    yb = s_table(c, s, 240, 287, [14, 32, 26, 30, 26, 12], rows, 5.0, 1.7, True, 'DOOR SCHEDULE (PER UNIT)', 3.5)
    s_text(c, s, 240, yb - 3, 'D101 AT BAY 2-3 AND D102 AT BAY 5-6 OF THE FRONT ENDWALL. 22 DOORS TOTAL FOR 11 UNITS.', 1.7, width=140)
    scale_text('A114', '1 : 20')
    s = SH['A115']
    put('A115', V['gSide'], 75, 240, 'SIDE GUTTER DETAIL', 1)
    put('A115', V['gMid'], 80, 150, 'MIDDLE (VALLEY) GUTTER DETAIL', 2)
    s_text(c, s, 12, 86, GUTTER_NOTE, 1.8, width=150)
    put('A115', V['gutterplan'], 268, 175, 'GUTTER SYSTEM PLAN', 3)
    scale_text('A115', 'AS INDICATED')
    s = SH['A116']
    put('A116', V['mkF'], 128, 170, 'PROJECT MARKER - FRONT VIEW', 1)
    put('A116', V['mkS'], 330, 188, 'PROJECT MARKER - SIDE VIEW', 2)
    s_text(c, s, 272, 78, BILLBOARD, 1.7, width=138)
    scale_text('A116', '1 : 20')
    s = SH['S117']
    put('S117', V['found'], 141, 160, 'FOUNDATION & PEDESTAL LAYOUT PLAN', 1)
    n1, n2 = PED_COUNT.get('P-1', 64), PED_COUNT.get('P-2', 65)
    rows = [['MARK', 'SIZE', 'BOF', 'COLUMN', 'QTY'],
            ['P-1', '150 x 150', '-900', '1 1/4" \u00d8 G.I.', str(n1)],
            ['P-2', '150 x 150', '-900', '1 1/4" \u00d8 G.I.', str(n2)],
            ['TOTAL', '', '', '', str(n1 + n2)]]
    yb = s_table(c, s, 255, 287, [20, 30, 20, 50, 20], rows, 5.0, 1.8, True, 'PEDESTAL SCHEDULE (PER UNIT)', 3.5)
    s_text(c, s, 255, yb - 4,
           'NOTES:\n'
           '1.  P-1: PERIMETER PEDESTAL, 150 x 150 MM CAST-IN-PLACE CLASS "A" CONCRETE TO BOF -900, WITH 1 1/4" \u00d8 G.I. PIPE (SCH. 20) EMBEDDED 450 MM MIN. AND A 10 MM \u00d8 DEFORMED SHEAR PIN (SEE 1 & 2 / S118).\n'
           '2.  P-2: INTERIOR (VALLEY) PEDESTAL, SAME SIZE AND EMBEDMENT AS P-1 (SEE 2 / S118).\n'
           '3.  PEDESTALS ARE SPACED 2.0 M O.C. ALONG THE ENDWALLS AND GRIDS 1 TO 7.\n'
           '4.  SET ALL COLUMNS PLUMB AND TRUE TO GRID BEFORE CONCRETING.', 1.8, width=150)
    scale_text('S117', '1 : 200')
    put('S118', V['ped1'], 100, 185, 'PEDESTAL PLAN DETAIL', 1)
    put('S118', V['pedsec'], 280, 165, 'PEDESTAL SECTION DETAIL', 2)
    scale_text('S118', 'AS INDICATED')
    # general notes
    s = SH['A119']
    x, y = 14.0, 285.0
    col = 0
    for head, items in GENERAL_NOTES:
        body = '\n'.join('%d.  %s' % (i + 1, t) for i, t in enumerate(items))
        est = 4.0 + sum(math.ceil(len(t) / 112.0) for t in items) * 3.05 + 8
        if y - est < 46 and col == 0:
            col = 1; x = 214.0; y = 285.0
        s_text(c, s, x, y, head, 2.4, True, width=190)
        s_text(c, s, x, y - 5.0, body, 1.9, width=192)
        y -= est
    scale_text('A119', 'NONE')
    scale_text('A114', '')


# ---------------------------------------------------------------- run
dedlib.LOG = LOGS
cleanup()
tbs = None
try:
    tbs = dedtb.build_titleblocks(app, doc, PREPARED)
    LOGS.append('ok  title blocks')
except Exception:
    ERR.append('titleblocks: ' + traceback.format_exc()[-1500:])
t0 = tx('init styles'); c = Ctx(doc); VPT = vp_type(); t0.Commit()
if tbs:
    make_sheets(tbs)
make_views()
make_details()
bd = datums()
ann_plan()
ann_elev()
ann_sec()
ann_details()
gutters()
r = ann_found()
if r:
    PED_COUNT.update(r)
compose_a()
compose_b()
compose_c()

out = {'log': LOGS, 'errors': ERR, 'ped': PED_COUNT, 'datum_err': bd}
try:
    boxes = {}
    for num, s in SH.items():
        if s.IsValidObject:
            boxes[num] = [[doc.GetElement(vp.ViewId).Name, [round(v) for v in box_mm(vp)]] for vp in [doc.GetElement(i) for i in s.GetAllViewports()]]
    out['boxes'] = boxes
except Exception:
    out['box_err'] = traceback.format_exc()[-800:]
result = out




