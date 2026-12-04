# Builds the A3 title block families (with and without the title strip) and loads them into the project.
from pyrevit.api import DB
from dedlib import mm, nm, P

TEMPLATE = r"C:\ProgramData\Autodesk\RVT 2024\Family Templates\English\Titleblocks\A3 metric.rft"

# column x positions (mm) of the title strip, frame 5..415, strip 5..41
COLS = [5, 45, 107, 155, 205, 265, 325, 385, 415]
STRIP_TOP = 41.0
HEAD = 36.6


from pyrevit.revit.db.create import FamilyLoaderOptionsHandler as _Opts


def _build(app, doc, with_strip, prepared_by):
    fd = app.NewFamilyDocument(TEMPLATE)
    try:
        t = DB.Transaction(fd, 'DED title block')
        t.Start()
        view = [v for v in DB.FilteredElementCollector(fd).OfClass(DB.ViewSheet)][0]
        for e in list(DB.FilteredElementCollector(fd).OfClass(DB.CurveElement)):
            try:
                fd.Delete(e.Id)
            except Exception:
                pass
        cat = fd.Settings.Categories.get_Item(DB.BuiltInCategory.OST_TitleBlocks)
        sub = {}
        for s in cat.SubCategories:
            sub[s.Name] = s.GetGraphicsStyle(DB.GraphicsStyleType.Projection)
        wide = sub.get('Wide Lines'); med = sub.get('Medium Lines'); fine = sub.get('Fine Lines')

        def ln(x1, y1, x2, y2, st):
            c = fd.FamilyCreate.NewDetailCurve(view, DB.Line.CreateBound(P(x1, y1), P(x2, y2)))
            if st is not None:
                c.Subcategory = st
            return c

        tts = list(DB.FilteredElementCollector(fd).OfClass(DB.TextNoteType))
        base = tts[0]
        cache = {}

        def tt(size, bold=False):
            k = (size, bold)
            if k in cache:
                return cache[k]
            x = base.Duplicate('TB %.1f%s' % (size, 'B' if bold else ''))
            x.get_Parameter(DB.BuiltInParameter.TEXT_SIZE).Set(mm(size))
            x.get_Parameter(DB.BuiltInParameter.TEXT_FONT).Set('Arial')
            x.get_Parameter(DB.BuiltInParameter.TEXT_STYLE_BOLD).Set(1 if bold else 0)
            x.get_Parameter(DB.BuiltInParameter.TEXT_BACKGROUND).Set(1)
            cache[k] = x
            return x

        def tx(x, y, s, size=1.8, bold=False, align='L', width=None):
            o = DB.TextNoteOptions(tt(size, bold).Id)
            o.HorizontalAlignment = {'L': DB.HorizontalTextAlignment.Left, 'C': DB.HorizontalTextAlignment.Center, 'R': DB.HorizontalTextAlignment.Right}[align]
            o.VerticalAlignment = DB.VerticalTextAlignment.Top
            if width:
                return DB.TextNote.Create(fd, view.Id, P(x, y), mm(width), s, o)
            return DB.TextNote.Create(fd, view.Id, P(x, y), s, o)

        # paper edge + frame
        ln(0, 0, 420, 0, fine); ln(420, 0, 420, 297, fine); ln(420, 297, 0, 297, fine); ln(0, 297, 0, 0, fine)
        ln(5, 5, 415, 5, wide); ln(415, 5, 415, 292, wide); ln(415, 292, 5, 292, wide); ln(5, 292, 5, 5, wide)
        if with_strip:
            ln(5, STRIP_TOP, 415, STRIP_TOP, wide)
            for x in COLS[1:-1]:
                ln(x, 5, x, STRIP_TOP, med)
            ln(COLS[2], HEAD, 415, HEAD, fine)                 # header row
            ln(COLS[1], 23.5, COLS[2], 23.5, fine)            # association / address split
            for i in (4, 5, 6):
                ln(COLS[i], 12.0, COLS[i + 1], 12.0, fine)    # name line
            ln(COLS[7], 22.0, COLS[8], 22.0, fine)
            ln(COLS[7], 12.0, COLS[8], 12.0, fine)
            # emblem: double ring with DED monogram
            cx, cy = 25.0, 23.0
            for r, st in ((15.5, med), (13.8, fine)):
                for a0, a1 in ((0.0, 3.14159265), (3.14159265, 6.28318531)):
                    arc = DB.Arc.Create(P(cx, cy), mm(r), a0, a1, DB.XYZ.BasisX, DB.XYZ.BasisY)
                    c = fd.FamilyCreate.NewDetailCurve(view, arc)
                    c.Subcategory = st
            ln(cx - 11, cy - 1.2, cx + 11, cy - 1.2, fine)
            tx(cx, cy + 9.0, 'WALK-IN TUNNEL', 1.5, True, 'C')
            tx(cx, cy + 5.3, 'DED', 6.0, True, 'C')
            tx(cx, cy - 2.4, 'DETAILED\nENGINEERING\nDESIGN', 1.4, False, 'C')
            # association / address
            tx(COLS[1] + 1.5, 39.5, "ALFONSO CASTA\u00d1EDA\nVEGETABLE GROWERS'\nASSOCIATION", 2.2, True, 'L', 58)
            tx(COLS[1] + 1.5, 21.5, "BRGY. LUBLUB & GALINTUJA,\nALFONSO CASTA\u00d1EDA,\nNUEVA VIZCAYA", 1.8, False, 'L', 58)
            heads = ['PROJECT TITLE:', 'SHEET CONTENT:', 'PREPARED BY:', 'REVIEWED BY:', 'APPROVED BY:', 'SHEET NO.:']
            for i, h in enumerate(heads):
                tx(COLS[i + 2] + 1.2, 40.2, h, 1.5, False, 'L')
            tx(COLS[2] + 1.2, 34.5, 'DESIGN AND\nCONSTRUCTION OF\nELEVEN (11) UNITS\nWALK-IN TUNNEL', 2.2, True, 'L', 46)
            mid = lambda i: (COLS[i] + COLS[i + 1]) / 2.0
            tx(mid(4), 15.5, prepared_by.upper(), 1.8, True, 'C')
            for i in (4, 5, 6):
                tx(mid(i), 10.8, 'SIGNATURE OVER PRINTED NAME', 1.3, False, 'C')
            tx(mid(4), 7.6, 'DESIGNER / CAD OPERATOR', 1.5, False, 'C')
            tx(mid(5), 7.6, 'AGRICULTURAL & BIOSYSTEMS ENGINEER', 1.5, False, 'C')
            tx(mid(6), 7.6, 'PRESIDENT, ALCAVEGA', 1.5, False, 'C')
            tx(COLS[7] + 1.2, 10.8, 'SCALE:', 1.5, False, 'L')
        t.Commit()
        fam = fd.LoadFamily(doc, _Opts())
    finally:
        fd.Close(False)
    return fam


def build_titleblocks(app, doc, prepared_by):
    out = {}
    for key, strip, name in (('main', True, 'DED A3 Title Block'), ('cover', False, 'DED A3 Cover Frame')):
        # remove an older copy so the reload is clean
        old = [f for f in DB.FilteredElementCollector(doc).OfClass(DB.Family) if f.Name == name]
        fam = _build(app, doc, strip, prepared_by)
        t = DB.Transaction(doc, 'Name title block')
        t.Start()
        if old and old[0].IsValidObject and old[0].Id != fam.Id:
            doc.Delete(old[0].Id)
        fam.Name = name
        sid = list(fam.GetFamilySymbolIds())[0]
        sym = doc.GetElement(sid)
        if not sym.IsActive:
            sym.Activate()
        t.Commit()
        out[key] = sym
    return out


