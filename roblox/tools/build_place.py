"""Builds iHateChess.rbxlx from default.project.json without Rojo: open it in Roblox Studio (File > Open).
.server.lua -> Script, .client.lua -> LocalScript, other .lua -> ModuleScript, folders -> Folder."""
import json, os, sys
from xml.sax.saxutils import escape
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ref = [0]
def nid(): ref[0] += 1; return f'RBX{ref[0]:08X}'
def item(cls, name, source=None, kids=''):
    p = f'<string name="Name">{escape(name)}</string>'
    if source is not None: p += f'<ProtectedString name="Source"><![CDATA[{source.replace("]]>", "]]]]><![CDATA[>")}]]></ProtectedString>'
    return f'<Item class="{cls}" referent="{nid()}"><Properties>{p}</Properties>{kids}</Item>'
def path(p, name):
    full = os.path.join(ROOT, p)
    if os.path.isfile(full):
        for suf, cls in (('.server.lua', 'Script'), ('.client.lua', 'LocalScript'), ('.lua', 'ModuleScript')):
            if full.endswith(suf): return item(cls, name, open(full, encoding='utf-8').read())
    kids = ''
    for f in sorted(os.listdir(full)):
        if f.startswith('.') or f.endswith('.md'): continue
        n = f
        for suf in ('.server.lua', '.client.lua', '.lua'):
            if n.endswith(suf): n = n[:-len(suf)]; break
        kids += path(os.path.join(p, f), n)
    return item('Folder', name, kids=kids)
def node(name, t):
    if '$path' in t: return path(t['$path'], name)
    kids = ''.join(node(k, v) for k, v in t.items() if not k.startswith('$'))
    return item(t.get('$className', name), name, kids=kids)
tree = json.load(open(os.path.join(ROOT, 'default.project.json')))['tree']
body = ''.join(node(k, v) for k, v in tree.items() if not k.startswith('$'))
out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, 'iHateChess.rbxlx')
open(out, 'w', encoding='utf-8').write(f'<roblox version="4">{body}</roblox>')
print(out, ref[0], 'instances')
