"""CPU Kokoro narration and fixed-safe-area captions; no paid inference API."""
import json, subprocess, wave, os
from pathlib import Path
import numpy as np
import soundfile as sf
import torch
from kokoro import KPipeline
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops
R=24000
DURATION=24
N=DURATION*30
CUES=[
(0,4,"How can a laser measure distance? It starts with a pulse.","LASER PULSE"),
(4,8,"Light hits a nearby object. Some reflects back to the receiver.","ROUND TRIP"),
(8,15,"A farther object takes longer to return the pulse. The sensor measures that delay.","LONGER FLIGHT TIME"),
(15,18,"Multiply the round-trip time by light speed, then divide by two.","DISTANCE = c x TIME / 2"),
(18,21,"Repeat in different directions to build a map of distances.","SAMPLE MULTIPLE RANGES"),
(21,23,"Light becomes a ruler.","LIGHT BECOMES A RULER")]
def run(*args):subprocess.run(args,check=True)
torch.set_num_threads(min(4,os.cpu_count() or 1))
pipe=KPipeline(lang_code='a',device='cpu',repo_id='hexgrad/Kokoro-82M')
mix=np.zeros(R*DURATION,dtype=np.float32);meta=[]
for i,(start,end,words,caption) in enumerate(CUES):
    chunks=[np.asarray(a.detach().cpu() if hasattr(a,'detach') else a,dtype=np.float32) for _,_,a in pipe(words,voice='af_heart',speed=1.)]
    assert chunks,words
    y=np.concatenate(chunks)
    available=end-start-.20
    if len(y)>available*R:
        sf.write(f'preview/cue-{i}.wav',y,R)
        tempo=len(y)/R/available
        raw=subprocess.check_output(['ffmpeg','-v','error','-i',f'preview/cue-{i}.wav','-af',f'atempo={tempo:.6f}','-f','f32le','-ar',str(R),'-ac','1','-'])
        y=np.frombuffer(raw,dtype='<f4')
    assert len(y)<=(end-start-.08)*R,(words,len(y)/R)
    assert np.max(np.abs(y))>.01,words
    pos=int((start+.05)*R)
    mix[pos:pos+len(y)]+=y*.87
    meta.append({'start':start,'end':end,'speech_seconds':len(y)/R,'text':words})
assert max(x['start']+.05+x['speech_seconds'] for x in meta)<=DURATION-1.0,meta
sf.write('preview/narration.wav',np.clip(mix,-1,1),R)
Path('preview/narration.json').write_text(json.dumps(meta,indent=2))
# Tracked screen-space labels use the actual camera/world projection.
bold='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
regular='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
def center(d,txt,y,size,col,font=bold):
    f=ImageFont.truetype(font,size)
    while d.textlength(txt,font=f)>820:
        size-=1;f=ImageFont.truetype(font,size)
    d.text((510,y),txt,font=f,fill=col,anchor='mm')
font=ImageFont.truetype(bold,35)
def tag(d,text,anchor,y,align):
    ax,ay=anchor
    w=int(d.textlength(text,font=font))+40;h=62
    x=54 if align=='left' else 954-w
    cy=y+h//2
    edge=x+w if ax>x+w else x if ax<x else max(x+12,min(x+w-12,ax))
    sy=cy if ax<x or ax>x+w else (y+h if ay>cy else y)
    joint=(edge+(18 if ax>edge else -18),sy)
    pts=[(edge,sy),joint,(ax,ay)]
    d.line(pts,fill='#08131f',width=9,joint='curve')
    d.line(pts,fill='#75e6e5',width=3,joint='curve')
    d.ellipse((ax-8,ay-8,ax+8,ay+8),fill='#0b1624',outline='#75e6e5',width=3)
    d.rounded_rectangle((x,y,x+w,y+h),radius=13,fill='#142b3c',outline='#75e6e5',width=2)
    d.text((x+20,cy),text,font=font,fill='#f3fbfc',anchor='lm')
frames=sorted(Path('frames').glob('f_*.png'))
preflight=os.environ.get('EGI_RENDER_MODE','preflight')=='preflight'
assert len(frames)==(5 if preflight else N),len(frames)
data=json.loads(Path('preview/anchors.json').read_text())
Path('composed').mkdir(exist_ok=True)
for p in frames:
    frame=int(p.stem.split('_')[1])
    info=data[str(frame)]
    im=Image.open(p).convert('RGB')
    assert im.size==(1080,1920),im.size
    box=info['focus'];mask=Image.new('L',im.size,65)
    dm=ImageDraw.Draw(mask)
    dm.rounded_rectangle((max(0,box[0]-100),max(0,box[1]-100),min(1080,box[2]+100),min(1920,box[3]+100)),radius=110,fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(115))
    darker=Image.blend(im,Image.new('RGB',im.size,'#091523'),.34)
    im=Image.composite(im,darker,mask)
    # Local optical bloom precisely follows projected core/cladding bounce points.
    # Teaching overlay only: no suggestion of real light escaping the cladding.
    for flash in info.get('flashes',[]):
        ax,ay=map(int,flash['point']);q=flash['strength']
        if not (50<ax<1030 and 195<ay<1510):continue
        radius=44
        box=(ax-radius,ay-radius,ax+radius,ay+radius)
        halo=Image.new('RGB',(2*radius,2*radius))
        hd=ImageDraw.Draw(halo)
        rr=12+int(6*q)
        hd.ellipse((radius-rr,radius-rr,radius+rr,radius+rr),fill=(int(120*q),int(225*q),int(255*q)))
        halo=halo.filter(ImageFilter.GaussianBlur(9))
        im.paste(ImageChops.add(im.crop(box),halo),box[:2])
        hd=ImageDraw.Draw(im)
        rr=3+int(5*q)
        hd.ellipse((ax-rr,ay-rr,ax+rr,ay+rr),fill=(int(150+105*q),int(220+35*q),255))
    d=ImageDraw.Draw(im)
    d.rectangle((0,0,1080,180),fill='#0b1624')
    d.rectangle((0,1530,1080,1920),fill='#0b1624')
    center(d,'EGI  /  CURIOSITY IN MOTION',62,28,'#64e0e0')
    center(d,'HOW LIDAR MEASURES DISTANCE',126,51,'#f4f8fb')
    if info['settled']:
        for k,item in enumerate(sorted(info['labels'],key=lambda x:x['point'][1])):
            tag(d,item['text'],item['point'],220 if k==0 else 1410,'left' if k==0 else 'right')
    center(d,CUES[info['shot']][3],1592,40,'#f4f8fb')
    center(d,'SCHEMATIC / SLOW MOTION',1660,26,'#a7bfd0',regular)
    center(d,'Ekrem Gökberk İşcan',1712,25,'#a7bfd0',regular)
    if preflight:im.save(f'preview/v2-frame-{frame:04d}.jpg',quality=96)
    else:im.save(f'composed/{frame-1:04d}.png')
if not preflight:
    run('ffmpeg','-y','-v','error','-framerate','30','-i','composed/%04d.png','-i','preview/narration.wav','-c:v','libx264','-crf','17','-preset','fast','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart','-t',str(DURATION),'preview/EGI_LiDAR_V2.mp4')
