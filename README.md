# Revit DED Automation: ALCAVEGA Walk-in Tunnel

Builds the 20-sheet Detailed Engineering Design (DED) set for the 11-unit walk-in tunnel project in Revit 2024 with pyRevit, then exports it to PDF.

## Contents
- `revit/ReplicatedALCAVEGA.rvt`: the Revit model with the DED sheets.
- `output/ALCAVEGA_WalkIn_Tunnel_DED.pdf`: the exported 20-page DED (A3).
- `scripts/build.py`: idempotent build of all title blocks, views, annotations and sheets.
- `scripts/ws/`: helpers (`dedlib.py`), title-block families (`dedtb.py`), sheet text (`dedtext.py`).
- `tools/`: Node scripts to render PDF pages to PNG (`render2.mjs`) and reorder pages (`reorder.mjs`).

## Rebuild
```powershell
cd scripts
pyrevit agent run build.py --mode=modify --title="Rebuild DED sheets" --workspace="$PWD\ws" --timeout=900
```
Approve the prompt in Revit, then File > Export > PDF (Sheets, excluding OLD-*).

## Reorder the PDF so A119 is last
```powershell
cd tools; npm install
node reorder.mjs <pdf> "0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,18,19,17"
```
