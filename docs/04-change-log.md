# Change Log

[← Back to README](../README.md)

This is a record of what was done to produce this DED set from the Revit model. It follows the reference DED (20 pages) sheet for sheet.

## 1. Changes to the Revit model

The 3D model itself was **not** modified: frame, pedestals, beds, film, net, doors and marker are unchanged.

- **Levels renamed:**
  - Level 0 → **NGL**
  - Tunnel CL +2100 → **CL**
  - Tunnel RL +3000 → **RL**
  - Tunnel BOF −900 → **BOF**
- **Old sheets:** the earlier sheets A100–A103 were renumbered **OLD-A100 to OLD-A103** and removed from the sheet list. They were not deleted.
- **Pedestal material:** given a *Concrete* cut pattern so pedestals read correctly in section.
- **New title blocks:**
  - *DED A3 Title Block*, with the full title strip.
  - *DED A3 Cover Frame*, a plain border for the cover.
- **New views**, all named "DED – …":
  - Floor plan, gutter plan, site plan and foundation plan
  - Elevation and framing view for each of the four sides
  - Cross section H, arch details, door elevation and door section
  - Marker front and side, pedestal plan and pedestal section
  - Gutter profiles, perspectives and a shaded front view
- **Sheet list schedule:** sorted in sheet order, so A119 comes last.
- **20 new sheets** (A000 to A119), as listed in the [Sheet Guide](02-sheet-guide.md).

## 2. Content corrections against the reference

- **Bed length:** set to 1.0 × 25.0 m to match the model.
- **Planting capacity recomputed:** 71 plants per row, 142 per bed, 2,840 per unit, 31,240 for 11 units.
- **Blanks in the General Notes filled in:**
  - f'c = 20.7 MPa
  - 450 mm column embedment
  - 10 mm shear pin
  - 50 mm concrete cover
  - 100 mm gutter laps
- **Notes rewritten** to be clearer and shorter: General, Additional, Billboard and Gutter notes.
- **Left blank on purpose:** actual signatures, the DA logo, and the reviewer and approver names, to be filled in by the signatories.

## 3. Layout fixes after review

1. **Viewport alignment:** every drawing is centred on its own crop, and nothing runs off the sheet border.
2. **Cross section H:** was mirrored (Grids 7→1) and now reads 1→7.
3. **Cover sheet:** overlapping text fixed.
4. **Shaded front view:** no longer renders black.
5. **Level heads:**
   - RL and CL heads no longer overlap.
   - All heads sit on the left.
   - Stray heads in the middle of the side views (A111) removed.
6. **Grid bubbles A–O:** staggered on the floor, foundation and gutter plans so they no longer touch.
7. **Schedule titles:** site, door and pedestal schedule titles no longer cross the table lines.
8. **A115 and A116:** notes no longer overlap the view titles.
9. **Sheet order:** A119 General Notes is now the last page in both the sheet list and the PDF.
10. **Title bubbles:** moved away from the sheet border on A103, A106/A107, A110/A111, A116 and S117. This is applied in the Revit model; the PDF still needs to be re-exported to show it.

## 4. Still open

- Re-export the PDF from Revit to include fix no. 10, then update `output/` in this repository.
