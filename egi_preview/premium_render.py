"""Render committed scene data or a reviewed native Python module, using the same premium toolkit."""
import json,os,runpy,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'egi_preview'))
sys.path.insert(0,str(ROOT/'scripts'))
from egi_scene_schema import validate_scene
e=next(x for x in json.loads((ROOT/'config/egi_production_queue.json').read_text())['episodes'] if x['slug']==os.environ['EGI_EPISODE'])
slug=e['slug']
if e.get('scene_type','python')=='python':
    runpy.run_path(str(ROOT/'egi_preview/premium_episodes'/f'{slug}.py'),run_name='__main__')
else:
    import premium_scene_common as b
    from mathutils import Vector
    d=validate_scene(json.loads((ROOT/'egi_preview/premium_scenes'/f'{slug}.json').read_text()))
    mats={k:b.mat(k,v['rgb'],v['metal'],v['rough'],v['emission']) for k,v in d['materials'].items()}
    # Scoped experiment: retain the native Cycles pipeline and all other episodes.
    if d.get('style')=='comic-v1' or (slug=='microwave_door_mesh' and e['revision']==2):
        b.S.view_settings.view_transform='Standard'
        # Cycles-compatible stepped illustration shading; no Eevee Shader-to-RGB.
        # A fixed world-space directional key produces coherent bands across meshes.
        for k,m in mats.items():
            v=d['materials'][k]
            if v['emission']>0 or k=='floor':
                continue
            nt=m.node_tree
            n=nt.nodes
            link=nt.links.new
            n.clear()
            geo=n.new('ShaderNodeNewGeometry')
            dot=n.new('ShaderNodeVectorMath')
            dot.operation='DOT_PRODUCT'
            dot.inputs[1].default_value=(-.35,.45,.82)
            link(geo.outputs['Normal'],dot.inputs[0])
            ramp=n.new('ShaderNodeValToRGB')
            ramp.color_ramp.interpolation='CONSTANT'
            def tone(scale):
                return (*[min(1,c*scale) for c in v['rgb']],1)
            els=ramp.color_ramp.elements
            els[0].position=0.0;els[0].color=tone(.40)
            els[1].position=.66;els[1].color=tone(1.0)
            els.new(.26).color=tone(.72)
            link(dot.outputs['Value'],ramp.inputs['Fac'])
            ink=n.new('ShaderNodeEmission')
            link(ramp.outputs['Color'],ink.inputs['Color'])
            diffuse=n.new('ShaderNodeBsdfDiffuse')
            diffuse.inputs['Color'].default_value=(*v['rgb'],1)
            mix=n.new('ShaderNodeMixShader')
            mix.inputs[0].default_value=.78
            link(diffuse.outputs[0],mix.inputs[1])
            link(ink.outputs[0],mix.inputs[2])
            out=n.new('ShaderNodeOutputMaterial')
            link(mix.outputs[0],out.inputs['Surface'])
    objs={}
    # Per-object cutaway fade, sharing only identical authored profiles.
    # Keep mesh/transform in place; do not replace the appliance with a new scene.
    fade_cache={}
    def apply_opacity(obj,keys):
        original=obj.data.materials[0]
        key=(original.name,tuple(tuple(k) for k in keys))
        if key not in fade_cache:
            m=original.copy()
            m.name=original.name+' / cutaway '+str(len(fade_cache))
            nt=m.node_tree
            out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
            surface=out.inputs['Surface']
            shader=surface.links[0].from_socket
            nt.links.remove(surface.links[0])
            transparent=nt.nodes.new('ShaderNodeBsdfTransparent')
            mix=nt.nodes.new('ShaderNodeMixShader')
            nt.links.new(transparent.outputs[0],mix.inputs[1])
            nt.links.new(shader,mix.inputs[2])
            nt.links.new(mix.outputs[0],surface)
            for t,opacity in keys:
                mix.inputs[0].default_value=opacity
                mix.inputs[0].keyframe_insert(data_path='default_value',frame=min(b.N,1+round(t*b.FPS)))
            fade_cache[key]=m
        obj.data.materials[0]=fade_cache[key]
    if any('opacity' in o for o in d['objects']):
        b.S.cycles.transparent_max_bounces=max(32,b.S.cycles.transparent_max_bounces)
    def make(o):
        k=o['kind'];n=o['name'];p=o.get('loc',[0,0,0]);r=o.get('rot',[0,0,0]);m=mats.get(o.get('material'))
        if k=='group':return b.empty(n,p)
        if k=='cube':x=b.cube(n,p,o['dim'],m,o.get('bevel',.025));x.rotation_euler=r
        elif k=='cyl':x=b.cyl(n,p,o['radius'],o['depth'],m,r)
        elif k=='sphere':x=b.sphere(n,p,o['radius'],m)
        elif k=='torus':x=b.torus(n,p,o['major'],o['minor'],m,r)
        elif k=='tube':x=b.tube(n,o['points'],m,o['radius'])
        elif k=='annulus':
            x=b.annulus(n,(0,0,0),o['inner'],o['outer'],-o['depth']/2,o['depth']/2,m,o['start'],o['end'],48)
            x.location=p;x.rotation_euler=r
        return x
    for o in d['objects']:
        if o['kind']=='group':objs[o['name']]=make(o)
    for o in d['objects']:
        if o['kind']=='group':continue
        x=make(o);objs[o['name']]=x
        if 'opacity' in o:apply_opacity(x,o['opacity'])
        if o.get('parent'):b.parent_keep(x,objs[o['parent']])
    def along(points,q):
        ps=[Vector(p) for p in points];ls=[(y-x).length for x,y in zip(ps,ps[1:])]
        dist=max(0,min(1,q))*sum(ls)
        for x,y,l in zip(ps,ps[1:],ls):
            if l and dist<=l:return x.lerp(y,dist/l)
            dist-=l
        return ps[-1]
    for o in d['objects']:
        x=objs[o['name']]
        for prop,frames in o.get('animate',{}).items():
            for f in frames:
                setattr(x,prop,f[1:]);x.keyframe_insert(data_path=prop,frame=min(b.N,1+round(f[0]*b.FPS)))
        if 'travel' in o or 'visible' in o:
            for f in range(1,b.N+1):
                t=(f-1)/b.FPS
                visible=any(a<=t<z for a,z in o.get('visible',[[0,24]]))
                if 'travel' in o:
                    a=o['travel'];q=(t-a['start'])/(a['end']-a['start'])
                    visible=visible and 0<=q<1
                    x.location=along(a['points'],(max(0,min(1,q))*a['cycles']+a['phase'])%1)
                    x.keyframe_insert(data_path='location',frame=f)
                x.hide_render=not visible;x.keyframe_insert(data_path='hide_render',frame=f)
    b.finish(d['shots'],d['anchors'],d['focus'],d['scope'],camera_plan=d.get('camera'))
