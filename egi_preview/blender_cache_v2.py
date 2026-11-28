"""Original CPU cache read demonstration; simplified single-level read-allocate model.
Blender 4.5 LTS / CPU Cycles / native 1080x1920 at 30fps. R&D only.
"""
import bpy, math, os, json
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
import time, statistics
from math import sin, cos, pi

bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene
S.render.engine='CYCLES'
S.cycles.device='CPU'
S.cycles.samples=32
S.cycles.use_adaptive_sampling=True
S.cycles.adaptive_threshold=.035
S.cycles.use_denoising=True
S.cycles.denoiser='OPENIMAGEDENOISE'
S.cycles.denoising_input_passes='RGB_ALBEDO_NORMAL'
S.render.use_persistent_data=True
bpy.context.preferences.edit.keyframe_new_interpolation_type='LINEAR'
S.cycles.max_bounces=4
S.render.resolution_x=1080
S.render.resolution_y=1920
S.render.resolution_percentage=100
FPS=30
N=24*FPS
S.render.fps=FPS
S.frame_start=1
S.frame_end=N
S.render.image_settings.file_format='PNG'
S.render.filepath=os.path.abspath('frames/f_')
S.world=bpy.data.worlds.new('Studio')
S.world.use_nodes=True
S.world.node_tree.nodes.get('Background').inputs[0].default_value=(.065,.09,.13,1)
S.world.node_tree.nodes.get('Background').inputs[1].default_value=.4
S.view_settings.view_transform='AgX'

def mat(name,c,metal=0,rough=.35,em=0):
    m=bpy.data.materials.new(name); m.use_nodes=True
    m.diffuse_color=(*c,1)
    n=m.node_tree.nodes.get('Principled BSDF')
    n.inputs['Base Color'].default_value=(*c,1)
    n.inputs['Metallic'].default_value=metal
    n.inputs['Roughness'].default_value=rough
    if em:
        n.inputs['Emission Color'].default_value=(*c,1)
        n.inputs['Emission Strength'].default_value=em
    return m
steel=mat('Brushed alloy',(.53,.63,.74),1,.29)
darksteel=mat('Dark alloy',(.20,.27,.35),1,.35)
rubber=mat('Tyre rubber',(.023,.033,.047),0,.67)
copper=mat('Copper winding',(.79,.29,.075),1,.3)
board=mat('PCB',(.025,.16,.15),0,.49)
case=mat('Anodised blue',(.06,.13,.22),0,.38)
bg=mat('Studio navy',(.018,.038,.065),0,.6)
red=mat('North magnet',(.65,.045,.06),0,.29)
blue=mat('South magnet',(.025,.34,.63),0,.29)
green=mat('Charge indicator',(.05,.8,.35),0,.3,1.8)
phase=[mat('Phase A',(.05,.62,.82),0,.3,.25),mat('Phase B',(.86,.36,.06),0,.3,.25),mat('Phase C',(.41,.18,.79),0,.3,.25)]
glow=[mat('Signal '+str(i),c,0,.3,2) for i,c in enumerate([(.05,.9,1), (1,.5,.08),(.65,.3,1)])]

def use(obj,name,m):
    obj.name=name; obj.data.materials.append(m)
    return obj
def bevel(obj,w=.05,n=2):
    mod=obj.modifiers.new('Machined edges','BEVEL');mod.width=w;mod.segments=n
    return obj
def cube(name,loc,dim,m,w=.04):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=bpy.context.object;o.dimensions=dim
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    use(o,name,m)
    if w: bevel(o,w)
    return o
def cyl(name,loc,r,depth,m,rot=None,verts=48):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts,radius=r,depth=depth,location=loc,rotation=rot or (0,0,0))
    o=use(bpy.context.object,name,m);bevel(o,.018)
    for f in o.data.polygons:
        if len(f.vertices)==4: f.use_smooth=True
    return o
def torus(name,loc,r,minor,m,rot=(0,0,0)):
    bpy.ops.mesh.primitive_torus_add(location=loc,rotation=rot,major_radius=r,minor_radius=minor,major_segments=48,minor_segments=10)
    o=use(bpy.context.object,name,m)
    for f in o.data.polygons:f.use_smooth=True
    return o
def annulus(name,center,r0,r1,z0,z1,m,start=0,end=2*pi,n=72):
    verts=[];faces=[]
    for k in range(n+1):
        a=start+(end-start)*k/n
        for r,z in [(r0,z0),(r1,z0),(r1,z1),(r0,z1)]:
            verts.append((center[0]+r*cos(a),center[1]+r*sin(a),z))
    for k in range(n):
        i=4*k
        for j in range(4):faces.append((i+j,i+(j+1)%4,i+4+(j+1)%4,i+4+j))
    faces.extend([(3,2,1,0),(4*n,4*n+1,4*n+2,4*n+3)])
    mesh=bpy.data.meshes.new(name);mesh.from_pydata(verts,[],faces);mesh.update()
    obj=bpy.data.objects.new(name,mesh);S.collection.objects.link(obj);obj.data.materials.append(m)
    # Normalize winding; caps and curved faces remain explicit.
    import bmesh
    bm=bmesh.new();bm.from_mesh(mesh);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(mesh);bm.free()
    return obj
def tube(name,pts,m,r=.055):
    c=bpy.data.curves.new(name,'CURVE');c.dimensions='3D';c.resolution_u=8;c.bevel_depth=r;c.bevel_resolution=3
    p=c.splines.new('POLY');p.points.add(len(pts)-1)
    for q,xyz in zip(p.points,pts):q.co=(*xyz,1)
    o=bpy.data.objects.new(name,c);S.collection.objects.link(o);o.data.materials.append(m);return o
def empty(name,loc):
    o=bpy.data.objects.new(name,None);S.collection.objects.link(o);o.location=loc;return o
def parent_keep(o,p):
    # Update matrices before parenting: retain the original world transform.
    bpy.context.view_layer.update()
    world=o.matrix_world.copy();o.parent=p;o.matrix_world=world
def radial_point(x,y,r,a,z):return (x+r*cos(a),y+r*sin(a),z)
def sphere(name,loc,r,m):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=r,location=loc)
    return use(bpy.context.object,name,m)



# Original physical-looking cutaway of a simplified CPU die, SRAM cache and external DRAM.
pcb=mat('Deep teal PCB',(.025,.18,.16),.08,.38)
silicon=mat('Silicon die',(.18,.27,.37),.65,.28)
gold=mat('Copper gold traces',(.75,.43,.12),.82,.25)
sub=mat('Chip carrier',(.055,.11,.16),.1,.32)
cell=mat('Unfilled SRAM cell',(.12,.18,.24),.35,.35)
ramcell=mat('DRAM cell',(.14,.24,.35),.35,.29)
request=mat('Address request',(.95,.43,.055),0,.3,4.5)
data=mat('Read data',(.065,.84,1),0,.25,6.5)
hit=mat('Valid cached line',(.05,.85,.40),0,.25,2.4)
miss=mat('Tag miss',(.96,.19,.10),0,.28,3.2)
z=.94
cube('Studio backdrop',(0,0,-.8),(17,24,.2),bg,0)
cube('Motherboard',(0,0,-.30),(5.7,12.8,.48),pcb,.13)
for x in (-2.48,2.48):
    for y in (-5.9,5.9):cyl('Board screw',(x,y,0),.13,.10,steel,verts=24)
for y in (-5.15,5.15):
    for j in range(10):
        x=-2.16+j*.48
        cube('Board surface component',(x,y,.03),(.25,.33,.16),rubber,.025)
        for dy in (-.18,.18):cube('Component solder',(x,y+dy,.018),(.24,.09,.05),steel,.012)
# A single CPU package: processing core above, cache array adjacent on the same die.
cube('CPU package carrier',(0,2.34,.10),(4.32,5.60,.31),sub,.15)
cube('Exposed silicon die',(0,2.34,.34),(3.83,5.06,.26),silicon,.095)
for x in (-1.92,1.92):
    for j in range(18):cube('Package contact',(x,-.04+j*.27,.27),(.16,.13,.07),gold,.014)
for y in (-.19,4.87):
    for j in range(14):cube('Package contact',(-1.71+j*.263,y,.27),(.13,.15,.07),gold,.014)
cube('CPU core substrate',(0,3.62,.56),(2.86,1.71,.22),darksteel,.09)
for i in range(3):
    for j in range(6):
        x=-1.05+j*.42;y=3.10+i*.48
        cube('Core execution block',(x,y,.74),(.34,.37,.19),silicon,.035)
        for k in range(3):cube('Core micro interconnect',(x-.11+k*.11,y,.845),(.025,.29,.018),gold,.004)
cube('Cache SRAM substrate',(0,1.18,.55),(2.96,1.96,.20),darksteel,.07)
for row in range(4):
    for col in range(8):
        x=-1.25+col*.35;y=.48+row*.45
        cube('SRAM bit group',(x,y,.69),(.29,.35,.13),cell,.025)
        for k in range(2):cube('SRAM micro trace',(x-.08+k*.16,y,.77),(.023,.26,.018),gold,.004)
# Tag/valid metadata beside the SRAM bank (schematic, not a literal transistor layout).
for row in range(4):
    y=.48+row*.45
    cube('Tag comparator',(1.61,y,.68),(.22,.29,.16),silicon,.025)
    cube('Valid bit pad',(-1.61,y,.68),(.22,.29,.16),cell,.025)
# A separate DRAM package, with selected source cache line modeled as 8 groups.
cube('DRAM module carrier',(0,-3.53,.10),(4.35,3.38,.30),sub,.12)
cube('DRAM exposed die',(0,-3.53,.34),(3.90,2.91,.24),silicon,.075)
for row in range(5):
    for col in range(8):
        x=-1.4+col*.40;y=-4.56+row*.50
        cube('DRAM bank cell',(x,y,.52),(.33,.39,.16),ramcell,.025)
        for k in range(2):cube('DRAM micro trace',(x-.08+k*.16,y,.615),(.022,.29,.015),gold,.004)
for j in range(14):
    x=-1.71+j*.263
    for y in (-5.0,-2.06):cube('DRAM contact',(x,y,.25),(.14,.12,.08),gold,.012)
# Physical traces and separate schematic signal channel with connected endpoints.
for j in range(10):
    x=-1.62+j*.36
    tube('Board data trace',[(x,-.22,.005),(x,-.71,.005),(x*.87,-1.12,.005),(x*.87,-1.96,.005)],gold,.025)
for j in range(6):
    x=-1.2+j*.48
    tube('On-die interconnect',[(x,2.72,.52),(x,2.32,.52),(x,2.14,.52)],gold,.028)
core_p=(0,3.04,z);cache_p=(0,1.80,z);ram_p=(0,-3.06,z)
short=[core_p,(0,2.64,z),(0,2.15,z),cache_p]
long=[cache_p,(1.40,1.80,z),(1.40,-1.20,z),(.75,-2.15,z),(.75,-3.06,z),ram_p]
basewire=mat('Schematic bus',(.09,.36,.48),.3,.32,.10)
for path in (short,long):tube('Teaching bus',path,basewire,.045)
def along(points,t):
    vs=[Vector(p) for p in points];ls=[(b-a).length for a,b in zip(vs,vs[1:])]
    d=max(0,min(1,t))*sum(ls)
    for a,b,l in zip(vs,vs[1:],ls):
        if d<=l:return a.lerp(b,d/l)
        d-=l
    return vs[-1]
def packet(name,path,start,end,m,r=.10):
    o=sphere(name,path[0],r,m)
    for f in range(1,N+1):
        t=(f-1)/FPS;q=(t-start)/(end-start)
        o.location=along(path,q);o.scale=(1,1.55,1) if 0<=q<=1 else (0,0,0)
        o.keyframe_insert(data_path='location',frame=f);o.keyframe_insert(data_path='scale',frame=f)
# First read: request / tag miss / lower memory / data-line refill / return.
packet('First read address',short,1.15,3.1,request)
packet('Read miss request',long,5.0,8.65,request)
for i in range(4):
    packet('Memory data burst '+str(i),list(reversed(long)),9.0+i*.36,12.4+i*.36,data,.095)
packet('First requested word',list(reversed(short)),13.65,15.30,data)
# Same read: cache hit; no external-memory request.
packet('Repeated read address',short,16.05,17.0,request)
packet('Cache hit data',list(reversed(short)),17.65,18.7,data)
def state(o,on,off=99):
    for f in range(1,N+1):
        t=(f-1)/FPS;q=1 if on<=t<off else 0
        o.scale=(q,q,q);o.keyframe_insert(data_path='scale',frame=f)
# Highlight the matching source row, then the stored copy. Valid only after last burst.
for i in range(8):
    x=-1.4+i*.40
    state(cube('Requested DRAM line',(x,-3.06,.64),(.31,.35,.085),data,.02),8.65,13.50)
    x=-1.25+i*.35
    state(cube('Filled SRAM cache line',(x,1.38,.80),(.27,.32,.085),hit,.02),13.5)
state(cube('Tag mismatch indicator',(1.61,1.38,.80),(.20,.27,.08),miss,.02),3.10,5.0)
state(cube('Valid cache tag',(1.61,1.38,.80),(.20,.27,.08),hit,.02),13.5)
state(cube('Valid bit set',(-1.61,1.38,.80),(.20,.27,.08),hit,.02),13.5)
# Lit core indicator on return; the cached copy persists through final overview.
state(cube('Completed first read',(0,3.74,.87),(.34,.25,.10),data,.03),15.30,16.0)
state(cube('Completed cache hit',(0,3.74,.87),(.34,.25,.10),hit,.03),18.70)
# Studio lighting and continuous camera.
def light(name,loc,energy,size,color):
    d=bpy.data.lights.new(name,'AREA');d.energy=energy;d.shape='DISK';d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);S.collection.objects.link(o);o.location=loc;o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
light('Cool key',(-6,5,11),2300,7,(.92,.96,1))
light('Warm fill',(6,-2,7),1600,6,(1,.82,.64))
light('Blue rim',(0,8,5),1800,5,(.60,.82,1))
d=bpy.data.cameras.new('Studio camera');cam=bpy.data.objects.new('Studio camera',d);S.collection.objects.link(cam);S.camera=cam
d.type='ORTHO';d.sensor_fit='VERTICAL'
shots=[(0,(0,2.56,.5),8.2),(4,(0,.20,.5),12.3),(8,(0,-.65,.5),13.5),(13,(0,2.32,.5),8.0),(17,(0,2.46,.5),8.1),(21,(0,0,.5),17.4)]
def smooth(x):x=max(0,min(1,x));return x*x*(3-2*x)
def shot_index(t):return max(i for i,(a,*_) in enumerate(shots) if a<=t)
def camera_pose(t):
    i=shot_index(t);start,p,scale=shots[i]
    if i and t-start<.72:
        _,prev,old=shots[i-1];q=smooth((t-start)/.72)
        p=Vector(prev).lerp(Vector(p),q);scale=old+(scale-old)*q
    else:p=Vector(p)
    cam.location=p+Vector((1.10+.07*sin(t*.48),-2.5,24))
    cam.rotation_euler=(p-cam.location).to_track_quat('-Z','Y').to_euler();d.ortho_scale=scale
for f in range(1,N+1):
    camera_pose((f-1)/FPS)
    cam.keyframe_insert(data_path='location',frame=f);cam.keyframe_insert(data_path='rotation_euler',frame=f);d.keyframe_insert(data_path='ortho_scale',frame=f)
anchors=[
    [('CPU CORE',(0,3.62,.85)),('CACHE',(0,1.38,.80))],
    [('CACHE MISS',(1.61,1.38,.80)),('MAIN MEMORY',(0,-3.06,.64))],
    [('CACHE LINE',(0,1.38,.80)),('READ DATA',(0,-3.06,.64))],
    [('CPU CORE',(0,3.62,.85)),('VALID LINE',(0,1.38,.80))],
    [('SAME REQUEST',(0,3.04,z)),('CACHE HIT',(1.61,1.38,.80))],
    [('CPU + CACHE',(0,2.34,.56)),('MAIN MEMORY',(0,-3.53,.64))]
]
focus=[
    [(-1.8,.20,.1),(1.8,4.55,1.1)],
    [(-1.9,-4.2,.1),(1.9,2.2,1.1)],
    [(-1.9,-4.2,.1),(1.9,2.2,1.1)],
    [(-1.8,.25,.1),(1.8,4.5,1.1)],
    [(-1.8,.25,.1),(1.8,4.5,1.1)],
    [(-2.3,-5.3,.0),(2.3,5.1,1.1)]
]
def project(p):
    q=world_to_camera_view(S,cam,Vector(p));return [round(q.x*1080,2),round((1-q.y)*1920,2)]
os.makedirs('frames',exist_ok=True);os.makedirs('preview',exist_ok=True)
anchors_data={}
for f in range(1,N+1):
    t=(f-1)/FPS;S.frame_set(f);bpy.context.view_layer.update();i=shot_index(t)
    lo,hi=focus[i];cs=[project((x,y,z)) for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2])]
    labels=[{'text':name,'point':project(p)} for name,p in anchors[i]]
    settled=i==0 or t-shots[i][0]>=.72
    anchors_data[str(f)]={'t':t,'shot':i,'settled':settled,'labels':labels,'focus':[min(p[0] for p in cs),min(p[1] for p in cs),max(p[0] for p in cs),max(p[1] for p in cs)]}
    if settled:
        for label in labels:
            x,y=label['point'];assert 24<x<1056 and 180<y<1530,(f,label)
with open('preview/anchors.json','w') as f:json.dump(anchors_data,f)
assert sum(o.type=='MESH' for o in S.objects)>100
assert all(len(o.data.vertices)>0 and len(o.data.polygons)>0 for o in S.objects if o.type=='MESH')
with open('preview/geometry.json','w') as f:json.dump({'blender':bpy.app.version_string,'meshes':sum(o.type=='MESH' for o in S.objects),'objects':len(S.objects),'native':[1080,1920,FPS],'frames':N,'samples':S.cycles.samples,'denoise':S.cycles.denoiser,'scope':'simplified single-level read-allocate cache; symbolic line and timing; no measured latency'},f,indent=2)
S.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('preview/egi_cache_v2.blend'))
print('SCENE_PREPARED: native 1080x1920, 30fps, 32 samples, OIDN')
