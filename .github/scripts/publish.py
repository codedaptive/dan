"""Validate the native archives and publish only a complete GitHub draft."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import zipfile

TARGETS = ('macos-arm64', 'linux-x86_64', 'linux-arm64', 'windows-x64', 'windows-arm64')


def require(ok, detail):
    if not ok:
        raise SystemExit(detail)


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def verify(path, program):
    if path.suffix == '.zip':
        with zipfile.ZipFile(path) as z:
            items = [f for f in z.infolist() if f.filename == program + '.exe']
            require(len(items) == 1 and items[0].file_size and z.testzip() is None, path.name)
    else:
        with tarfile.open(path, 'r:gz') as t:
            items = [f for f in t if f.name == program]
            require(len(items) == 1 and items[0].isfile() and items[0].size
                    and items[0].mode & 0o111, path.name)


def gh(*args):
    return subprocess.check_output(['gh', *args], text=True).strip()


def publish(program, tag, sha):
    candidate = tag.startswith('candidate-')
    if candidate:
        require(re.fullmatch(r'candidate-\d+\.\d+\.x-' + sha, tag), 'Invalid candidate')
    else:
        require(re.fullmatch(r'v\d+\.\d+\.\d+(-[\w.-]+)?', tag), 'Invalid tag')
        require(gh('api', 'repos/{owner}/{repo}/commits/' + tag, '--jq', '.sha') == sha,
                'Release tag moved')
        if '-' not in tag:
            require(gh('api', 'repos/{owner}/{repo}/compare/' + sha + '...main',
                       '--jq', '.merge_base_commit.sha') == sha, 'Stable release must be on main')

    flat = Path('assets/flat')
    expected = {f'{program}-{tag}-{target}' + ('.zip' if target.startswith('win') else '.tar.gz')
                for target in TARGETS}
    require({p.name for p in flat.iterdir()} == expected, f'Expected {sorted(expected)}')
    for path in flat.iterdir():
        verify(path, program)
    subprocess.run(['sha256sum', '--check', '../checksums.txt'], cwd=flat, check=True)
    files = [*sorted(flat.iterdir()), Path('assets/checksums.txt')]
    signature = Path('assets/checksums.txt.minisig')
    if signature.exists():
        files.append(signature)
    hashes = {p.name: 'sha256:' + digest(p) for p in files}
    preview = '-' in tag
    # A retry may repair this draft, never replace live assets.
    releases = json.loads(gh('api', '--paginate', '--slurp', 'repos/{owner}/{repo}/releases?per_page=100'))
    found = [r for page in releases for r in page if r['tag_name'] == tag]
    if found:
        require(len(found) == 1, 'Multiple releases with the same tag')
        info = found[0]
    else:
        info = json.loads(gh('api', 'repos/{owner}/{repo}/releases', '-f', 'tag_name=' + tag,
                             '-f', 'target_commitish=' + sha, '-f', 'name=' + tag,
                             '-F', 'draft=true', '-F', 'generate_release_notes=true',
                             '-F', 'prerelease=' + str(preview).lower()))
    require(info['draft'] and info['target_commitish'] == sha, 'Existing release is public or target differs')
    endpoint = 'repos/{owner}/{repo}/releases/' + str(info['id'])
    gh('release', 'upload', tag, *map(str, files), '--clobber')
    assets = json.loads(gh('api', endpoint))['assets']
    require({a['name']: a['digest'] for a in assets} == hashes, 'Remote checksums differ, leaving draft')
    gh('api', '-X', 'PATCH', endpoint, '-F', 'draft=false',
       '-F', 'prerelease=' + str(preview).lower(), '-f', 'make_latest=' + ('false' if preview else 'legacy'))


if __name__ == '__main__':
    publish(sys.argv[1], os.environ['RELEASE_TAG'], os.environ['GITHUB_SHA'])
