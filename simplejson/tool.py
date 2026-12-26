r"""Command-line tool to validate and pretty-print JSON

Usage::

    $ echo '{"json":"obj"}' | python -m simplejson.tool
    {
        "json": "obj"
    }
    $ echo '{ 1.2:3.4}' | python -m simplejson.tool
    Expecting property name: line 1 column 2 (char 2)

"""
import sys
import simplejson as json

def main():
    if len(sys.argv) == 1:
        infile = sys.stdin
        outfile_name = None
    elif len(sys.argv) == 2:
        infile = open(sys.argv[1], 'rb')
        outfile_name = None
    elif len(sys.argv) == 3:
        infile = open(sys.argv[1], 'rb')
        outfile_name = sys.argv[2]
    else:
        raise SystemExit(sys.argv[0] + " [infile [outfile]]")
    with infile:
        try:
            obj = json.load(infile,
                            object_pairs_hook=json.OrderedDict,
                            use_decimal=True)
        except ValueError:
            raise SystemExit(sys.exc_info()[1])
    # Open the outfile only after the input has been read and parsed,
    # so invalid input does not truncate an existing outfile and the
    # outfile may be the same file as the infile.
    outfile = sys.stdout if outfile_name is None else open(outfile_name, 'w')
    with outfile:
        json.dump(obj, outfile, sort_keys=True, indent='    ', use_decimal=True)
        outfile.write('\n')


if __name__ == '__main__':
    main()
