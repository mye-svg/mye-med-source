import sys
import os as _os
# A plate's kit must be findable on any box, not only the one this lesson was
# written in. MYE_KIT wins; the kit recorded at build time is the fallback.
_kit = _os.environ.get('MYE_KIT')
for _cand in (_kit, '/downloads/work/kit-5.68'):
    if _cand and _os.path.isdir(_cand):
        sys.path.insert(0, _cand)
        break
_os.makedirs('figs', exist_ok=True)
from plate_geom import Canvas
grey, teal, blue, brown = '#6b6b6b', '#27656a', '#2b5d8a', '#865b33'
INK = '#1e4048'
S = 42

# plate 1: three columns of the erector spinae
c = Canvas('One mass, three columns', h=1040, min_label=S)
a = c.box(70, 80, 1450, 320, fill='#eef4f5', outline=blue, r=10)
c.text(100, 120, 'spinalis', S, True, blue, inside=a)
c.text(100, 190, 'the most medial column in the thorax', S, False, grey, inside=a)
c.text(100, 250, 'T11 to L2 up to the upper thoracic spines', S, False, grey, inside=a)
b = c.box(70, 340, 1450, 580, fill='#eef4f5', outline=teal, r=10)
c.text(100, 370, 'longissimus', S, True, teal, inside=b)
c.text(100, 440, 'the middle column, and the largest', S, False, grey, inside=b)
c.text(100, 500, 'transverse processes at successive levels', S, False, grey, inside=b)
e = c.box(70, 600, 1450, 840, fill='#eef4f5', outline=brown, r=10)
c.text(100, 620, 'iliocostalis', S, True, brown, inside=e)
c.text(100, 690, 'the lateral column', S, False, grey, inside=e)
c.text(100, 760, 'the ribs and the costal angles', S, False, grey, inside=e)
c.text(750, 900, 'all three share one tendinous origin', S, False, INK, anchor='ma')
c.text(750, 970, 'and the mass controls the forward flexion of the thorax', S, False, INK, anchor='ma')
c.save('figs/erector.png', 'The three columns of the erector spinae, spinalis medially, longissimus in the middle and iliocostalis laterally, each with the levels it spans.',
       caption_section='2.1')

# plate 2: the two longitudinal ligaments
c = Canvas('One in front, one behind', h=1060, min_label=S)
a = c.box(70, 100, 1450, 330, fill='#f3efe4', outline=brown, r=10)
c.text(100, 130, 'the anterior longitudinal ligament', S, True, brown, inside=a)
c.text(100, 200, 'on the front of the bodies', S, False, grey, inside=a)
c.text(100, 265, 'resists extension, translation and rotation', S, False, grey, inside=a)
b = c.box(70, 380, 1450, 610, fill='#eef4f5', outline=blue, r=10)
c.text(100, 410, 'the posterior longitudinal ligament', S, True, blue, inside=b)
c.text(100, 480, 'on the backs of the bodies', S, False, grey, inside=b)
c.text(100, 545, 'and it is the anterior border of the canal', S, False, grey, inside=b)
e = c.box(70, 650, 1450, 900, fill='#e6eef0', outline=teal, r=10)
c.text(100, 690, 'in hyperextension of the neck', S, True, teal, inside=e)
c.text(100, 760, 'the anterior ligament tears, and the movement', S, False, grey, inside=e)
c.text(100, 830, 'then crushes the posterior parts of the vertebrae', S, False, grey, inside=e)
c.text(750, 985, 'the ligament that stops a movement is the one that fails first', S, False, INK, anchor='ma')
c.save('figs/longitudinal.png', 'The anterior and posterior longitudinal ligaments drawn on the vertebral bodies with the movement each one resists and the whiplash injury that follows when the anterior one tears.',
       caption_section='6.1')

# plate 3: the pars bridge
c = Canvas('The bridge between two joints', h=1060, min_label=S)
a = c.box(70, 100, 1450, 340, fill='#eef4f5', outline=blue, r=10)
c.text(100, 130, 'the pars interarticularis', S, True, blue, inside=a)
c.text(100, 200, 'the lamina between the superior and', S, False, grey, inside=a)
c.text(100, 265, 'the inferior articular processes', S, False, grey, inside=a)
b = c.box(70, 390, 1450, 630, fill='#f3efe4', outline=brown, r=10)
c.text(100, 420, 'repetitive loading in hyperextension', S, True, brown, inside=b)
c.text(100, 490, 'breaks or elongates the bridge', S, False, grey, inside=b)
c.text(100, 555, 'and that is spondylolysis', S, False, grey, inside=b)
e = c.box(70, 670, 1450, 920, fill='#e6eef0', outline=teal, r=10)
c.text(100, 710, 'if the body then translates forwards', S, True, teal, inside=e)
c.text(100, 780, 'the segment slips, and the canal and', S, False, grey, inside=e)
c.text(100, 850, 'the exiting root are narrowed', S, False, grey, inside=e)
c.text(750, 995, 'the growing spine is the one that develops the stress fracture', S, False, INK, anchor='ma')
c.save('figs/pars.png', 'The pars interarticularis drawn as the bridge between the two articular processes, with the extension load that fractures it and the forward slip that can follow.',
       caption_section='9.1')

# plate 4: the two triangles
c = Canvas('Two gaps made by muscle borders', h=1020, min_label=S)
a = c.box(70, 100, 1450, 400, fill='#eef4f5', outline=blue, r=10)
c.text(100, 130, 'the triangle of auscultation', S, True, blue, inside=a)
c.text(100, 200, 'latissimus dorsi below', S, False, grey, inside=a)
c.text(100, 265, 'trapezius medially, scapula laterally', S, False, grey, inside=a)
c.text(100, 335, 'floor: rhomboid major, ribs six and seven', S, False, grey, inside=a)
b = c.box(70, 450, 1450, 750, fill='#f3efe4', outline=brown, r=10)
c.text(100, 480, 'the inferior lumbar triangle', S, True, brown, inside=b)
c.text(100, 550, 'latissimus dorsi behind', S, False, grey, inside=b)
c.text(100, 615, 'external oblique in front, iliac crest below', S, False, grey, inside=b)
c.text(100, 685, 'floor: internal oblique', S, False, grey, inside=b)
c.text(750, 830, 'one is a thin spot for listening', S, False, INK, anchor='ma')
c.text(750, 920, 'the other is a rare route for a lumbar hernia', S, False, INK, anchor='ma')
c.save('figs/triangles.png', 'The triangle of auscultation and the inferior lumbar triangle drawn with the muscles that border each one and the floor beneath each.',
       caption_section='12.1')
print('four plates written')
