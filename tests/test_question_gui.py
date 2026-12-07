"""
Tests for the question editor (gui.notebooks.QuestionNotebook).

Same set-up as test_table_gui: offscreen Qt, stand-in collections, no mongod.

    python3 -m unittest tests.test_question_gui       (from the project root)

Questions made with add_question() in the terminal are not shaped like the ones
from add_json(): a multichoice question may lack 'single' or store it as a bool.
The editor must open them, and switching to Raw and back must not lose anything,
including pairs added or removed in Raw.
"""

import gc
import json
import os
import sys
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import context                                                  # noqa: F401
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
sys.path.insert(0, ROOT)

_DB_ROOT = os.path.join(ROOT, 'databases')
_DATABASE = next(
    (name for name in sorted(os.listdir(_DB_ROOT))
     if os.path.isfile(os.path.join(_DB_ROOT, name, 'config.json'))),
    'poodle'
)
sys.argv = ['launch.py', 'mongodb://localhost:27017', _DATABASE]

from PySide6.QtWidgets import QApplication, QPushButton

from poodle import config


class _Collection:

    def find(self, query=None):
        return []

    def find_one(self, query=None):
        return None


def _multichoice(**extra):
    q = {
        'name': 'ABC0199', 'moodle_type': 'multichoice', 'family_type': 'single',
        'points': 1.0, 'difficulty': 1, 'time_est': 1, 'in_exams': {},
        'question': 'Q?', 'correct_answers': ['a'], 'false_answers': ['b', 'c'],
    }
    q.update(extra)
    return q


def _matching():
    return {
        'name': 'ABC0299', 'moodle_type': 'matching', 'family_type': 'single',
        'points': 1.0, 'difficulty': 1, 'time_est': 1, 'in_exams': {},
        'question': 'Match.', 'false_answers': ['x'],
        'correct_answers': {'a': '1', 'b': '2', 'c': '3'},
    }


def _gapselect():
    return {
        'name': 'ABC0399', 'moodle_type': 'gapselect', 'family_type': 'single',
        'points': 1.0, 'difficulty': 1, 'time_est': 1, 'in_exams': {},
        'question': '[[1]] and [[2]]',
        'correct_answers': {'1': ['a'], '2': ['b']},
        'false_answers': {'1': ['x'], '2': ['y']},
    }


class QuestionTestCase(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)
        config.QUESTIONS = _Collection()
        config.EXAMS = _Collection()
        import gui.theming
        gui.theming.load(palette='cobalt')
        cls.notebooks = __import__('gui.notebooks', fromlist=['notebooks'])

    def tearDown(self):
        QApplication.instance().processEvents()
        gc.collect()

    def round_trip(self, question):
        nb = self.notebooks.QuestionNotebook(None, question)
        nb.setCurrentIndex(1)                       # to Raw
        nb.setCurrentIndex(0)                       # and back
        self.assertEqual(nb.currentIndex(), 0)      # no aborted switch
        return nb.question_grid.update_content()


class TestTerminalMultichoice(QuestionTestCase):

    def test_missing_single_one_correct_answer(self):
        self.assertEqual(self.round_trip(_multichoice())['single'], 1)

    def test_missing_single_several_correct_answers(self):
        q = _multichoice(correct_answers=['a', 'b'])
        self.assertEqual(self.round_trip(q)['single'], 0)

    def test_single_stored_as_bool(self):
        self.assertEqual(self.round_trip(_multichoice(single=False))['single'], 0)
        self.assertEqual(self.round_trip(_multichoice(single=True))['single'], 1)

    def test_single_as_int_unchanged(self):
        q = _multichoice(correct_answers=['a', 'b'], single=1)
        self.assertEqual(self.round_trip(q)['single'], 1)


class TestDictFields(QuestionTestCase):

    def edit_raw(self, question, key, value):
        """Change one field in Raw, then return what the form tab holds."""
        nb = self.notebooks.QuestionNotebook(None, question)
        nb.setCurrentIndex(1)
        content = json.loads(nb.raw_page.toPlainText())
        content[key] = value
        nb.raw_page.setPlainText(json.dumps(content))
        nb.setCurrentIndex(0)
        self.assertEqual(nb.currentIndex(), 0)
        return nb.question_grid.update_content()[key]

    def test_plus_button_stays_below_the_rows(self):
        nb = self.notebooks.QuestionNotebook(None, _matching())
        grid = nb.question_grid.correct_answers_field
        plus = next(b for b in grid.findChildren(QPushButton) if b.text() == '+')
        plus.click()
        plus.click()
        self.assertEqual(len(grid._key_entries), 5)
        self.assertIs(grid._layout.itemAtPosition(5, 0).widget(), plus)

    def test_matching_pair_added_in_raw(self):
        pairs = {'a': '1', 'b': '2', 'c': '3', 'd': '4'}
        self.assertEqual(self.edit_raw(_matching(), 'correct_answers', pairs), pairs)

    def test_matching_pair_removed_in_raw(self):
        pairs = {'a': '1'}
        self.assertEqual(self.edit_raw(_matching(), 'correct_answers', pairs), pairs)

    def test_gapselect_gap_added_and_removed_in_raw(self):
        more = {'1': ['a'], '2': ['b'], '3': ['c']}
        self.assertEqual(self.edit_raw(_gapselect(), 'correct_answers', more), more)
        fewer = {'1': ['a']}
        self.assertEqual(self.edit_raw(_gapselect(), 'false_answers', fewer), fewer)


if __name__ == '__main__':
    unittest.main()
