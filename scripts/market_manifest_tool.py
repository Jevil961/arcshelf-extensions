"""Author-owned market metadata; no code execution, accounts or central approval."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit, unquote

from plugin_repository_tool import load_json, verify_repository
from repository_validation import validate_plugin_icon
import base64


def owns_url(repo: str, url: str) -> bool:
    value = urlsplit(url)
    parts = [unquote(p) for p in value.path.split('/') if p]
    if any(p in {'.', '..'} or '/' in p or '\\' in p for p in parts):
        return False
    return (value.scheme == 'https' and value.netloc in {'github.com', 'raw.githubusercontent.com'}
            and not value.query and not value.fragment and len(parts) >= 4
            and '/'.join(parts[:2]).lower() == repo.lower()
            and (value.netloc == 'raw.githubusercontent.com'
                 or len(parts) >= 6 and parts[2:4] == ['releases', 'download']))


def validate_market_manifest(data: dict, repo: str) -> None:
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}', repo):
        raise ValueError('Expected GitHub owner/repository')
    if (data.get('market_version') not in {1, 2} or not isinstance(data.get('plugins'), list)
            or not 1 <= len(data['plugins']) <= 16
            or len(json.dumps(data, ensure_ascii=False).encode()) > 1024 * 1024):
        raise ValueError('Invalid market manifest')
    ids = set()
    for p in data['plugins']:
        for field, limit in {'id': 64, 'kind': 9, 'name': 80, 'summary': 160,
                             'description': 12000, 'author': 80, 'version_name': 40,
                             'license': 100}.items():
            if not isinstance(p.get(field), str) or not p[field].strip() or len(p[field]) > limit:
                raise ValueError(f'Missing or oversized {field}')
        if (not re.fullmatch(r'[a-z][a-z0-9_-]{0,63}', p['id']) or p['id'] in ids
                or p['kind'] not in {'apk', 'json', 'theme', 'feature'}
                or p['kind'] in {'theme', 'feature'} and data['market_version'] != 2
                or type(p.get('version_code')) is not int or p['version_code'] < 1
                or type(p.get('min_host_build')) is not int or p['min_host_build'] < 1
                or (p['kind'] in {'theme', 'feature'} and p.get('content_types', []) != [])
                or (p['kind'] not in {'theme', 'feature'} and (not isinstance(p.get('content_types'), list)
                    or not 1 <= len(p['content_types']) <= 2
                    or not set(p['content_types']) <= {'novel', 'comic'}))
                or not isinstance(p.get('screenshots'), list) or len(p['screenshots']) > 4
                or not all(owns_url(repo, u) for u in p['screenshots'])):
            raise ValueError('Invalid identity, compatibility or screenshot')
        if data['market_version'] == 2:
            allowed = {'feature_actions'} if p['kind'] == 'feature' else {'app_theme', 'reader_theme', 'interface_layout'} if p['kind'] == 'theme' else {'content_source'}
            caps = p.get('capabilities')
            if (p.get('category') != ('tools' if p['kind'] == 'feature' else 'appearance' if p['kind'] == 'theme' else 'content')
                    or not isinstance(caps, list) or not caps or not all(isinstance(c, str) for c in caps)
                    or len(set(caps)) != len(caps) or not set(caps) <= allowed
                    or p['kind'] == 'theme' and 'app_theme' not in caps):
                raise ValueError('Invalid extension category or capabilities')
        platforms=p.get('platforms',['android'] if p['kind'] in {'apk','feature'} else ['android','ios'])
        if (not isinstance(platforms,list) or not platforms or any(v not in ('android','ios') for v in platforms)
            or len(set(platforms))!=len(platforms) or p['kind'] in {'apk','feature'} and platforms!=['android']):
            raise ValueError('Invalid target platforms')
        ids.add(p['id'])
        if 'icon_base64' in p or 'icon_sha256' in p:
            icon = base64.b64decode(p.get('icon_base64', ''), validate=True)
            validate_plugin_icon(icon)
            if hashlib.sha256(icon).hexdigest() != p.get('icon_sha256'):
                raise ValueError('Icon hash mismatch')
        if p['kind'] == 'apk':
            if (not re.fullmatch(r'[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*){2,12}', p.get('package_name', ''))
                    or not owns_url(repo, p.get('repository_url', ''))
                    or urlsplit(p['repository_url']).hostname != 'raw.githubusercontent.com'):
                raise ValueError('APK must use its author-owned signed repository')
        elif p['kind'] == 'feature':
            if (not re.fullmatch(r'[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*){2,12}', p.get('package_name',''))
                or not owns_url(repo,p.get('download_url',''))
                or not re.fullmatch(r'[0-9a-f]{64}',p.get('file_sha256',''))
                or not re.fullmatch(r'[0-9a-f]{64}',p.get('certificate_sha256',''))
                or type(p.get('file_size')) is not int or not 1 <= p['file_size'] <= 96*1024*1024):
                raise ValueError('Invalid feature APK identity, author URL or integrity data')
        elif (not owns_url(repo, p.get('download_url', ''))
              or not re.fullmatch(r'[0-9a-f]{64}', p.get('file_sha256', ''))
              or type(p.get('file_size')) is not int or not 1 <= p['file_size'] <= (512 * 1024 if p['kind'] == 'theme' else 8 * 1024 * 1024)):
            raise ValueError('JSON file must have a pinned hash, size and author-owned URL')


def generate_apks(directory: Path, repo: str, branch: str = 'main') -> dict:
    verify_repository(directory)
    descriptor = load_json(directory / 'repository.community.json') if (directory / 'repository.community.json').exists() else load_json(directory / 'repository.json')
    url = descriptor['indexes']['com.arcshelf.community']
    index = load_json(directory / urlsplit(url).path.split('/')[-1])
    plugins = []
    for entry in index['plugins']:
        if entry['status'] != 'ready':
            continue
        d = entry['descriptor']
        p = dict(id=d['package_name'].split('.')[-1], kind='apk', name=d['name'],
                 summary=d['description'][:160], description=d['description'],
                 author=d['author'], license='MIT', version_name=entry['version_name'],
                 version_code=entry['version_code'], min_host_build=d['min_host_build'],
                 content_types=sorted({s['content_type'] for s in d['sources']}),
                 screenshots=[], package_name=d['package_name'],
                 repository_url=f'https://raw.githubusercontent.com/{repo}/{branch}/' +
                 ('repository.community.json' if (directory / 'repository.community.json').exists() else 'repository.json'))
        p.update({k: entry[k] for k in ('icon_base64', 'icon_sha256') if k in entry})
        plugins.append(p)
    result = {'market_version': 1, 'plugins': plugins}
    validate_market_manifest(result, repo)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['verify', 'apk', 'json'])
    parser.add_argument('--directory', default='.')
    parser.add_argument('--repo', required=True)
    parser.add_argument('--branch', default='main')
    parser.add_argument('--file')
    parser.add_argument('--market-file', default='arcshelf-plugin.json', help='Use arcshelf-plugin.v2.json for interface themes')
    parser.add_argument('--metadata', help='JSON entry metadata; download URL, name, description, license, etc.')
    args = parser.parse_args()
    directory = Path(args.directory).resolve()
    target = directory / args.market_file
    if not target.resolve().is_relative_to(directory):
        parser.error('Market file must remain inside --directory')
    if args.command == 'verify':
        validate_market_manifest(load_json(target), args.repo)
    else:
        if args.command == 'apk':
            result = generate_apks(directory, args.repo, args.branch)
        else:
            if not args.file or not args.metadata:
                parser.error('json requires --file and --metadata')
            entry = load_json(Path(args.metadata))
            data = Path(args.file).read_bytes()
            json.loads(data.decode('utf-8-sig'))
            entry.update(kind='json', file_size=len(data), file_sha256=hashlib.sha256(data).hexdigest())
            result = {'market_version': 1, 'plugins': [entry]}
            validate_market_manifest(result, args.repo)
        if target.exists():
            raise ValueError('Market file exists; update the existing entries explicitly, never silently overwrite them')
        target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'valid': True, 'file': target.name}))


if __name__ == '__main__':
    main()
