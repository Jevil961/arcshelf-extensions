"""Source classifications must survive repository validation without broadening API 1."""
import copy
import unittest
from test_repository import descriptor
from repository_validation import validate_descriptor

class CatalogFilterTests(unittest.TestCase):
    def source(self, filters):
        value=descriptor()
        source=value['sources'][0]
        source['capabilities'].append('discover')
        source['discover_views']=['all']
        source['filter_options']=filters
        return value

    def test_real_filters_survive_and_legacy_still_works(self):
        filters={'genre':['科幻','恋爱'],'status':['已完结'],'region':['日本']}
        value=self.source(filters)
        self.assertEqual(validate_descriptor(value)['sources'][0]['filter_options'],filters)
        self.assertNotIn('filter_options',validate_descriptor(descriptor())['sources'][0])

    def test_malformed_filters_are_rejected(self):
        for filters in [[], {'script':['x']}, {'genre':['']}, {'genre':['科幻','科幻']},
                        {'genre':[{}]}, {'genre':['x'*65]}, {'genre':[str(i) for i in range(257)]}]:
            with self.subTest(filters_type=type(filters).__name__):
                with self.assertRaises(ValueError):validate_descriptor(self.source(filters))

    def test_search_only_source_cannot_advertise_discovery_filters(self):
        value=self.source({'genre':['科幻']})
        value['sources'][0]['capabilities'].remove('discover')
        with self.assertRaises(ValueError):validate_descriptor(value)

if __name__=='__main__':unittest.main()
