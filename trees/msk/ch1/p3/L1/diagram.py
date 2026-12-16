import sys
import os as _os
# A plate's kit must be findable on any box, not only the one this lesson was
# written in. MYE_KIT wins; the kit recorded at build time is the fallback.
_kit = _os.environ.get('MYE_KIT')
for _cand in (_kit, '/downloads/work/kit-5.63'):
    if _cand and _os.path.isdir(_cand):
        sys.path.insert(0, _cand)
        break
_os.makedirs('figs', exist_ok=True)
from plate_geom import Canvas
bone, edge, grey, teal, blue, red = '#f4e8cb', '#8e7e62', '#6b6b6b', '#27656a', '#2b5d8a', '#a33b32'
deep = '#d8c49a'

# ---------------------------------------------------------------- 1. the hip bone, lateral view
c = Canvas('The hip bone from the lateral side', h=760, min_label=42)
hip = [(360,150),(470,110),(600,120),(700,170),(780,240),(820,320),(810,400),(800,470),
       (790,540),(760,610),(700,650),(640,640),(610,580),(580,520),(540,470),(470,470),
       (420,500),(380,540),(340,540),(310,480),(330,420),(380,370),(400,300),(370,230)]
c.d.polygon(hip, fill=bone, outline=edge)
c.line(hip + [hip[0]], edge, 4, obstacle=True)
c.d.ellipse([588, 368, 732, 512], fill='#ffffff', outline=edge, width=5)   # the socket
c.d.ellipse([612, 392, 708, 488], outline=edge, width=3)
c.line([(736,398),(800,470)], edge, 4, obstacle=True)   # ilium / ischium seam
c.line([(596,478),(470,470)], edge, 4, obstacle=True)   # ilium / pubis seam
c.line([(640,516),(610,580)], edge, 4, obstacle=True)   # ischium / pubis seam
c.anchor('ilium', 470, 150); c.anchor('ischium', 700, 650); c.anchor('pubis', 380, 500)
c.anchor('socket', 732, 440); c.anchor('crest', 400, 122)
c.text(150, 186, 'ilium', 42, True, teal); c.leader(292, 206, 470, 150, to='ilium')
c.text(860, 636, 'ischium', 42, True, blue); c.leader(852, 640, 700, 650, to='ischium')
c.text(150, 586, 'pubis', 42, True, red); c.leader(272, 596, 380, 500, to='pubis')
c.text(900, 446, 'acetabulum', 42, True, grey); c.leader(896, 456, 732, 440, to='socket')
c.text(60, 92, 'iliac crest', 42, False, grey); c.leader(306, 110, 400, 122, to='crest')
c.save('figs/hipbone.png', 'The three parts fuse at the socket, so a fracture of any one of them is a fracture of the ring.',
       caption_section='1.1')

# ---------------------------------------------------------------- 2. the acetabulum from below
c = Canvas('The acetabulum from below', h=800, min_label=42)
c.d.ellipse([380, 110, 1060, 790], fill=bone, outline=edge, width=5)        # the rim
c.d.arc([380, 110, 1060, 790], 34, 326, fill=deep, width=74)                # the lunate surface
c.d.ellipse([560, 290, 880, 610], fill='#ffffff', outline=edge, width=4)    # the fossa
c.d.rectangle([640, 700, 800, 736], fill=teal, outline=teal)                # the transverse ligament
c.anchor('lunate', 470, 200); c.anchor('fossa', 600, 450); c.anchor('lig', 800, 718)
c.anchor('antcol', 420, 620); c.anchor('postcol', 1020, 620)
c.text(60, 180, 'lunate surface', 42, True, teal); c.leader(382, 200, 470, 200, to='lunate')
c.text(60, 400, 'fossa,', 42, False, grey)
c.text(60, 448, 'not articular', 42, False, grey)
c.leader(312, 430, 600, 450, to='fossa')
c.text(1080, 690, 'the notch', 42, True, teal)
c.leader(1076, 706, 800, 718, to='lig')
c.text(60, 600, 'anterior column', 42, True, blue); c.leader(396, 620, 420, 620, to='antcol')
c.text(1080, 600, 'posterior column', 42, True, blue); c.leader(1076, 620, 1020, 620, to='postcol')
c.save('figs/acetabulum.png', 'The articular surface is a horseshoe open at the notch, and the centre of the socket carries no cartilage.',
       caption_section='5.1')

# ---------------------------------------------------------------- 3. the pelvic inlet and its diameters
c = Canvas('The pelvic inlet and its diameters', h=840, min_label=42)
inlet = [(700,170),(820,182),(920,226),(980,300),(1000,390),(980,480),(920,548),(820,592),
         (700,612),(600,592),(500,548),(440,480),(420,390),(440,300),(500,226),(600,182)]
c.d.polygon(inlet, fill=bone, outline=edge)
c.line(inlet + [inlet[0]], edge, 4, obstacle=True)
c.line([(700,178),(700,566)], red, 6, obstacle=True)     # obstetric conjugate
c.line([(724,178),(724,606)], teal, 6, obstacle=True)    # diagonal conjugate
c.line([(430,390),(990,390)], blue, 6, obstacle=True)    # transverse
c.anchor('obst', 700, 566); c.anchor('diag', 724, 606); c.anchor('trans', 470, 390)
c.anchor('prom', 700, 178); c.anchor('symph', 700, 612)
c.text(760, 84, 'obstetric conjugate', 42, True, red); c.leader(820, 130, 700, 178, to='prom')
c.text(780, 656, 'diagonal conjugate', 42, True, teal)
c.leader(800, 690, 724, 606, to='diag')
c.text(150, 366, 'transverse', 42, True, blue); c.leader(380, 388, 470, 390, to='trans')
c.text(60, 650, 'the symphysis in front,', 42, False, grey)
c.text(60, 698, 'the promontory behind', 42, False, grey)
c.save('figs/inlet.png', 'The inlet is described by its diameters, and the narrowest plane of the pelvis is not the inlet but the mid-plane.',
       caption_section='8.1')
print('three plates written')
