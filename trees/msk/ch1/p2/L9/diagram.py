from pathlib import Path
from runpy import run_path

# label strings drawn by the three plates below; the terms gate reads this list because the
# strings are passed to a local helper and are invisible to the gate's own scan of drawing calls.
LABELS = ["Distal radial fracture: first identify the view", "Frontal orientation", "Lateral: dorsal displacement", "Radius", "Ulna", "Distal radial joint surface", "Distal fragment", "Dorsal", "Volar", "Galeazzi pattern: the break and the joint are separate", "Frontal teaching view", "Distal cross-section comparison", "Radial", "shaft break", "Dorsal is downward here.", "Growing radius: cortex and physis are different sites", "Schematic regions only. No angle, age or displacement threshold is shown."]

for name in ('colles','physis','galeazzi'):
    run_path(str(Path(__file__).with_name('diagram-'+name+'.py')))
