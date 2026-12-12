"""Build the reading site from the book .docx:  python3 build.py book.docx [output-folder]"""
import sys, os, json, base64, re, subprocess, shutil
from PIL import Image, ImageDraw
here = os.path.dirname(os.path.abspath(__file__)); site = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(here, 'site')
os.makedirs(os.path.join(site, 'fonts'), exist_ok=True)
subprocess.run([sys.executable, '-I', os.path.join(here, 'extract.py'), sys.argv[1], os.path.join(site, 'book.json')], check=True)
data = json.load(open(os.path.join(site, 'book.json'), encoding='utf8'))
# fonts: subset to the characters in use
chars = set(open(os.path.join(site, 'book.json'), encoding='utf8').read()) | set(" אבגדהוזחטיכךלמםנןסעפףצץקרשת0123456789.,:;!?\"'()[]-–—/•◇◆…׳״־%+=*&#@abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ")
open(os.path.join(here, 'chars.txt'), 'w', encoding='utf8').write(''.join(c for c in sorted(chars) if ord(c) >= 32))
FONTS = ['Shofar-Regular', 'Shofar-Bold', 'SuezOne-Regular']
for f in FONTS:
    subprocess.run(['pyftsubset', f'{here}/fontsrc/{f}.ttf', f'--text-file={here}/chars.txt', '--flavor=woff2', "--layout-features=*", f'--output-file={site}/fonts/{f}.woff2'], check=True, capture_output=True)
app = open(os.path.join(here, 'app.html'), encoding='utf8').read()
open(os.path.join(site, 'index.html'), 'w', encoding='utf8').write(app)
# offline single file
off = app.replace('<link rel="manifest" href="manifest.json">\n', '')
for f in FONTS:
    b64 = base64.b64encode(open(f'{site}/fonts/{f}.woff2', 'rb').read()).decode()
    off = off.replace(f'url(fonts/{f}.woff2)', f'url(data:font/woff2;base64,{b64})')
js = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')
off = off.replace('<!--DATA-->', '<script>window.__BOOK__=' + js + '</script>')
open(os.path.join(site, 'offline.html'), 'w', encoding='utf8').write(off)
# app icon, manifest and service worker (used only when the site is hosted on its own domain)
for size in (192, 512):
    im = Image.new('RGB', (size, size), (36, 67, 107)); d = ImageDraw.Draw(im); c = size / 2; r = size * 0.16
    for dx, fill in ((-1.15, None), (0, (255, 255, 255)), (1.15, None)):
        x = c + dx * r * 1.25; pts = [(x, c - r), (x + r * .75, c), (x, c + r), (x - r * .75, c)]
        d.polygon(pts, fill=fill, outline=(255, 255, 255), width=max(2, size // 64))
    im.save(f'{site}/icon-{size}.png')
json.dump({'name': 'חסדי דוד הנאמנים', 'short_name': 'חסדי דוד', 'lang': 'he', 'dir': 'rtl', 'start_url': './', 'display': 'standalone',
           'background_color': '#ffffff', 'theme_color': '#24436b',
           'icons': [{'src': 'icon-192.png', 'sizes': '192x192', 'type': 'image/png'}, {'src': 'icon-512.png', 'sizes': '512x512', 'type': 'image/png'}]},
          open(f'{site}/manifest.json', 'w', encoding='utf8'), ensure_ascii=False)
ver = data['updated'] + '-' + str(os.path.getsize(f'{site}/book.json'))
SW = "self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(FILES)));self.skipWaiting()});\nself.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==V).map(k=>caches.delete(k)))));self.clients.claim()});\nconst fallback=q=>caches.match(q,{ignoreSearch:true}).then(r=>r||(q.mode==='navigate'?caches.match('index.html'):Response.error()));\nself.addEventListener('fetch',e=>{const q=e.request;if(q.method!=='GET'||new URL(q.url).origin!==location.origin)return;\n e.respondWith(new Promise(res=>{let done=false;const give=r=>{if(!done&&r){done=true;res(r)}};\n  const t=setTimeout(()=>caches.match(q,{ignoreSearch:true}).then(give),6000);\n  fetch(q,{cache:'no-cache'}).then(r=>{clearTimeout(t);if(r.ok&&r.type==='basic'){const c=r.clone();caches.open(V).then(x=>x.put(q,c))}give(r)})\n  .catch(()=>{clearTimeout(t);fallback(q).then(give)})}))});\n"
open(f'{site}/sw.js', 'w').write(f"const V='hdn-{ver}';\nconst FILES=['./','index.html','book.json','manifest.json','icon-192.png','icon-512.png',{','.join(repr('fonts/'+f+'.woff2') for f in FONTS)}];\n" + SW)
for lic in ('LICENSE-Shofar.txt', 'OFL-SuezOne.txt'): shutil.copy(f'{here}/fontsrc/{lic}', f'{site}/fonts/{lic}')
for f in sorted(os.listdir(site)): 
    p = os.path.join(site, f); print(f, os.path.getsize(p) if os.path.isfile(p) else '')
