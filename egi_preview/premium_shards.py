"""Single native frame partition contract for the premium queue."""
import json

TOTAL_FRAMES = 720
FRAMES_PER_SHARD = 45
SHARD_COUNT = TOTAL_FRAMES // FRAMES_PER_SHARD
assert TOTAL_FRAMES % FRAMES_PER_SHARD == 0

def shard_range(index):
    if not 0 <= index < SHARD_COUNT:
        raise ValueError(f'invalid shard index: {index}')
    return index * FRAMES_PER_SHARD + 1, (index + 1) * FRAMES_PER_SHARD

def shard_matrix():
    return {'include': [
        {'shard': i, 'start': lo, 'end': hi}
        for i in range(SHARD_COUNT) for lo, hi in [shard_range(i)]
    ]}

if __name__ == '__main__':
    print('matrix=' + json.dumps(shard_matrix(), separators=(',', ':')))
