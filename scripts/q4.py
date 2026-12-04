from pyrevit.api import DB
FT = 304.8
def nm(e):
    try:
        return e.Name
    except Exception:
        return '?'
fd = app.NewFamilyDocument(r"C:\ProgramData\Autodesk\RVT 2024\Family Templates\English\Titleblocks\A3 metric.rft")
r = {}
try:
    items = []
    for e in DB.FilteredElementCollector(fd).WhereElementIsNotElementType():
        cat = e.Category.Name if e.Category else None
        d = [e.Id.IntegerValue, e.GetType().Name, cat, nm(e)]
        if isinstance(e, DB.CurveElement):
            c = e.GeometryCurve
            d.append([round(v*FT, 1) for v in (c.GetEndPoint(0).X, c.GetEndPoint(0).Y, c.GetEndPoint(1).X, c.GetEndPoint(1).Y)])
            d.append(nm(e.LineStyle))
        if isinstance(e, DB.TextElement):
            d.append(e.Text if hasattr(e, 'Text') else None)
            try:
                d.append([round(e.Coord.X*FT, 1), round(e.Coord.Y*FT, 1)])
            except Exception:
                pass
        items.append(d)
    r['items'] = items
    r['text_types'] = [[nm(t), t.Id.IntegerValue] for t in DB.FilteredElementCollector(fd).OfClass(DB.TextNoteType)]
    cat = fd.Settings.Categories.get_Item(DB.BuiltInCategory.OST_TitleBlocks)
    r['subcats'] = [nm(s) for s in cat.SubCategories]
    r['fam_params'] = [p.Definition.Name for p in fd.FamilyManager.Parameters]
finally:
    fd.Close(False)
result = r
