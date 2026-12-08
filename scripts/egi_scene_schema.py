"""Validate declarative Blender scenes. Data only; no scripts, imports or expressions."""
import math
ALLOWED={'cube','cyl','sphere','torus','annulus','tube','group'}
TIMES=[0,4,8,13,18,21]
def need(ok,why):
    if not ok:raise ValueError(why)
def number(v,lo=-30,hi=30):
    return type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi
def vec(v,n=3,lo=-30,hi=30):
    return isinstance(v,list) and len(v)==n and all(number(x,lo,hi) for x in v)
def validate_scene(d):
    need(set(d)=={'version','scope','materials','objects','shots','anchors','focus'} and d['version']==1,'scene schema')
    need(isinstance(d['scope'],str) and 10<=len(d['scope'])<=400,'scope')
    mats=d['materials'];need(isinstance(mats,dict) and 1<=len(mats)<=40,'materials')
    for k,v in mats.items():
        need(isinstance(k,str) and 1<=len(k)<=50 and set(v)=={'rgb','metal','rough','emission'} and vec(v['rgb'],3,0,1) and number(v['metal'],0,1) and number(v['rough'],0,1) and number(v['emission'],0,12),'material')
    objects=d['objects'];need(isinstance(objects,list) and 30<=len(objects)<=450,'objects')
    names=set();groups={o['name'] for o in objects if o.get('kind')=='group'}
    for o in objects:
        kind=o['kind'];name=o['name']
        need(kind in ALLOWED and isinstance(name,str) and 1<=len(name)<=80 and name not in names,'object name/type')
        names.add(name)
        keys={'kind','name','loc','rot','material','parent','visible','animate','travel'}
        geometry={'cube':{'dim','bevel'},'cyl':{'radius','depth'},'sphere':{'radius'},'torus':{'major','minor'},'annulus':{'inner','outer','depth','start','end'},'tube':{'points','radius'},'group':set()}[kind]
        need(set(o)<=keys|geometry and vec(o.get('loc',[0,0,0])) and vec(o.get('rot',[0,0,0]),3,-100,100),'transform/keys')
        if kind=='group':need('parent' not in o and 'material' not in o and 'travel' not in o and 'visible' not in o,'group fields')
        else:need(o.get('material') in mats and ('parent' not in o or o['parent'] in groups),'material/parent')
        if kind=='cube':need(vec(o['dim'],3,.001,30) and number(o.get('bevel',.025),0,.2),'cube')
        if kind in ('sphere','cyl','tube'):need(number(o['radius'],.001,8),'radius')
        if kind in ('cyl','annulus'):need(number(o['depth'],.001,15),'depth')
        if kind=='torus':need(number(o['minor'],.001,2) and number(o['major'],o['minor']+.001,10),'torus')
        if kind=='annulus':need(number(o['inner'],.001,10) and number(o['outer'],o['inner']+.001,12) and number(o['start'],0,2*math.pi) and number(o['end'],o['start']+.001,2*math.pi+1e-8),'annulus')
        if kind=='tube':need(2<=len(o['points'])<=40 and all(vec(p) for p in o['points']),'tube path')
        if 'visible' in o:
            prev=-1
            for w in o['visible']:
                need(vec(w,2,0,24) and prev<=w[0]<w[1],'visibility');prev=w[1]
        for prop,frames in o.get('animate',{}).items():
            need(prop in ('location','rotation_euler','scale') and 2<=len(frames)<=100,'animation')
            prev=-1
            for f in frames:
                need(isinstance(f,list) and len(f)==4 and number(f[0],0,24) and f[0]>prev and vec(f[1:],3,0 if prop=='scale' else -100,100),'keyframe');prev=f[0]
        if 'travel' in o:
            t=o['travel'];need(kind=='sphere' and 'parent' not in o and 'location' not in o.get('animate',{}) and set(t)=={'points','start','end','cycles','phase'} and 2<=len(t['points'])<=40 and all(vec(p) for p in t['points']) and number(t['start'],0,24) and number(t['end'],t['start']+.01,24) and number(t['cycles'],.1,30) and number(t['phase'],0,1),'travel')
    need(len(d['shots'])==len(d['anchors'])==len(d['focus'])==6,'shots')
    for i,(shot,anchors,focus) in enumerate(zip(d['shots'],d['anchors'],d['focus'])):
        need(len(shot)==3 and shot[0]==TIMES[i] and vec(shot[1]) and number(shot[2],3,25),'camera')
        need(1<=len(anchors)<=2 and all(len(a)==2 and isinstance(a[0],str) and 1<=len(a[0])<=28 and vec(a[1]) for a in anchors),'labels')
        need(len(focus)==2 and all(vec(p) for p in focus) and all(a<b for a,b in zip(*focus)),'focus')
    return d
