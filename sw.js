const V='hdn-2026-11-29-2020636-2';
const FILES=['./','index.html','book.json','manifest.json','icon-192.png','icon-512.png','fonts/Shofar-Regular.woff2','fonts/Shofar-Bold.woff2','fonts/SuezOne-Regular.woff2'];
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>c.addAll(FILES)));self.skipWaiting()});
self.addEventListener('activate',e=>{e.waitUntil(caches.keys().then(ks=>Promise.all(ks.filter(k=>k!==V).map(k=>caches.delete(k)))));self.clients.claim()});
const fallback=q=>caches.match(q,{ignoreSearch:true}).then(r=>r||(q.mode==='navigate'?caches.match('index.html'):Response.error()));
self.addEventListener('fetch',e=>{const q=e.request;if(q.method!=='GET'||new URL(q.url).origin!==location.origin)return;
 e.respondWith(new Promise(res=>{let done=false;const give=r=>{if(!done&&r){done=true;res(r)}};
  const t=setTimeout(()=>caches.match(q,{ignoreSearch:true}).then(give),6000);
  fetch(q,{cache:'no-cache'}).then(r=>{clearTimeout(t);if(r.ok&&r.type==='basic'){const c=r.clone();caches.open(V).then(x=>x.put(q,c))}give(r)})
  .catch(()=>{clearTimeout(t);fallback(q).then(give)})}))});
