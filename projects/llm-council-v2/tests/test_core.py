import os, sys, tempfile, unittest
from pathlib import Path

# Allow offline smoke-tests to import the agent module if OpenAI SDK is unavailable.
try:
    import openai  # noqa: F401
except ImportError:
    class _DummyClient:
        def __init__(self, *args, **kwargs): pass
    sys.modules['openai'] = type('FakeOpenAI', (), {'AsyncOpenAI': _DummyClient})

from app.agent import safe_calculate
from app import db

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        db.DB_PATH=Path(self.tmp.name)/'test.sqlite'
        db.init_db()
    def tearDown(self): self.tmp.cleanup()
    def test_safe_calculator_math(self):
        self.assertEqual(safe_calculate('sqrt(81) + 2*3'),15)
        self.assertAlmostEqual(safe_calculate('sin(0)'),0)
    def test_calculator_blocks_python_execution(self):
        for expr in ['__import__("os")','(1).__class__','open("secret")','2**100']:
            with self.assertRaises(Exception): safe_calculate(expr)
    def test_memory_project_isolation(self):
        db.memory_put('alpha','fact','local')
        self.assertEqual(db.memory_get('alpha')[0]['value'],'local')
        self.assertEqual(db.memory_get('beta'),[])
        self.assertEqual(db.memory_search('alpha','local')[0]['key'],'fact')
    def test_project_document_search(self):
        db.document_put('alpha','manual.txt','cooling coil freeze protection','sha-test')
        self.assertEqual(len(db.document_search('alpha','freeze')),1)
        self.assertEqual(db.document_search('beta','freeze'),[])
        self.assertEqual(db.documents_list('alpha')[0]['filename'],'manual.txt')

if __name__=='__main__': unittest.main()
