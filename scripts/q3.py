from pyrevit.api import DB
FT = 304.8
def nm(e):
    try:
        return e.Name
    except Exception:
        return '?'
def solids_bb(eid):
    e = doc.GetElement(DB.ElementId(eid))
    out = []
    for o in e.get_Geometry(DB.Options()):
        if isinstance(o, DB.Solid) and o.Volume > 0:
            b = o.GetBoundingBox()
            tr = b.Transform
            mn = tr.OfPoint(b.Min); mx = tr.OfPoint(b.Max)
            out.append([round(min(mn.X, mx.X)*FT), round(min(mn.Y, mx.Y)*FT), round(min(mn.Z, mx.Z)*FT), round(max(mn.X, mx.X)*FT), round(max(mn.Y, mx.Y)*FT), round(max(mn.Z, mx.Z)*FT)])
    return out
r = {}
r['beds'] = solids_bb(313515)
r['doors'] = solids_bb(313519)
r['marker'] = solids_bb(313520)
ped = solids_bb(313514)
r['ped_count'] = len(ped)
r['ped_sample'] = ped[:5]
fr = solids_bb(313513)
# classify frame members by size
import collections
kinds = collections.Counter()
for b in fr:
    dx, dy, dz = b[3]-b[0], b[4]-b[1], b[5]-b[2]
    kinds[(dx > 500, dy > 500, dz > 500)] += 1
r['frame_kinds'] = {str(k): v for k, v in kinds.items()}
# frame members near y=0 face that are tall (columns)
r['front_columns_x'] = sorted(set(round((b[0]+b[3])/2) for b in fr if b[4] < 100 and (b[5]-b[2]) > 1500 and (b[3]-b[0]) < 100))
r['side_columns_y'] = sorted(set(round((b[1]+b[4])/2) for b in fr if b[0] < -10 and (b[5]-b[2]) > 1500 and (b[4]-b[1]) < 100))
r['film_sample'] = solids_bb(313517)[:3]
# views info
vinfo = {}
for vid in [313459, 313470, 8201, 8157, 8176, 8237, 8251, 313480]:
    v = doc.GetElement(DB.ElementId(vid))
    cb = v.CropBox
    t = cb.Transform
    d = {'crop_active': v.CropBoxActive, 'crop_min': [round(cb.Min.X*FT), round(cb.Min.Y*FT), round(cb.Min.Z*FT)], 'crop_max': [round(cb.Max.X*FT), round(cb.Max.Y*FT), round(cb.Max.Z*FT)],
         'origin': [round(t.Origin.X*FT), round(t.Origin.Y*FT), round(t.Origin.Z*FT)], 'vdir': [round(v.ViewDirection.X, 3), round(v.ViewDirection.Y, 3), round(v.ViewDirection.Z, 3)],
         'right': [round(v.RightDirection.X, 3), round(v.RightDirection.Y, 3), round(v.RightDirection.Z, 3)], 'display': str(v.DisplayStyle), 'scale': v.Scale}
    if isinstance(v, DB.ViewPlan):
        vr = v.GetViewRange()
        d['range'] = {str(p): round(vr.GetOffset(p)*FT) for p in [DB.PlanViewPlane.TopClipPlane, DB.PlanViewPlane.CutPlane, DB.PlanViewPlane.BottomClipPlane, DB.PlanViewPlane.ViewDepthPlane]}
        d['level'] = v.GenLevel.Name if v.GenLevel else None
    hidden = [i.IntegerValue for i in []]
    vinfo[v.Name + '#' + str(vid)] = d
r['views'] = vinfo
r['vft'] = [[str(t.ViewFamily), nm(t), t.Id.IntegerValue] for t in DB.FilteredElementCollector(doc).OfClass(DB.ViewFamilyType)]
r['fill_patterns'] = [[nm(p), str(p.GetFillPattern().Target), p.Id.IntegerValue] for p in DB.FilteredElementCollector(doc).OfClass(DB.FillPatternElement)][:60]
r['filled_region_types'] = [[nm(t), t.Id.IntegerValue] for t in DB.FilteredElementCollector(doc).OfClass(DB.FilledRegionType)]
r['arrowheads'] = [nm(t) for t in DB.FilteredElementCollector(doc).OfClass(DB.ElementType) if t.Category is None and 'Arrow' in nm(t) or (nm(t).startswith('Arrow') or 'Tick' in nm(t) or 'Dot' in nm(t))][:30]
r['line_styles'] = [nm(c) for c in doc.Settings.Categories.get_Item(DB.BuiltInCategory.OST_Lines).SubCategories]
r['viewport_types'] = [[nm(t), t.Id.IntegerValue] for t in DB.FilteredElementCollector(doc).OfClass(DB.ElementType) if t.Category and t.Category.Id.IntegerValue == int(DB.BuiltInCategory.OST_Viewports)]
pi = doc.ProjectInformation
r['project_info'] = {p.Definition.Name: p.AsString() for p in pi.Parameters if p.StorageType == DB.StorageType.String and p.AsString()}
tb = list(DB.FilteredElementCollector(doc).OfCategory(DB.BuiltInCategory.OST_TitleBlocks).WhereElementIsNotElementType())
r['tb_params'] = {p.Definition.Name: (p.AsString() or p.AsValueString()) for p in tb[0].Parameters} if tb else None
# pedestal material cut pattern
m = [x for x in DB.FilteredElementCollector(doc).OfClass(DB.Material) if nm(x).startswith('Tunnel')]
r['tunnel_mats'] = [[nm(x), x.CutForegroundPatternId.IntegerValue, x.SurfaceForegroundPatternId.IntegerValue] for x in m]
result = r
