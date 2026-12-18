"""Fast real PNG fixtures; never render or publish an episode."""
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
from premium_shards import TOTAL_FRAMES, SHARD_COUNT, FRAMES_PER_SHARD, shard_matrix, shard_range

COMMIT = '1' * 40
CHECK = ROOT / 'egi_preview/premium_check_shard.py'
GATHER = ROOT / 'egi_preview/premium_gather_shards.py'

class ShardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)

    def fixture(self):
        src = self.root / 'fixture.png'
        Image.new('RGB', (1080, 1920), (12, 34, 56)).save(src)
        for item in shard_matrix()['include']:
            i, lo, hi = item['shard'], item['start'], item['end']
            part = self.root / 'shards' / f'egi-v2-shard-{i}'
            frames = part / 'frames'
            frames.mkdir(parents=True)
            for n in range(lo, hi + 1):
                os.link(src, frames / f'f_{n:04d}.png')
            self.call(CHECK, i, lo, hi, cwd=part)

    def call(self, script, *args, cwd=None, success=True):
        result = subprocess.run([sys.executable, str(script), *map(str, args)],
                                cwd=cwd or self.root,
                                env={**os.environ, 'GITHUB_SHA': COMMIT},
                                capture_output=True, text=True)
        if success:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout)
        return result

    def test_partition_contract(self):
        self.assertEqual((SHARD_COUNT, FRAMES_PER_SHARD, TOTAL_FRAMES), (16, 45, 720))
        matrix = shard_matrix()['include']
        self.assertEqual(len(matrix), 16)
        numbers = [n for i, part in enumerate(matrix) for n in range(part['start'], part['end']+1)]
        self.assertEqual(numbers, list(range(1, 721)))
        self.assertEqual([p['shard'] for p in matrix], list(range(16)))
        self.assertTrue(all(p['end']-p['start']+1 == 45 for p in matrix))
        self.assertEqual((shard_range(0), shard_range(15)), ((1,45), (676,720)))
        with self.assertRaises(ValueError):
            shard_range(16)
        with self.assertRaises(ValueError):
            shard_range(-1)

    def test_full_gather(self):
        self.fixture()
        result = self.call(GATHER, COMMIT)
        self.assertIn('720 unique native Full HD PNG frames', result.stdout)
        self.assertEqual(sorted(p.name for p in (self.root/'frames').iterdir()),
                         [f'f_{n:04d}.png' for n in range(1, 721)])
        manifests = json.loads((self.root/'preview/shard-manifests.json').read_text())
        self.assertEqual(len(manifests), 16)

    def test_checker_rejects_90_frame_range(self):
        self.call(CHECK, 0, 1, 90, success=False)

    def test_gather_rejects_missing_frame(self):
        self.fixture()
        (self.root/'shards/egi-v2-shard-0/frames/f_0045.png').unlink()
        self.call(GATHER, COMMIT, success=False)

    def test_gather_rejects_wrong_source_commit(self):
        self.fixture()
        self.call(GATHER, '2'*40, success=False)

    def test_gather_rejects_hash_mismatch(self):
        self.fixture()
        p = self.root/'shards/egi-v2-shard-0/manifest.json'
        data = json.loads(p.read_text())
        data['sha256']['f_0001.png'] = '0'*64
        p.write_text(json.dumps(data))
        self.call(GATHER, COMMIT, success=False)

    def test_gather_rejects_extra_shard(self):
        self.fixture()
        (self.root/'shards/egi-v2-shard-16').mkdir()
        self.call(GATHER, COMMIT, success=False)

if __name__ == '__main__':
    unittest.main()
