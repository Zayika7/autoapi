from pathlib import Path

def repair_file(path):
    p = Path(path)
    backup = p.with_suffix('.bak')
    backup.write_bytes(p.read_bytes())
    print('backup written to', backup)
    lines = p.read_bytes().splitlines()
    new_lines = []
    repaired = False
    for l in lines:
        # detect long lines that contain literal backslash-n sequences
        if b'\\n' in l and len(l) > 200:
            s = l.decode('utf-8', errors='replace')
            try:
                s2 = s.encode('utf-8').decode('unicode_escape')
            except Exception as e:
                print('unicode_escape failed:', e)
                s2 = s
            parts = s2.split('\\n')
            for part in parts:
                new_lines.append(part.encode('utf-8'))
            repaired = True
        else:
            new_lines.append(l)
    if repaired:
        p.write_bytes(b\"\\n\".join(new_lines) + b\"\\n\")
        print('repaired file written')
    else:
        print('no corrupted line found')

if __name__ == '__main__':
    repair_file('gui_modern.py')

