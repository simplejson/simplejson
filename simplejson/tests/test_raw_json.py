import unittest
from decimal import Decimal

import simplejson as json

dct1 = {
    'key1': 'value1'
}

dct2 = {
    'key2': 'value2',
    'd1': dct1
}

dct3 = {
    'key2': 'value2',
    'd1': json.dumps(dct1)
}

dct4 = {
    'key2': 'value2',
    'd1': json.RawJSON(json.dumps(dct1))
}


class TestRawJson(unittest.TestCase):

    def test_normal_str(self):
        self.assertNotEqual(json.dumps(dct2), json.dumps(dct3))

    def test_raw_json_str(self):
        self.assertEqual(json.dumps(dct2), json.dumps(dct4))
        self.assertEqual(dct2, json.loads(json.dumps(dct4)))

    def test_list(self):
        self.assertEqual(
            json.dumps([dct2]),
            json.dumps([json.RawJSON(json.dumps(dct2))]))
        self.assertEqual(
            [dct2],
            json.loads(json.dumps([json.RawJSON(json.dumps(dct2))])))

    def test_direct(self):
        self.assertEqual(
            json.dumps(dct2),
            json.dumps(json.RawJSON(json.dumps(dct2))))
        self.assertEqual(
            dct2,
            json.loads(json.dumps(json.RawJSON(json.dumps(dct2)))))

    def test_subclass_for_json_uses_raw_json(self):
        # Pure Python checks isinstance(..., RawJSON) before for_json().
        class RawWithForJson(json.RawJSON):
            def for_json(self):
                return {"from": "for_json"}

        raw = '{"from": "raw"}'
        obj = RawWithForJson(raw)
        for kwargs in (
            {'for_json': True},
            {'for_json': True, 'indent': 2},
        ):
            self.assertEqual(json.dumps(obj, **kwargs), raw)
            listed = json.dumps([obj], **kwargs)
            self.assertEqual(json.loads(listed), [{'from': 'raw'}])
            self.assertIn(raw, listed)
            nested = json.dumps({'b': obj, 'a': 1}, sort_keys=True, **kwargs)
            self.assertEqual(json.loads(nested), {'a': 1, 'b': {'from': 'raw'}})
            self.assertIn(raw, nested)

    def test_subclass_asdict_uses_raw_json(self):
        # Pure Python checks isinstance(..., RawJSON) before _asdict().
        class RawWithAsDict(json.RawJSON):
            def _asdict(self):
                return {"from": "_asdict"}

        raw = '{"from": "raw"}'
        obj = RawWithAsDict(raw)
        for kwargs in (
            {'namedtuple_as_object': True},
            {'namedtuple_as_object': True, 'indent': 2, 'sort_keys': True},
        ):
            self.assertEqual(json.dumps(obj, **kwargs), raw)
            self.assertEqual(
                json.loads(json.dumps([obj], **kwargs)),
                [{'from': 'raw'}])
            self.assertEqual(
                json.loads(json.dumps({'k': obj}, **kwargs)),
                {'k': {'from': 'raw'}})

    def test_container_and_decimal_subclasses_use_raw_json(self):
        raw = '{"from": "raw"}'

        class RawList(list, json.RawJSON):
            def __init__(self, encoded_json):
                list.__init__(self)
                self.encoded_json = encoded_json

        class RawDict(dict, json.RawJSON):
            def __init__(self, encoded_json):
                dict.__init__(self, {'from': 'dict'})
                self.encoded_json = encoded_json

        class RawTuple(tuple, json.RawJSON):
            def __new__(cls, encoded_json):
                obj = tuple.__new__(cls, ())
                obj.encoded_json = encoded_json
                return obj

        class RawDecimal(Decimal, json.RawJSON):
            def __new__(cls, encoded_json):
                obj = Decimal.__new__(cls, '1.25')
                obj.encoded_json = encoded_json
                return obj

        class RawInt(int, json.RawJSON):
            def __new__(cls, encoded_json):
                obj = int.__new__(cls, 7)
                obj.encoded_json = encoded_json
                return obj

        class RawIterable(json.RawJSON):
            def __iter__(self):
                return iter([1, 2, 3])

        cases = [
            RawList(raw),
            RawDict(raw),
            RawTuple(raw),
            RawDecimal(raw),
            RawInt(raw),
            RawIterable(raw),
        ]
        for obj in cases:
            self.assertEqual(json.dumps(obj), raw)
            self.assertEqual(json.dumps([obj]), '[' + raw + ']')
            self.assertEqual(json.dumps({'k': obj}), '{"k": ' + raw + '}')
            self.assertEqual(
                json.dumps(obj, iterable_as_array=True, use_decimal=True),
                raw)
            indented = json.dumps({'b': obj, 'a': 1}, indent=2, sort_keys=True)
            self.assertEqual(
                json.loads(indented),
                {'a': 1, 'b': {'from': 'raw'}})
            self.assertIn(raw, indented)

    def test_non_string_encoded_json_raises_typeerror(self):
        obj = json.RawJSON(123)
        self.assertRaises(TypeError, json.dumps, obj)
        self.assertRaises(TypeError, json.dumps, [obj])
        self.assertRaises(TypeError, json.dumps, {'k': obj})

    def test_raw_json_honours_replaced_class(self):
        # isinstance() honours a replaced or mocked __class__, including
        # for objects whose exact type is not a built-in.
        class LooksLikeRaw(object):
            pass

        obj = LooksLikeRaw()
        obj.encoded_json = '{"from": "class"}'
        obj.__class__ = json.RawJSON
        self.assertEqual(json.dumps(obj), '{"from": "class"}')
        self.assertEqual(json.dumps([obj]), '[{"from": "class"}]')

        class MockClass(object):
            encoded_json = '{"from": "mock"}'

            @property
            def __class__(self):
                return json.RawJSON

        mocked = MockClass()
        self.assertEqual(json.dumps(mocked), '{"from": "mock"}')
        self.assertEqual(json.dumps({'k': mocked}), '{"k": {"from": "mock"}}')
