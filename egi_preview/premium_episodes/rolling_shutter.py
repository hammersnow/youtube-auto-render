import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from premium_scene_common import *

# Original image-sensor readout bench. A moving bar is sampled at different row times.
boardmat=mat('Imaging PCB',(.035,.15,.17),.18,.35)
gold=mat('Gold routing',(.85,.50,.15),.8,.26)
pixel=mat('Unexposed photodiode',(.06,.20,.27),.4,.32)
lit=mat('Exposed photodiode',(.08,.8,1),0,.22,3)
read=mat('Row select',(.95,.42,.07),0,.25,3)
record=mat('Recorded bright pixel',(.08,.9,.50),0,.25,3)
bar=mat('Moving bright object',(.87,.9,.95),.14,.28,1)
cube('Backdrop',(0,0,-.65),(20,26,.25),bg,0)
cube('Imaging test rail',(0,0,-.24),(5.35,12.6,.42),darksteel,.14)
for x in (-2.35,2.35):
    for y in (-5.75,5.75):cyl('Rail screw',(x,y,.05),.12,.1,steel,verts=24)
# Upper stage is an optical image-plane model, not a real lens or exposure simulation.
cube('Image plane housing',(0,3.52,.16),(4.05,2.60,.36),case,.10)
cube('Projection surface',(0,3.52,.37),(3.6,2.2,.10),rubber,.04)
for x in (-1.74,1.74):
    cube('Stage rail',(x,3.52,.48),(.075,2.15,.13),steel,.015)
moving=cube('Moving vertical image bar',(-1.4,3.52,.55),(.32,1.94,.15),bar,.035)
# CMOS array (middle), each row a distinct select bus, output memory (lower).
cube('CMOS carrier',(0,.20,.12),(4.25,3.22,.28),boardmat,.09)
cube('CMOS die',(0,.20,.32),(3.6,2.78,.15),steel,.05)
cube('Image buffer carrier',(0,-3.55,.12),(4.22,3.20,.30),boardmat,.09)
cube('Buffer die',(0,-3.55,.32),(3.6,2.78,.15),darksteel,.05)
ROWS=8;COLS=10
for r in range(ROWS):
    sy=1.25-r*.30;by=-2.50-r*.30
    for c in range(COLS):
        x=-1.44+c*.32
        cube('CMOS pixel',(x,sy,.45),(.27,.25,.12),pixel,.018)
        cube('Buffer pixel',(x,by,.45),(.27,.25,.12),pixel,.018)
    tube('Row select trace',[(-1.67,sy,.43),(-1.91,sy,.43),(-1.91,sy-.10,.43)],gold,.021)
    cube('Readout transistor',(1.86,sy,.40),(.24,.22,.16),darksteel,.02)
for c in range(10):
    x=-1.44+c*.32
    tube('Readout data bus',[(x,-1.31,.25),(x,-1.58,.25),(x*.92,-1.84,.25),(x*.92,-2.0,.25)],gold,.024)
# Symbolic sweep. Pixel exposure window is short; sample position moves across rows.
def sample_col(r):return min(COLS-1,1+r)
def scan(t):return 5<=t<13
def col_at(t):
    if t<5:return 1
    if t<13:return min(8,1+int(t-5))
    if t<17:return 8
    if t<21:return 4
    return 4
def show(o,pred):
    for f in range(1,N+1):
        o.hide_render=not pred((f-1)/FPS);o.keyframe_insert(data_path='hide_render',frame=f)
for f in range(1,N+1):
    t=(f-1)/FPS
    q=max(0,min(7,(t-5)))
    moving.location=(-1.44+.32*(1+q) if t<17 else -1.44+.32*4,3.52,.55)
    moving.keyframe_insert(data_path='location',frame=f)
for r in range(ROWS):
    sy=1.25-r*.30;by=-2.50-r*.30
    select=cube('Active row',(0,sy,.535),(3.25,.065,.055),read,.007)
    show(select,lambda t,r=r:5+r<=t<6+r)
    for c in range(COLS):
        x=-1.44+c*.32
        live=cube('Bright sensor sample',(x,sy,.535),(.25,.23,.055),lit,.014)
        show(live,lambda t,c=c:c==col_at(t))
        if c==sample_col(r):
            # Rolling shutter records a different x position for each row.
            out=cube('Captured rolling pixel',(x,by,.535),(.25,.23,.055),record,.014)
            show(out,lambda t,r=r:6+r<=t<18.0 or t>=21)
        if c==4:
            # Contrast: a global simultaneous sample is aligned across all rows.
            g=cube('Simultaneous reference pixel',(x,by,.545),(.25,.23,.060),lit,.014)
            show(g,lambda t:18<=t<21)
# Visual signal marker travels toward storage at each row read.
for r in range(ROWS):
    o=sphere('Row read transfer',(1.7,1.25-r*.30,.65),.085,read)
    for f in range(1,N+1):
        t=(f-1)/FPS;q=(t-(5.65+r))/.30
        o.location=Vector((1.7,1.25-r*.30,.65)).lerp(Vector((-1.44+.32*sample_col(r),-2.50-r*.30,.65)),max(0,min(1,q)))
        o.scale=(1,1,1) if 0<=q<=1 else (0,0,0);o.keyframe_insert(data_path='location',frame=f);o.keyframe_insert(data_path='scale',frame=f)
shots=[(0,(0,1.8,.4),13.1),(4,(0,1.5,.4),10.5),(8,(0,.05,.4),14.6),(13,(0,-3.55,.4),7.6),(18,(0,-3.55,.4),7.6),(21,(0,0,.4),16.3)]
anchors=[
 [('MOVING IMAGE',(0,3.52,.55)),('CMOS SENSOR',(0,.2,.54))],
 [('MOVING BAR',(0,3.52,.55)),('ROW READOUT',(0,.20,.54))],
 [('SENSOR ROWS',(0,.20,.54)),('CAPTURE BUFFER',(0,-3.55,.54))],
 [('FIRST ROW',(-1.12,-2.5,.56)),('LAST ROW',(1.12,-4.60,.56))],
 [('SIMULTANEOUS SAMPLE',(-.16,-3.55,.56)),('IMAGE BUFFER',(1.2,-3.55,.54))],
 [('SENSOR',(0,.2,.54)),('SKEWED CAPTURE',(0,-3.55,.54))]
]
focus=[[(-2.1,-1.3,.1),(2.1,4.9,.9)],[(-2.1,-1.3,.1),(2.1,4.9,.9)],[(-2.1,-4.9,.1),(2.1,2,.9)],[(-1.8,-4.9,.1),(1.8,-2.1,.9)],[(-1.8,-4.9,.1),(1.8,-2.1,.9)],[(-2.1,-5.0,.1),(2.1,4.9,.9)]]
finish(shots,anchors,focus,'Rolling-shutter image-plane analogy: sequential row sample times compared with simultaneous exposure, symbolic timing; not a sensor circuit simulation.')
