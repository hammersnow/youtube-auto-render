"""Original pulsed LiDAR range measurement cutaway; schematic visible rays, illustrative time.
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




# Original sensor, scanning optics, two calibration surfaces and point-return geometry.
pcb=mat('Teal electronics',(.025,.17,.15),.08,.36)
gold=mat('Gold contact',(.81,.48,.14),.78,.24)
housing=mat('Anodised enclosure',(.085,.14,.21),.72,.3)
glass=mat('Cutaway optics',(.16,.48,.66),.22,.18)
amber=mat('Outgoing teaching pulse',(1,.40,.055),0,.24,7)
cyan=mat('Returned teaching pulse',(.06,.79,1),0,.22,8)
ambertrail=mat('Outgoing schematic path',(.85,.25,.03),0,.35,1.3)
cyantrail=mat('Return schematic path',(.045,.55,.82),0,.35,1.5)
targetmat=mat('Calibration ceramic',(.58,.63,.68),.08,.49)
mark=mat('Return point',(.04,.85,.51),0,.24,4)
z=.95
cube('Navy floor',(0,0,-.70),(20,25,.30),bg,0)
cube('Machined optical test rail',(0,0,-.26),(5.15,13.3,.33),housing,.13)
for x in (-2.12,2.12):
    cube('Rail strip',(x,0,-.045),(.16,12.6,.11),steel,.03)
    for i in range(24):
        y=-5.8+i*.5
        cube('Rail graduation',(x+(.16 if x<0 else -.16),y,.019),(.12 if i%4 else .24,.035,.025),gold,.004)
# Emitter and receiver are close to one another in a simplified direct-ToF sensor.
cube('Sensor base',(0,4.32,.13),(3.94,2.30,.37),housing,.10)
cube('Sensor PCB',(0,4.32,.39),(3.60,2.02,.11),pcb,.07)
for j in range(9):
    x=-1.40+j*.35
    cube('SMD package',(x,5.07,.53),(.22,.27,.17),rubber,.025)
    for k in (-1,1):
        cube('Solder pad',(x,5.07+k*.15,.47),(.23,.07,.045),gold,.006)
for x in (-1.62,1.62):
    for y in (3.52,5.10):cyl('Mounting bolt',(x,y,.48),.095,.09,steel,verts=24)
for x,side in [(-.29,'TX'),(.29,'RX')]:
    cube(side+' driver chip',(x,4.70,.52),(.40,.44,.16),darksteel,.04)
    for j in range(5):
        for k in (-1,1):
            cube(side+' chip pin',(x+k*.23,4.52+j*.09,.47),(.10,.044,.035),gold,.006)
    cube(side+' optical block',(x,4.12,.68),(.47,.63,.43),housing,.065)
    cyl(side+' lens barrel',(x,3.85,z),.212,.46,steel,(pi/2,0,0),48)
    cyl(side+' optical face',(x,3.60,z),.168,.075,glass,(pi/2,0,0),48)
    cyl(side+' active aperture',(x,3.55,z),.078,.030,amber if side=='TX' else cyantrail,(pi/2,0,0),32)
for j in range(6):
    x=-1.40+j*.56
    tube('Timing circuit trace',[(x,4.80,.45),(x,4.42,.45),(x*.35,4.42,.45),(x*.35,4.18,.45)],gold,.016)
cube('Timing processor',(1.22,4.52,.54),(.58,.55,.22),silicon if 'silicon' in globals() else darksteel,.05)
for j in range(5):
    for k in (-1,1):
        cube('Timing chip pin',(1.22+k*.34,4.30+j*.11,.47),(.16,.05,.038),gold,.007)
# Separate calibrated targets with unobstructed sightlines. Two distances are illustrative.
tx=Vector((-.29,3.53,z));rx=Vector((.29,3.53,z))
near=Vector((-1.36,.42,z));far=Vector((1.26,-3.12,z))
def target(name,p):
    cube(name+' footing',(p.x,p.y-.35,.13),(1.72,1.32,.30),housing,.09)
    cube(name+' pedestal',(p.x,p.y-.35,.46),(.53,.60,.65),steel,.065)
    cube(name+' target face',(p.x,p.y-.10,z),(1.54,.20,1.36),targetmat,.035)
    for i in range(3):
        for j in range(3):
            cube(name+' reference tile',(p.x-.46+i*.46,p.y+.012,z-.40+j*.40),(.36,.028,.29),steel if (i+j)%2 else targetmat,.012)
    for x in (p.x-.63,p.x+.63):
        for zz in (z-.52,z+.52):
            cyl(name+' face bolt',(x,p.y+.03,zz),.052,.035,gold,(pi/2,0,0),16)
target('Near',near);target('Far',far)
# Symbolic paths represent selected rays, not visible real-world laser beams or intensity.
def show(o,first,last):
    for f in (1,max(1,int(first*FPS)+1),min(N,int(last*FPS)+1),N):
        o.hide_render=not(first<=(f-1)/FPS<last);o.keyframe_insert(data_path='hide_render',frame=f)
def pulse(name,a,b,t0,t1,m,r=.10):
    o=sphere(name,a,r,m)
    direction=b-a
    o.rotation_euler=direction.to_track_quat('Y','Z').to_euler()
    for f in range(1,N+1):
        t=(f-1)/FPS;q=(t-t0)/(t1-t0)
        o.location=a.lerp(b,max(0,min(1,q)))
        o.scale=(.85,2.3,.85) if 0<=q<=1 else (0,0,0)
        o.keyframe_insert(data_path='location',frame=f);o.keyframe_insert(data_path='scale',frame=f)
def flash(name,p,events,m,r=.14):
    o=sphere(name,p,r,m)
    for f in range(1,N+1):
        t=(f-1)/FPS;q=max(math.exp(-((t-e)/.20)**2) for e in events)
        o.scale=(q,q,q);o.keyframe_insert(data_path='scale',frame=f)
# Near and far demonstrations: farther path takes longer in the same slow-motion scale.
near_t=(4.20,5.45,6.70);far_t=(9.10,11.55,14.00)
for name,p,timing in [('Near',near,near_t),('Far',far,far_t)]:
    t0,t1,t2=timing
    out=tube(name+' outbound ray',[tx,p],ambertrail,.034)
    back=tube(name+' returned ray',[p,rx],cyantrail,.034)
    show(out,t0,t1+.12);show(back,t1,t2+.18)
    pulse(name+' emitted pulse',tx,p,t0,t1,amber)
    pulse(name+' reflected pulse',p,rx,t1,t2,cyan,.085)
    flash(name+' reflected point',p,[t1],cyan,.19)
flash('Receiver arrival',rx,[near_t[2],far_t[2]],cyan,.13)
flash('Emitter launch',tx,[near_t[0],far_t[0]],amber,.13)
# Timing result indicators on the sensor PCB; distinct from optical path.
def persist(o,start):
    for f in (1,int(start*FPS)+1,N):
        q=1 if (f-1)/FPS>=start else 0
        o.scale=(q,q,q);o.keyframe_insert(data_path='scale',frame=f)
for i,t in enumerate([near_t[2],far_t[2]]):
    persist(cube('Received measurement LED',(.87+i*.31,3.64,.53),(.22,.24,.10),mark,.035),t)
# Final scene records range returns at sampled points, not a fictional full scan.
for i,p in enumerate([near,far]):
    for x in (-.34,0,.34):
        for zz in (-.25,0,.25):
            q=p+Vector((x,.05,zz))
            persist(sphere('Illustrative sampled surface point',q,.045,mark),18.0+i*.6)
# Light rig and tracked shot poses.
def light(name,loc,energy,size,color):
    d=bpy.data.lights.new(name,'AREA');d.energy=energy;d.shape='DISK';d.size=size;d.color=color
    o=bpy.data.objects.new(name,d);S.collection.objects.link(o);o.location=loc;o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
light('Cool key',(-6,5,11),2300,7,(.92,.96,1))
light('Warm fill',(6,-2,7),1600,6,(1,.82,.64))
light('Blue rim',(0,8,5),1800,5,(.60,.82,1))
d=bpy.data.cameras.new('Studio camera');cam=bpy.data.objects.new('Studio camera',d);S.collection.objects.link(cam);S.camera=cam
d.type='ORTHO';d.sensor_fit='VERTICAL'
shots=[(0,(0,3.88,.55),7.6),(4,(0,1.94,.65),10.4),(8,(0,.20,.65),15.7),(15,(0,3.88,.55),7.6),(18,(0,.20,.65),16.6),(21,(0,.20,.65),17.4)]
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
    [('LASER EMITTER',tuple(tx)),('RECEIVER',tuple(rx))],
    [('OUT AND BACK',tuple(rx)),('NEAR TARGET',tuple(near))],
    [('SENSOR',tuple(rx)),('FAR TARGET',tuple(far))],
    [('TIMING CHIP',(1.22,4.52,.65)),('DETECTOR',tuple(rx))],
    [('NEAR RETURN',tuple(near)),('FAR RETURN',tuple(far))],
    [('LIDAR SENSOR',tuple(rx)),('DISTANCE POINT',tuple(far))]
]
focus=[
    [(-1.8,3.15,.1),(1.8,5.25,1.3)],
    [(-2.1,.0,.1),(1.5,4.3,1.5)],
    [(-2.1,-3.8,.1),(2.1,4.3,1.5)],
    [(-1.8,3.15,.1),(1.8,5.25,1.3)],
    [(-2.1,-3.8,.1),(2.1,4.3,1.5)],
    [(-2.1,-3.8,.1),(2.1,4.3,1.5)]
]
def project(p):
    q=world_to_camera_view(S,cam,Vector(p));return [round(q.x*1080,2),round((1-q.y)*1920,2)]
os.makedirs('frames',exist_ok=True);os.makedirs('preview',exist_ok=True)
anchors_data={}
flash_events=[(tx,near_t[0]),(near,near_t[1]),(rx,near_t[2]),(tx,far_t[0]),(far,far_t[1]),(rx,far_t[2])]
for f in range(1,N+1):
    t=(f-1)/FPS;S.frame_set(f);bpy.context.view_layer.update();i=shot_index(t)
    lo,hi=focus[i];cs=[project((x,y,z)) for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2])]
    labels=[{'text':name,'point':project(p)} for name,p in anchors[i]]
    settled=i==0 or t-shots[i][0]>=.72
    flashes=[{'point':project(p),'strength':math.exp(-((t-e)/.23)**2)} for p,e in flash_events if abs(t-e)<.4]
    anchors_data[str(f)]={'t':t,'shot':i,'settled':settled,'labels':labels,'flashes':flashes,'focus':[min(p[0] for p in cs),min(p[1] for p in cs),max(p[0] for p in cs),max(p[1] for p in cs)]}
    if settled:
        for label in labels:
            x,y=label['point'];assert 24<x<1056 and 180<y<1530,(f,label)
with open('preview/anchors.json','w') as f:json.dump(anchors_data,f)
assert sum(o.type=='MESH' for o in S.objects)>100
assert all(len(o.data.vertices)>0 and len(o.data.polygons)>0 for o in S.objects if o.type=='MESH')
with open('preview/geometry.json','w') as f:json.dump({'blender':bpy.app.version_string,'meshes':sum(o.type=='MESH' for o in S.objects),'objects':len(S.objects),'native':[1080,1920,FPS],'frames':N,'samples':S.cycles.samples,'denoise':S.cycles.denoiser,'scope':'symbolic direct time-of-flight sensor with two range targets; slow motion and visible paths are teaching aids; no calibration claim'},f,indent=2)
S.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('preview/egi_lidar_v2.blend'))
print('SCENE_PREPARED: native 1080x1920, 30fps, 32 samples, OIDN')
