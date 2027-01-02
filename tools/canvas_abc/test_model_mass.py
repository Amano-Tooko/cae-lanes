import copy
import unittest
from general_series import build
from sol101 import Desk, digest
from model_mass import assess, integrate


class MassTests(unittest.TestCase):
    def audit(self, t, printed):
        deck=build(t=str(t))
        dat=('TOTAL MASS OF MODEL\n\n'+str(printed)+'\n').encode()
        return assess(deck,dat,dict(inp=digest(deck),dat=digest(dat)))

    def test_from_current_properties_only(self):
        for t in (1,1.3):
            expected=2*(1e-6+7.8e-9*(24*10*(t+.5)+2*24))
            result=self.audit(t,expected)
            self.assertEqual(result['state'],'consistent')
            self.assertAlmostEqual(result['integrated'],expected,places=13)
        self.assertEqual(self.audit(1,expected)['state'],'mismatch')

    def test_no_mass_check_without_coverage(self):
        self.assertEqual(self.audit(1,'unknown')['state'],'unchecked')
        dat=b'TOTAL MASS OF MODEL\n0.0001'
        for extra in (b'*Mass\n1\n', b'*Include,input=x\n', b'*Element, type=B31\n1,2,3\n'):
            deck=build()+extra
            self.assertEqual(assess(deck,dat,dict(inp=digest(deck),dat=digest(dat)))['state'],'unchecked')
        with self.assertRaises(ValueError):assess(build(),dat,dict(inp=digest(build(t='3')),dat=digest(dat)))

    def test_no_legacy_dependency_or_mutation(self):
        j=dict(projectId='rib-panel',revision=4,phase='diagnostic',state='completed',
               verdict='failed',summary=dict(warnNodes=2,massError=900))
        old=copy.deepcopy(j)
        public=Desk.visible(None,j)
        self.assertEqual(j,old)
        self.assertNotIn('massError',public['summary'])
        self.assertEqual(public['verdict'],'unchecked')
        self.assertEqual(Desk.visible(None,dict(j,reason='fatal'))['verdict'],'failed')
        j['summary'].pop('massError')
        self.assertEqual(Desk.visible(None,j)['verdict'],'failed')
        self.assertEqual(public['summary'],Desk.visible(None,j)['summary'])
