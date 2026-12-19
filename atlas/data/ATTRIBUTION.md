# MYE_N 3D atlas: attribution and licences

Educational use only. Not for diagnosis or treatment.

## Show this text in the app (About / Credits)
3D anatomy: Z-Anatomy (https://github.com/Z-Anatomy/Models-of-human-anatomy), CC BY-SA 4.0, which builds on BodyParts3D, (c) The Database Center for Life Science, CC BY. Organ models: Human Reference Atlas 3D Reference Object Library, HuBMAP Consortium and the Cyberinfrastructure for Network Science Center, Indiana University, CC BY 4.0. Latin names from Terminologia Anatomica 2 as distributed with Z-Anatomy. Kidney, renal pelvis and ureter in the Z-Anatomy model come from the HRA male set. The inner ear (cochlea, vestibule, three semicircular canals, both sides) comes from 'Cochlea and semicircular canals' (MRI) by Nevit Dilmen, Wikimedia Commons, CC BY-SA 3.0, https://commons.wikimedia.org/wiki/File:3DPX-002432_Cochlea_and_semicircular_canals_Nevit_Dilmen.stl (changes: scaled to metres, split into parts, rotated into the body frame and fitted to the Z-Anatomy temporal bone landmarks, mirrored for the left side, decimated). Changes: converted to GLB, merged and split into layers, decimated, renamed to stable ids, some objects replaced. Licence texts: CC BY-SA 4.0 https://creativecommons.org/licenses/by-sa/4.0/ and CC BY 4.0 https://creativecommons.org/licenses/by/4.0/

## What each folder is
- models/zanatomy, models/zanatomy-lite: Z-Anatomy derived layers. Licence CC BY-SA 4.0 (ShareAlike: these files and adaptations of them stay CC BY-SA 4.0). Full text: licenses/CC-BY-SA-4.0.txt, Z-Anatomy notice: licenses/ZA_License.txt.
- models/hra_male, models/hra_female (+ -lite): HRA organ sets. Licence CC BY 4.0. Text: licenses/HRA_LICENSE.txt.
- Inner ear parts (sense.cochlea, sense.vestibule, three semicircular canals, .l/.r) inside models/zanatomy/nerves.glb: Nevit Dilmen MRI model, CC BY-SA 3.0, adapted and shared here under CC BY-SA 4.0 with the rest of the Z-Anatomy layers.

## Non-commercial parts
The upstream Z-Anatomy release includes Kidney, Renal pelvis, Ureter (Lissie Cowley, CC BY NC 4.0) and Dundee inner ear models (CC BY NC SA 4.0). All of them were removed from these assets and replaced (see licenses/replacement-log.txt). No CC BY NC geometry is in these files. The replaced meshes were placed using only the old bounding boxes as position references.
