from pyrevit.api import DB
FT = 304.8
def nm(e):
    try:
        return e.Name
    except Exception:
        return '?'
out = []
for cat in ['OST_GenericModel', 'OST_StructuralFraming', 'OST_StructuralFoundation', 'OST_PipeSegments', 'OST_Cameras']:
    for e in DB.FilteredElementCollector(doc).OfCategory(getattr(DB.BuiltInCategory, cat)).WhereElementIsNotElementType():
        b = e.get_BoundingBox(None)
        bb = [round(v*FT) for v in (b.Min.X, b.Min.Y, b.Min.Z, b.Max.X, b.Max.Y, b.Max.Z)] if b else None
        info = [cat, e.Id.IntegerValue, e.GetType().Name, nm(e), bb]
        if isinstance(e, DB.DirectShape):
            p = e.get_Parameter(DB.BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS)
            info.append(p.AsString() if p else None)
            opt = DB.Options()
            g = e.get_Geometry(opt)
            kinds = {}
            for o in g:
                k = o.GetType().Name
                kinds[k] = kinds.get(k, 0) + 1
            info.append(kinds)
        out.append(info)
# annotations per view
ann = {}
for vid in [313459, 313470, 8201, 8157, 8176, 8237, 313480]:
    v = doc.GetElement(DB.ElementId(vid))
    c = {}
    for e in DB.FilteredElementCollector(doc, v.Id).WhereElementIsNotElementType():
        if e.Category is None: continue
        if e.Category.CategoryType == DB.CategoryType.Annotation:
            c[e.Category.Name] = c.get(e.Category.Name, 0) + 1
    vt = doc.GetElement(v.ViewTemplateId)
    ann[v.Name] = [c, nm(vt) if vt else None, str(v.DetailLevel), v.Scale]
mats = sorted(set(nm(m) for m in DB.FilteredElementCollector(doc).OfClass(DB.Material)))
result = {'elements': out, 'annotations': ann, 'materials': mats}
