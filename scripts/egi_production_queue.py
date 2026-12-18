"""Read-only premium scheduler with bounded cross-run frame checkpoint recovery."""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'egi_preview'))
from premium_shards import checkpoint_name, parse_checkpoint, plan_checkpoints, shard_matrix
from egi_scene_schema import validate_scene

MAX_PENDING=4
MAX_ATTEMPTS=2
MAX_RECOVERY_ATTEMPTS=8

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
        limit=MAX_RECOVERY_ATTEMPTS if s.get('recoverable',False) else MAX_ATTEMPTS
        if e['id'] not in scheduled and not s['ready'] and s['attempts']<limit:
            return e,'RECOVER' if s['attempts'] else 'RENDER'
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

def run_artifacts(repo,run_id):
    page=1;out=[]
    while True:
        rows=api(f'repos/{repo}/actions/runs/{run_id}/artifacts?per_page=100&page={page}')['artifacts']
        out.extend(a for a in rows if not a['expired'])
        if len(rows)<100:return out
        page+=1

def checkpoints(repo,episode,attempts,source_commit):
    """Never reuse another source SHA or expired checkpoint; original scene is frozen."""
    eligible=[]
    for attempt in sorted(attempts,key=lambda a:a['workflow_run']['id']):
        run_id=attempt['workflow_run']['id']
        run=api(f'repos/{repo}/actions/runs/{run_id}')
        if run['status']!='completed' or run['head_sha']!=source_commit:
            continue
        rows=run_artifacts(repo,run_id)
        if not any(a['name']=='egi-v2-common-scene' for a in rows):
            continue
        parts=[]
        for a in rows:
            interval=parse_checkpoint(a['name'],episode['slug'],episode['revision'])
            if interval:
                lo,hi=interval
                parts.append({'start':lo,'end':hi,'name':a['name'],'run_id':run_id})
        eligible.append((run_id,parts))
    base=next((run_id for run_id,parts in eligible if parts),None)
    if base is None:return None,[]
    return base,[part for run_id,parts in eligible if run_id>=base for part in parts]

def main():
    entries=validate(json.loads((ROOT/'config/egi_production_queue.json').read_text())['episodes'])
    catalog=json.loads((ROOT/'config/egi_episode_catalog.json').read_text())['schedule']
    repo=os.environ['GITHUB_REPOSITORY']
    source_commit=os.environ['GITHUB_SHA']
    approved={x['id'] for eps in catalog.values() for x in eps}
    states={}
    inventory={}
    for e in entries:
        if e['id'] in approved:
            states[e['id']]={'ready':False,'attempts':0,'recoverable':False}
            continue
        attempt_name,preview_name=names(e)
        attempts=artifacts(repo,attempt_name)
        ready=False
        for a in artifacts(repo,preview_name):
            run=api(f"repos/{repo}/actions/runs/{a['workflow_run']['id']}")
            if run['status']=='completed' and run['conclusion']=='success':
                ready=True;break
        scene_run,cached=checkpoints(repo,e,attempts,source_commit) if attempts and not ready else (None,[])
        inventory[e['id']]=(scene_run,cached)
        states[e['id']]={'ready':ready,'attempts':len({a['workflow_run']['id'] for a in attempts}),'recoverable':bool(cached)}
    today=datetime.now(timezone(timedelta(hours=3))).date()
    e,reason=choose(entries,catalog,today,states)
    print('EGI_QUEUE',reason,json.dumps(states,sort_keys=True))
    with open(os.environ['GITHUB_OUTPUT'],'a') as output:
        print('render='+('true' if e else 'false'),file=output)
        if e:
            scene_run,cached=inventory[e['id']]
            saved,missing=plan_checkpoints(cached,retry=states[e['id']]['attempts']>0)
            current_run=int(os.environ['GITHUB_RUN_ID'])
            for chunk in missing:
                chunk['name']=checkpoint_name(e['slug'],e['revision'],chunk['start'],chunk['end'])
                chunk['run_id']=current_run
            chunks=sorted(saved+missing,key=lambda a:a['start'])
            attempt_name,preview_name=names(e)
            media='EGI_'+e['slug']+'_V2.mp4'
            values={'episode':e['slug'],'revision':e['revision'],'episode_id':e['id'],
                    'attempt':attempt_name,'artifact':preview_name,'output':media,
                    'scene_run':scene_run or '','missing':'true' if missing else 'false',
                    'shards':json.dumps(shard_matrix([{k:c[k] for k in ('name','start','end')} for c in missing]),separators=(',',':'))}
            for key,value in values.items():print(f'{key}={value}',file=output)
            Path('queue-plan.json').write_text(json.dumps({
                'episode':e,'source_commit':source_commit,'source_run':current_run,
                'scene_run':scene_run,'output':media,'artifact_name':preview_name,
                'review_status':'pending','checkpoints':chunks
            },indent=2))
            print('EGI_CHECKPOINT_PLAN',json.dumps({'saved':len(saved),'missing':len(missing),'frames_saved':sum(c['end']-c['start']+1 for c in saved),'scene_run':scene_run}))
        else:
            # Matrix is evaluated before the job-level if expression by Actions.
            print('shards='+json.dumps(shard_matrix([]),separators=(',',':')),file=output)
            print('missing=false',file=output)
    if reason=='QUEUE_EMPTY_OR_RETRY_LIMIT':
        print('::warning::No eligible source or bounded recovery capacity. Review source before a new revision.')

if __name__=='__main__':
    main()
