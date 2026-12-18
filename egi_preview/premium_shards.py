"""Native 720-frame coverage planner. Only completed, nonoverlapping checkpoints are reused."""
import json
import re

TOTAL_FRAMES = 720
FIRST_CHUNK = 45
RETRY_CHUNK = 15
MAX_CHUNK = 45
RE_CHECKPOINT = re.compile(r"^egi-v2-ckpt-([a-z][a-z0-9_]{2,39})-r([1-9][0-9]{0,2})-([0-9]{4})-([0-9]{4})$")


def checkpoint_name(slug, revision, start, end):
    if not 1 <= start <= end <= TOTAL_FRAMES or end-start+1 > MAX_CHUNK:
        raise ValueError("invalid checkpoint range")
    return f"egi-v2-ckpt-{slug}-r{revision}-{start:04d}-{end:04d}"


def parse_checkpoint(name, slug, revision):
    m = RE_CHECKPOINT.fullmatch(name)
    if m and m.group(1) == slug and int(m.group(2)) == revision:
        start, end = map(int, m.group(3, 4))
        if 1 <= start <= end <= TOTAL_FRAMES and end-start+1 <= MAX_CHUNK:
            return start, end
    return None


def plan_checkpoints(candidates, retry=False):
    """Select disjoint checkpoints and partition uncovered gaps without frame overlap."""
    valid = {}
    for candidate in candidates:
        lo, hi = candidate['start'], candidate['end']
        if 1 <= lo <= hi <= TOTAL_FRAMES and hi-lo+1 <= MAX_CHUNK:
            valid.setdefault(lo, []).append(candidate)
    saved, missing = [], []
    position = 1
    chunk = RETRY_CHUNK if retry else FIRST_CHUNK
    while position <= TOTAL_FRAMES:
        options = [c for c in valid.get(position, []) if c['end'] <= TOTAL_FRAMES]
        if options:
            best = max(options, key=lambda c: (c['end'], c.get('run_id', 0)))
            saved.append(best)
            position = best['end'] + 1
        else:
            boundary = min((lo for lo in valid if lo > position), default=TOTAL_FRAMES+1)
            end = min(position+chunk-1, boundary-1)
            missing.append({'start': position, 'end': end})
            position = end+1
    # A candidate overlapping a selected shard is intentionally not reused.
    coverage = [n for c in saved+missing for n in range(c['start'], c['end']+1)]
    assert sorted(coverage) == list(range(1, TOTAL_FRAMES+1))
    return saved, missing


def shard_matrix(chunks):
    return {'include': chunks if chunks else [{'start': 1, 'end': 1, 'noop': True}]}


if __name__ == '__main__':
    print('matrix='+json.dumps(shard_matrix([{'start': i, 'end': min(TOTAL_FRAMES,i+44)}
      for i in range(1, TOTAL_FRAMES+1, 45)]),separators=(',',':')))
