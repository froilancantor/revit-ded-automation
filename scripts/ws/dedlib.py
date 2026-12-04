# Helpers for building the DED sheet set. All lengths given in millimetres.
from pyrevit.api import DB
from System.Collections.Generic import List

FT = 304.8
LOG = []


def mm(v):
    return v / FT


def nm(e):
    try:
        return e.Name
    except Exception:
        p = e.get_Parameter(DB.BuiltInParameter.SYMBOL_NAME_PARAM)
        return p.AsString() if p else '?'


def ids(lst):
    out = List[DB.ElementId]()
    for x in lst:
        out.Add(x if isinstance(x, DB.ElementId) else x.Id)
    return out


def P(x, y, z=0.0):
    return DB.XYZ(mm(x), mm(y), mm(z))


class Ctx(object):
    def __init__(self, doc):
        self.doc = doc
        self._tt = {}
        self.arrow = None
        for t in DB.FilteredElementCollector(doc).OfClass(DB.ElementType):
            if nm(t) == 'Arrow Filled 15 Degree' and t.get_Parameter(DB.BuiltInParameter.ARROW_TYPE) is not None:
                self.arrow = t.Id
                break
        self.base_tt = [t for t in DB.FilteredElementCollector(doc).OfClass(DB.TextNoteType) if nm(t) == '2.5mm Arial'][0]
        self.gs = {}
        for g in DB.FilteredElementCollector(doc).OfClass(DB.GraphicsStyle):
            self.gs.setdefault(nm(g), g)
        dts = [t for t in DB.FilteredElementCollector(doc).OfClass(DB.DimensionType) if nm(t) == 'Diagonal - 2.5mm Arial']
        base = dts[0]
        ex = [t for t in DB.FilteredElementCollector(doc).OfClass(DB.DimensionType) if nm(t) == 'DED Dim 2.0']
        self.dimtype = ex[0] if ex else base.Duplicate('DED Dim 2.0')
        self.dimtype.get_Parameter(DB.BuiltInParameter.TEXT_SIZE).Set(mm(2.0))
        self.dimtype.get_Parameter(DB.BuiltInParameter.TEXT_FONT).Set('Arial')

    def tt(self, size, bold=False, border=False):
        key = 'DED %.1fmm%s%s' % (size, ' Bold' if bold else '', ' Box' if border else '')
        if key in self._tt:
            return self._tt[key]
        ex = [t for t in DB.FilteredElementCollector(self.doc).OfClass(DB.TextNoteType) if nm(t) == key]
        t = ex[0] if ex else self.base_tt.Duplicate(key)
        t.get_Parameter(DB.BuiltInParameter.TEXT_SIZE).Set(mm(size))
        t.get_Parameter(DB.BuiltInParameter.TEXT_FONT).Set('Arial')
        t.get_Parameter(DB.BuiltInParameter.TEXT_STYLE_BOLD).Set(1 if bold else 0)
        t.get_Parameter(DB.BuiltInParameter.TEXT_BACKGROUND).Set(1)
        t.get_Parameter(DB.BuiltInParameter.TEXT_BOX_VISIBILITY).Set(1 if border else 0)
        t.get_Parameter(DB.BuiltInParameter.TEXT_WIDTH_SCALE).Set(1.0)
        if self.arrow is not None:
            t.get_Parameter(DB.BuiltInParameter.LEADER_ARROWHEAD).Set(self.arrow)
        self._tt[key] = t
        return t

    def style(self, name):
        return self.gs.get(name) or self.gs.get('<Thin Lines>')


# ---------- sheet-space drawing ----------
def s_text(c, sheet, x, y, text, size=2.0, bold=False, align='L', width=None, border=False, rot=0.0, valign='T'):
    o = DB.TextNoteOptions(c.tt(size, bold, border).Id)
    o.HorizontalAlignment = {'L': DB.HorizontalTextAlignment.Left, 'C': DB.HorizontalTextAlignment.Center, 'R': DB.HorizontalTextAlignment.Right}[align]
    o.VerticalAlignment = {'T': DB.VerticalTextAlignment.Top, 'M': DB.VerticalTextAlignment.Middle, 'B': DB.VerticalTextAlignment.Bottom}[valign]
    if rot:
        o.Rotation = rot
    if width:
        return DB.TextNote.Create(c.doc, sheet.Id, P(x, y), mm(width), text, o)
    return DB.TextNote.Create(c.doc, sheet.Id, P(x, y), text, o)


def s_line(c, view, x1, y1, x2, y2, style='<Thin Lines>'):
    l = c.doc.Create.NewDetailCurve(view, DB.Line.CreateBound(P(x1, y1), P(x2, y2)))
    l.LineStyle = c.style(style)
    return l


def s_table(c, sheet, x, y, colw, rows, rowh=4.5, size=1.8, head_bold=True, title=None, title_size=3.5):
    """Table with top-left at (x,y) in sheet mm. rows: list of lists of strings."""
    W = sum(colw)
    top = y
    if title:
        s_line(c, sheet, x, top, x + W, top, '<Medium Lines>')
        s_text(c, sheet, x + W / 2.0, top - 1.2, title, title_size, True, 'C')
        top -= title_size * 1.6 + 2.6
    n = len(rows)
    s_line(c, sheet, x, top, x + W, top, '<Medium Lines>')
    yy = top
    for i, r in enumerate(rows):
        lines = max(len(str(v).split('\n')) for v in r)
        h = rowh + (lines - 1) * size * 1.5
        xx = x
        for j, v in enumerate(r):
            s_text(c, sheet, xx + 1.0, yy - (rowh - size) / 2.0 + 0.2, str(v), size, head_bold and i == 0, 'L', width=colw[j] - 2.0)
            xx += colw[j]
        yy -= h
        s_line(c, sheet, x, yy, x + W, yy, '<Medium Lines>' if i == 0 or i == n - 1 else '<Thin Lines>')
    xx = x
    for j in range(len(colw) + 1):
        s_line(c, sheet, xx, y, xx, yy, '<Medium Lines>' if j in (0, len(colw)) else '<Thin Lines>')
        if j < len(colw):
            xx += colw[j]
    if title:
        s_line(c, sheet, x, y, x, yy, '<Medium Lines>')
        s_line(c, sheet, x + W, y, x + W, yy, '<Medium Lines>')
    return yy


# ---------- view-space helpers ----------
def onplane(view, p):
    if isinstance(view, DB.ViewPlan) or view.ViewType == DB.ViewType.DraftingView:
        return DB.XYZ(p.X, p.Y, 0) if view.ViewType == DB.ViewType.DraftingView else DB.XYZ(p.X, p.Y, view.GenLevel.Elevation)
    d = view.ViewDirection
    o = view.Origin
    k = (p - o).DotProduct(d)
    return p - d.Multiply(k)


def v_text(c, view, at, text, size=2.0, width=None, leader=None, side='L', bold=False, align='L', elbow=None):
    """at / leader are model points (DB.XYZ); width in paper mm."""
    o = DB.TextNoteOptions(c.tt(size, bold).Id)
    o.HorizontalAlignment = {'L': DB.HorizontalTextAlignment.Left, 'C': DB.HorizontalTextAlignment.Center, 'R': DB.HorizontalTextAlignment.Right}[align]
    o.VerticalAlignment = DB.VerticalTextAlignment.Top
    pos = onplane(view, at)
    if width:
        tn = DB.TextNote.Create(c.doc, view.Id, pos, mm(width), text, o)
    else:
        tn = DB.TextNote.Create(c.doc, view.Id, pos, text, o)
    if leader is not None:
        ld = tn.AddLeader(DB.TextNoteLeaderTypes.TNLT_STRAIGHT_L if side == 'L' else DB.TextNoteLeaderTypes.TNLT_STRAIGHT_R)
        ld.End = onplane(view, leader)
        if elbow is not None:
            try:
                ld.Elbow = onplane(view, elbow)
            except Exception:
                pass
    return tn


def v_line(c, view, a, b, style='<Thin Lines>'):
    a = onplane(view, a); b = onplane(view, b)
    l = c.doc.Create.NewDetailCurve(view, DB.Line.CreateBound(a, b))
    l.LineStyle = c.style(style)
    return l


def v_poly(c, view, pts, style='<Medium Lines>', close=False):
    out = []
    seq = list(pts) + ([pts[0]] if close else [])
    for i in range(len(seq) - 1):
        out.append(v_line(c, view, seq[i], seq[i + 1], style))
    return out


def v_circle(c, view, ctr, r, style='<Medium Lines>'):
    ctr = onplane(view, ctr)
    n = view.ViewDirection
    xa = view.RightDirection
    ya = view.UpDirection
    for a0, a1 in ((0.0, 3.14159265), (3.14159265, 6.28318531)):
        arc = DB.Arc.Create(ctr, mm(r), a0, a1, xa, ya)
        l = c.doc.Create.NewDetailCurve(view, arc)
        l.LineStyle = c.style(style)


def dim_pts(c, view, pts, along, offset_pt, tick=60.0):
    """Chain dimension through model points `pts` measured along unit vector `along` (DB.XYZ);
    the dimension line passes through offset_pt. Uses invisible tick lines as references."""
    ra = DB.ReferenceArray()
    perp = view.ViewDirection.CrossProduct(along).Normalize()
    for p in pts:
        q = onplane(view, p)
        a = q - perp.Multiply(mm(tick)); b = q + perp.Multiply(mm(tick))
        l = c.doc.Create.NewDetailCurve(view, DB.Line.CreateBound(a, b))
        l.LineStyle = c.style('<Invisible lines>')
        ra.Append(l.GeometryCurve.Reference)
    o = onplane(view, offset_pt)
    line = DB.Line.CreateUnbound(o, along)
    return c.doc.Create.NewDimension(view, line, ra, c.dimtype)


def dim_refs(c, view, refs, along, offset_pt):
    ra = DB.ReferenceArray()
    for r in refs:
        ra.Append(r)
    o = onplane(view, offset_pt)
    return c.doc.Create.NewDimension(view, DB.Line.CreateUnbound(o, along), ra, c.dimtype)


def set_crop(view, pmin, pmax):
    """Crop to the box spanned by model points pmin/pmax projected into view coords."""
    cb = view.CropBox
    inv = cb.Transform.Inverse
    pts = []
    for x in (pmin.X, pmax.X):
        for y in (pmin.Y, pmax.Y):
            for z in (pmin.Z, pmax.Z):
                pts.append(inv.OfPoint(DB.XYZ(x, y, z)))
    nb = DB.BoundingBoxXYZ()
    nb.Transform = cb.Transform
    nb.Min = DB.XYZ(min(p.X for p in pts), min(p.Y for p in pts), cb.Min.Z)
    nb.Max = DB.XYZ(max(p.X for p in pts), max(p.Y for p in pts), cb.Max.Z)
    view.CropBoxActive = True
    view.CropBoxVisible = False
    view.CropBox = nb


def place(c, sheet, view, cx, cy, title=None, num=None, vptype=None):
    vp = DB.Viewport.Create(c.doc, sheet.Id, view.Id, P(cx, cy))
    if vptype is not None:
        vp.ChangeTypeId(vptype)
    if title is not None:
        view.get_Parameter(DB.BuiltInParameter.VIEW_DESCRIPTION).Set(title)
    if num is not None:
        vp.get_Parameter(DB.BuiltInParameter.VIEWPORT_DETAIL_NUMBER).Set(str(num))
    # Align the drawing itself (crop region centre), not the annotation-inflated box, to (cx, cy).
    c.doc.Regenerate()
    target = P(cx, cy)
    try:
        if view.CropBoxActive:
            cb = view.CropBox
            ctr = cb.Transform.OfPoint((cb.Min + cb.Max) * 0.5)
            m2p = list(view.GetModelToProjectionTransforms())[0].GetModelToProjectionTransform()
            sp = vp.GetProjectionToSheetTransform().OfPoint(m2p.OfPoint(ctr))
            d = target - DB.XYZ(sp.X, sp.Y, 0)
        else:
            bc = vp.GetBoxCenter()
            d = target - DB.XYZ(bc.X, bc.Y, 0)
        vp.SetBoxCenter(vp.GetBoxCenter() + d)
    except Exception as ex:
        LOG.append('align fail %s: %s' % (view.Name, ex))
    return vp


def box_mm(vp):
    o = vp.GetBoxOutline()
    return [o.MinimumPoint.X * FT, o.MinimumPoint.Y * FT, o.MaximumPoint.X * FT, o.MaximumPoint.Y * FT]

