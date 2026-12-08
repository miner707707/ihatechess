"""Builds the files to upload to Roblox: piece PNGs (from the web app's SVG sets) and synthesised sounds.
Run from the repo root: python3 roblox/tools/make_assets.py   (needs node + playwright for SVG rendering, ffmpeg for .ogg)"""
import json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.path.dirname(ROOT)
SETS = ['papercut', 'cburnett']          # papercut: CC BY 4.0, cburnett: see its LICENSE (GPL-2.0+)
SIZE = 256

def pieces():
    jobs = []
    for s in SETS:
        out = f'{ROOT}/assets/pieces/{s}'; os.makedirs(out, exist_ok=True)
        src = f'{REPO}/site/play/pieces/{s}'
        for f in sorted(os.listdir(src)):
            if f.endswith('.svg'): jobs.append([f'{src}/{f}', f'{out}/{f[:-4]}.png'])
        lic = f'{src}/LICENSE'
        if os.path.exists(lic): open(f'{out}/LICENSE', 'w').write(open(lic).read())
    js = """const {chromium}=require('playwright');const fs=require('fs');const jobs=JSON.parse(process.argv[2]);
(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:%d,height:%d}});
for(const [src,dst] of jobs){await p.setContent('<html><body style="margin:0;background:transparent"><img src="data:image/svg+xml;base64,'+fs.readFileSync(src).toString('base64')+'" style="width:%dpx;height:%dpx"></body></html>');
await p.screenshot({path:dst,omitBackground:true});}await b.close();})();""" % (SIZE, SIZE, SIZE, SIZE)
    with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False) as t: t.write(js)
    subprocess.run(['node', t.name, json.dumps(jobs)], check=True); os.remove(t.name)
    print(len(jobs), 'piece PNGs')

def sounds():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import numpy as np; from scipy.io import wavfile; import sfx
    out = f'{ROOT}/assets/sounds'; os.makedirs(out, exist_ok=True)
    S = sfx.SOUNDS
    m = {'move': S['move'], 'capture': S['capture'], 'check': S['tick'], 'brilliant': S['good'], 'blunder': S['bad'],
         'fork': lambda: sfx._mix(S['pop'](), S['tick']()), 'sac': S['whoosh'], 'miss': S['bad'], 'cooked': lambda: sfx._mix(S['bad'](), sfx.boom()),
         'mate': S['mate'], 'tick': S['tick'], 'win': S['good'], 'lose': S['bad'], 'click': S['pop']}
    for k, f in m.items():
        a = np.tanh(f() * 1.2) * .9; w = f'{out}/{k}.wav'
        wavfile.write(w, sfx.SR, (a * 32767).astype(np.int16))
        subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', w, '-c:a', 'libvorbis', '-q:a', '5', f'{out}/{k}.ogg'], check=True); os.remove(w)
    print(len(m), 'sounds')

if __name__ == '__main__':
    pieces(); sounds()
