import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from modipe_sig.updater import version_tuple, asset_names, release_info, validate_zip, installed_version

class UpdaterTests(unittest.TestCase):
    def package(self, root, version='0.1.2', extra=None):
        path=Path(root)/'package.zip'
        with ZipFile(path,'w') as z:
            z.writestr('modipe_sig/metadata.txt',f'[general]\nversion={version}\n')
            z.writestr('modipe_sig/__init__.py','')
            z.writestr('modipe_sig/plugin.py','')
            if extra:z.writestr(extra,'not valid')
        return path
    def test_numeric_version_order(self):
        self.assertGreater(version_tuple('v0.10.0'),version_tuple('0.9.9'))
    def test_bad_version(self):
        with self.assertRaises(ValueError):version_tuple('main')
    def test_asset_selection(self):
        data={'tag_name':'v0.1.2','assets':[{'name':'source.zip'},{'name':'HidroMODIPE_0_1_2.zip'}]}
        self.assertEqual(release_info(data)['name'],'HidroMODIPE_0_1_2.zip')
        self.assertEqual(asset_names('0.1.2')[1],'MODIPE_SIG_0_1_2.zip')
    def test_missing_asset(self):
        with self.assertRaises(ValueError):release_info({'tagName':'v0.1.2','assets':[]})
    def test_valid_package(self):
        with tempfile.TemporaryDirectory() as d:self.assertEqual(validate_zip(self.package(d),current='0.1.1',expected='0.1.2'),'0.1.2')
    def test_downgrade_and_equal(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.package(d)
            for ver in ['0.1.2','0.2.0']:
                with self.assertRaises(ValueError):validate_zip(p,current=ver)
    def test_mismatching_release(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):validate_zip(self.package(d),expected='0.1.3')
    def test_unsafe_path(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):validate_zip(self.package(d,extra='modipe_sig/../outside.py'))
    def test_wrong_root(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):validate_zip(self.package(d,extra='other_plugin/__init__.py'))
    def test_installed_version(self):
        self.assertEqual(len(version_tuple(installed_version())),3)
