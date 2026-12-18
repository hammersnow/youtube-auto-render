"""Strict checkpoint join: no unverified, missing, overlapping, or foreign PNG frames."""
import hashlib
import json
import shutil
import sys
from pathlib import Path
from PIL import Image
from premium_shards import TOTAL_FRAMES, checkpoint_name

ROOT=Path('shards')
OUT=Path('frames')

def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def main():
    plan=json.loads(Path('queue-plan.json').read_text())
    assert plan['source_commit'] == sys.argv[1], 'source commit mismatch'
    segments=plan['checkpoints']
    expected_dirs={p['name'] for p in segments}
    assert {p.name for p in ROOT.iterdir() if p.is_dir()} == expected_dirs, 'checkpoint count mismatch'
    assert len(segments)==len(expected_dirs), 'duplicate checkpoint names'
    assert segments and len(segments)<=TOTAL_FRAMES
    source_scene=digest(Path('preview/scene.sha256'))
    OUT.mkdir(exist_ok=True)
    assert not list(OUT.iterdir()), 'frames directory not empty'
    observed=set()
    records=[]
    for p in segments:
        start,end=p['start'],p['end']
        name=checkpoint_name(plan['episode']['slug'],plan['episode']['revision'],start,end)
        assert p['name']==name
        part=ROOT/name
        m=json.loads((part/'manifest.json').read_text())
        assert (m['name'],m['start'],m['end'],m['slug'],m['revision']) == (name,start,end,plan['episode']['slug'],plan['episode']['revision']),name
        assert m['commit']==plan['source_commit'] and m['scene_manifest_sha256']==source_scene, 'foreign source or scene'
        files={f'f_{j:04d}.png' for j in range(start,end+1)}
        assert set(m['sha256'])==files and {x.name for x in (part/'frames').glob('*.png')}==files, name
        for filename in sorted(files):
            assert filename not in observed, 'overlapping frames'
            path=part/'frames'/filename
            assert digest(path)==m['sha256'][filename], filename
            with Image.open(path) as im:
                assert im.size == (1080,1920)
                im.verify()
            shutil.move(path,OUT/filename)
            observed.add(filename)
        records.append(m)
    assert observed=={f'f_{j:04d}.png' for j in range(1,TOTAL_FRAMES+1)}, 'missing native frames'
    Path('preview/shard-manifests.json').write_text(json.dumps(records,indent=2))
    print(f'SHARD_QA_PASS: exactly {TOTAL_FRAMES} unique native Full HD PNG frames from {len(records)} checkpoints')

if __name__=='__main__':
    main()
