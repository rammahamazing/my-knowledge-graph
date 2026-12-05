import sys
import types
import unittest

# Allow offline routing tests without installing or contacting the SDK.
dotenv = types.ModuleType('dotenv')
dotenv.load_dotenv = lambda *a, **k: None
sys.modules.setdefault('dotenv', dotenv)
openai = types.ModuleType('openai')
class DummyAsyncOpenAI:
    def __init__(self, *a, **k): pass
openai.AsyncOpenAI = DummyAsyncOpenAI
sys.modules.setdefault('openai', openai)

sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parents[1]))
import council

class RoutingTests(unittest.TestCase):
    def test_auto_simple(self):
        self.assertEqual(council.choose_mode('Explain DNS briefly', 'auto'), 'single')

    def test_auto_compare(self):
        self.assertEqual(council.choose_mode('Compare SQL vs NoSQL', 'auto'), 'parallel')

    def test_auto_review(self):
        self.assertEqual(council.choose_mode('Review this PowerShell script', 'auto'), 'review')

    def test_auto_implementation(self):
        self.assertEqual(council.choose_mode('Implement a Python script', 'auto'), 'chain')

    def test_explicit_mode_wins(self):
        self.assertEqual(council.choose_mode('Compare two options', 'single'), 'single')

if __name__ == '__main__':
    unittest.main(verbosity=2)
