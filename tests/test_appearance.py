import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from theme_extension_tool import validate_theme, icon_png
from market_manifest_tool import validate_market_manifest
from repository_validation import validate_plugin_icon


class AppearanceTests(unittest.TestCase):
    def setUp(self):
        self.template = json.loads((ROOT / 'templates/appearance/paper-ink.json').read_text('utf-8'))

    def test_both_real_layouts_and_generated_icon(self):
        for path in (ROOT / 'templates/appearance').glob('*.json'):
            with self.subTest(file=path.name):
                data = validate_theme(path.read_text('utf-8'))
                self.assertIn('home', data['ui'])
                self.assertIn('detail', data['ui'])
        self.assertEqual(validate_plugin_icon(icon_png())['icon_sha256'], hashlib.sha256(icon_png()).hexdigest())

    def test_reject_unsafe_or_inaccessible_descriptions(self):
        for field, value in [('script', 'code'), ('light', {'seed': '#123456'}),
                              ('ui', {'navigation_order': ['local']}),
                              ('ui', {'columns': 2.5}), ('ui', {'file_path': '/private'})]:
            with self.subTest(field=field, value=value):
                data = copy.deepcopy(self.template)
                data[field] = value
                with self.assertRaises(ValueError):
                    validate_theme(json.dumps(data))

    def test_feeds_cannot_be_duplicate_or_nested_in_horizontal_layout(self):
        data = copy.deepcopy(self.template)
        data['ui']['home']['children'].append({'type': 'row', 'children': [{'type': 'slot', 'name': 'books'}]})
        with self.assertRaises(ValueError):
            validate_theme(json.dumps(data))

    def test_author_cli_produces_installable_pinned_metadata_without_overwrite(self):
        tool = ROOT / 'scripts/theme_extension_tool.py'
        with tempfile.TemporaryDirectory() as folder:
            def run(*args):
                return subprocess.run([sys.executable, '-X', 'utf8', str(tool), *args, '--directory', folder],
                                      capture_output=True, encoding='utf-8')
            self.assertEqual(run('new', '--id', 'my-studio', '--name', 'My studio', '--author', 'Example', '--license', 'MIT').returncode, 0)
            self.assertNotEqual(run('new', '--id', 'my-studio', '--name', 'My studio', '--author', 'Example', '--license', 'MIT').returncode, 0)
            self.assertEqual(run('market', '--repo', 'example/my-studio').returncode, 0)
            manifest = json.loads((Path(folder) / 'arcshelf-plugin.v2.json').read_text('utf-8'))
            validate_market_manifest(manifest, 'example/my-studio')
            entry = manifest['plugins'][0]
            raw = (Path(folder) / 'theme.json').read_bytes()
            self.assertEqual(entry['file_sha256'], hashlib.sha256(raw).hexdigest())
            self.assertEqual(entry['file_size'], len(raw))
            self.assertIn('interface_layout', entry['capabilities'])
            self.assertNotEqual(run('market', '--repo', 'example/my-studio').returncode, 0)
            manifest['plugins'][0]['download_url'] = 'https://raw.githubusercontent.com/someone/else/main/theme.json'
            with self.assertRaises(ValueError):
                validate_market_manifest(manifest, 'example/my-studio')


if __name__ == '__main__':
    unittest.main()
