"""Fetch only the run-specific immutable frame checkpoints selected by the planner."""
import json
import os
from pathlib import Path
import subprocess

plan=json.loads(Path('queue-plan.json').read_text())
repo=os.environ['GITHUB_REPOSITORY']
root=Path('shards')
root.mkdir(exist_ok=True)
for item in plan['checkpoints']:
    dest=root/item['name']
    assert not dest.exists(), dest
    subprocess.run([
        'gh','run','download',str(item['run_id']),'--repo',repo,
        '--name',item['name'],'--dir',str(dest)
    ],check=True)
print('DOWNLOADED_CHECKPOINTS',len(plan['checkpoints']))
