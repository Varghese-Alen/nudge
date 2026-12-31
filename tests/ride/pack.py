"""Packs the pictures from ride-frames for the web page. Usage: python pack.py <folder> <virtual-test-data.js>"""
import base64, gzip, json, sys
out = {}
for n in ('motor', 'bicycle'):
    read = lambda e: open(f'{sys.argv[1]}/{n}.{e}', 'rb').read()
    out[n] = {'index': base64.b64encode(read('idx')).decode(), 'frames': base64.b64encode(gzip.compress(read('frames'), 9, mtime=0)).decode()}
out['gone'] = [int(n) for n in open(sys.argv[1] + '/steps.txt').read().split(',')]
open(sys.argv[2], 'w', newline='\n').write('window.RIDE=' + json.dumps(out) + ';\n')
