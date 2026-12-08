import os
import tempfile
import unittest

from brand_assets import app_icon_path, create_app_icon


class BrandAssetsTests(unittest.TestCase):
    def test_icon_generator_creates_multisize_ico(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "app.ico")
            self.assertEqual(create_app_icon(path), path)
            self.assertTrue(os.path.isfile(path))
            with Image.open(path) as icon:
                self.assertEqual(icon.format, "ICO")
                self.assertIn((256, 256), icon.ico.sizes())

    def test_runtime_icon_path_points_to_assets(self):
        self.assertTrue(app_icon_path().endswith(os.path.join("assets", "naraka.ico")))


if __name__ == "__main__":
    unittest.main()
