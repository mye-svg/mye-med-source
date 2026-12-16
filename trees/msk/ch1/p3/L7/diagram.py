import sys
import os as _os
# A plate's kit must be findable on any box, not only the one this lesson was
# written in. MYE_KIT wins; the kit recorded at build time is the fallback.
_kit = _os.environ.get('MYE_KIT')
for _cand in (_kit, '/downloads/work/kit-5.62'):
    if _cand and _os.path.isdir(_cand):
        sys.path.insert(0, _cand)
        break
_os.makedirs('figs', exist_ok=True)
from plate_geom import Canvas
bone, edge, grey, teal, blue, red = '#f4e8cb', '#8e7e62', '#6b6b6b', '#27656a', '#2b5d8a', '#a33b32'
soft = '#efe6d6'

# ---------------------------------------------------------------- 1. the surfaces
c = Canvas('The surfaces of the knee', h=760)
c.d.ellipse([420, 210, 700, 470], fill=bone, outline=edge, width=5)    # medial condyle, reaching further distally
c.d.ellipse([820, 180, 1100, 400], fill=bone, outline=edge, width=5)   # lateral condyle
c.d.rectangle([420, 500, 700, 580], fill=soft, outline=edge, width=4)  # medial plateau
c.d.rectangle([820, 500, 1100, 580], fill=soft, outline=edge, width=4) # lateral plateau
c.d.ellipse([690, 430, 830, 510], fill=bone, outline=edge, width=4)    # patella
c.anchor('med', 560, 210); c.anchor('lat', 960, 180)
c.text(560, 140, 'medial condyle', 42, True, blue, anchor='ma')
c.leader(560, 158, 560, 210, to='med')
c.text(980, 120, 'lateral condyle', 42, True, red, anchor='ma')
c.leader(980, 138, 960, 180, to='lat')
c.text(406, 518, 'medial plateau', 42, True, blue, anchor='rm')
c.leader(412, 538, 480, 538)
c.text(1140, 540, 'lateral plateau', 42, True, red)
c.text(760, 620, 'patella, in front of both', 42, True, grey, anchor='ma')
c.leader(760, 602, 760, 512)
c.save('figs/surfaces.png', 'The knee opened from the front: the two femoral condyles, the two tibial plateaus and the patella in front of both.',
       caption_section='1.1')

# ---------------------------------------------------------------- 2. the menisci
c = Canvas('The two menisci from above', h=700)
c.d.ellipse([380, 160, 1140, 560], fill=soft, outline=edge, width=5)
c.d.arc([560, 230, 780, 500], 40, 320, fill=edge, width=22)   # medial C
c.d.ellipse([800, 250, 1060, 480], outline=edge, width=22)       # lateral O
c.anchor('med', 600, 330); c.anchor('lat', 930, 270)
c.text(300, 148, 'medial meniscus', 42, True, blue)
c.leader(440, 196, 600, 330, to='med')
c.text(1000, 150, 'lateral meniscus', 42, True, red)
c.leader(1000, 168, 930, 270, to='lat')
c.text(400, 596, 'C-shaped, tethered to the capsule', 42, True, blue)
c.text(400, 642, 'nearly circular, free of the ligament', 42, True, red)
c.save('figs/menisci.png', 'The two menisci from above: the medial C-shaped and tethered, the lateral nearly circular and free of the lateral collateral ligament.',
       caption_section='3.1')

# ---------------------------------------------------------------- 3. the cruciate ligaments
c = Canvas('The cruciate ligaments', h=676)
c.d.rectangle([380, 180, 1120, 560], fill=soft, outline=edge, width=5)
c.line([(560, 520), (900, 240)], blue, 18, obstacle=True)     # anterior: front of tibia to lateral condyle
c.line([(700, 520), (860, 240)], red, 18, obstacle=True)       # posterior: back of tibia to medial condyle
c.anchor('acl', 700, 400); c.anchor('pcl', 800, 340)
c.text(140, 240, 'anterior', 42, True, blue)
c.text(140, 288, 'cruciate', 42, True, blue)
c.leader(352, 264, 700, 400, to='acl')
c.text(1192, 300, 'posterior', 42, True, red)
c.text(1192, 348, 'cruciate', 42, True, red)
c.leader(1186, 324, 800, 340, to='pcl')
c.text(760, 610, 'front of the tibia below, lateral condyle above', 42, True, blue, anchor='ma')
c.save('figs/cruciate.png', 'The two cruciate ligaments crossing inside the joint, the anterior from the front of the tibia to the lateral condyle and the posterior from the back of the tibia to the medial condyle.',
       caption_section='5.1')
print('three plates written')
