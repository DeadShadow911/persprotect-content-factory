"""REVIEW-40-r10 (Claude, 09.10.2026): the avatar stage route reaches create with Max's exact request review; CLI paths."""
import json
from pathlib import Path
from unittest.mock import patch

from factory.tests.test_brief38 import Base
from factory.tests import test_fix40b_r7 as r7
from factory.tests.test_fix39_workflows import avatar_answer
from factory.tests.test_imagecheck import png
from core import write_json
import lesson_avatar as A
import lesson_models as M
import refs


class AvatarR10(Base):
    reviewed = r7.FixR7.reviewed
    submit = r7.FixR7.submit
    vcli = r7.FixR7.vcli

    def approved_script(self):
        draft = A.draft('spam_calls', 'neighbor', self.state, runner=lambda *a, **kw: avatar_answer())
        # CTA 1 = 'See how it works': 'free' outside a CTA field is blocked by the dossier lint when the script becomes one story.
        return A.approve(draft, 'Explicit fixture Max approval of this avatar script', cta=1)

    def own_frame(self):
        frame = self.root / 'own.png'
        frame.write_bytes(png(6, 7))
        refs.add(frame, ['identity'], 'own:fixture Max declaration of the pictured synthetic speaker')
        return frame

    def test_stage_carries_exact_review_and_reaches_create(self):
        with patch.object(refs, 'HERE', self.root):
            approved, frame = self.approved_script(), self.own_frame()
            first = M.plan(A.stage(approved, 'angles', {'image': str(frame)}), self.out, self.state)
            self.assertTrue(first['request_review_required'])
            review = self.reviewed(first)
            plan = M.plan(A.stage(approved, 'angles', {'image': str(frame)}, request_review=review), self.out, self.state)
            self.assertEqual(self.submit(plan)['submitted'], [0])

    def test_stage_without_review_stops_before_create(self):
        with patch.object(refs, 'HERE', self.root):
            approved, frame = self.approved_script(), self.own_frame()
            plan = M.plan(A.stage(approved, 'angles', {'image': str(frame)}), self.out, self.state)
            import hf_cli
            with self.assertRaisesRegex(hf_cli.ArgError, 'request_review'):
                self.submit(plan)

    def test_select_speaker_cli_accepts_a_file_path(self):
        from types import SimpleNamespace
        options = A.draft('spam_calls', 'not sure', self.state)
        file = self.root / 'options.json'
        write_json(file, options)
        args = SimpleNamespace(action='select-speaker', file=str(file), speaker=1, state=self.state, save=None)
        with patch('cp_runtime.codex_json', return_value=avatar_answer()):
            code = A.cmd(args)
        self.assertEqual(code, 0)

    def test_avatar_save_writes_json(self):
        from types import SimpleNamespace
        target = self.root / 'quiz answers.json'
        code = A.cmd(SimpleNamespace(action='quiz', file=None, save=str(target), state=self.state))
        self.assertEqual(code, 0)
        self.assertTrue(target.is_file())
