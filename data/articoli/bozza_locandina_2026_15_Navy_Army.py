import sys, json, os, subprocess, tempfile, shutil
sys.path.insert(0, '/home/claude/purestats/scripts')
from pagine_statiche import Stemmi
R = '/home/claude/purestats/docs'
col = json.load(open(R + '/stemmi.json'))['college']
ST = Stemmi(col)
W, H = 1920, 1080
navy, army = ST.svg('Navy', True), ST.svg('Army', True)
html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><link rel="stylesheet" href="file://{R}/font/font.css"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:{W}px;height:{H}px;overflow:hidden;background:#05070d;font-family:Inter,sans-serif;color:#F5F7FB;position:relative}}
.nv{{position:absolute;inset:0;background:radial-gradient(ellipse 70% 90% at 12% 55%,#0a3a8c 0%,#00225B 45%,#00122f 100%);clip-path:polygon(0 0,58% 0,42% 100%,0 100%)}}
.ar{{position:absolute;inset:0;background:radial-gradient(ellipse 70% 90% at 90% 55%,#262626 0%,#0c0c0c 50%,#000 100%);clip-path:polygon(58% 0,100% 0,100% 100%,42% 100%)}}
.lin{{position:absolute;inset:0;background:repeating-linear-gradient(90deg,rgba(255,255,255,.045) 0 3px,transparent 3px 96px);mix-blend-mode:screen}}
.sp{{position:absolute;top:0;left:0;width:100%;height:100%}}
.testa{{position:absolute;top:24px;left:560px;width:800px;padding:16px 0;background:radial-gradient(ellipse 60% 80% at 50% 50%,rgba(3,5,10,.92),rgba(3,5,10,0));text-align:center;font:800 34px 'Barlow Condensed';letter-spacing:6px}}
.testa i{{font-style:normal;color:#EF4444}}.testa span{{color:#A3ADC2;font-weight:700}}
.st{{display:block}}.st svg{{width:100%;height:100%;filter:drop-shadow(0 18px 30px rgba(0,0,0,.6))}}
.sq{{position:absolute;top:120px;width:330px;height:330px}}
.l{{left:150px}}.r{{right:150px}}
.nome{{position:absolute;top:470px;width:560px;text-align:center;font:800 118px/1 'Barlow Condensed';letter-spacing:4px;text-transform:uppercase}}
.nl{{left:40px;color:#fff}}.nr{{right:40px;color:#D3BC8D}}
.sub{{position:absolute;top:590px;width:560px;text-align:center;font:700 30px 'Barlow Condensed';letter-spacing:5px;text-transform:uppercase;color:#B5A67C}}
.sl{{left:40px}}.sr{{right:40px;color:#D3BC8D}}
.cen{{position:absolute;left:560px;width:800px;top:128px;text-align:center;padding:14px 0 18px;background:radial-gradient(ellipse 60% 62% at 50% 50%,rgba(3,5,10,.94) 0%,rgba(3,5,10,.9) 55%,rgba(3,5,10,0) 100%)}}
.ed{{font:800 40px 'Barlow Condensed';letter-spacing:10px;color:#D3BC8D}}
.vs{{font:800 250px/0.9 'Archivo';letter-spacing:-6px;color:#EF4444;text-shadow:0 10px 50px rgba(0,0,0,.7)}}
.rec{{margin-top:6px;font:800 46px 'Barlow Condensed';letter-spacing:3px}}.rec b{{color:#EF4444}}
.rec2{{font:600 26px Inter;color:#A3ADC2;letter-spacing:2px;margin-top:4px}}
.bar{{position:absolute;left:0;right:0;bottom:250px;height:84px;z-index:3;display:flex;align-items:center;justify-content:center;gap:50px;background:rgba(3,5,10,.92);border-top:2px solid #D3BC8D;border-bottom:2px solid #D3BC8D;font:800 44px 'Barlow Condensed';letter-spacing:4px;text-transform:uppercase}}
.fondo{{position:absolute;left:0;right:0;bottom:0;height:300px;background:linear-gradient(0deg,rgba(3,5,10,.96),rgba(3,5,10,0));z-index:2}}
.bar span{{color:#A3ADC2;font-weight:700}}.bar i{{width:2px;height:40px;background:#EF4444}}
.ai{{position:absolute;right:30px;bottom:12px;font:500 15px Inter;color:#6B7691;letter-spacing:1px}}
</style></head><body>
<div class="nv"></div><div class="ar"></div><div class="lin"></div>
<svg class="sp" viewBox="0 0 {W} {H}"><line x1="{W*0.58}" y1="0" x2="{W*0.42}" y2="{H}" stroke="#D3BC8D" stroke-width="5"/><line x1="{W*0.58+16}" y1="0" x2="{W*0.42+16}" y2="{H}" stroke="#EF4444" stroke-width="2"/></svg>
<div class="testa">PURE<i>STATS</i> <span>· COLLEGE FOOTBALL</span></div>
<div class="sq l">{navy}</div><div class="sq r">{army}</div>
<div class="nome nl">Navy</div><div class="nome nr">Army</div>
<div class="sub sl">Midshipmen · Annapolis</div><div class="sub sr">Black Knights · West Point</div>
<div class="cen"><div class="ed">127ª EDIZIONE · DAL 1890</div><div class="vs">VS</div>
<div class="rec">NAVY <b>64</b> · ARMY <b>55</b> · PARI <b>7</b></div><div class="rec2">LA SERIE DOPO 126 INCONTRI</div></div>
<div class="fondo"></div><div class="bar">Sabato 12 dicembre<i></i><span>MetLife Stadium · New Jersey</span><i></i>21:00 italiane</div>
</body></html>"""
out = sys.argv[1]
with tempfile.TemporaryDirectory() as t:
    s = t + '/p.html'; png = t + '/p.png'
    open(s, 'w').write(html)
    subprocess.run(['google-chrome' if shutil.which('google-chrome') else 'chromium', '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--allow-file-access-from-files', f'--window-size={W},{H}', '--force-device-scale-factor=2', '--virtual-time-budget=4000', '--screenshot=' + png, 'file://' + s], capture_output=True, timeout=120)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', png, '-vf', f'scale={W}:{H}:flags=lanczos', '-pix_fmt', 'yuvj444p', '-q:v', '2', out], check=True)
print(os.path.getsize(out))
