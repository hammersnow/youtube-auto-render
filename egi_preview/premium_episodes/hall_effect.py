import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from premium_scene_common import *

# Hall plate: electron drift +Y, B +Z, electron force -X; conventional current -Y.
plate=mat('Doped semiconductor',(.14,.38,.43),.26,.32)
gold=mat('Contact alloy',(.83,.48,.12),.8,.25)
neg=mat('Electron excess',(.045,.62,1),0,.27,4)
pos=mat('Electron deficit',(.95,.32,.045),0,.3,3)
field=mat('Magnetic field schematic',(.56,.21,1),0,.3,2.2)
current=mat('Electron drift',(.10,.88,1),0,.27,4)
pcb=mat('Teal board',(.035,.16,.14),.12,.38)
cube('Studio base',(0,0,-.65),(18,24,.25),bg,0)
cube('Sensor carrier',(0,0,-.22),(5.4,11.5,.42),pcb,.12)
for x in (-2.38,2.38):
    for y in (-5.2,5.2):cyl('Carrier screw',(x,y,.07),.12,.10,steel,verts=24)
for j in range(12):
    x=-2.15+j*.39
    for y in (-4.72,4.72):
        cube('SMD component',(x,y,.08),(.24,.32,.17),darksteel,.025)
        for dy in (-.20,.20):cube('Solder pad',(x,y+dy,.024),(.23,.08,.045),gold,.008)
cube('Sensor package',(0,.10,.18),(3.88,4.85,.34),darksteel,.10)
cube('Hall semiconductor plate',(0,.1,.47),(2.85,3.65,.24),plate,.065)
for y in (-1.49,1.69):
    cube('Longitudinal current terminal',(0,y,.65),(2.42,.40,.12),gold,.025)
    for i in range(8):cube('Bond strip',(-1.05+i*.30,y,.74),(.16,.25,.045),steel,.008)
for x in (-1.53,1.53):
    cube('Transverse voltage contact',(x,.1,.57),(.28,1.0,.16),gold,.035)
    tube('Sense trace',[(x,.1,.57),(x*1.35,.1,.22),(x*1.35,3.25,.22),(x*.67,3.25,.22)],gold,.038)
cube('Readout module',(0,3.55,.16),(3.35,1.20,.30),darksteel,.09)
for i in range(12):
    for y in (3.03,4.07):cube('Readout pin',(-1.38+i*.25,y,.24),(.12,.15,.06),gold,.012)
cube('Sense amplifier',(0,3.55,.38),(1.56,.78,.22),steel,.06)
for x in (-.45,0,.45):cube('Amplifier detail',(x,3.55,.51),(.27,.46,.10),case,.02)
cube('Zero bias LED',(-1.12,3.55,.37),(.27,.30,.15),darksteel,.03)
on=cube('Hall voltage LED',(1.12,3.55,.37),(.27,.30,.15),pos,.03)
# Magnet moves under the plate from an offset location, with +Z field shown schematically.
mag=empty('Moving magnet assembly',(0,-3.8,-.05))
for name,loc,dim,m in [('North pole',(0,-3.8,.14),(2.45,1.1,.36),red),('South pole',(0,-3.8,-.12),(2.45,1.1,.28),blue)]:
    o=cube(name,loc,dim,m,.07);parent_keep(o,mag)
# Board is solid in the model; magnet stays visibly alongside plate, not through it.
def field_on(t):return 7.0<=t<18.2 or t>=20
def frac(t):
    if t<5:return 0
    if t<7:return (t-5)/2
    if t<17:return 1
    if t<19:return (19-t)/2
    if t<20:return t-19
    return 1
# Move magnet laterally along carrier outside plate, showing changes in nearby field.
for f in range(1,N+1):
    t=(f-1)/FPS;q=frac(t)
    mag.location=(2.0*q,-3.8+1.6*q,.15);mag.keyframe_insert(data_path='location',frame=f)
def show(o,pred):
    for f in range(1,N+1):
        o.hide_render=not pred((f-1)/FPS);o.keyframe_insert(data_path='hide_render',frame=f)
show(on,field_on)
# Field arrows are symbolic B vectors normal to plate, not rays from a real magnet.
for x in (-.72,0,.72):
    for y in (-.96,.10,1.16):
        p=(x,y,.70)
        line=tube('B normal to plate',[p,(x,y,1.26)],field,.034)
        bpy.ops.mesh.primitive_cone_add(vertices=20,radius1=.105,radius2=0,depth=.23,location=(x,y,1.30))
        tip=use(bpy.context.object,'B vector tip',field)
        show(line,field_on);show(tip,field_on)
# Moving electron markers follow a deflected drift under field; the contact charge is persistent.
for j in range(12):
    lane=-.66+(j%4)*.44
    o=sphere('Drifting electron',(lane,-1.24,.72),.085,current)
    for f in range(1,N+1):
        t=(f-1)/FPS;q=(t*.48+j/12)%1
        x=lane-(.50*q if field_on(t) else 0)
        o.location=(x,-1.23+2.66*q,.72);o.keyframe_insert(data_path='location',frame=f)
for i in range(9):
    y=-1.02+i*.28
    show(sphere('Accumulated negative charge',(-1.30,y,.71),.075,neg),field_on)
    show(sphere('Opposite positive charge',(1.30,y,.71),.075,pos),field_on)
for x,m in [(-1.52,neg),(1.52,pos)]:
    show(cube('Hall voltage contact highlight',(x,.1,.70),(.22,.82,.05),m,.01),field_on)
shots=[(0,(0,.10,.50),12.2),(4,(0,.10,.55),7.6),(8,(0,.10,.55),7.6),(13,(0,1.2,.5),10.2),(18,(0,.10,.55),7.6),(21,(0,.15,.50),13.6)]
anchors=[
 [('HALL PLATE',(0,.1,.61)),('CURRENT CONTACT',(0,-1.49,.74))],
 [('ELECTRON DRIFT',(0,.60,.72)),('SEMICONDUCTOR',(0,-.7,.61))],
 [('MAGNETIC FIELD',(0,1.16,1.3)),('CHARGE DEFLECTION',(-1.30,.1,.71))],
 [('VOLTAGE CONTACT',(-1.53,.1,.70)),('SENSE AMPLIFIER',(0,3.55,.51))],
 [('HALL PLATE',(0,.1,.61)),('SENSE CONTACT',(1.53,.1,.70))],
 [('HALL SENSOR',(0,.1,.61)),('VOLTAGE OUTPUT',(1.12,3.55,.37))]
]
focus=[[(-2.25,-2.2,.0),(2.25,4.2,1.5)],[(-1.8,-1.9,.3),(1.8,2.0,1.6)],[(-1.8,-1.9,.3),(1.8,2.0,1.6)],[(-2,-.8,.1),(2,4.3,1.5)],[(-1.8,-1.9,.3),(1.8,2.0,1.6)],[(-2.4,-4.5,.0),(2.4,4.3,1.6)]]
finish(shots,anchors,focus,'Simplified Hall plate: electron drift, normal magnetic field, transverse voltage; symbolic fields and charges, not measured values.')
