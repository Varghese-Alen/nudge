"""Packs the pictures from sign-frames for design/virtual-check.html. Usage: python signs.py <folder> <virtual-check-data.js>"""
import base64, gzip, json, struct, sys
read = lambda e: open(f'{sys.argv[1]}/{e}', 'rb').read()
rides = []
for l in read('signs.txt').decode('utf-8').split('\n'):
    if not l.strip(): continue
    name, start, steps, no, words, big = l.strip('\r').split('|')
    rides.append({'name': name, 'start': int(start), 'steps': int(steps), 'no': no, 'words': words, 'big': [[int(x.split(',')[0]), x.split(',')[1]] for x in big.split(';') if x]})
# pictures of the same kind next to each other, each stored as the change from the one before, so the file stays small
idx, pics, order = struct.unpack(f"<{len(read('signs.idx')) // 2}H", read('signs.idx')), read('signs.frames'), {}
for col in range(11):
    for i in idx[col:-6:11]: order.setdefault(i, len(order))
for i in idx[-6:]: order.setdefault(i, len(order))
last, packed = 0, []
for i in order:
    now = int.from_bytes(pics[i * 12000:(i + 1) * 12000], 'big')
    packed.append((now ^ last).to_bytes(12000, 'big')); last = now
out = {'rides': rides, 'index': base64.b64encode(struct.pack(f'<{len(idx)}H', *[order[i] for i in idx])).decode(), 'frames': base64.b64encode(gzip.compress(b''.join(packed), 9, mtime=0)).decode()}
open(sys.argv[2], 'w', encoding='utf-8', newline='\n').write('window.SIGNS=' + json.dumps(out, ensure_ascii=False) + ';\n')
