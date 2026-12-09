import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from market_manifest_tool import validate_market_manifest
from new_feature_plugin import create


class FeatureAuthorTools(unittest.TestCase):
    def test_scaffold_is_standalone_and_does_not_copy_sources_or_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / 'tool'
            create(target, 'org.example.readingtools', 'My Tool', ROOT)
            desc = json.loads((target / 'plugin/src/main/assets/arcshelf-feature.json').read_text('utf-8'))
            self.assertEqual(desc['kind'], 'feature')
            self.assertEqual(desc['actions'][0]['id'], 'text.trim')
            self.assertTrue((target / 'gradle/wrapper/gradle-wrapper.jar').is_file())
            self.assertEqual((target / 'sdk/LICENSE').read_bytes(), (ROOT / 'LICENSE').read_bytes())
            self.assertEqual((target / 'sdk/src/main/assets/arcshelf-sdk-license.txt').read_bytes(), (ROOT / 'LICENSE').read_bytes())
            self.assertFalse(any(target.rglob('*.jks')))
            self.assertFalse(any(target.rglob('arcshelf-plugin.json')))
            self.assertRaises(ValueError, create, target, 'org.example.readingtools', 'My Tool', ROOT)

    def test_scaffold_rejects_official_namespace_and_path_injection(self):
        for package in ('com.arcshelf.community','../../escape','org.example.bad-name'):
            with tempfile.TemporaryDirectory() as directory:
                self.assertRaises(ValueError, create, Path(directory)/'tool', package, 'Tool', ROOT)

    def test_feature_market_checks_ownership_signature_and_format(self):
        data = dict(market_version=2,plugins=[dict(id='tools',kind='feature',name='Tools',summary='Tools',description='Tools',author='Author',license='MIT',version_name='1.0',version_code=1,min_host_build=103,category='tools',capabilities=['feature_actions'],platforms=['android'],screenshots=[],package_name='org.example.tools',download_url='https://github.com/example/reader/releases/download/v1/tools.apk',file_size=1000,file_sha256='ab'*32,certificate_sha256='cd'*32)])
        validate_market_manifest(data,'example/reader')
        for patch in ({'certificate_sha256':'invalid'},{'download_url':'https://github.com/other/repo/releases/download/v1/tools.apk'},{'platforms':['ios']},{'file_size':97*1024*1024},{'capabilities':['content_source']}):
            changed=copy.deepcopy(data);changed['plugins'][0].update(patch)
            self.assertRaises(ValueError,validate_market_manifest,changed,'example/reader')
        changed=copy.deepcopy(data);changed['market_version']=1
        self.assertRaises(ValueError,validate_market_manifest,changed,'example/reader')


if __name__ == '__main__': unittest.main()
