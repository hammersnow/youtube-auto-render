"""Read-only production scheduler. No publisher or catalog mutation."""
import json, os, re, subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from egi_scene_schema import validate_scene

ROOT=Path(__file__).resolve().parents[1]
MAX_PENDING=4
MAX_ATTEMPTS=2
def validate(entries):
    ids=set();slugs=set()
    for e in entries:
        slug=e['slug'];eid=e['id'];rev=e['revision']
        if not re.fullmatch(r'[a-z][a-z0-9_]{2,39}',slug) or not re.fullmatch(r'egi-[a-z0-9-]+-premium-v2',eid) or type(rev)!=int or not 1<=rev<=999:
            raise ValueError('unsafe queue identifier/revision')
        if eid in ids or slug in slugs:raise ValueError('duplicate topic')
        ids.add(eid);slugs.add(slug)
        if len(e['cues'])!=6 or [(a,b) for a,b,_,_ in e['cues']]!=[(0,4),(4,8),(8,13),(13,18),(18,21),(21,23)]:
            raise ValueError('cue/shot mismatch')
        if not e['sources']:raise ValueError('missing reference')
        mode=e.get('scene_type','python')
        if mode=='python':
            if not (ROOT/'egi_preview/premium_episodes'/f'{slug}.py').is_file():raise ValueError('missing scene module')
        elif mode=='declarative':validate_scene(json.loads((ROOT/'egi_preview/premium_scenes'/f'{slug}.json').read_text()))
        else:raise ValueError('unknown scene type')
    return entries

def names(e):
    key=f"{e['slug']}-r{e['revision']}"
    return 'egi-queue-attempt-'+key,'egi-queue-preview-'+key

def choose(entries,catalog,today,states):
    scheduled={x['id'] for eps in catalog.values() for x in eps}
    uncovered=sum(not catalog.get((today+timedelta(days=i)).isoformat()) for i in range(1,5))
    if uncovered==0:return None,'APPROVED_BUFFER_FULL'
    pending=sum(bool(states[e['id']]['ready']) for e in entries if e['id'] not in scheduled)
    if pending>=MAX_PENDING:return None,'PREVIEW_BACKLOG_FULL'
    for e in entries:
        s=states[e['id']]
        if e['id'] not in scheduled and not s['ready'] and s['attempts']<MAX_ATTEMPTS:
            return e,'RENDER'
    return None,'QUEUE_EMPTY_OR_RETRY_LIMIT'

def api(path):
    return json.loads(subprocess.check_output(['gh','api',path],text=True))
def artifacts(repo,name):
    page=1;out=[]
    while True:
        x=api(f'repos/{repo}/actions/artifacts?name={name}&per_page=100&page={page}')['artifacts']
        out.extend(a for a in x if a['name']==name and not a['expired'])
        if len(x)<100:return out
        page+=1

def main():
    entries=validate(json.loads((ROOT/'config/egi_production_queue.json').read_text())['episodes'])
    catalog=json.loads((ROOT/'config/egi_episode_catalog.json').read_text())['schedule']
    repo=os.environ['GITHUB_REPOSITORY']
    states={}
    approved={x['id'] for eps in catalog.values() for x in eps}
    for e in entries:
        if e['id'] in approved:
            states[e['id']]={'ready':False,'attempts':0};continue
        attempt,preview=names(e)
        attempts=artifacts(repo,attempt)
        ready=False
        for a in artifacts(repo,preview):
            run=api(f"repos/{repo}/actions/runs/{a['workflow_run']['id']}")
            if run['status']=='completed' and run['conclusion']=='success':
                ready=True;break
        states[e['id']]={'ready':ready,'attempts':len({a['workflow_run']['id'] for a in attempts})}
    today=datetime.now(timezone(timedelta(hours=3))).date()
    e,reason=choose(entries,catalog,today,states)
    print('EGI_QUEUE',reason,json.dumps(states,sort_keys=True))
    with open(os.environ['GITHUB_OUTPUT'],'a') as f:
        print('render='+('true' if e else 'false'),file=f)
        if e:
            attempt,preview=names(e)
            output='EGI_'+e['slug']+'_V2.mp4'
            for k,v in {'episode':e['slug'],'episode_id':e['id'],'attempt':attempt,'artifact':preview,'output':output}.items():print(f'{k}={v}',file=f)
            Path('queue-plan.json').write_text(json.dumps({'episode':e,'source_commit':os.environ['GITHUB_SHA'],'source_run':int(os.environ['GITHUB_RUN_ID']),'output':output,'artifact_name':preview,'review_status':'pending'},indent=2))
    if reason=='QUEUE_EMPTY_OR_RETRY_LIMIT':print('::warning::No render-ready unique episode. Add a new scene/queue revision; never reuse published content.')
if __name__=='__main__':main()
