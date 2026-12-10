"""Executable evidence, source integrity and arithmetic for BRIEF-39."""
import contextlib
import copy
import io
import json
from pathlib import Path
import unittest

from factory import factory as F


class Coverage(unittest.TestCase):
    def test_wave39_targets_and_every_default_has_a_scenario(self):
        import lessons
        rows=lessons.registry()['items']
        # Immutable historical cohort shared with lesson 8, not every pre-L8 row.
        fixture=json.loads(Path(__file__).with_name('fixtures').joinpath('lessons39-before.json').read_text(encoding='utf-8'))
        historical={r['id'] for r in fixture['items']}
        self.assertEqual(len(historical),131)
        self.assertTrue(historical<={r['id'] for r in rows})
        baseline=[r for r in rows if r['id'] in historical]
        self.assertEqual(len(baseline),131)
        report=lessons.coverage(baseline)
        self.assertGreaterEqual(report['coverage_pct'],90)
        self.assertGreaterEqual(report['default_pct'],70)
        self.assertTrue(all(r['status'] in ('implemented','partial','decided_out') for r in baseline))
        self.assertEqual(lessons.coverage(rows)['total'],len(rows))
        self.assertTrue({f'L8.{n}' for n in range(1,50)} | {f'L9.{n}' for n in range(1,13)} <= {r['id'] for r in rows})
        self.assertTrue(all(r.get('decision') for r in rows if r['status']=='partial'))
        self.assertEqual(lessons.validate(rows),[])
        self.assertTrue(all(r.get('default_scenario') for r in rows if r['default_in_mass']))

    def test_wave51_all_61_ids_in_global_denominator_and_valid_registry(self):
        import lessons
        rows=lessons.registry()['items']
        expected={f'L8.{n}' for n in range(1,50)}|{f'L9.{n}' for n in range(1,13)}
        self.assertEqual(len(expected),61)
        self.assertEqual({r['id'] for r in rows if r['id'].split('.')[0] in ('L8','L9')},expected)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(F.main(['lessons','coverage','--json']),0)
        report=json.loads(out.getvalue())
        self.assertEqual(report['total'],len(rows))
        self.assertEqual(report['total']-lessons.coverage([r for r in rows if r['id'] not in expected])['total'],61)
        self.assertEqual(lessons.validate(rows),[])

    def test_registry_has_all_audit_items_and_new_sources(self):
        """L0.1: every lesson remains measurable, including unavailable techniques."""
        import lessons
        rows = lessons.registry()['items']
        self.assertEqual(len({r['id'] for r in rows}), len(rows))
        self.assertEqual({r['audit_id'] for r in rows if r.get('audit_id')},
                         {f'{n}.{i}' for n, count in [(0,21),(1,27),(2,17),(3,15)]
                          for i in range(1,count+1)} | {f'V{i}' for i in range(1,19)})
        self.assertTrue({f'L4.{i}' for i in range(1,19)} <= {r['id'] for r in rows})
        self.assertTrue({f'L5.{i}' for i in range(1,26)} <= {r['id'] for r in rows})
        self.assertTrue(all(r['source'].startswith('../AI generation/ai-kreativ-challenge/urok-5/') for r in rows if r['id'].startswith('L5.')))
        self.assertTrue(any(r['id'].startswith('CALL.') for r in rows))
        self.assertEqual(lessons.validate(rows), [])

    def test_wave52_and_53_all_141_ids_in_denominator(self):
        import lessons
        rows=lessons.registry()['items']
        cohort=[r for r in rows if r['id'].startswith('L10.')]
        self.assertEqual({r['id'] for r in cohort},{f'L10.{n}' for n in range(1,142)})
        self.assertEqual(lessons.coverage(cohort)['total'],141)
        self.assertEqual(lessons.coverage(cohort)['missing'],0)
        self.assertEqual(lessons.coverage(rows)['total']-lessons.coverage([r for r in rows if not r['id'].startswith('L10.')])['total'],141)

    def test_weighted_denominator_includes_decided_out(self):
        import lessons
        rows = [dict(id=f'L0.{i}', status=s, default_in_mass=(i==0))
                for i,s in enumerate(['implemented','partial','missing','decided_out'])]
        report = lessons.coverage(rows)
        self.assertEqual(report['total'],4)
        self.assertEqual(report['coverage_pct'],37.5)
        self.assertEqual(report['default_pct'],25)

    def test_commands_json_filter_show_and_gaps(self):
        import lessons
        for argv in [('lessons','coverage','--json','--lesson','4'),
                     ('lessons','show','L1.13'),('lessons','gaps','--json')]:
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(F.main(list(argv)),0)
            data=json.loads(out.getvalue())
            if argv[1]=='coverage':
                self.assertEqual(set(data['lessons']),{'L4'})
                self.assertEqual(data['total'],18)
            elif argv[1]=='show': self.assertEqual(data['id'],'L1.13')
            else: self.assertIsInstance(data,list)

    def test_guard_rejects_false_evidence(self):
        import lessons
        good = next(r for r in lessons.registry()['items'] if r['status']=='implemented')
        for field, value in [('commands',['imaginary-operation']),('presets',['../absent']),
                             ('tests',['factory.tests.test_lessons_coverage.Coverage.no_test'])]:
            row=copy.deepcopy(good);row['implementation'][field]=value
            self.assertTrue(lessons.validate([row]),field)
        row=copy.deepcopy(good);row['source']=row['source'].rsplit(':',1)[0]+':999999'
        self.assertTrue(lessons.validate([row]))
        row=copy.deepcopy(good);row['status']='partial';row.pop('decision',None)
        self.assertTrue(lessons.validate([row]))


if __name__=='__main__': unittest.main()
