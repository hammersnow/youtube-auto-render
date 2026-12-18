"""Lossless checkpoint fixture tests; no video rendering, no publication."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'egi_preview'))
from premium_shards import (TOTAL_FRAMES, FIRST_CHUNK, RETRY_CHUNK,
                           checkpoint_name, parse_checkpoint, plan_checkpoints,
                           shard_matrix)

COMMIT='1'*40
SLUG='microwave_door_mesh'
REVISION=6
CHECK=ROOT/'egi_preview/premium_check_shard.py'
GATHER=ROOT/'egi_preview/premium_gather_shards.py'

class ShardTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        (self.root/'preview').mkdir()
        (self.root/'preview/scene.sha256').write_text('immutable scene digest input\n')

    def call(self, script, *args, cwd=None, success=True):
        result=subprocess.run([sys.executable, str(script), *map(str,args)],
            cwd=cwd or self.root,
            env={**os.environ,'GITHUB_SHA':COMMIT,'EGI_EPISODE':SLUG,'EGI_REVISION':str(REVISION)},
            capture_output=True,text=True)
        if success:self.assertEqual(result.returncode,0,result.stderr)
        else:self.assertNotEqual(result.returncode,0,result.stdout)
        return result

    def fixture(self, chunks=None):
        if chunks is None:
            _,chunks=plan_checkpoints([])
        source=self.root/'fixture.png'
        Image.new('RGB',(1080,1920),(12,34,56)).save(source)
        entries=[]
        for chunk in chunks:
            lo,hi=chunk['start'],chunk['end']
            name=checkpoint_name(SLUG,REVISION,lo,hi)
            part=self.root/'shards'/name
            frames=part/'frames'
            frames.mkdir(parents=True)
            (part/'preview').mkdir()
            (part/'preview/scene.sha256').write_bytes((self.root/'preview/scene.sha256').read_bytes())
            for frame in range(lo,hi+1):
                os.link(source,frames/f'f_{frame:04d}.png')
            self.call(CHECK,lo,hi,cwd=part)
            entries.append({'start':lo,'end':hi,'name':name,'run_id':100})
        (self.root/'queue-plan.json').write_text(json.dumps({
            'source_commit':COMMIT,'episode':{'slug':SLUG,'revision':REVISION},
            'checkpoints':entries}))
        return entries

    def test_initial_partition(self):
        saved,missing=plan_checkpoints([])
        self.assertFalse(saved)
        self.assertEqual(len(missing),16)
        self.assertEqual((FIRST_CHUNK,RETRY_CHUNK,TOTAL_FRAMES),(45,15,720))
        self.assertEqual(missing[0],{'start':1,'end':45})
        self.assertEqual(missing[-1],{'start':676,'end':720})
        self.assertEqual(sorted(n for p in missing for n in range(p['start'],p['end']+1)),list(range(1,721)))
        self.assertEqual(len(shard_matrix(missing)['include']),16)

    def test_recovery_only_uncovered_small_ranges(self):
        cached=[{'start':1,'end':45,'name':'a','run_id':20},
                {'start':91,'end':135,'name':'b','run_id':21}]
        saved,missing=plan_checkpoints(cached,retry=True)
        self.assertEqual([p['name'] for p in saved],['a','b'])
        self.assertEqual(missing[:3],[{'start':46,'end':60},{'start':61,'end':75},{'start':76,'end':90}])
        self.assertTrue(all(p['end']-p['start']+1<=15 for p in missing))
        self.assertEqual(sorted(n for p in saved+missing for n in range(p['start'],p['end']+1)),list(range(1,721)))

    def test_explicit_names(self):
        name=checkpoint_name(SLUG,REVISION,1,45)
        self.assertEqual(parse_checkpoint(name,SLUG,REVISION),(1,45))
        self.assertIsNone(parse_checkpoint(name,SLUG,7))
        self.assertIsNone(parse_checkpoint(name,'wrong_slug',REVISION))
        with self.assertRaises(ValueError):checkpoint_name(SLUG,REVISION,1,90)

    def test_full_gather(self):
        self.fixture()
        out=self.call(GATHER,COMMIT)
        self.assertIn('720 unique native Full HD PNG frames',out.stdout)
        self.assertEqual(sorted(p.name for p in (self.root/'frames').iterdir()),
                         [f'f_{n:04d}.png' for n in range(1,721)])
        self.assertEqual(len(json.loads((self.root/'preview/shard-manifests.json').read_text())),16)

    def test_missing_frame(self):
        entries=self.fixture()
        (self.root/'shards'/entries[0]['name']/'frames/f_0045.png').unlink()
        self.call(GATHER,COMMIT,success=False)

    def test_wrong_commit(self):
        self.fixture()
        self.call(GATHER,'2'*40,success=False)

    def test_modified_frame_sha(self):
        entries=self.fixture()
        m=self.root/'shards'/entries[0]['name']/'manifest.json'
        d=json.loads(m.read_text())
        d['sha256']['f_0001.png']='0'*64
        m.write_text(json.dumps(d))
        self.call(GATHER,COMMIT,success=False)

    def test_foreign_scene(self):
        entries=self.fixture()
        m=self.root/'shards'/entries[0]['name']/'manifest.json'
        d=json.loads(m.read_text())
        d['scene_manifest_sha256']='0'*64
        m.write_text(json.dumps(d))
        self.call(GATHER,COMMIT,success=False)

    def test_extra_checkpoint(self):
        self.fixture()
        (self.root/'shards'/'unexpected').mkdir()
        self.call(GATHER,COMMIT,success=False)

    def test_missing_checkpoint(self):
        entries=self.fixture()
        p=self.root/'shards'/entries[0]['name']
        p.rename(self.root/'shards'/'unexpected')
        self.call(GATHER,COMMIT,success=False)

if __name__=='__main__':
    unittest.main()
