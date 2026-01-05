from pathlib import Path

def repair_gui_modern():
    p = Path("gui_modern.py")
    data = p.read_bytes()
    lines = data.splitlines()
    out_lines = []
    changed = False
    for l in lines:
        if b'\\n' in l and len(l) > 200:
            try:
                s = l.decode('utf-8', errors='replace')
                s2 = s.encode('utf-8').decode('unicode_escape')
            except Exception:
                s2 = s
            parts = s2.split('\n')
            for part in parts:
                out_lines.append(part.encode('utf-8'))
            changed = True
        else:
            out_lines.append(l)
    if changed:
        p.write_bytes(b'\\n'.join(out_lines) + b'\\n')
        print('gui_modern.py repaired')
    else:
        print('no changes needed')

if __name__ == '__main__':
    repair_gui_modern()

