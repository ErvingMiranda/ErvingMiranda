import io, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError
from committers import build, main

OTHERS = [f'user{i}' for i in range(120)]

def source(users=None, asof='2026-12-22 04:29:03 +0000'):
    return {'title': 'Nicaragua', 'user': users or OTHERS[:10] + ['ErvingMiranda'] + OTHERS[10:], 'data_asof': asof}

class Badge(unittest.TestCase):
    def test_present(self):
        badge, meta = build(source())
        self.assertEqual((badge['message'], badge['color'], meta['rank']), ('#11', '157A45', 11))
        # Shields rechaza propiedades desconocidas.
        self.assertEqual(set(badge), {'schemaVersion', 'label', 'message', 'color', 'labelColor', 'namedLogo', 'logoColor', 'style'})

    def test_absent_is_neutral(self):
        badge, meta = build(source(OTHERS))
        self.assertEqual((badge['message'], badge['color'], meta['rank']), ('—', '59636E', None))

    def test_rejects_bad_sources(self):
        good = source()
        for bad in ([], {}, {**good, 'title': 'Panama'}, {**good, 'user': 'ErvingMiranda'},
                    source(['ErvingMiranda']), source(OTHERS + ['USER1']), source(OTHERS + [None]),
                    source(OTHERS + ['<svg>']), {**good, 'data_asof': None}, {**good, 'data_asof': 'ayer'},
                    source(asof='2999-01-01 00:00:00 +0000')):
            with self.subTest(bad=str(bad)[:80]), self.assertRaises(ValueError):
                build(bad)
        with self.assertRaises(ValueError):
            build(good, previous={'data_asof': '2026-12-23 00:00:00 +0000'})

    def test_failures_keep_last_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            def run(response):
                kind = {'side_effect': response} if isinstance(response, Exception) else {'return_value': io.BytesIO(response)}
                with patch('committers.urlopen', **kind), patch('builtins.print'):
                    main(out)
            def files():
                return {p.name: p.read_bytes() for p in out.iterdir()}
            run(json.dumps(source()).encode())
            saved = files()
            self.assertEqual(len(saved), 2)
            truncated = json.dumps(source()).encode()[:200]
            for response, error in ((URLError('sin red'), URLError), (truncated, ValueError),
                                    (b'<html>error</html>', ValueError), (b'{}', ValueError)):
                with self.assertRaises(error):
                    run(response)
                self.assertEqual(files(), saved)

if __name__ == '__main__':
    unittest.main()
