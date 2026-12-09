import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from market_manifest_tool import owns_url, validate_market_manifest


def entry():
    return dict(market_version=1, plugins=[dict(id='reader', kind='json', name='Example',
        summary='A user-selected reader plugin', description='Usage and limitations', author='Example',
        license='Noncommercial', version_name='1.0.0', version_code=1, min_host_build=81,
        content_types=['novel'], screenshots=[], file_size=100, file_sha256='a'*64,
        download_url='https://github.com/example/reader/releases/download/v1/rules.json')])


class MarketplaceTests(unittest.TestCase):
    def test_author_urls_and_json_integrity_are_required(self):
        validate_market_manifest(entry(), 'example/reader')
        for field, value in [('download_url', 'https://github.com/other/reader/releases/download/v1/rules.json'),
                             ('file_size', 9*1024*1024), ('file_sha256', 'wrong'),
                             ('version_code', 0), ('screenshots', ['https://example.com/a.png'])]:
            data = entry()
            data['plugins'][0][field] = value
            with self.assertRaises(ValueError):
                validate_market_manifest(data, 'example/reader')

    def test_duplicate_ids_and_unbounded_descriptions_are_rejected(self):
        data = entry()
        data['plugins'].append(copy.deepcopy(data['plugins'][0]))
        with self.assertRaises(ValueError):
            validate_market_manifest(data, 'example/reader')
        data = entry()
        data['plugins'][0]['description'] = 'a'*12001
        with self.assertRaises(ValueError):
            validate_market_manifest(data, 'example/reader')

    def test_unsigned_apk_shortcuts_are_not_a_market_protocol(self):
        data = entry()
        p = data['plugins'][0]
        p.update(kind='apk', package_name='com.example.reader',
            repository_url='https://raw.githubusercontent.com/example/reader/main/repository.json')
        validate_market_manifest(data, 'example/reader')
        p['repository_url'] = 'https://github.com/example/reader/releases/download/v1/plugin.apk'
        with self.assertRaises(ValueError):
            validate_market_manifest(data, 'example/reader')

    def test_platform_metadata_cannot_advertise_apk_for_iphone(self):
        data=entry();p=data['plugins'][0]
        p.update(kind='apk',package_name='com.example.reader',repository_url='https://raw.githubusercontent.com/example/reader/main/repository.json',platforms=['android'])
        validate_market_manifest(data,'example/reader')
        for platforms in (['ios'],['android','ios'],[],['android','android']):
            p['platforms']=platforms
            with self.assertRaises(ValueError):validate_market_manifest(data,'example/reader')
        p.update(kind='json',platforms=['ios'])
        validate_market_manifest(data,'example/reader')

    def test_no_author_identity_by_redirecting_paths(self):
        self.assertFalse(owns_url('example/reader', 'https://raw.githubusercontent.com/example/reader/../other/a.json'))
        self.assertFalse(owns_url('example/reader', 'https://raw.githubusercontent.com/example/reader/main/%2e%2e/a.json'))


if __name__ == '__main__':
    unittest.main()
