"""JSON token scanner
"""
import re
import sys
from .errors import JSONDecodeError, JSONDecodeRecursionError, _RecursionError

def _import_c_make_scanner():
    try:
        from ._speedups import make_scanner
        return make_scanner
    except ImportError:
        return None
c_make_scanner = _import_c_make_scanner()

__all__ = ['make_scanner', 'JSONDecodeError']

ERR_RECURSION_OBJECT = 'Maximum recursion depth exceeded while decoding a JSON object'
ERR_RECURSION_ARRAY = 'Maximum recursion depth exceeded while decoding a JSON array'


def _is_recursion_limit(exc):
    """Return True if exc is the interpreter's own recursion limit error
    that has not already been converted to JSONDecodeRecursionError."""
    if isinstance(exc, JSONDecodeRecursionError):
        return False
    if _RecursionError is RuntimeError:
        # Python 2 has no RecursionError; leave other RuntimeErrors alone.
        return str(exc).startswith('maximum recursion depth exceeded')
    return True


NUMBER_RE = re.compile(
    r'(-?(?:0|[1-9][0-9]*))(\.[0-9]+)?([eE][-+]?[0-9]+)?',
    (re.VERBOSE | re.MULTILINE | re.DOTALL))


def py_make_scanner(context):
    parse_object = context.parse_object
    parse_array = context.parse_array
    parse_string = context.parse_string
    match_number = NUMBER_RE.match
    encoding = context.encoding
    strict = context.strict
    parse_float = context.parse_float
    parse_int = context.parse_int
    parse_constant = context.parse_constant
    object_hook = context.object_hook
    object_pairs_hook = context.object_pairs_hook
    array_hook = context.array_hook
    memo = context.memo
    # Index of the most recently opened array or object, so scan_once can
    # report where the recursion limit was hit without a try/except at
    # every nesting level.
    last_open = [-1]

    def _scan_once(string, idx):
        errmsg = 'Expecting value'
        try:
            nextchar = string[idx]
        except IndexError:
            raise JSONDecodeError(errmsg, string, idx)

        if nextchar == '"':
            return parse_string(string, idx + 1, encoding, strict)
        elif nextchar == '{':
            last_open[0] = idx
            return parse_object((string, idx + 1), encoding, strict,
                _scan_once, object_hook, object_pairs_hook, memo)
        elif nextchar == '[':
            last_open[0] = idx
            return parse_array((string, idx + 1), _scan_once, array_hook)
        elif nextchar == 'n' and string[idx:idx + 4] == 'null':
            return None, idx + 4
        elif nextchar == 't' and string[idx:idx + 4] == 'true':
            return True, idx + 4
        elif nextchar == 'f' and string[idx:idx + 5] == 'false':
            return False, idx + 5

        m = match_number(string, idx)
        if m is not None:
            integer, frac, exp = m.groups()
            if frac or exp:
                res = parse_float(integer + (frac or '') + (exp or ''))
            else:
                res = parse_int(integer)
            return res, m.end()
        elif parse_constant is not None and nextchar == 'N' and string[idx:idx + 3] == 'NaN':
            return parse_constant('NaN'), idx + 3
        elif parse_constant is not None and nextchar == 'I' and string[idx:idx + 8] == 'Infinity':
            return parse_constant('Infinity'), idx + 8
        elif parse_constant is not None and nextchar == '-' and string[idx:idx + 9] == '-Infinity':
            return parse_constant('-Infinity'), idx + 9
        else:
            raise JSONDecodeError(errmsg, string, idx)

    def scan_once(string, idx):
        if idx < 0:
            # Ensure the same behavior as the C speedup, otherwise
            # this would work for *some* negative string indices due
            # to the behavior of __getitem__ for strings. #98
            raise JSONDecodeError('Expecting value', string, idx)
        # Save and restore so that a hook which re-enters this scanner
        # doesn't clobber the outer call's state.
        saved_last_open = last_open[0]
        last_open[0] = -1
        try:
            return _scan_once(string, idx)
        except _RecursionError:
            pos = last_open[0]
            if pos < 0 or not _is_recursion_limit(sys.exc_info()[1]):
                raise
            if string[pos] == '{':
                msg = ERR_RECURSION_OBJECT
            else:
                msg = ERR_RECURSION_ARRAY
            exc = JSONDecodeRecursionError(msg, string, pos)
            # Match the C scanner, which doesn't chain the original error
            exc.__suppress_context__ = True
            raise exc
        finally:
            last_open[0] = saved_last_open
            memo.clear()

    return scan_once

make_scanner = c_make_scanner or py_make_scanner
