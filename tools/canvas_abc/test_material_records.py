"""Offline INP boundaries, including comments, multiline property tables and omissions."""
from unittest import TestCase

from condition_readback import study_cards, verify
from condition_studio import Study
from sol101 import digest
from study20 import audit
from test_conditions19 import SAMPLE, example


class MaterialRecords(TestCase):
    raw=SAMPLE.read_bytes().replace(b'\r\n',b'\n').rstrip(b'\n')
    engineering=(b'*Elastic, type=ENGINEERING CONSTANTS\n'
                 b'80000.,40000.,40000.,.2,.2,.2,18000.,21000.\n'
                 b'** G23 follows\n15000.,\n')

    def build(self,source,analysis=True):
        study=Study(source)
        state=example(study.model())
        if analysis:
            state['analysis']=dict(modes=3,name='Scan',layers=False)
        deck,receipt=study.build(state)
        self.assertEqual(receipt['proof'],digest(deck))
        self.assertFalse(receipt['eligible'])
        return deck

    def test_material_to_step_preserves_exact_records(self):
        for nl in (b'\n',b'\r\n'):
            for end in (b'',nl,nl+b'** trailing',nl+b'** comment'+nl+b'**'+nl):
                with self.subTest(nl=nl,end=end):
                    source=self.raw.replace(b'\n',nl)+end
                    tail=source[source.index(b'*Material'):]
                    deck=self.build(source)
                    expected=tail if tail.endswith(b'\n') else tail+b'\n'
                    self.assertEqual(deck[deck.index(b'*Material'):deck.index(b'*Step,')],expected)
                    self.assertIn(b'*CLOAD, op=NEW\n*DLOAD, op=NEW',deck)
                    self.assertIn(b'normalization=mass\n3,\n*Output',deck)
                    self.assertIn(b'\n, GRAV, 9810, 0, -1, 0\n',deck)

    def test_multiline_material_and_comments_survive_export(self):
        for enc in ('gb18030','utf8'):
            source=self.raw.split(b'*Elastic')[0].replace(b'7.8E-9\n',b'7.8E-9,\n')
            source+=self.engineering+'** 属性\n'.encode(enc)
            for analysis in (False,True):
                with self.subTest(enc=enc,analysis=analysis):
                    deck=self.build(source,analysis)
                    self.assertIn(source[source.index(b'*Material'):]+b'*Step,',deck)
                    self.assertEqual(deck.count(b'** G23 follows'),1)

    def test_reject_empty_rows_without_rewriting_input(self):
        for blank in (b'',b' \t ',b' , ,\t,'):
            for key,source in (
                ('ELASTIC',self.raw+b'\n** retained\n'+blank+b'\n'),
                ('ELASTIC',self.raw.replace(b'200000,0.3',blank+b'\n** note\n200000,0.3')),
                ('DENSITY',self.raw.replace(b'7.8E-9',b'7.8E-9,\r\n** note\r\n'+blank)),
                ('ELASTIC',self.raw.split(b'*Elastic')[0]+self.engineering.replace(b'15000.,',blank+b'\n15000.,'))):
                with self.subTest(key=key,blank=blank):
                    with self.assertRaisesRegex(ValueError,'empty [*]'+key+' record at line '):
                        Study(source)

    def test_missing_material_rows_and_incomplete_pair(self):
        for header in ('*Density','*Elastic'):
            for end in ('','\n*Step'):
                with self.assertRaisesRegex(ValueError,'missing [*]'):
                    study_cards(header+'\n** no data'+end)
        with self.assertRaisesRegex(ValueError,'incomplete [*]ELASTIC'):
            study_cards(self.engineering.decode('ascii').split('15000.,')[0]+'*Step')

    def test_reject_bad_final_bytes_even_after_earlier_checks(self):
        good=self.build(self.raw)
        damaged=good.replace(b'*Step, name=PULL',b'** property note\n\n*Step, name=PULL')
        self.assertNotEqual(good,damaged)
        with self.assertRaisesRegex(ValueError,'empty [*]ELASTIC record'):
            verify(damaged,[],{},[],{})
        with self.assertRaisesRegex(ValueError,'empty [*]ELASTIC record'):
            audit(Study(self.raw),damaged,[],None,0,[])

    def test_no_global_blank_record_policy(self):
        text=('*Distribution, name=Angles\n, 0.\n*Orientation, name=Local\n'
              '1.,0.,0.,0.,1.,0.\n3, 0.\n*Density\n7.8E-9,\n'
              '*Frequency\n20, , , ,\n** retained\n\n*End Step\n')
        self.assertEqual([k for k,_,_ in study_cards(text)],
                         ['DISTRIBUTION','ORIENTATION','DENSITY','FREQUENCY','END STEP'])
