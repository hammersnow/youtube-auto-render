"""Shared native premium V2 scene toolkit. Topic geometry remains separate."""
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






def finish(shots, anchors, focus, scope, camera_plan=None):
    # Light rig and tracked shot poses.
    def light(name,loc,energy,size,color):
        d=bpy.data.lights.new(name,'AREA');d.energy=energy;d.shape='DISK';d.size=size;d.color=color
        o=bpy.data.objects.new(name,d);S.collection.objects.link(o);o.location=loc;o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
    light('Cool key',(-6,5,11),2300,7,(.92,.96,1))
    light('Warm fill',(6,-2,7),1600,6,(1,.82,.64))
    light('Blue rim',(0,8,5),1800,5,(.60,.82,1))
    d=bpy.data.cameras.new('Studio camera');cam=bpy.data.objects.new('Studio camera',d);S.collection.objects.link(cam);S.camera=cam
    d.type='ORTHO';d.sensor_fit='VERTICAL'
    
    def smooth(x):x=max(0,min(1,x));return x*x*(3-2*x)
    def shot_index(t):return max(i for i,(a,*_) in enumerate(shots) if a<=t)
    if camera_plan is not None:
        from mathutils import Matrix
        from egi_scene_schema import camera_pose as authored_pose
        up=Vector(camera_plan['up']).normalized()
    def camera_pose(t):
        if camera_plan is not None:
            p,offset,scale=authored_pose(camera_plan,t)
            p=Vector(p);offset=Vector(offset)
            back=offset.normalized()
            right=up.cross(back).normalized()
            vertical=back.cross(right).normalized()
            cam.location=p+offset
            cam.rotation_euler=Matrix((right,vertical,back)).transposed().to_euler()
            d.ortho_scale=scale
            return
        i=shot_index(t);start,p,scale=shots[i]
        if i and t-start<.72:
            _,prev,old=shots[i-1];q=smooth((t-start)/.72)
            p=Vector(prev).lerp(Vector(p),q);scale=old+(scale-old)*q
        else:p=Vector(p)
        cam.location=p+Vector((-2.0+.08*sin(t*.48),-2.5,24))
        cam.rotation_euler=(p-cam.location).to_track_quat('-Z','Y').to_euler();d.ortho_scale=scale
    for f in range(1,N+1):
        camera_pose((f-1)/FPS)
        cam.keyframe_insert(data_path='location',frame=f);cam.keyframe_insert(data_path='rotation_euler',frame=f);d.keyframe_insert(data_path='ortho_scale',frame=f)
    def project(p):
        q=world_to_camera_view(S,cam,Vector(p));return [round(q.x*1080,2),round((1-q.y)*1920,2)]
    os.makedirs('frames',exist_ok=True);os.makedirs('preview',exist_ok=True)
    anchors_data={}
    for f in range(1,N+1):
        t=(f-1)/FPS;S.frame_set(f);bpy.context.view_layer.update();i=shot_index(t)
        lo,hi=focus[i];cs=[project((x,y,z)) for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2])]
        labels=[{'text':name,'point':project(p)} for name,p in anchors[i]]
        settled=(t-shots[i][0]>=camera_plan['beats'][i]['move']) if camera_plan is not None else (i==0 or t-shots[i][0]>=.72)
        anchors_data[str(f)]={'t':t,'shot':i,'settled':settled,'labels':labels,'focus':[min(p[0] for p in cs),min(p[1] for p in cs),max(p[0] for p in cs),max(p[1] for p in cs)]}
        if settled:
            for label in labels:
                x,y=label['point'];assert 24<x<1056 and 180<y<1530,(f,label)
    with open('preview/anchors.json','w') as f:json.dump(anchors_data,f)
    assert sum(o.type=='MESH' for o in S.objects)>100
    assert all(len(o.data.vertices)>0 and len(o.data.polygons)>0 for o in S.objects if o.type=='MESH')
    with open('preview/geometry.json','w') as f:json.dump({'blender':bpy.app.version_string,'meshes':sum(o.type=='MESH' for o in S.objects),'objects':len(S.objects),'native':[1080,1920,FPS],'frames':N,'samples':S.cycles.samples,'denoise':S.cycles.denoiser,'scope':scope},f,indent=2)
    S.frame_set(1);bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath('preview/egi_queue_v2.blend'))
    print('SCENE_PREPARED: native 1080x1920, 30fps, 32 samples, OIDN')
    
