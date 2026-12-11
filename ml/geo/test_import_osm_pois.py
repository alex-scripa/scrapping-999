import unittest
from pathlib import Path

from import_osm_pois import categories, osm_identity, representative_coordinate


class CategoryTest(unittest.TestCase):
    def test_selects_only_supported_infrastructure(self):
        self.assertEqual(categories({"amenity": "school"}), ("SCHOOL",))
        self.assertEqual(categories({"shop": "supermarket"}), ("SUPERMARKET",))
        self.assertEqual(categories({"railway": "tram_stop"}), ("TRANSPORT",))
        self.assertEqual(categories({"leisure": "park"}), ("PARK",))
        self.assertEqual(categories({"shop": "clothes", "name": "Shop"}), ())

    def test_reads_nodes_and_area_from_osm_fixture(self):
        try:
            import osmium
        except ImportError:
            self.skipTest("osmium недоступен в локальном Python; тест выполняется в образе импортёра")
        observed = []
        fixture = Path(__file__).parent / "test-fixtures" / "sample.osm"
        for obj in osmium.FileProcessor(str(fixture)).with_areas():
            for category in categories(obj.tags):
                identity = osm_identity(obj)
                point = representative_coordinate(obj)
                if identity is not None and point is not None:
                    observed.append((identity[0], identity[1], category, point))
        self.assertEqual({(item[0], item[1], item[2]) for item in observed}, {
            ("NODE", 1, "SCHOOL"), ("WAY", 10, "PARK"), ("NODE", 6, "TRANSPORT")
        })
        self.assertTrue(all(45 <= item[3][0] <= 49 for item in observed))


if __name__ == "__main__":
    unittest.main()
