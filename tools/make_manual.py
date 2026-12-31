"""Packs the user manual into one file, out/manual.html, with its pictures and letters inside. Usage: python tools/make_manual.py"""
import base64, pathlib
root = pathlib.Path(__file__).parent.parent; m = root / 'manual'
b = lambda f, t: f'data:{t};base64,' + base64.b64encode(f.read_bytes()).decode()
s = (m / 'index.html').read_text(encoding='utf-8')
s = s.replace('url(Inter.woff2)', f"url({b(m / 'Inter.woff2', 'font/woff2')})").replace('src="screens/15-map.png"', f'''src="{b(m / 'screens/15-map.png', 'image/png')}"''')
pics = ','.join(f"'{f.stem}':'{b(f, 'image/png')}'" for f in sorted((m / 'screens').glob('*.png')))
assert s.count('screens/${f}.png') == 2 and s.count('<script>{') == 1
s = s.replace('screens/${f}.png', '${P[f]}').replace('<script>{', '<script>{const P={' + pics + '}\n')
(root / 'out').mkdir(exist_ok=True); (root / 'out/manual.html').write_text(s, encoding='utf-8', newline='\n')
