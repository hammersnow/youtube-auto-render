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
def camera_pose(plan,t):
    """Cut at cue boundaries; smooth only the requested initial movement."""
    i=max(i for i,start in enumerate(TIMES) if start<=t)
    beat=plan['beats'][i]
    move=beat['move']
    q=min(1,max(0,(t-TIMES[i])/move)) if move else 1
    q=q*q*(3-2*q)
    a,b=beat['from'],beat['to']
    if q==1:return b
    if q==0:return a
    return [[x+(y-x)*q for x,y in zip(a[j],b[j])] for j in (0,1)]+[a[2]+(b[2]-a[2])*q]

def validate_camera(plan):
    need(isinstance(plan,dict) and set(plan)=={'up','beats'},'camera plan')
    up=plan['up']
    need(vec(up,3,-1,1) and sum(x*x for x in up)>.5,'camera up')
    beats=plan['beats']
    need(isinstance(beats,list) and len(beats)==6,'camera beats')
    for i,beat in enumerate(beats):
        need(isinstance(beat,dict) and set(beat)=={'from','to','move'},'camera beat')
        need(number(beat['move'],0,min(2,([4,8,13,18,21,24][i]-TIMES[i])-1)),'camera movement')
        for p in (beat['from'],beat['to']):
            need(isinstance(p,list) and len(p)==3 and vec(p[0]) and vec(p[1]) and number(p[2],.8,25),'camera pose')
            need(sum(x*x for x in p[1])>=25,'camera distance')
        if beat['move']==0:need(beat['from']==beat['to'],'stationary beat')
    # Validate every native frame, including interpolation (no zero or parallel basis).
    for frame in range(720):
        p,offset,scale=camera_pose(plan,frame/30)
        a=sum(x*x for x in offset);b=sum(x*x for x in up)
        dot=sum(x*y for x,y in zip(offset,up))
        need(a>=25 and dot*dot<a*b*.96,'degenerate camera basis')
    return plan

def validate_scene(d):
    required={'version','scope','materials','objects','shots','anchors','focus'}
    need(required<=set(d)<=required|{'style','camera'} and d['version']==1,'scene schema')
    if 'style' in d:need(d['style']=='comic-v1','scene style')
    if 'camera' in d:validate_camera(d['camera'])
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
        keys={'kind','name','loc','rot','material','parent','visible','animate','travel','opacity'}
        geometry={'cube':{'dim','bevel'},'cyl':{'radius','depth'},'sphere':{'radius'},'torus':{'major','minor'},'annulus':{'inner','outer','depth','start','end'},'tube':{'points','radius'},'group':set()}[kind]
        need(set(o)<=keys|geometry and vec(o.get('loc',[0,0,0])) and vec(o.get('rot',[0,0,0]),3,-100,100),'transform/keys')
        if kind=='group':need('parent' not in o and 'material' not in o and 'travel' not in o and 'visible' not in o and 'opacity' not in o,'group fields')
        else:need(o.get('material') in mats and ('parent' not in o or o['parent'] in groups),'material/parent')
        if kind=='cube':need(vec(o['dim'],3,.001,30) and number(o.get('bevel',.025),0,.2),'cube')
        if kind in ('sphere','cyl','tube'):need(number(o['radius'],.001,8),'radius')
        if kind in ('cyl','annulus'):need(number(o['depth'],.001,15),'depth')
        if kind=='torus':need(number(o['minor'],.001,2) and number(o['major'],o['minor']+.001,10),'torus')
        if kind=='annulus':need(number(o['inner'],.001,10) and number(o['outer'],o['inner']+.001,12) and number(o['start'],0,2*math.pi) and number(o['end'],o['start']+.001,2*math.pi+1e-8),'annulus')
        if kind=='tube':need(2<=len(o['points'])<=40 and all(vec(p) for p in o['points']),'tube path')
        if 'opacity' in o:
            keys=o['opacity']
            need(isinstance(keys,list) and 2<=len(keys)<=32,'opacity keys')
            prev=-1
            for k in keys:
                need(isinstance(k,list) and len(k)==2 and number(k[0],0,24) and k[0]>prev and number(k[1],0,1),'opacity key')
                prev=k[0]
            need(keys[0][0]==0 and keys[-1][0]==24,'opacity coverage')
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
        need(len(shot)==3 and shot[0]==TIMES[i] and vec(shot[1]) and number(shot[2],.8,25),'camera')
        need(1<=len(anchors)<=2 and all(len(a)==2 and isinstance(a[0],str) and 1<=len(a[0])<=28 and vec(a[1]) for a in anchors),'labels')
        need(len(focus)==2 and all(vec(p) for p in focus) and all(a<b for a,b in zip(*focus)),'focus')
    return d
