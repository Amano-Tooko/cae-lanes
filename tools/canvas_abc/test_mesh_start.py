"""No CAE execution. Test the local interactive boundaries."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import mesh_start as menu


class TestMenu(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.exe = self.root/'abq2022.bat'
        self.exe.touch()
        self.dest = self.root/'empty'
        self.dest.mkdir()

    def test_cancel_sample(self):
        with patch('builtins.input',return_value=''), patch.object(menu.subprocess,'run') as call:
            with self.assertRaises(ValueError):
                menu.new_copy(self.dest,self.exe,True)
            call.assert_not_called()
            self.assertFalse(list(self.dest.iterdir()))

    def test_local_only(self):
        for path in ['relative',r'\\server\share\model.cae','//host/share','C:/a&b']:
            with self.assertRaises(ValueError):
                menu.local(path)
        self.assertEqual(menu.local('"'+str(self.exe)+'"'),self.exe)

    def test_existing_files_untouched(self):
        src=self.dest/'other.cae'
        src.write_bytes(b'untouched')
        with self.assertRaises(ValueError):
            menu.new_copy(self.dest,self.exe,True)
        self.assertEqual(src.read_bytes(),b'untouched')

    def test_missing_or_changed_source(self):
        src=self.root/'demo.cae'
        src.write_bytes(b'original')
        with patch('builtins.input',side_effect=[str(src),'']), \
             patch.object(menu,'confirm',side_effect=lambda _:src.write_bytes(b'different')), \
             patch.object(menu,'prepare') as call:
            with self.assertRaisesRegex(ValueError,'Source changed'):
                menu.new_copy(self.dest,self.exe,False)
            call.assert_not_called()

    def test_invalid_radius(self):
        src=self.root/'demo.cae'
        src.write_bytes(b'original')
        for value in ['nan','0','inf','-4','not a number']:
            with patch('builtins.input',side_effect=[str(src),value]), patch.object(menu,'prepare') as call:
                with self.assertRaises(ValueError):
                    menu.new_copy(self.dest,self.exe,False)
                call.assert_not_called()
