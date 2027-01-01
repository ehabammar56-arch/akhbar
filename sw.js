/* ===== Web Push (VAPID) ===== */
self.addEventListener('push', function (event) {
  var d = {};
  try { d = event.data ? event.data.json() : {}; } catch (e) { d = { body: event.data ? event.data.text() : '' }; }
  var title = d.title || 'نبض — خبر مهم';
  var body = d.body || '';
  var url = d.url || './';
  var tag = d.tag || ('nabd-' + Date.now());
  event.waitUntil(self.registration.showNotification(title, {
    body: body, icon: './icon-192.png', badge: './icon-192.png',
    dir: 'rtl', lang: 'ar', tag: tag, renotify: true,
    data: { url: url, at: Date.now() }
  }));
});
self.addEventListener('notificationclick', function (event) {
  event.notification.close();
  var url = (event.notification.data && event.notification.data.url) || './';
  event.waitUntil((async function () {
    var all = await clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (var i = 0; i < all.length; i++) {
      var c = all[i];
      if (c.url.indexOf(location.origin) !== 0) continue;
      try { await c.focus(); } catch (e) {}
      // نبلّغ الصفحة تفتح الخبر من غير reload، ولو ماردّتش نوجّهها للينك
      var acked = false;
      try {
        var ch = new MessageChannel();
        ch.port1.onmessage = function () { acked = true; };
        c.postMessage({ type: 'nabd-open', url: url }, [ch.port2]);
      } catch (e) {}
      await new Promise(function (r) { setTimeout(r, 400); });
      if (!acked) { try { await c.navigate(url); } catch (e) {} }
      return;
    }
    if (clients.openWindow) return clients.openWindow(url);
  })());
});
var SHELL = 'nabd-shell-4f34fe1a-v1039';
var DATA = 'nabd-data-4f34fe1a';
/* (٢/١) مخزن أوفلاين التطبيق (معلومات عامة + كتب) — ممنوع يتمسح مع تحديث الـSW */
var OFF = 'nabd-offline';
var ASSETS = ['./', './index.html', './styles.1d196c79.css', './app.4f34fe1a.js', './manifest.webmanifest', './icon-192.png', './icon-512.png', './icon-maskable-192.png', './icon-maskable-512.png', './apple-touch-icon.png', './og.png'];

self.addEventListener('install', function (e) {
  e.waitUntil(
    caches.open(SHELL).then(function (c) {
      return Promise.all(ASSETS.map(function (u) {
        return c.add(u).catch(function () { return null; });
      }));
    }).then(function () { return self.skipWaiting(); })  /* (٣١/١٢) بيتفعّل فورًا لكن مفيش reload في وش المستخدم */
  );
});

self.addEventListener('activate', function (e) {
  e.waitUntil(
    caches.keys().then(function (keys) {
      return Promise.all(keys.filter(function (k) { return k !== SHELL && k !== DATA && k !== OFF; }).map(function (k) { return caches.delete(k); }));
    }).then(function () { return self.clients.claim(); }).then(function () {
      return self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    }).then(function (cs) {
      cs.forEach(function (c) { try { c.postMessage({ type: 'NABD_UPDATED', shell: SHELL }); } catch (err) {} });
    })
  );
});


/* (٣١/١٢) شبكة أولًا بمهلة ٣ ثواني: لو الشبكة بطيئة نخدم الكاش فورًا
   ونحدّثه في الخلفية — بدل ما التطبيق يفضل مستني ويبان «مفيش تحديث». */
function netFirst(req, cacheName, ms) {
  var timeout = new Promise(function (_, rej) { setTimeout(function () { rej(new Error('slow')); }, ms || 3000); });
  var net = fetch(req, { cache: 'no-store' }).then(function (res) {
    if (res && res.status === 200) {
      var copy = res.clone();
      caches.open(cacheName).then(function (c) { c.put(req, copy); });
    }
    return res;
  });
  return Promise.race([net, timeout]).catch(function () {
    return caches.match(req).then(function (r) { return r || net; });
  });
}
self.addEventListener('fetch', function (e) {
  var req = e.request;
  if (req.method !== 'GET') return;
  var url = new URL(req.url);
  if (/\/(sw\.js|manifest\.webmanifest)$/.test(url.pathname)) {
    e.respondWith(fetch(req, { cache: 'no-store' }).catch(function () { return caches.match(req); }));
    return;
  }
  if (url.pathname.indexOf('/news.json') !== -1) {
    e.respondWith(netFirst(req, DATA, 3000));
    return;
  }
  var isDoc = req.mode === 'navigate' || (req.headers.get('accept') || '').indexOf('text/html') !== -1;
  if (isDoc) {
    e.respondWith(netFirst(req, SHELL, 3000));
    return;
  }
  /* (٢/١) ملفات الأوفلاين (معلومات عامة + كتب) ملك التطبيق: هو اللي بيخزنها بمفتاح
     ثابت من غير ?t=، فالـSW مايكاشش نسخة تانية هنا عشان مايتضاعفش الحجم على الجهاز. */
  if (/(info\.json|books-(ar|en)\.json|books-summaries-(ar|en)\.json)$/.test(url.pathname)) {
    e.respondWith(fetch(req, { cache: 'no-store' }));
    return;
  }
  var isJson = /\.json$/.test(url.pathname);
  if (isJson) {
    e.respondWith(netFirst(req, DATA, 3000));
    return;
  }
  e.respondWith(
    caches.match(req).then(function (hit) {
      return hit || fetch(req).then(function (res) {
        if (res && res.status === 200 && url.origin === location.origin) {
          var copy = res.clone();
          caches.open(SHELL).then(function (c) { c.put(req, copy); });
        }
        return res;
      });
    })
  );
});

self.addEventListener('message', function (e) {
  if (e.data === 'SKIP_WAITING') { /* اتشال (٣١/١٢) */ }
});
