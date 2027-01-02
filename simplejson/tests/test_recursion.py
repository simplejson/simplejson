import pickle
import sys
from unittest import TestCase, skipIf

import simplejson as json
from simplejson import JSONDecodeError, JSONDecodeRecursionError

try:
    _RecursionError = RecursionError
except NameError:  # Python 2
    _RecursionError = RuntimeError

# Deep enough to exceed the recursion limit of every supported interpreter
# for both the C and pure-Python scanners.
DEEP = 10 ** 6

# These interpreters don't reliably turn stack exhaustion into a
# RecursionError: Pyodide's JavaScript stack overflows first, which is a
# fatal error, and GraalPy can raise MemoryError instead.
skip_if_unrecoverable_recursion = skipIf(
    sys.platform == 'emscripten' or
    getattr(getattr(sys, 'implementation', None), 'name', None) == 'graalpy',
    'Cannot reliably recover from unbounded recursion')

class JSONTestObject:
    pass


class RecursiveJSONEncoder(json.JSONEncoder):
    recurse = False
    def default(self, o):
        if o is JSONTestObject:
            if self.recurse:
                return [JSONTestObject]
            else:
                return 'JSONTestObject'
        return json.JSONEncoder.default(o)


class TestRecursion(TestCase):
    def test_listrecursion(self):
        x = []
        x.append(x)
        try:
            json.dumps(x)
        except ValueError:
            pass
        else:
            self.fail("didn't raise ValueError on list recursion")
        x = []
        y = [x]
        x.append(y)
        try:
            json.dumps(x)
        except ValueError:
            pass
        else:
            self.fail("didn't raise ValueError on alternating list recursion")
        y = []
        x = [y, y]
        # ensure that the marker is cleared
        json.dumps(x)

    def test_dictrecursion(self):
        x = {}
        x["test"] = x
        try:
            json.dumps(x)
        except ValueError:
            pass
        else:
            self.fail("didn't raise ValueError on dict recursion")
        x = {}
        y = {"a": x, "b": x}
        # ensure that the marker is cleared
        json.dumps(y)

    def test_defaultrecursion(self):
        enc = RecursiveJSONEncoder()
        self.assertEqual(enc.encode(JSONTestObject), '"JSONTestObject"')
        enc.recurse = True
        try:
            enc.encode(JSONTestObject)
        except ValueError:
            pass
        else:
            self.fail("didn't raise ValueError on default recursion")


class TestDecodeRecursion(TestCase):
    # Run with and without speedups by the test suite (see __init__.py).

    def assertTooDeep(self, doc, opener):
        with self.assertRaises(JSONDecodeRecursionError) as cm:
            json.loads(doc)
        e = cm.exception
        self.assertTrue(isinstance(e, JSONDecodeError))
        self.assertTrue(isinstance(e, ValueError))
        self.assertTrue(isinstance(e, _RecursionError))
        self.assertTrue(e.doc is doc or e.doc == doc)
        self.assertEqual(doc[e.pos], opener)
        self.assertTrue(e.msg.startswith('Maximum recursion depth exceeded'))
        return e

    @skip_if_unrecoverable_recursion
    def test_deep_array(self):
        e = self.assertTooDeep('[' * DEEP, '[')
        self.assertTrue('JSON array' in e.msg)

    @skip_if_unrecoverable_recursion
    def test_deep_object(self):
        e = self.assertTooDeep('{"a":' * DEEP, '{')
        self.assertTrue('JSON object' in e.msg)

    @skip_if_unrecoverable_recursion
    def test_deep_mixed(self):
        doc = ' [ {"x": ' * DEEP
        with self.assertRaises(JSONDecodeRecursionError) as cm:
            json.loads(doc)
        self.assertTrue(doc[cm.exception.pos] in '[{')

    @skip_if_unrecoverable_recursion
    def test_deep_bytes(self):
        with self.assertRaises(JSONDecodeRecursionError):
            json.loads(b'[' * DEEP)

    @skip_if_unrecoverable_recursion
    def test_caught_as_json_decode_error(self):
        # The point of #270: `except JSONDecodeError` is enough.
        try:
            json.loads('[' * DEEP)
        except JSONDecodeError:
            pass
        else:
            self.fail('expected JSONDecodeError')

    @skip_if_unrecoverable_recursion
    def test_caught_as_recursion_error(self):
        # Code that already handled RecursionError keeps working.
        try:
            json.loads('[' * DEEP)
        except _RecursionError:
            pass
        else:
            self.fail('expected RecursionError')

    @skip_if_unrecoverable_recursion
    def test_decoder_usable_after_failure(self):
        decoder = json.JSONDecoder()
        self.assertRaises(JSONDecodeRecursionError, decoder.decode, '[' * DEEP)
        self.assertEqual(decoder.decode('[[[1]]]'), [[[1]]])
        self.assertRaises(JSONDecodeRecursionError, decoder.decode, '{"a":' * DEEP)

    def test_moderate_nesting_still_decodes(self):
        expected = []
        for _ in range(99):
            expected = [expected]
        self.assertEqual(json.loads('[' * 100 + ']' * 100), expected)

    def test_other_hook_errors_pass_through(self):
        def hook(obj):
            raise RuntimeError('not a recursion error')
        with self.assertRaises(RuntimeError) as cm:
            json.loads('[[{"a": 1}]]', object_hook=hook)
        self.assertFalse(isinstance(cm.exception, JSONDecodeError))

    def test_hook_recursion_error_passes_through(self):
        # A RecursionError a hook raises itself is not about nesting depth.
        def hook(obj):
            raise _RecursionError('user bug')
        for kw in ({'object_hook': hook}, {'array_hook': hook},
                   {'parse_float': hook}):
            with self.assertRaises(_RecursionError) as cm:
                json.loads('[{"a": [1.5]}]', **kw)
            self.assertFalse(isinstance(cm.exception, JSONDecodeError))
            self.assertEqual(str(cm.exception), 'user bug')

    @skip_if_unrecoverable_recursion
    def test_near_limit_with_hooks(self):
        # On Python < 3.12 nesting and Python calls share one recursion
        # limit, so a hook called at the innermost level can be what hits
        # it. Whatever depth that happens at, it must be a JSONDecodeError.
        limit = sys.getrecursionlimit()
        identity = lambda value: value
        cases = [
            ('[', ']', {'use_decimal': True}),
            ('[', ']', {'array_hook': identity}),
            ('{"a":', '}', {'use_decimal': True}),
            ('{"a":', '}', {'object_hook': identity}),
        ]
        for depth in range(max(1, limit - 60), limit + 10):
            for open_, close, kw in cases:
                doc = open_ * depth + '1.5' + close * depth
                try:
                    json.loads(doc, **kw)
                except JSONDecodeRecursionError:
                    pass

    def test_pickle(self):
        e = JSONDecodeRecursionError('Maximum recursion depth exceeded', '[[[', 2)
        e2 = pickle.loads(pickle.dumps(e))
        self.assertTrue(isinstance(e2, JSONDecodeRecursionError))
        self.assertEqual((e2.msg, e2.doc, e2.pos), (e.msg, e.doc, e.pos))
        self.assertEqual(str(e2), str(e))
