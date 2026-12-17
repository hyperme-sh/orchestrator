"""Exercise release latest selection without a registry."""
import os
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
lines = (root / 'scripts/publish-runtime.sh').read_text().splitlines()
start = next(index for index, line in enumerate(lines) if line.startswith('descendants='))
latest_block = '\n'.join(lines[start:start + 5]) + '\n'

mock = r'''
git() {
  case "$1 $2" in
    'tag --contains') printf '%s\n' "$TAGS" ;;
    *) return 9 ;;
  esac
}
docker() {
  case "$1 $2 $3" in
    'buildx imagetools create') printf '%s\n' "$*" >> "$CALLS" ;;
    'buildx imagetools inspect') printf '%s\n' "$DIGEST" ;;
    *) return 9 ;;
  esac
}
export -f git docker
repository="ghcr.io/hyperme-sh/hypermesh-orchestrator/runtime"
VERSION_TAG=v0.1.5
version="$repository:$VERSION_TAG"
DIGEST=sha256:eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee
digest="$DIGEST"
manifest_digest() { printf '%s\n' "$DIGEST"; }
'''

with tempfile.TemporaryDirectory() as directory:
    for name, tags, advances_latest in [
        ('only-version', 'v0.1.5', True),
        ('newer-descendant', 'v0.1.5\nv0.1.6', False),
    ]:
        calls = Path(directory) / ('calls-' + name)
        calls.write_text('')
        body = mock + f'TAGS="{tags}"\nCALLS={calls}\nGITHUB_SHA={"a" * 40}\n' + latest_block
        result = subprocess.run(['bash', '-euo', 'pipefail', '-c', body],
                                capture_output=True, text=True)
        assert result.returncode == 0, (name, result.stderr)
        pushed_latest = any('latest' in line for line in calls.read_text().splitlines())
        assert pushed_latest == advances_latest, name
print('Release latest selection passed descendant ordering cases')