"""Assign one immutable release version per main commit and release line."""

import os
from pathlib import Path
import re
import subprocess
import tomllib


VERSION = re.compile(r'v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)')
RELEASE_LINE = re.compile(r'0\.\d+')


def git_tags(*arguments):
    return subprocess.check_output(['git', 'tag', *arguments], text=True).splitlines()


def select_version(release_line, tags, at_commit):
    if not RELEASE_LINE.fullmatch(release_line):
        raise ValueError('Expected a numeric MAJOR.MINOR release line')
    prefix = f'v{release_line}.'
    versions = {tag: int(tag.rsplit('.', 1)[1]) for tag in tags
                if tag.startswith(prefix) and VERSION.fullmatch(tag)}
    existing = sorted(versions.keys() & set(at_commit))
    if len(existing) > 1:
        raise ValueError('Main commit has multiple tags on its release line')
    tag = existing[0] if existing else prefix + str(max(versions.values(), default=0) + 1)
    return tag, bool(existing)


def main():
    commit = os.environ['GITHUB_SHA']
    if (os.environ['GITHUB_REF'] != 'refs/heads/main'
            or not re.fullmatch(r'[a-f0-9]{40}', commit)):
        raise ValueError('Expected the main push commit')
    release_line = Path('VERSION').read_text().strip()
    package = tomllib.loads(Path('pyproject.toml').read_text())['project']['version']
    if package.rsplit('.', 1)[0] != release_line:
        raise ValueError('pyproject major.minor must match VERSION')
    tag, exists = select_version(release_line, git_tags(), git_tags('--points-at', commit))
    if not exists:
        repository = os.environ['GITHUB_REPOSITORY']
        subprocess.run(['gh', 'api', '--method', 'POST', f'repos/{repository}/git/refs',
                        '-f', f'ref=refs/tags/{tag}', '-f', f'sha={commit}', '--silent'], check=True)
    with Path(os.environ['GITHUB_OUTPUT']).open('a') as output:
        output.write(f'version={tag}\n')
    print(f'{tag} identifies release commit {commit}')


if __name__ == '__main__':
    main()