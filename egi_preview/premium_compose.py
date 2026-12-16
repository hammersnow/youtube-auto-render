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
entry=next(e for e in json.loads(Path('config/egi_production_queue.json').read_text())['episodes'] if e['slug']==os.environ['EGI_EPISODE'])
CUES=entry['cues']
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
# Authored declarative comic style; historical r2 stays compatible.
scene_data=json.loads(Path(f"egi_preview/premium_scenes/{entry['slug']}.json").read_text()) if entry.get('scene_type')=='declarative' else {}
COMIC=scene_data.get('style')=='comic-v1' or (entry['slug']=='microwave_door_mesh' and entry['revision']==2)
INK='#19243a'
PAPER='#fff2d2'
ACCENT='#ffc34b'
if COMIC:
    # Fixed print grid: stable screen-space texture, no random temporal noise.
    yy,xx=np.ogrid[:1920,:1080]
    dot_grid=((xx%14-7)**2+(yy%14-7)**2)<=9
    del yy,xx

def comic_tag(d,text,anchor,y,align):
    ax,ay=anchor
    w=int(d.textlength(text,font=font))+38;h=60
    x=54 if align=='left' else 954-w
    edge=x+w if ax>x+w else x if ax<x else max(x+12,min(x+w-12,ax))
    sy=y+h//2 if ax<x or ax>x+w else (y+h if ay>y+h//2 else y)
    d.line([(edge,sy),(ax,ay)],fill=INK,width=7)
    d.ellipse((ax-6,ay-6,ax+6,ay+6),fill=ACCENT,outline=INK,width=3)
    d.rectangle((x+5,y+5,x+w+5,y+h+5),fill=INK)
    d.rectangle((x,y,x+w,y+h),fill=PAPER,outline=INK,width=4)
    d.text((x+19,y+h//2),text,font=font,fill=INK,anchor='lm')

def comic_frame(im,info):
    # Native full-resolution art, ink contours from color edges, restrained
    # printed halftone in mid-shadows only. Preserve the wavelength colors.
    luma=np.asarray(im.convert('L'))
    edges=im.filter(ImageFilter.GaussianBlur(.85)).filter(ImageFilter.FIND_EDGES)
    edge=np.asarray(edges).max(axis=2)
    strength=np.clip((edge.astype(np.float32)-20)/68,0,1)
    mask=Image.fromarray((strength*218).astype(np.uint8)).filter(ImageFilter.MaxFilter(3))
    ink=Image.new('RGB',im.size,INK)
    im=Image.composite(ink,im,mask)
    dots=dot_grid & (luma>54) & (luma<156)
    dot_alpha=np.where(dots,np.minimum(66,(156-luma.astype(np.int16))*1.4),0).astype(np.uint8)
    im=Image.composite(ink,im,Image.fromarray(dot_alpha))
    d=ImageDraw.Draw(im)
    d.rectangle((0,0,1080,180),fill=PAPER)
    d.rectangle((0,1530,1080,1920),fill=PAPER)
    d.rectangle((30,185,1049,1525),outline=INK,width=8)
    # Only the border and captions are graphic panels; geometry is unoccluded.
    d.polygon([(35,28),(305,28),(288,74),(35,74)],fill=INK)
    d.text((52,51),'EGI / SCIENCE',font=ImageFont.truetype(bold,25),fill=PAPER,anchor='lm')
    center(d,'WHY TINY HOLES?' if entry['slug']=='microwave_door_mesh' else entry['title'],128,67,INK)
    if info['settled']:
        for k,item in enumerate(sorted(info['labels'],key=lambda x:x['point'][1])):
            comic_tag(d,item['text'],item['point'],220 if k==0 else 1410,'left' if k==0 else 'right')
    shot=info['shot']
    # Short offset ink shadow and slanted caption box, held through each cue.
    # Never flash or obscure the illustrated mechanism.
    fill=ACCENT if shot in (0,2,4) else '#c5eef1'
    panel=[(56,1550),(947,1550),(925,1650),(35,1650)]
    d.polygon([(x+7,y+8) for x,y in panel],fill=INK)
    d.polygon(panel,fill=fill)
    d.line(panel+[panel[0]],fill=INK,width=5,joint='curve')
    center(d,CUES[shot][3],1600,52,INK)
    center(d,'SIMPLIFIED SCHEMATIC',1691,27,INK,regular)
    center(d,'Ekrem Gökberk İşcan',1740,25,INK,regular)
    return im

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
    if COMIC:
        im=comic_frame(im,info)
        if preflight:im.save(f'preview/v2-frame-{frame:04d}.jpg',quality=96)
        else:im.save(f'composed/{frame-1:04d}.png')
        continue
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
    center(d,entry['title'],126,51,'#f4f8fb')
    if info['settled']:
        for k,item in enumerate(sorted(info['labels'],key=lambda x:x['point'][1])):
            tag(d,item['text'],item['point'],220 if k==0 else 1410,'left' if k==0 else 'right')
    center(d,CUES[info['shot']][3],1592,40,'#f4f8fb')
    center(d,'SIMPLIFIED SCHEMATIC',1660,26,'#a7bfd0',regular)
    center(d,'Ekrem Gökberk İşcan',1712,25,'#a7bfd0',regular)
    if preflight:im.save(f'preview/v2-frame-{frame:04d}.jpg',quality=96)
    else:im.save(f'composed/{frame-1:04d}.png')
if not preflight:
    run('ffmpeg','-y','-v','error','-framerate','30','-i','composed/%04d.png','-i','preview/narration.wav','-c:v','libx264','-crf','17','-preset','fast','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart','-t',str(DURATION),'preview/'+os.environ['EGI_OUTPUT'])
