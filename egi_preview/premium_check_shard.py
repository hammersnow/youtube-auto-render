"""Verify the exact native PNG segment and sign its origin and frame hashes."""
import hashlib
import json
import os
import struct
import sys
from pathlib import Path
from premium_shards import checkpoint_name

start, end = map(int, sys.argv[1:])
slug = os.environ['EGI_EPISODE']
revision = int(os.environ['EGI_REVISION'])
name = checkpoint_name(slug, revision, start, end)
expected = {f'f_{i:04d}.png' for i in range(start, end+1)}
frames = Path('frames')
assert {x.name for x in frames.glob('*.png')} == expected
digest = {}
for filename in sorted(expected):
    with (frames / filename).open('rb') as stream:
        header = stream.read(24)
        assert header[:8] == b'\x89PNG\r\n\x1a\n' and header[12:16] == b'IHDR', filename
        assert struct.unpack('>II', header[16:24]) == (1080,1920), filename
        stream.seek(0)
        digest[filename] = hashlib.file_digest(stream,'sha256').hexdigest()
with Path('preview/scene.sha256').open('rb') as stream:
    scene_sha = hashlib.file_digest(stream,'sha256').hexdigest()
Path('manifest.json').write_text(json.dumps({
    'name':name,'start':start,'end':end,'slug':slug,'revision':revision,
    'commit':os.environ['GITHUB_SHA'], 'scene_manifest_sha256':scene_sha, 'sha256':digest
},indent=2))
print(f'CHECKPOINT_PASS {name} ({end-start+1} frames)')
