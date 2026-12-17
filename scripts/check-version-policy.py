#!/usr/bin/env python3
"""Offline owner-authorized version freeze; no prior release is required."""
import argparse,json,os,pathlib,re,subprocess,tomllib

def check(root, base_package=None):
    policy=json.loads((root/'.github/version-policy.json').read_text())
    if policy.get('schema') != 1:
        raise ValueError('Unsupported version policy schema')
    for file,expected in policy['versions'].items():
        p=root/file
        if p.name=='VERSION':
            actual=p.read_text().strip()
        elif p.suffix=='.json':
            actual=json.loads(p.read_text()).get('version')
        else:
            data=tomllib.loads(p.read_text())
            actual=data.get('project',data.get('package',{})).get('version')
        if actual!=expected: raise ValueError(f'{file}: version {actual} differs from frozen {expected}; explicit owner authorization required')
        if p.name=='VERSION':
            if not re.fullmatch(r'0\.\d+', actual):
                raise ValueError(f'{file}: release line is outside pre-0.24.0 policy')
            continue
        m=re.fullmatch(r'0\.(\d+)\.(\d+)',actual)
        if not m or int(m[1])>=24: raise ValueError(f'{file}: version is outside pre-0.24.0 policy')
    release_line=(root/'VERSION').read_text().strip()
    package_version=policy['versions']['pyproject.toml']
    if package_version.rsplit('.', 1)[0] != release_line:
        raise ValueError('pyproject major.minor must match VERSION')
    if base_package is not None:
        previous = tomllib.loads(base_package.read())['project']['version']
        current = policy['versions']['pyproject.toml']
        if previous != current and previous.split('.')[:2] == current.split('.')[:2]:
            raise ValueError('Release patch versions are allocated on main; change only major or minor in a PR')
    tracked=subprocess.check_output(['git','ls-files','-z'],cwd=root).decode().split('\0')
    for file in tracked:
        if not file or file.startswith(('evidence/', 'releases/')): continue
        path=root/file
        if path.name=='uv.lock':
            for package in tomllib.loads(path.read_text()).get('package',[]):
                expected=policy.get('owned_dependency_versions',{}).get(package['name'])
                if expected and package['version'] != expected:
                    raise ValueError(f"{file}: {package['name']} {package['version']} differs from authorized {expected}")
    return policy

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=pathlib.Path,default=pathlib.Path(__file__).resolve().parents[1])
    parser.add_argument('--base-package', type=argparse.FileType('rb'), metavar='FILE')
    args=parser.parse_args()
    try:
        check(args.root, args.base_package)
    finally:
        if args.base_package is not None:
            args.base_package.close()
    print('Frozen pre-0.24.0 versions verified; no release baseline or publication required.')