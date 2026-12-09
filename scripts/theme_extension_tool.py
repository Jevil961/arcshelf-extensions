"""Create, validate and package declarative ArcShelf interface themes (API 1)."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
from pathlib import Path
import re
import struct
from urllib.parse import quote
import zlib

MAX_BYTES = 128 * 1024


def object_fields(value, fields):
    if not isinstance(value, dict) or set(value) - fields:
        raise ValueError('Unsupported theme fields')
    return value


def number(value, default, low, high):
    if value is None:
        return default
    if type(value) not in {int, float} or not low <= value <= high:
        raise ValueError('Interface dimension out of range')
    return value


def luminance(color):
    if not isinstance(color, str) or not re.fullmatch(r'#[0-9a-fA-F]{6}', color):
        raise ValueError('Colors must be opaque #RRGGBB')
    channels = [int(color[i:i+2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
    return sum(a * b for a, b in zip(linear, (.2126, .7152, .0722)))


def contrast(a, b, minimum):
    x, y = sorted((luminance(a), luminance(b)))
    if (y + .05) / (x + .05) < minimum:
        raise ValueError('Text/background contrast is too low')


def validate_interface(data):
    object_fields(data, {'navigation', 'navigation_order', 'radius', 'spacing', 'text_scale',
                        'collection_view', 'columns', 'cover_ratio', 'discovery_hero', 'home', 'detail'})
    for key, choices, default in [
        ('navigation', {'floating', 'bar', 'rail'}, 'floating'),
        ('collection_view', {'grid', 'list'}, 'grid'),
        ('discovery_hero', {'cover', 'compact', 'none'}, 'cover'),
    ]:
        if data.get(key, default) not in choices:
            raise ValueError('Unsupported interface option')
    ids = ['local', 'shelf', 'discover', 'plugins', 'settings']
    order = data.get('navigation_order', ids)
    if not isinstance(order, list) or len(order) != 5 or sorted(order) != sorted(ids):
        raise ValueError('Navigation must keep all five destinations exactly once')
    for key, default, low, high in [('radius', 22, 0, 32), ('spacing', 14, 8, 28),
                                   ('text_scale', 1, .9, 1.2), ('columns', 3, 2, 6),
                                   ('cover_ratio', .75, .6, 1.2)]:
        value = number(data.get(key), default, low, high)
        if key == 'columns' and int(value) != value:
            raise ValueError('Columns must be an integer')
    for page, slots, required in [
        ('home', {'import', 'search', 'filters', 'continue', 'books', 'summary'},
         {'import', 'search', 'filters', 'books'}),
        ('detail', {'poster', 'title', 'routes', 'description', 'chapters'},
         {'title', 'routes', 'description', 'chapters'}),
    ]:
        if page not in data:
            continue
        seen, counter = set(), [0]

        def node(raw, depth=0, boxed=False):
            counter[0] += 1
            if counter[0] > 64 or depth > 8 or not isinstance(raw, dict):
                raise ValueError('Layout complexity exceeds the host limit')
            kind = raw.get('type')
            fields = {
                'column': {'type', 'children', 'gap', 'padding'},
                'row': {'type', 'children', 'gap', 'padding'},
                'card': {'type', 'child', 'padding', 'radius', 'tone'},
                'slot': {'type', 'name'}, 'gap': {'type', 'size'},
                'text': {'type', 'text', 'size', 'weight', 'tone'},
            }.get(kind)
            if fields is None:
                raise ValueError('Unsupported layout component')
            object_fields(raw, fields)
            if kind == 'slot':
                name = raw.get('name')
                if name not in slots or name in seen or boxed and name in {'books', 'chapters'}:
                    raise ValueError('Repeated slot, unknown slot or nested scrolling feed')
                seen.add(name)
            if kind == 'text':
                text = raw.get('text')
                if not isinstance(text, str) or not text.strip() or len(text) > 200:
                    raise ValueError('Invalid layout text')
                number(raw.get('size'), 18, 10, 48)
                if raw.get('weight', 'regular') not in {'regular', 'medium', 'bold'}:
                    raise ValueError('Unsupported font weight')
            for key, default, high in [('padding', 0, 32), ('gap', 0, 32), ('radius', 22, 32)]:
                number(raw.get(key), default, 0, high)
            if kind == 'gap':
                number(raw.get('size'), 14, 0, 64)
            if raw.get('tone', 'surface') not in {'surface', 'accent', 'muted'}:
                raise ValueError('Unsupported color role')
            if kind in {'row', 'column'}:
                children = raw.get('children')
                if not isinstance(children, list) or not 1 <= len(children) <= 16:
                    raise ValueError('Invalid layout children')
                for child in children:
                    node(child, depth + 1, boxed or kind == 'row')
            elif kind == 'card':
                node(raw.get('child'), depth + 1, True)

        node(data[page])
        if data[page].get('type') != 'column' or not required <= seen:
            raise ValueError('A page must be a column and retain its essential slots')


def validate_theme(text):
    if len(text.encode('utf-8')) > MAX_BYTES:
        raise ValueError('Theme exceeds 128 KiB')
    data = object_fields(json.loads(text), {
        'arcshelf_theme', 'id', 'name', 'author', 'description', 'license',
        'version_name', 'version_code', 'min_host_build', 'light', 'dark', 'reader', 'ui',
    })
    if type(data.get('arcshelf_theme')) is not int or data['arcshelf_theme'] != 1:
        raise ValueError('Unsupported appearance API')
    for key, maximum in {'id': 64, 'name': 80, 'author': 80, 'description': 2000,
                          'license': 100, 'version_name': 40}.items():
        value = data.get(key)
        if (not isinstance(value, str) or not value.strip() or len(value) > maximum
                or re.search(r'[\x00-\x08\x0b-\x1f]', value)):
            raise ValueError(f'Invalid {key}')
    if not re.fullmatch(r'[a-z][a-z0-9_-]{0,63}', data['id']):
        raise ValueError('Invalid stable theme ID')
    for key in ('version_code', 'min_host_build'):
        if type(data.get(key)) is not int or not 1 <= data[key] <= 2147483647:
            raise ValueError('Invalid theme version')
    for mode in ('light', 'dark'):
        palette = object_fields(data.get(mode), {'seed', 'background', 'surface', 'text'})
        luminance(palette.get('seed'))
        contrast(palette.get('text'), palette.get('background'), 4.5)
        contrast(palette['text'], palette.get('surface'), 4.5)
        lightness = luminance(palette['background'])
        if mode == 'light' and lightness < .5 or mode == 'dark' and lightness > .2:
            raise ValueError('Light/dark palette brightness does not match its mode')
    if 'reader' in data:
        reader = object_fields(data['reader'], {'light', 'dark'})
        for mode in ('light', 'dark'):
            palette = object_fields(reader.get(mode), {'background', 'text', 'title', 'secondary'})
            for field in ('text', 'title', 'secondary'):
                contrast(palette.get(field), palette.get('background'), 3 if field == 'secondary' else 4.5)
    if 'ui' in data:
        validate_interface(data['ui'])
    return data


def icon_png():
    """Small static book icon, generated without third-party image assets."""
    rows = bytearray()
    for y in range(64):
        rows.append(0)
        for x in range(64):
            color = (72, 87, 115)
            if 14 <= x < 50 and 14 <= y < 50:
                color = (247, 244, 236) if x < 31 or x > 32 else (168, 158, 141)
            rows.extend(color)
    def chunk(kind, body):
        return struct.pack('>I', len(body)) + kind + body + struct.pack('>I', zlib.crc32(kind + body) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 64, 64, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


def write_new(path, data):
    # Exclusive creation is safe even when two release jobs race.
    with path.open('x', encoding='utf-8', newline='\n') as file:
        file.write(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['new', 'verify', 'market'])
    parser.add_argument('--directory', default='.')
    parser.add_argument('--file', default='theme.json')
    parser.add_argument('--id')
    parser.add_argument('--name')
    parser.add_argument('--author')
    parser.add_argument('--license')
    parser.add_argument('--repo')
    parser.add_argument('--branch', default='main')
    parser.add_argument('--summary', default='独立界面主题，重新组织阅读空间')
    args = parser.parse_args()
    directory = Path(args.directory).resolve()
    target = directory / args.file
    if not target.resolve().is_relative_to(directory):
        parser.error('--file must remain inside --directory')
    if args.command == 'new':
        if not all((args.id, args.name, args.author, args.license)):
            parser.error('new requires --id, --name, --author and --license')
        example = Path(__file__).resolve().parent.parent / 'templates/appearance/paper-ink.json'
        data = json.loads(example.read_text(encoding='utf-8'))
        data.update(id=args.id, name=args.name, author=args.author, license=args.license)
        text = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
        validate_theme(text)
        target.parent.mkdir(parents=True, exist_ok=True)
        write_new(target, text)
    else:
        text = target.read_bytes().decode('utf-8')
        data = validate_theme(text)
        if args.command == 'market':
            if not args.repo:
                parser.error('market requires --repo owner/repository')
            from market_manifest_tool import validate_market_manifest
            raw = target.read_bytes()
            if raw.decode('utf-8') != text:
                raise ValueError('Use LF line endings before calculating the release hash')
            icon = icon_png()
            entry = {key: data[key] for key in ('id', 'name', 'author', 'license', 'description',
                                               'version_name', 'version_code', 'min_host_build')}
            entry.update(kind='theme', category='appearance',
                         capabilities=['app_theme'] + (['reader_theme'] if 'reader' in data else [])
                         + (['interface_layout'] if 'ui' in data else []),
                         summary=args.summary, screenshots=[],
                         download_url=f'https://raw.githubusercontent.com/{args.repo}/'
                         + quote(args.branch, safe='') + '/' + quote(target.relative_to(directory).as_posix(), safe='/'),
                         file_size=len(raw), file_sha256=hashlib.sha256(raw).hexdigest(),
                         icon_base64=base64.b64encode(icon).decode(), icon_sha256=hashlib.sha256(icon).hexdigest())
            manifest = {'market_version': 2, 'plugins': [entry]}
            validate_market_manifest(manifest, args.repo)
            write_new(directory / 'arcshelf-plugin.v2.json', json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'valid': True, 'id': data['id'], 'file': str(target)}, ensure_ascii=False))


if __name__ == '__main__':
    main()
