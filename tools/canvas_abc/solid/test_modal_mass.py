"""Matrix and modal export guards, without a solver or any stored run."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from verify_modal_mass import compare, frequency, read_dofs, read_matrix


class MassAuditChecks(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def test_dof_order(self):
        path = self.folder/'solid.dof'
        fixed = np.array([True, False, False, False, True, True])
        path.write_text('2.1\n1.3\n1.2\n')
        np.testing.assert_equal(read_dofs(path, fixed), [3, 2, 1])
        for text in ['2.1\n1.3\n1.3','1.1\n1.2\n1.3','1.3\n2.1','2.0\n1.3\n1.2']:
            path.write_text(text)
            with self.subTest(text=text), self.assertRaises(ValueError):
                read_dofs(path, fixed)

    def test_matrix(self):
        path = self.folder/'solid.mas'
        path.write_text('1 1 4\n1 2 1\n2 2 3\n')
        np.testing.assert_equal(read_matrix(path, 2), [[4,1],[1,3]])
        for row in ['1 2 1','1 1 4','2 2 nan','2 2 -1','2 3 1','2 1 1']:
            path.write_text('1 1 4\n'+row)
            with self.subTest(row=row), self.assertRaises(ValueError):
                read_matrix(path, 2)

    def test_vector_sign_and_wrong_order(self):
        hz = np.arange(1.,5.)
        k = np.diag((2*np.pi*hz)**2)
        m = np.eye(4)
        compare(k, m, hz, -np.eye(4))
        with self.assertRaises(ValueError):
            compare(k, m, hz, np.eye(4)[:,::-1])
        with self.assertRaises(ValueError):
            compare(k, m, hz*1.00002, np.eye(4))

    def test_frd_vector_integrity(self):
        dat = self.folder/'solid.dat'
        frd = self.folder/'solid.frd'
        dat.write_text('E I G E N V A L U E   O U T P U T\n'+
                       ''.join(f'{i} 1 1 {i} 0\n' for i in range(1,5))+'P A R T I C I P A T I O N\n')
        raw = ''.join(f'    1PMODE {i}\n  100CL 101 {i} 1\n -4  DISP\n'
                      f' -1{1:10}{i:12.5E}{-i:12.5E}{0:12.5E}\n -3\n' for i in range(1,5))+' 9999\n'
        frd.write_text(raw)
        np.testing.assert_equal(frequency(self.folder,1)[1][:,0], [1,-1,0])
        for text in [raw[:-6], raw.replace('1PMODE 2','1PMODE 1'), raw.replace('101 2','101 3'),
                     raw.replace(' -1         1',' -1         2')]:
            frd.write_text(text)
            with self.assertRaises(ValueError):
                frequency(self.folder,1)
        dat.write_text('')
        with self.assertRaises(ValueError):
            frequency(self.folder,1)


if __name__ == '__main__':
    unittest.main(verbosity=2)
