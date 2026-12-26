"""Publish release assets only. No token values or HTTP response bodies in logs."""
import os
import re
import time
from pathlib import Path
import requests

mr = 'https://api.modrinth.com/v2'
cf = 'https://minecraft.curseforge.com/api'
platform = os.environ['PLATFORM']
live = os.environ.get('LIVE') == 'true'
tag = os.environ['TAG']
session = requests.Session()
session.headers['User-Agent'] = '0304mattidk-source/Craftable-slimeball/1.1 (GitHub Actions)'


def request(url, **kwargs):
    response = session.request('POST' if kwargs else 'GET', url, timeout=60,
                               allow_redirects=False, **kwargs)
    if not 200 <= response.status_code < 300:
        raise RuntimeError(f'{url}: HTTP {response.status_code}')
    return response.json()


def run():
    import json
    token = os.environ.get('TOKEN', '').strip()
    if not token:
        raise RuntimeError(f'Missing {platform} secret')
    modrinth = platform == 'modrinth'
    if modrinth:
        session.headers['Authorization'] = token
        versions = {v['version']: v['version'] for v in request(mr+'/tag/game_version')}
        existing = {f['filename'] for v in request(mr+'/project/a7V0SJER/version')
                    for f in v['files']}
    else:
        session.headers['X-Api-Token'] = token
        versions = {v['name']: v['id'] for v in request(cf+'/game/versions')}
    jobs = []
    for path in sorted(Path('jars').glob('*.jar')):
        match = re.fullmatch(r'craftable-slimeball-([0-9.]+)-(fabric|forge|neoforge)-mc([0-9.]+)\.jar', path.name)
        if not match or 'v'+match[1] != tag:
            raise ValueError(path.name)
        version, loader, mc = match.groups()
        if os.getenv('ONLY') and os.environ['ONLY'] != path.name:
            continue
        label = dict(fabric='Fabric', forge='Forge', neoforge='NeoForge')[loader]
        title = f'Craftable Slimeball {version} [{label} {mc}]'
        notes = 'One kelp crafts one slimeball. Archive checks passed. In-game testing pending.'
        if modrinth:
            if path.name in existing:
                print('Already published:', path.name)
                continue
            url = mr+'/version'
            data = dict(project_id='a7V0SJER', name=title, version_number=f'{version}-{loader}-{mc}',
                        loaders=[loader], game_versions=[versions[mc]], version_type='beta',
                        changelog=notes, dependencies=[], featured=False, file_parts=['file'],
                        primary_file='file')
        else:
            url = cf+'/projects/1640418/upload-file'
            data = dict(displayName=title, gameVersions=[versions[mc], versions[label]],
                        changelog=notes, changelogType='text', releaseType='beta')
        jobs.append((path, url, data))
    if not jobs and (not modrinth or not list(Path('jars').glob('*.jar'))):
        raise ValueError('No matching files')
    print(platform, len(jobs), 'planned uploads, live =', live, flush=True)
    if live:
        for path, url, data in jobs:
            key = 'data' if modrinth else 'metadata'
            with path.open('rb') as stream:
                result = request(url, files={key: (None, json.dumps(data), 'application/json'),
                                             'file': (path.name, stream, 'application/java-archive')})
            print(path.name, result['id'], flush=True)
            time.sleep(3)


if __name__ == '__main__':
    run()
