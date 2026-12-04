def nm(e):
    try:
        return e.Name
    except Exception:
        p = e.get_Parameter(DB.BuiltInParameter.SYMBOL_NAME_PARAM)
        return p.AsString() if p else '?'
from pyrevit.api import DB
from collections import Counter
FT = 304.8
r = {}
r['grids'] = sorted([(g.Name, [round(c*FT) for c in (g.Curve.GetEndPoint(0).X, g.Curve.GetEndPoint(0).Y, g.Curve.GetEndPoint(1).X, g.Curve.GetEndPoint(1).Y)]) for g in DB.FilteredElementCollector(doc).OfClass(DB.Grid)])
views = []
for v in DB.FilteredElementCollector(doc).OfClass(DB.View):
    if v.IsTemplate: continue
    views.append([v.Id.IntegerValue, str(v.ViewType), v.Name, getattr(v, 'Scale', None)])
r['views'] = sorted(views, key=lambda x: (x[1], x[2]))
r['titleblock_types'] = [(s.FamilyName, nm(s), s.Id.IntegerValue) for s in DB.FilteredElementCollector(doc).OfCategory(DB.BuiltInCategory.OST_TitleBlocks).WhereElementIsElementType()]
cats = Counter()
fams = Counter()
for e in DB.FilteredElementCollector(doc).WhereElementIsNotElementType():
    if e.Category is None: continue
    if e.Category.CategoryType != DB.CategoryType.Model: continue
    cats[e.Category.Name] += 1
    if isinstance(e, DB.FamilyInstance):
        fams[e.Symbol.FamilyName + ' : ' + nm(e.Symbol)] += 1
r['model_cats'] = dict(cats)
r['families'] = dict(fams)
# bounding box of model
bb = None
xs=[];ys=[];zs=[]
for e in DB.FilteredElementCollector(doc).WhereElementIsNotElementType():
    if e.Category is None or e.Category.CategoryType != DB.CategoryType.Model: continue
    b = e.get_BoundingBox(None)
    if b is None: continue
    xs += [b.Min.X, b.Max.X]; ys += [b.Min.Y, b.Max.Y]; zs += [b.Min.Z, b.Max.Z]
r['extent_mm'] = [round(min(xs)*FT), round(min(ys)*FT), round(min(zs)*FT), round(max(xs)*FT), round(max(ys)*FT), round(max(zs)*FT)]
sheets = []
for s in DB.FilteredElementCollector(doc).OfClass(DB.ViewSheet):
    vps = [doc.GetElement(i) for i in s.GetAllViewports()]
    sheets.append([s.SheetNumber, s.Name, [doc.GetElement(vp.ViewId).Name for vp in vps]])
r['sheets'] = sheets
r['text_types'] = [nm(t) for t in DB.FilteredElementCollector(doc).OfClass(DB.TextNoteType)]
r['dim_types'] = [nm(t) for t in DB.FilteredElementCollector(doc).OfClass(DB.DimensionType) if t.StyleType == DB.DimensionStyleType.Linear]
result = r


