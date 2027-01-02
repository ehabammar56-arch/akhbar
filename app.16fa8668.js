(function () {
  'use strict';
  var FIX_URL = 'fixtures.json', fixtures = null, numDoc = null, egFix = null;
  /* (٣١/١٢) الداتا تتقرا من raw مش من Pages: Pages بيكاش ١٠ دقايق وخلّى إيهاب يشوف نسخة قديمة */
  /* (١/١ — طلب الأب) الداتا من نفس أصل التطبيق: Pages، والـ?t= بيتخطى الكاش (اتأكد بالتجربة) */
  var DATA_BASE = 'https://ehabammar56-arch.github.io/akhbar/';
  var DATA_URL = 'news.json', HIGHLIGHTS_URL = 'highlights.json', STOCKS_URL = 'stocks_list.json', DIGEST_URL = 'digest.json', FUND_URL = 'fundamentals.json',
      WEATHER_URL = 'weather.json', WORLD_URL = 'world.json', INFO_URL = 'info.json';
  var RAIL_MAX = 12;
  var K_DATA = 'akhbar.data.v3', K_SAVED = 'akhbar.saved.v1', K_TABS = 'akhbar.tabs.v1',
      K_SEEN = 'akhbar.seen.v1', K_THEME = 'akhbar.theme.v1', K_FS = 'akhbar.fs.v1', K_COLOR = 'akhbar.color.v1',
      K_FOLLOW = 'akhbar.follow.v1', K_STATS = 'akhbar.stats.unlocked.v2', K_READ = 'akhbar.read.v1', K_DAILY = 'akhbar.daily.v1',
      K_ALERTS = 'akhbar.alerts.v1';
  var REFRESH_MS = 5 * 60 * 1000;
  var ARCH_PAGE = 50;
  var archive = null, archShown = 0, highlights = null, railIdx = 0;
  var stocksList = null, stockQ = '', followFilter = null, digest = null, stockShown = 25, drawerOpen = false, fundamentals = null;
  var supportsDoc = null, indexPerf = null, econCal = null, egyCal = null, dayEvents = null, corpActions = null, extrasDoc = null;
  /* تحميل بتراجع متزايد: ٣ محاولات (٥ث · ١٥ث · ٦٠ث) وبعدها «مش متاح» — مفيش ضرب مستمر للمصدر */
  var _bo = {};
  function bustUrl(u) {
    if (!/\.json(\?|$)/.test(u)) return u;
    return u + (u.indexOf('?') >= 0 ? '&' : '?') + 't=' + Math.floor(Date.now() / 60000);
  }
  function loadWithBackoff(key, url, setter) {
    var st = _bo[key] || (_bo[key] = { tries: 0, nextAt: 0, failed: false });
    if (st.failed) return Promise.resolve(null);
    var now = Date.now();
    if (now < st.nextAt) return Promise.resolve(null);
    st.tries++;
    return fetch(bustUrl(url), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { setter(d); st.failed = false; st.tries = 0; return d; })
      .catch(function () {
        if (st.tries >= 3) { st.failed = true; }
        else { st.nextAt = Date.now() + [5000, 15000, 60000][Math.min(st.tries - 1, 2)]; }
        return null;
      });
  }
  function boState(key) { return _bo[key] || { tries: 0, nextAt: 0, failed: false }; }

  /* ===== (٢/١ — طلب إيهاب) تاب «معلومات عامة» و«كتب» يشتغلوا أوفلاين =====
     الملفات بتتخزن على الجهاز (Cache Storage) بعد أول فتح بالنت بمفتاح ثابت
     من غير ?t=، والقراءة بعد كده من المخزن لو الشبكة وقعت. */
  var OFF_CACHE = 'nabd-offline';
  var K_OFF = 'akhbar.offline.v1';
  /* المفتاح دايمًا من نفس أصل الصفحة — Cache Storage بيرفض مفتاح من أصل تاني */
  function offKey(name) { try { return new URL(name, location.href).href; } catch (e) { return DATA_BASE + name; } }
  function offMeta() { return readJSON(K_OFF, {}); }
  function offMark(name) {
    var m = offMeta(); var now = Date.now();
    m[name] = now; m.at = now;
    try { localStorage.setItem(K_OFF, JSON.stringify(m)); } catch (e) {}
  }
  function offPut(name, data) {
    try {
      if (!(window.caches && caches.open)) return;
      caches.open(OFF_CACHE).then(function (c) {
        return c.put(offKey(name), new Response(JSON.stringify(data), { headers: { 'content-type': 'application/json' } }));
      }).then(function () { offMark(name); }).catch(function () {});
    } catch (e) {}
  }
  function offGet(name) {
    try {
      if (!(window.caches && caches.open)) return Promise.resolve(null);
      return caches.open(OFF_CACHE).then(function (c) { return c.match(offKey(name)); })
        .then(function (r) { return r ? r.json() : null; }).catch(function () { return null; });
    } catch (e) { return Promise.resolve(null); }
  }
  /* بيرجع { d: البيانات, off: هل اتقرأت من المخزن } — لو المخزن ناقص يكمّل من الشبكة ويكمّل التخزين */
  function loadOffline(name) {
    return fetch(offKey(name) + '?t=' + Date.now(), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { offPut(name, d); return { d: d, off: false }; })
      .catch(function () {
        return offGet(name).then(function (d) {
          if (!d) throw new Error('offline-miss');
          return { d: d, off: true };
        });
      });
  }
  function offNow() { try { return navigator.onLine === false; } catch (e) { return false; } }
  function offStamp() {
    var m = offMeta(), at = 0, k;
    for (k in m) { if (k !== 'at' && m[k] > at) at = m[k]; }
    if (!at) return '';
    var d = new Date(at), hh = d.getHours(), mm = d.getMinutes();
    var p = hh < 12 ? 'ص' : 'م', h12 = hh % 12; if (!h12) h12 = 12;
    return d.getDate() + ' ' + AR_MONTHS[d.getMonth()] + ' · ' + h12 + ':' + (mm < 10 ? '0' : '') + mm + ' ' + p;
  }
  /* (٢/١ — طلب إيهاب) «آخر تحديث» جوه كل تاب تحت عنوانه — عشان يبان إن التطبيق شغال
     حتى لو التاب مفيهوش جديد. الوقت من generated_at بتاع نفس الملف اللي التاب بيقراه. */
  function updTime(iso) {
    if (!iso) return '';
    /* الوقت بيتاخد زي ما مكتوب في الملف (بتوقيت القاهرة) مش بتوقيت جهاز القارئ */
    var mm = /T(\d{2}):(\d{2})/.exec(String(iso)), h, mi;
    if (mm) { h = +mm[1]; mi = +mm[2]; }
    else {
      var d = new Date(iso);
      if (isNaN(d.getTime())) return '';
      h = d.getHours(); mi = d.getMinutes();
    }
    var p = h < 12 ? 'ص' : 'م', h12 = h % 12;
    if (!h12) h12 = 12;
    return h12 + ':' + (mi < 10 ? '0' : '') + mi + ' ' + p;
  }
  /* فرق أقل من ساعة بين آخر تحديث وأحدث خبر → نعرض الأول بس (طلب الأب) */
  function updParts(iso) {
    var m = /T(\d{2}):(\d{2})/.exec(String(iso || ''));
    if (!m) return null;
    var d = /(\d{4}-\d{2}-\d{2})/.exec(String(iso));
    return { day: d ? d[1] : '', min: (+m[1]) * 60 + (+m[2]) };
  }
  function updLine(iso, newestIso, cls) {
    var t = updTime(iso);
    var txt = 'آخر تحديث ' + (t || '—');
    var a = updParts(iso), b = updParts(newestIso);
    var n = updTime(newestIso);
    if (a && b && n) {
      var same = (a.day === b.day) && Math.abs(a.min - b.min) < 60;
      if (!same) txt += ' · أحدث خبر ' + n;
    }
    var e = el('div', cls || 'updline', txt);
    e.setAttribute('data-upd', '1');
    return e;
  }
  /* سطر «آخر تحديث» أول حاجة تحت شريط التابات في تابات الأخبار */
  var UPD_TABS = ['egypt', 'global', 'sport', 'markets', 'stocks', 'weather', 'world'];
  function paintUpdLine() {
    var olds = document.querySelectorAll('#main > .updline');
    for (var i = 0; i < olds.length; i++) if (olds[i].parentNode) olds[i].parentNode.removeChild(olds[i]);
    if (view !== 'feed' || UPD_TABS.indexOf(activeTab) < 0) return;
    var mn = document.getElementById('main');
    if (!mn) return;
    var newest = '';
    try {
      (data.items || []).forEach(function (i) {
        if (i.tab === activeTab && (i.published || '') > newest) newest = i.published || '';
      });
    } catch (e) {}
    mn.insertBefore(updLine(data && data.generated_at, newest), mn.firstChild);
  }
  function offBadge() {
    var b = el('div', 'offbadge');
    b.id = 'offbadge';
    b.appendChild(el('span', 'offdot'));
    var st = offStamp();
    b.appendChild(el('span', null, 'أوفلاين — آخر تحديث ' + (st || 'مش معروف')));
    return b;
  }
  var follow = readJSON(K_FOLLOW, []);
  var alerts = readJSON(K_ALERTS, []);
  var readTopics = readJSON(K_READ, []);
  /* (٣١/١٢) سجل القراءة اليومي: { 'YYYY-MM-DD': [ids] } — عشان «النهاردة/الأسبوع/السلسلة» تتحسب من الفتح الحقيقي */
  var K_READDAY = 'akhbar.read.days.v1';
  var readDays = readJSON(K_READDAY, {});
  var dailyDays = readJSON(K_DAILY, []);
  var dailyEl = document.getElementById('daily'), dailyPick = null;
  var K_LANG = 'akhbar.lang.v1';
  var LANG = 'ar';  /* English version removed - Arabic only */
  var EN = {
    'نبض': 'Nabd', 'أخبار مصر والعالم': 'Egypt & world news',
    'مصر': 'Egypt', 'عالم': 'World', 'رياضة': 'Sport', 'أسواق وذهب': 'Markets & gold',
    'البورصة': 'EGX', 'البورصة المصرية': 'EGX', 'الطقس': 'Weather', 'البورصة العالمية': 'World markets', 'معلومات عامة': 'Facts',
    'أرقام': 'Numbers', 'أهم أخبار في': 'Top stories in', 'أهم أخبار': 'Top stories',
    'عاجل': 'Breaking', 'معلومات': 'Facts', 'ملخص أمس': 'Yesterday', 'اقرأ من المصدر': 'Read at source',
    'حفظ': 'Save', 'استمع': 'Listen', 'شارك': 'Share', 'القصة من الأول': 'The story', 'نفهم إيه': "What it means",
    'الدلالة ليك': 'For you', 'الخبر باختصار': 'In short', 'المصدر': 'Source',
    'أخبار أقدم': 'Older stories', 'حدّث دلوقتي': 'Refresh now', 'رجوع للأخبار': 'Back to news',
    'الجزيرة نت': 'Al Jazeera', 'الجزيرة': 'Al Jazeera', 'عربية': 'Al Arabiya', 'العربية': 'Al Arabiya',
    'اليوم السابع': 'Youm7', 'الأهرام': 'Al-Ahram', 'الشروق': 'Al-Shorouk', 'المصري اليوم': 'Al-Masry Al-Youm',
    'صدى البلد': 'Sada El-Balad', 'فيتو': 'Vetogate', 'مصراوي': 'Masrawy', 'الوطن': 'Al-Watan',
    'بوابة أخبار اليوم': 'Akhbar Al-Youm', 'أموال الغد': 'Amwal Al-Ghad', 'جريدة البورصة': 'Al-Borsa',
    'جريدة المال': 'Al-Mal', 'مباشر': 'Mubasher', 'سكاي نيوز عربية': 'Sky News Arabia', 'فرانس 24': 'France 24',
    'بي بي سي عربي': 'BBC Arabic', 'سي إن إن عربية': 'CNN Arabic', 'آر تي عربية': 'RT Arabic',
    'الشرق الأوسط': 'Asharq Al-Awsat', 'عربي 21': 'Arabi21', 'الشرق': 'Asharq', 'الخليج': 'Al-Khaleej',
    'مونت كارلو الدولية': 'Monte Carlo Doualiya', 'الحرة': 'Alhurra', 'مدى مصر': 'Mada Masr',
    'يلا كورة': 'Yallakora', 'كورة': 'Kooora', 'فيل جول': 'FilGoal', 'يلا بيزنس': 'Yalla Business',
    'الشرق بلومبرغ': 'Asharq Bloomberg', 'آراب فاينانس': 'Arab Finance', 'إرم بزنس': 'Erem Business',
    'الهيئة الوطنية للإعلام': 'National Media Authority', 'مجلة البوصلة الاقتصادية': 'Al-Bousla',
    'جريدة حابي': 'Hapi Journal', 'بنكي': 'Banky', 'الأناضول': 'Anadolu', 'البوابة نيوز': 'Al-Bawaba News',
    'المصدر': 'Al-Masdar', 'العربي الجديد': 'Al-Araby Al-Jadeed',
    'الذهب عالميًا': 'Gold (global)', 'الأونصة العالمية': 'Global ounce', 'الذهب (مصر)': 'Gold (Egypt)',
    'الدوري الاسباني': 'La Liga', 'الدوري الايطالي': 'Serie A', 'الدوري الالماني': 'Bundesliga',
    'الدوري الانجليزي': 'Premier League', 'الدوري الاوروبي': 'Europa League', 'دوري ابطال اوروبا': 'Champions League',
    'الدوري السعودي': 'Saudi Pro League', 'الدوري الفرنسي': 'Ligue 1', 'كأس الامم الافريقية': 'AFCON',
    'كأس السوبر المصري': 'Egyptian Super Cup',
    'حاجة تتعلمها في دقيقة': 'Learn something in a minute', 'دقيقة واحدة': 'One minute', 'خلصت النهارده ✓': 'Done today ✓',
    'معلومة اليوم': 'Fact of the day', 'اسحب للتحديث': 'Pull to refresh', 'جاري التحميل…': 'Loading…',
    'المزيد': 'More', 'أهم الأخبار': 'Top stories', 'باقي الأخبار': 'More stories', 'ملخص أمس': "Yesterday's digest",
    'آخر تحديث': 'Last update', 'بتوقيت القاهرة': 'Cairo time', 'الأندية المصرية': 'Egyptian clubs',
    'الجولة الجاية': 'Next round', 'الدوري المصري': 'Egyptian Premier League', 'مصري': 'Egyptian',
    'الهدافين —': 'Scorers —', 'انتهت': 'FT', 'جارية': 'Live', 'النتيجة': 'Result', 'النهاردة': 'Today',
    'بيع': 'Sell', 'شراء': 'Buy',
    'EGX33 الشريعة': 'EGX33 Sharia',
    'متابعة': 'Follow', 'متابع ✓': 'Following ✓',
    'دوس على أي شركة تفتح كارت الشركة، و«متابعة» تثبّتها عندك.': 'Tap any company to open its card; Follow pins it for you.',
    'بنجيب قايمة الأسهم…': 'Loading the stock list…', 'مفيش شركة بالاسم ده.': 'No company with that name.',
    'أمريكا': 'US', 'أوروبا': 'Europe', 'آسيا': 'Asia', 'السلع': 'Commodities',
    'ناسداك': 'Nasdaq', 'داو جونز': 'Dow Jones', 'راسل 2000': 'Russell 2000',
    'فوتسي 100': 'FTSE 100', 'داكس': 'DAX', 'كاك 40': 'CAC 40', 'يورو ستوكس 50': 'Euro Stoxx 50',
    'إيبكس 35': 'IBEX 35', 'فوتسي إم آي بي': 'FTSE MIB',
    'تداول السعودية': 'Saudi Exchange', 'دبي': 'Dubai', 'أبوظبي': 'Abu Dhabi', 'قطر': 'Qatar',
    'الكويت': 'Kuwait', 'مسقط': 'Muscat', 'البحرين': 'Bahrain',
    'نيكاي': 'Nikkei', 'هانج سنج': 'Hang Seng', 'شنغهاي': 'Shanghai',
    'برنت': 'Brent', 'غرب تكساس': 'WTI', 'الذهب': 'Gold', 'النحاس': 'Copper',
    'لا أخبار في القسم ده دلوقتي': 'No stories in this section yet', 'جرّب تحديث بعد شوية.': 'Try refreshing in a moment.',
    'محتاج نت للبحث في الأرشيف': 'Connection needed to search the archive',
    'محتاج نت عشان نحمّل المعلومات': 'Connection needed to load facts',
    'محتاج نت عشان نحمّل الأخبار الأقدم. اتأكد من الاتصال وجرب تاني.': 'Connection needed to load older stories. Check your connection and try again.',
    'أخبار أقدم': 'Older stories', 'بيتحمّل…': 'Loading…', 'جرب تاني': 'Try again',
    'حدّث دلوقتي': 'Refresh now', 'مفيش محفوظات لسه': 'Nothing saved yet', 'مفيش نتايج للبحث ده': 'No results for this search',
    'بحث': 'Search', 'احفظ': 'Save', 'حفظ': 'Save', 'شارك': 'Share', 'استمع': 'Listen', 'اقرأ من المصدر': 'Read at source',
    'نفهم إيه': 'What it means', 'الدلالة ليك': 'For you', 'الخبر باختصار': 'In short', 'المصدر': 'Source',
    'القصة من الأول': 'The story', 'رجوع للأخبار': 'Back to news', 'امسح البحث': 'Clear search', 'رجوع': 'Back',
    'عملات': 'Currencies', 'ذهب وفضة': 'Gold & silver', 'بورصة ونفط': 'Markets & oil', 'رياضة': 'Sport', 'طقس': 'Weather',
    'أرقام': 'Numbers', 'شراء': 'Buy', 'بيع': 'Sell', 'عيار': 'K', 'الجنيه الذهب': 'Gold pound',
    'الذهب عيار': 'Gold', 'الأونصة (مصر)': 'Ounce (Egypt)', 'الأونصة (عالمي)': 'Ounce (global)',
    'الدولار': 'US dollar', 'اليورو': 'Euro', 'الإسترليني': 'Sterling', 'الريال السعودي': 'Saudi riyal',
    'الدرهم الإماراتي': 'UAE dirham', 'الدينار الكويتي': 'Kuwaiti dinar', 'الدينار البحريني': 'Bahraini dinar',
    'الريال العماني': 'Omani riyal', 'الريال القطري': 'Qatari riyal', 'الدينار الأردني': 'Jordanian dinar',
    'الين الياباني': 'Japanese yen', 'الفرنك السويسري': 'Swiss franc', 'الليرة التركية': 'Turkish lira',
    'الجنيه السوداني': 'Sudanese pound', 'اليوان الصيني': 'Chinese yuan',
    'الإسكندرية': 'Alexandria', 'البحيرة': 'Beheira', 'كفر الشيخ': 'Kafr El-Sheikh', 'الدقهلية': 'Dakahlia',
    'دمياط': 'Damietta', 'بورسعيد': 'Port Said', 'الغربية': 'Gharbia', 'المنوفية': 'Menoufia', 'الشرقية': 'Sharqia',
    'الإسماعيلية': 'Ismailia', 'السويس': 'Suez', 'شمال سيناء': 'North Sinai', 'جنوب سيناء': 'South Sinai',
    'القاهرة': 'Cairo', 'الجيزة': 'Giza', 'القليوبية': 'Qalyubia', 'الفيوم': 'Fayoum', 'بني سويف': 'Beni Suef',
    'المنيا': 'Minya', 'أسيوط': 'Asyut', 'سوهاج': 'Sohag', 'قنا': 'Qena', 'الأقصر': 'Luxor', 'أسوان': 'Aswan',
    'البحر الأحمر': 'Red Sea', 'الوادي الجديد': 'New Valley', 'مطروح': 'Matrouh',
    'الدوري الإسباني': 'La Liga', 'الدوري الإنجليزي': 'Premier League', 'الدوري الإيطالي': 'Serie A',
    'الدوري الالماني': 'Bundesliga', 'الدوري الألماني': 'Bundesliga', 'كأس فرنسا': 'Coupe de France',
    'الدوري البرتغالي': 'Primeira Liga', 'الدوري الهولندي': 'Eredivisie', 'دوري أبطال أفريقيا': 'CAF Champions League',
    'كأس الكونفيدرالية': 'CAF Confederation Cup', 'الدوري المغربي': 'Botola Pro', 'الدوري التركي': 'Süper Lig',
    'كأس السوبر السعودي': 'Saudi Super Cup', 'الدوري المصري الممتاز': 'Egyptian Premier League',
    'معلومات عامة': 'Facts', 'موضوع': 'topics', 'أقسام': 'sections', 'بنجيب المعلومات…': 'Loading facts…',
    'أسواق': 'Markets', 'ذهب': 'Gold', 'بورصة': 'EGX', 'تكنولوجيا': 'Tech', 'أخبار محلية وعالمية': 'Local & world news',
    'أعرف . أفهم . أتعلم': 'Know. Understand. Learn.',

    'امسح البحث': 'Clear search', 'مفيش محفوظات لسه': 'Nothing saved yet',
    'مفيش نتايج للبحث ده': 'No results for this search', 'لا أخبار في القسم ده دلوقتي': 'No stories in this section right now',
    'جرّب تحديث بعد شوية.': 'Try refreshing in a moment.',
    'دوس على أيقونة الحفظ في أي خبر يتحفظ هنا، وهتلاقيه في الصفحة دي.': 'Tap save on any story and it will show up here.',
    'جرّب كلمة تانية أو امسح البحث.': 'Try another word or clear the search.',
    'الإعدادات': 'Settings', 'الإشعارات': 'Notifications', 'المظهر': 'Theme', 'لون الموقع': 'Accent colour',
    'حجم الخط': 'Text size', 'التنبيهات': 'Alerts', 'اللغة': 'Language', 'تمام': 'Done',
    'نهاري': 'Light', 'ليلي': 'Dark', 'تلقائي': 'Auto', 'صغير': 'Small', 'عادي': 'Medium', 'كبير': 'Large',
    'عن التطبيق': 'About', 'عن التطبيق والمصادر': 'About & sources', 'الإصدار': 'Version', 'تحديث التطبيق': 'Update app',
    'حظك اليوم': 'Daily horoscope', 'أقسام الأرقام': 'Number sections', 'دوس على القسم يظهر على طول': 'Tap a section to show it',
    'الأسهم': 'Stocks', 'تابع': 'Follow', 'متابع': 'Following', 'متابعتي': 'My watchlist',
    'البيانات الأساسية': 'Key data', 'إفصاحات الشركة الرسمية': 'Official company disclosures',
    'أخبار السهم': 'Stock news', 'القوائم المالية': 'Financial statements', 'غير متاح': 'n/a',
    'بحث': 'Search', 'المحفوظات': 'Saved', 'إغلاق': 'Close', 'رجوع': 'Back',
    'معلومات عامة': 'Facts', 'إنجازك النهارده': 'Your progress today', 'معلومة اليوم': 'Fact of the day',
    /* --- v662: remaining UI strings --- */
    'لو التطبيق فاتح نسخة قديمة، دوس «تحديث التطبيق» مرة واحدة.': 'If the app is showing an old copy, tap Update app once.',
    'الأقسام اللي تظهر في البار تحت': 'Sections shown in the bottom bar',
    'شغّل إشعارات الأخبار': 'Turn on news alerts',
    'فعّل تنبيه الأخبار المهمة': 'Enable breaking-news alerts',
    'الإشعارات مفعّلة ✓': 'Alerts are on ✓',
    'الإشعارات مقفولة من إعدادات الجهاز': 'Alerts are blocked in device settings',
    'المتصفح ده مش بيدعم الإشعارات': 'This browser does not support alerts',
    'ثبّت التطبيق الأول': 'Install the app first',
    'بفتح إذن الإشعارات…': 'Asking for permission…',
    'الإشعارات مرفوضة': 'Alerts were declined',
    'مفيش رد من الجهاز': 'No answer from the device',
    'الإشعارات مفعّلة ✓ هيوصلك تنبيه على الموبايل أول ما ينزل خبر مهم.': 'Alerts are on ✓ You get a phone notification as soon as a big story lands.',
    'تم ✓ الإشعارات اتفعّلت. هيوصلك تنبيه أول ما ينزل خبر مهم.': 'Done ✓ Alerts are on. You get a notification as soon as a big story lands.',
    'دوس الزرار ووافق على الإشعارات. على الآيفون لازم التطبيق يكون مثبّت على الشاشة الرئيسية.': 'Tap the button and allow alerts. On iPhone the app must be on the home screen.',
    'دوس الزرار، وهتلاقي رسالة من الجهاز بتسألك تسمح بالإشعارات — دوس «سماح».': 'Tap the button, then allow alerts when your phone asks.',
    'خطوات التثبيت: ١) اضغط زرار المشاركة في سفاري (المربع اللي فيه سهم لفوق). ٢) اختار «إضافة إلى الشاشة الرئيسية». ٣) افتح «نبض» من الأيقونة اللي على الشاشة، وبعدين ارجع هنا ودوس الزرار تاني.': 'To install: 1) tap Share in Safari. 2) choose Add to Home Screen. 3) open Nabd from the icon, come back here and tap again.',
    'عربي': 'Arabic',
    'شراء': 'Buy', 'بيع': 'Sell', 'شراء / بيع': 'Buy / Sell',
    'آخر التطورات': 'Latest developments',
    'عن الموقع': 'About this site',
    'سياسة النشر': 'Publishing policy',
    'المصادر': 'Sources',
    'مفيش خبر من غير مصدر ولينك للأصل — أي خبر بدون مصدر بيتشال.': 'No story without a source and a link to the original. Anything unsourced is dropped.',
    'الملخص منقول من نص الخبر نفسه، و«نفهم إيه» شرح مبسّط من غير رأي.': 'The summary comes from the story text itself; “What it means” is plain explanation, no opinion.',
    '«الدلالة» رأي تحريري واضح إنه رأي، مش خبر.': '“For you” is editorial opinion, labelled as opinion, not news.',
    'الأرقام والأسعار بتتحدث مع كل دورة، والأسعار المرجعية مكتوب عليها إنها تقريبية.': 'Numbers and prices refresh every cycle, and reference prices are marked as approximate.',
    'بنفضّل التنويع: حد أقصى 3 أخبار من نفس المصدر في الدورة.': 'We spread the mix: at most 3 stories from one source per cycle.',
    'تسلية مش أخبار — محتوى منشور في مواقع مصرية، وبيتجدد كل يوم': 'Entertainment, not news — published by Egyptian sites, refreshed daily',
    'الدولار': 'US dollar', 'اليورو': 'Euro', 'الإسترليني': 'Sterling', 'الريال السعودي': 'Saudi riyal',
    'الدرهم الإماراتي': 'UAE dirham', 'الدينار الكويتي': 'Kuwaiti dinar', 'الدينار البحريني': 'Bahraini dinar',
    'الذهب عيار 21': 'Gold 21k', 'الذهب عيار 24': 'Gold 24k', 'الذهب عيار 18': 'Gold 18k', 'الفضة': 'Silver',
    'الجنيه المصري': 'Egyptian pound', 'الدينار الأردني': 'Jordanian dinar', 'الليرة': 'Lira',

    'على أندرويد: من Chrome دوس على النقطة الثلاثة فوق، واختار «تثبيت التطبيق» أو «إضافة إلى الشاشة الرئيسية».': 'On Android: in Chrome tap the three dots, then Install app or Add to Home screen.' ,

    'عن التطبيق': 'About the app',
    'نبض تطبيق أخبار عربي بسيط، بيعرض لك اللي بيحصل في مصر والعالم، والأرقام اللي بتتحرك، وحاجات تفهم منها الدنيا — في شاشة واحدة سريعة، من غير حساب ولا تسجيل.': 'Nabd is a simple Arabic news app: what is happening in Egypt and the world, the numbers that move, and things that help you make sense of it, on one fast screen, with no account and no sign-up.',
    'لمين؟': 'Who it is for',
    'لأي حد عايز يعرف الدنيا حواليه، وخصوصًا الشباب: تفتحه في المواصلات أو قبل النوم، تقرا خبر، تشوف سعر، تتعلم حاجة، وتقفل. من غير ما تغرق في مواقع ومصادر.': 'For anyone who wants to know what is going on around them, especially younger readers: open it on the way to work or before bed, read a story, check a price, learn something, and close it, without drowning in sites and sources.',
    'بيهدف لإيه؟': 'What it is for',
    'إنك تلاقي في مكان واحد: خبر محلي وعالمي، وأرقام لحظية بمصدرها، وبورصة، ومعلومات عامة مكتوبة بلغة سهلة. وكل خبر وراه مصدره، وكل رقم مكتوب جنبه مصدره ووقت قراءته — مفيش رقم بنخترعه.': 'One place for local and world news, live numbers with their source, the market, and plain-language facts. Every story has its source behind it, every number has its source and read time next to it, and no number is invented.',
    'اللي جواه': 'What is inside',
    'أخبار البلد من مصادر مصرية.': 'Egyptian news from Egyptian outlets.',
    'أخبار العالم اللي بتأثر علينا.': 'World news that reaches us.',
    'الدولار والذهب والفضة بأسعار البيع والشراء.': 'The dollar, gold and silver with buy and sell prices.',
    'مؤشرات البورصة وأسعار الأسهم.': 'Egyptian index levels and share prices.',
    'أسواق أمريكا وأوروبا وآسيا والسلع.': 'US, European and Asian markets and commodities.',
    'حرارة كل محافظة، العليا والدنيا.': 'Temperature for every governorate, high and low.',
    'مواضيع بسيطة تشرح الدنيا، ومعاها «معلومة اليوم» وإنجاز يومي.': 'Short explainers, plus a fact of the day and daily progress.',
    'بياخد منين؟': 'Where it comes from',
    'من وكالات وصحف ومصادر رسمية وموسوعات: مواقع الأخبار المصرية والعالمية، وبيانات البنك المركزي والبنوك، ومنصات أسعار السوق، وهيئة الأرصاد والطقس، وويكيبيديا وناسا وموسوعة بريتانيكا للتبسيط العلمي. وكل حاجة معروض في التطبيق مكتوب جنبها مصدرها.': 'Agencies, newspapers, official sources and encyclopedias: Egyptian and world news sites, central-bank and bank data, market price platforms, the weather service, and Wikipedia, NASA and Britannica for the explainers. Everything shown in the app names its source.',
    'مفيش خبر من غير مصدر': 'No story without a source',
    'أي خبر من غير لينك للأصل مابينشرش.': 'Nothing is published without a link to the original.',
    '«نفهم إيه» شرح': '“What it means” is explanation',
    'ملخص من نص الخبر نفسه، من غير رأي.': 'Taken from the story text itself, with no opinion.',
    '«الدلالة ليك» رأي': '“For you” is opinion',
    'رأي تحريري واضح إنه رأي، مش خبر.': 'Labelled editorial opinion, not news.',
    'الأرقام بمصدرها': 'Numbers with their source',
    'كل سعر أو مؤشر مكتوب جنبه مصدره ووقت قراءته.': 'Every price or index shows its source and read time.',
    'تنويع المصادر': 'A mix of sources',
    'حد أقصى 3 أخبار من نفس المصدر في الدورة.': 'At most 3 stories from one source per cycle.',
    'خصوصيتك': 'Your privacy',
    'مفيش حساب ومفيش تسجيل. المحفوظات وعلامة «قريت» وإنجاز اليوم بيتحفظوا على جهازك انت بس، ومش بيتبعتوا لأي مكان.': 'No account, no sign-up. Saved stories, read marks and daily progress stay on your device only and are never sent anywhere.',
    'وبيكبر': 'And it keeps growing',
    'المحتوى بيتوسّع كل أسبوع: دفعة مواضيع جديدة بمصادرها في تاب المعلومات، والأخبار والأرقام بتتحدث على مدار اليوم.': 'Content grows every week: new sourced explainers in Facts, and news and numbers refresh through the day.',
    'ثبّته على شاشتك': 'Install it on your screen',
    'على الآيفون: افتح اللينك في Safari، دوس زرار المشاركة (المربع اللي فيه سهم طالع)، اختار «إضافة إلى الشاشة الرئيسية»، وبعدها «إضافة». هتلاقي أيقونة «نبض» على شاشتك، وتفتح التطبيق على طول من غير شريط المتصفح.': 'On iPhone: open the link in Safari, tap Share, choose Add to Home Screen, then Add. The Nabd icon appears on your screen and opens without the browser bar.',
    'ثبّت التطبيق': 'Install the app',
    'اتثبّت ✓': 'Installed ✓',
    'حظك اليوم لسه ما نزلش النهاردة. جرّب بعد شوية.': 'Today’s horoscope is not out yet. Try again in a bit.',
    'حظ النهاردة': 'Today', 'معناه إيه': 'What it means', 'دلالته': 'Why it matters',

    'المحتوى ده ترفيهي وملوش أساس علمي — القرارات الحقيقية بتتاخد بالمعلومات والأرقام.': 'This is entertainment with no scientific basis. Real decisions are made with facts and numbers.',
  };
  function isEN() { return LANG === 'en'; }
  function tr(s) { return isEN() && EN[s] ? EN[s] : s; }
  var TEAM_EN = {"آرسنال": "Arsenal", "أبو قير للأسمدة": "Abu Qir Fertilizers", "أتالانتا": "Atalanta", "أتلتيكو مدريد": "Atletico Madrid", "أودينيزي": "Udinese", "أورلاندو بايرتس": "Orlando Pirates", "أياكس": "Ajax", "إستريلا": "Estrela", "إلتشي": "Elche", "اتحاد العاصمة": "USM Alger", "الأهلي": "Al Ahly", "الاتحاد السكندري": "Al Ittihad Alexandria", "البنك الاهلي": "National Bank of Egypt", "الجونة": "El Gouna", "الخلود": "Al Kholood", "الرجاء البيضاوي": "Raja Casablanca", "الزمالك": "Zamalek", "الشرقية إنبي": "Enppi", "الصفاقسي": "CS Sfaxien", "القناة": "El Qanah", "الكوكب المراكشي": "Kawkab Marrakech", "المصري": "Al Masry", "المقاولون العرب": "Arab Contractors", "النادي الرياضي المكناسي": "COD Meknes", "النصر السعودي": "Al Nassr", "ايندهوفن": "PSV Eindhoven", "بترول أسيوط": "Petrol Asyut", "بريسيور": "Bressuire", "بشكتاش": "Besiktas", "بلاك بولز": "Black Bulls", "بورغ بيرونا": "Bourg-Peronnas", "بوروسيا مونشنجلادباخ": "Borussia Monchengladbach", "بيراميدز": "Pyramids FC", "بيسانسون": "Besancon", "جنوى": "Genoa", "جو أهيد إيجلز": "Go Ahead Eagles", "حسنية أغادير": "Hassania Agadir", "خيتافي": "Getafe", "ديبورتيفو ألافيس": "Deportivo Alaves", "ديبورتيفو لاكورونيا": "Deportivo La Coruna", "رايبيرتسفيلر": "Reipertswiller", "ريال باماكو": "Real Bamako", "ريال مدريد": "Real Madrid", "ريزة سبور": "Rizespor", "زد": "Zed", "زفوله": "Zwolle", "سانت أومير": "Saint-Omer", "سانتا كلارا": "Santa Clara", "سموحة": "Smouha", "سيراميكا كليوباترا": "Ceramica Cleopatra", "سيلتا فيجو": "Celta Vigo", "شالكه 04": "Schalke 04", "طلائع الجيش": "Tala’ea El Gaish", "غزل المحلة": "Ghazl El Mahalla", "فلوري ميروجيس": "Fleury Merogis", "فيتوريا غيمارايش": "Vitoria Guimaraes", "كولومبي سبورتيف": "Colombe Sportive", "كونكارنو": "Concarneau", "لى جينيه أنغليه": "Le Genest Angle", "ليفانتي": "Levante", "لينس": "Lens", "ماريتيمو": "Maritimo", "مانشستر يونايتد": "Manchester United", "مرسيليا إندوم": "Marseille Endoume", "منتخب السويس بتروجيت": "Petrojet", "مودرن سبورت": "Modern Sport", "موريرنسي": "Moreirense", "موناكو": "Monaco", "نابولي": "Napoli", "ناسيونال": "Nacional", "نهضة الزمامرة": "Nahdat Zemamra", "نواديبو": "Nouadhibou", "هوفنهايم": "Hoffenheim", "وادي دجلة": "Wadi Degla", "ويليت إس سي": "Willett SC", "يونيون برلين": "Union Berlin", "الإسماعيلي": "Ismaily", "الاسماعيلي": "Ismaily", "فاركو": "Pharco", "الداخلية": "El Dakhleya", "أسوان": "Aswan", "اسوان": "Aswan", "بتروجت": "Petrojet", "إنبي": "Enppi", "انبي": "Enppi", "المحلة": "El Mahalla", "سيراميكا": "Ceramica Cleopatra", "فيتوريا": "Vitoria", "غولدن أروز": "Golden Arrows", "سيمبا": "Simba SC", "نهضة بركان": "RS Berkane", "الترجي": "Esperance", "الوداد": "Wydad Casablanca"};
  function teamEN(n) { return isEN() && TEAM_EN[n] ? TEAM_EN[n] : (n || ''); }
  var TR_DAYS = { 'الأحد': 'Sun', 'الاثنين': 'Mon', 'الثلاثاء': 'Tue', 'الأربعاء': 'Wed', 'الخميس': 'Thu', 'الجمعة': 'Fri', 'السبت': 'Sat' };
  var TR_MONTHS = { 'يناير': 'Jan', 'فبراير': 'Feb', 'مارس': 'Mar', 'أبريل': 'Apr', 'مايو': 'May', 'يونيو': 'Jun',
                    'يوليو': 'Jul', 'أغسطس': 'Aug', 'سبتمبر': 'Sep', 'أكتوبر': 'Oct', 'نوفمبر': 'Nov', 'ديسمبر': 'Dec' };
  function trText(key) {
    if (!key) return key;
    if (EN[key]) return EN[key];
    var m;
    if ((m = /^قبل\s+(\d+)?\s*(دقيقة|دقائق|ساعة|ساعات|يوم|أيام|ساعتين|دقيقتين|يومين)$/.exec(key))) {
      if (m[2] === 'ساعتين') return '2 hours ago';
      if (m[2] === 'دقيقتين') return '2 mins ago';
      if (m[2] === 'يومين') return '2 days ago';
      var n2 = m[1] || '1';
      var u = /دقيق/.test(m[2]) ? (n2 === '1' ? 'min' : 'mins') : /ساع/.test(m[2]) ? (n2 === '1' ? 'hour' : 'hours') : (n2 === '1' ? 'day' : 'days');
      return n2 + ' ' + u + ' ago';
    }
    if (key === 'قبل ساعتين') return '2 hours ago';
    if (key === 'قبل دقيقتين') return '2 mins ago';
    if (key === 'قبل يومين') return '2 days ago';
    if (key === 'قبل ساعة') return '1 hour ago';
    if (key === 'قبل دقيقة') return '1 min ago';
    if (key === 'قبل يوم') return '1 day ago';
    if (key === 'الآن') return 'now';
    if (key === 'أمس') return 'Yesterday';
    if ((m = /^شراء\s+([^·•]+)$/.exec(key))) return 'Buy ' + m[1].trim();
    if ((m = /^بيع\s+([^·•]+)$/.exec(key))) return 'Sell ' + m[1].trim();
    if ((m = /^([\d.,]+)\s*ج$/.exec(key))) return m[1] + ' EGP';
    if ((m = /^الذهب عيار\s*(\d+)$/.exec(key))) return 'Gold ' + m[1] + 'K';
    if ((m = /^(الأحد|الاثنين|الثلاثاء|الأربعاء|الخميس|الجمعة|السبت)\s+(\d{1,2})\s+(\S+)$/.exec(key)))
      return TR_DAYS[m[1]] + ' ' + m[2] + ' ' + (TR_MONTHS[m[3]] || m[3]);
    if ((m = /^(\d+)\s*ماتش$/.exec(key))) return m[1] + ' games';
    if ((m = /^ماتشات\s+(.+?)\s*·\s*(\d+)\s*ماتش\s*·\s*بتوقيت القاهرة$/.exec(key))) {
      var d2 = /^(\d{1,2})\s+(\S+)\s+(\d{4})$/.exec(m[1]);
      var ds = d2 ? d2[1] + ' ' + (TR_MONTHS[d2[2]] || d2[2]) + ' ' + d2[3] : m[1];
      return 'Matches ' + ds + ' · ' + m[2] + ' games · Cairo time';
    }
    if ((m = /^(الأحد|الاثنين|الثلاثاء|الأربعاء|الخميس|الجمعة|السبت)\s+(\d{1,2})\s+(\S+)\s*•\s*آخر تحديث\s*([\d:]+)(.*)$/.exec(key)))
      return TR_DAYS[m[1]] + ' ' + m[2] + ' ' + (TR_MONTHS[m[3]] || m[3]) + ' · updated ' + m[4] + m[5];
    var mm = /^(أهم أخبار في|معلومات|أخبار)\s+(.+)$/.exec(key);
    if (mm && EN[mm[1]] && EN[mm[2]]) return EN[mm[1]] + ' ' + EN[mm[2]];
    if ((m = /^آخر تحديث\s+([\d:]+)\s*[·•]?$/.exec(key))) return 'updated ' + m[1];
    if ((m = /^(\d{1,2})\s+(يناير|فبراير|مارس|أبريل|مايو|يونيو|يوليو|أغسطس|سبتمبر|أكتوبر|نوفمبر|ديسمبر)$/.exec(key)))
      return m[1] + ' ' + TR_MONTHS[m[2]];
    if (/[·•]/.test(key)) {
      var parts = key.split(/\s*[·•]\s*/);
      var out2 = parts.map(function (pp) {
        if (pp === '') return '';
        var r0 = trText(pp);
        if (r0 == null && !/[؀-ۿ]/.test(pp)) return pp;
        return r0;
      });
      var allOk = true;
      for (var pi = 0; pi < parts.length; pi++) { if (parts[pi] !== '' && out2[pi] == null) { allOk = false; break; } }
      if (allOk && out2.join('|') !== parts.join('|')) return out2.join(' · ');
    }
    return null;
  }
  function translateNode(root) {
    if (!isEN() || !root) return;
    var walk = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    var n;
    while ((n = walk.nextNode())) {
      var raw = n.nodeValue;
      var key = raw.trim();
      if (!key) continue;
      var done = trText(key);
      if (done && done !== key) n.nodeValue = raw.replace(key, done);
    }
  }

  function applyLang(l) {
    LANG = l === 'en' ? 'en' : 'ar';
    try { writeJSON(K_LANG, LANG); } catch (e) {}
    var d = document.documentElement;
    d.setAttribute('lang', LANG);
    d.setAttribute('dir', LANG === 'en' ? 'ltr' : 'rtl');
    d.classList.toggle('lang-en', LANG === 'en');
    Array.prototype.forEach.call(document.querySelectorAll('[data-lang-opt]'), function (b) {
      b.classList.toggle('on', b.getAttribute('data-lang-opt') === LANG);
    });
    paintLangBtn();
    try { renderDaily(); } catch (e) {}
    try { paintDigestCard(); } catch (e) {}
    try { render(); } catch (e) {}
    translateNode(document.body);
    setTimeout(function () { try { translateNode(document.body); } catch (e) {} }, 700);
    setTimeout(function () { try { translateNode(document.body); } catch (e) {} }, 2000);
  }
  function paintLangBtn() {
    var t = document.getElementById('btn-lang-txt');
    if (t) t.textContent = isEN() ? 'ع' : 'EN';
  }
  function bindLang() {
    var lb = document.getElementById('btn-lang');
    if (lb) lb.addEventListener('click', function () { applyLang(isEN() ? 'ar' : 'en'); paintLangBtn(); });
    paintLangBtn();
    Array.prototype.forEach.call(document.querySelectorAll('[data-lang-opt]'), function (b) {
      b.classList.toggle('on', b.getAttribute('data-lang-opt') === LANG);
      b.addEventListener('click', function () { applyLang(b.getAttribute('data-lang-opt')); });
    });
  }
  var ALL_TABS = ['egypt', 'world', 'sport', 'markets', 'stocks', 'weather', 'global', 'info', 'books'];
  var TAB_NAME = { egypt: 'مصر', world: 'عالم', sport: 'رياضة', markets: 'أسواق وذهب', stocks: 'البورصة المصرية',
                   weather: 'الطقس', global: 'البورصة العالمية', info: 'معلومات عامة',
                   books: 'كتب' };
  var K_TABS_V2 = 'akhbar.tabs.v4';
  var BOOK_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 6.5C10.5 5 8.5 4.4 5.5 4.4c-.6 0-1 .4-1 1v11.2c0 .6.4 1 1 1 3 0 5 .6 6.5 2.1 1.5-1.5 3.5-2.1 6.5-2.1.6 0 1-.4 1-1V5.4c0-.6-.4-1-1-1-3 0-5 .6-6.5 2.1Z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M12 6.5v13.2" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>';

  var feedEl = document.getElementById('feed'), marketsEl = document.getElementById('markets'),
      stateEl = document.getElementById('state'), todayEl = document.getElementById('today'),
      updatedEl = document.getElementById('updated'), refreshBtn = document.getElementById('refresh'), top3El = document.getElementById('top3'),
      searchBar = document.getElementById('searchbar'), qEl = document.getElementById('q'),
      sheet = document.getElementById('sheet'), aboutEl = document.getElementById('about'),
      breakingEl = document.getElementById('breaking'), pullEl = document.getElementById('pull');
  var tabs = Array.prototype.slice.call(document.querySelectorAll('.tab'));

  var data = null, view = 'feed', query = '',
      saved = readJSON(K_SAVED, []), enabled = readJSON(K_TABS, ALL_TABS), seen = readJSON(K_SEEN, {});
  var weatherDoc = null, worldDoc = null, infoDoc = null, infoOpen = '', infoBranchOpen = '';
  if (!readJSON(K_TABS_V2, false)) {          // one-time: show the new tabs to existing users
    ['weather', 'global', 'info', 'sport'].forEach(function (t) { if (enabled.indexOf(t) === -1) enabled.push(t); });
    writeJSON(K_TABS, enabled); writeJSON(K_TABS_V2, true);
  }
  var K_TABS_V3 = 'akhbar.tabs.v5';
  if (!readJSON(K_TABS_V3, false)) {
    ['books'].forEach(function (t) { if (enabled.indexOf(t) === -1) enabled.push(t); });
    writeJSON(K_TABS, enabled); writeJSON(K_TABS_V3, true);
  }
  var activeTab = (location.hash || '').replace('#', '') || 'egypt';
  // لينك الإشعار لازم يتقرا قبل أي replaceState بيمسح الـquery
  var DEEP_URL = (function () {
    try {
      var m = /[?&]a=([^&]*)/.exec(location.search || '');
      if (m && m[1]) { var v = decodeURIComponent(m[1]); sessionStorage.setItem('nabd.deep', v); return v; }
      return sessionStorage.getItem('nabd.deep') || null;
    } catch (e) { return null; }
  })();
  if (ALL_TABS.indexOf(activeTab) === -1) activeTab = 'egypt';


  var TOPICS = [
    { id: 'usd', name: 'الدولار والجنيه', keys: ['الدولار', 'الجنيه', 'سعر الصرف', 'المركزي'],
      brief: 'سعر الدولار قدام الجنيه بيتحدد بالعرض والطلب في البنوك، والبنك المركزي بيتدخل أحيانًا. لما الدولار يغلى، أسعار المستوردات والسلع بتغلى معاه.' },
    { id: 'gold', name: 'الذهب', keys: ['الذهب', 'عيار', 'جرام', 'الأونصة'],
      brief: 'سعر الذهب في مصر = السعر العالمي للأونصة + سعر الدولار + المصنعية والتجارة المحلية. عشان كده الجرام بيتحرك حتى لو السعر العالمي واقف.' },
    { id: 'interest', name: 'الفايدة والتضخم', keys: ['الفائدة', 'التضخم'],
      brief: 'سعر الفائدة هو تكلفة الاقتراض اللي بيحددها البنك المركزي. رفعه بيكبح التضخم لكن بيغلي القروض وبيبطأ النمو، وخفضه بيعمل العكس.' },
    { id: 'gas', name: 'الطاقة والوقود', keys: ['الغاز', 'الكهرباء', 'الوقود', 'البنزين', 'السولار'],
      brief: 'الغاز والوقود من أكبر مدخلات التكلفة في الكهرباء والمصانع والنقل. أي تغيير في سعرهم بيوصل بعد فترة لفاتورة البيت وسعر المنتج في السوق.' },
    { id: 'shipping', name: 'الشحن والبحر الأحمر', keys: ['الشحن', 'البحر الأحمر', 'الحوثي', 'الناقلات', 'السويس', 'هرمز'],
      brief: 'أي توتر في البحر الأحمر أو مضيق هرمز بيرفع تكلفة تأمين السفن والشحن، والتكلفة دي بتتوزع على سعر البضاعة اللي بتوصلك في الآخر.' },
    { id: 'oil', name: 'النفط', keys: ['النفط', 'أوبك', 'البرميل'],
      brief: 'سعر النفط بيتحدد عالميًا بالعرض والطلب وقرارات أوبك والتوترات الجيوسياسية. مصر مستورد صافي، فزيادة السعر بتضغط على الميزان التجاري وأسعار الوقود.' },
    { id: 'gaza', name: 'غزة والهدنة', keys: ['غزة', 'الهدنة', 'إسرائيل', 'حماس', 'وقف إطلاق النار'],
      brief: 'الحرب في غزة ومسار الهدنة بيأثروا على أسعار النفط والذهب وأسواق المنطقة. كل تصريح أو جولة مفاوضات بيتحرك معاها السوق.' },
    { id: 'stocks', name: 'البورصة والأسهم', keys: ['البورصة', 'الأسهم', 'المؤشر', 'السندات'],
      brief: 'البورصة المصرية بتتحرك مع الفايدة والتضخم وسعر الدولار وتدفق الأموال. الأسهم بتبقى أرخص لما الفايدة تطلع، والفلوس بتحب تروح للسندات.' }
  ];

  var AR_MONTHS = ['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر'];
  var AR_DAYS = ['الأحد','الاثنين','الثلاثاء','الأربعاء','الخميس','الجمعة','السبت'];

  function readJSON(k, d) { try { var v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } }
  function writeJSON(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} }

  function plural(n, one, two, few, many) {
    if (n === 1) return one; if (n === 2) return two;
    if (n >= 3 && n <= 10) return few; return many;
  }
  function relTime(iso) {
    var t = new Date(iso).getTime(); if (isNaN(t)) return '';
    var mins = Math.max(0, Math.floor((Date.now() - t) / 60000));
    if (mins < 1) return 'الآن';
    if (mins < 60) return 'قبل ' + mins + ' ' + plural(mins, 'دقيقة', 'دقيقتين', 'دقائق', 'دقيقة');
    var h = Math.floor(mins / 60);
    if (h < 24) return 'قبل ' + h + ' ' + plural(h, 'ساعة', 'ساعتين', 'ساعات', 'ساعة');
    var d = Math.floor(h / 24);
    if (d === 1) return 'أمس';
    if (d < 7) return 'قبل ' + d + ' أيام';
    var dd = new Date(iso); return dd.getDate() + ' ' + AR_MONTHS[dd.getMonth()];
  }
  function clock(iso) {
    var d = new Date(iso); if (isNaN(d.getTime())) return '';
    var h = d.getHours(), m = d.getMinutes();
    var hm = (h < 10 ? '0' + h : h) + ':' + (m < 10 ? '0' + m : m);
    // (٣١/١٢ — طلب إيهاب) أي خبر مش من النهاردة لازم يبان معاه التاريخ مش الوقت بس
    var n = new Date();
    if (d.getFullYear() !== n.getFullYear() || d.getMonth() !== n.getMonth() || d.getDate() !== n.getDate()) {
      return d.getDate() + ' ' + AR_MONTHS[d.getMonth()] + ' · ' + hm;
    }
    return hm;
  }
  // تنظيف أي بقايا من المصدر: فواصل زيادة، فراغات، إنجليزي ملزوق
  var AR_MON = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
  function fixDates(t) {
    return String(t).replace(/(\d{1,4})[-\/.\u2011](\d{1,2})[-\/.\u2011](\d{2,4})/g, function (m, a, b, c) {
      var y, mo, d;
      if (a.length === 4) { y = +a; mo = +b; d = +c; }
      else { d = +a; mo = +b; y = +c; if (y < 100) y += 2000; }
      if (!(mo >= 1 && mo <= 12) || !(d >= 1 && d <= 31)) return m;
      return d + ' ' + AR_MON[mo - 1] + ' ' + y;
    });
  }
  function tidy(t) {
    if (!t) return '';
    var out = fixDates(String(t))
      .replace(/\s*[\u00b7\u2022|]\s*(?=[\u00b7\u2022|]|$)/g, ' ')
      .replace(/\s{2,}/g, ' ')
      .replace(/^[\s\u00b7\u2022|\-]+/, '')
      .trim();
    return out;
  }

  /* ===== شيل لواحق المصدر/القسم من العنوان ===== */
  var T_SEC = {'africa':1,'sports':1,'sport':1,'world':1,'business':1,'politics':1,'middle east':1,'middle-east':1,
    'opinion':1,'egypt':1,'economy':1,'news':1,'health':1,'technology':1,'culture':1,'football':1,'life':1,
    'travel':1,'science':1,'markets':1,'features':1,'analysis':1,'sport news':1,'world news':1,'top news':1,
    'tourism':1,'arts':1,'books':1,'media':1,'energy':1,'ramadan':1,'real estate':1,'health news':1,
    'عربي':1,'عالم':1,'رياضة':1,'اقتصاد':1,'سياسة':1,'مصر':1,'ثقافة':1,'حوادث':1,'تحقيقات':1,'مقالات':1,
    'الشرق الأوسط':1,'أخبار':1,'اخبار':1,'تكنولوجيا':1,'صحة':1,'علوم':1,'فن':1,'رياضه':1,'العالم':1};
  function stripTitleSuffix(title, source) {
    if (!title) return title;
    var t = String(title).trim();
    var src = String(source || '').trim().toLowerCase();
    for (var g = 0; g < 6; g++) {
      var m = /^(.*\S)\s+[-–—|]\s+([^-–—|]+)$/.exec(t);
      if (!m) break;
      var head = m[1].trim(), tail = m[2].trim(), tl = tail.toLowerCase();
      if (!head) break;
      var hit = T_SEC[tl] === 1;
      if (!hit && src && (tl === src || (tl.length > 3 && src.indexOf(tl) === 0) || (src.length > 3 && tl.indexOf(src) === 0))) hit = true;
      if (!hit) break;
      t = head;
    }
    if (src && t.length > src.length + 3) {
      var low = t.toLowerCase();
      if (low.lastIndexOf(src) === low.length - src.length) {
        var cut = t.slice(0, t.length - src.length).replace(/[\s\-–—|,]+$/, '').trim();
        if (cut) t = cut;
      }
    }
    return t;
  }
  function fixTitles(d) {
    if (!d || !d.items) return d;
    d.items.forEach(function (i) {
      if (!i) return;
      if (i.title) i.title = stripTitleSuffix(i.title, i.source);
      if (i.summary) i.summary = stripTitleSuffix(i.summary, i.source);
    });
    return d;
  }
  function srcTime(source, iso) {
    var t = clock(iso);
    return (source || '') + (t ? ' · ' + t : '');
  }
  function srcTimeRel(source, iso) {
    var t = clock(iso), r = relTime(iso);
    var out = (source || '');
    if (t) out += ' · ' + t;
    if (r) out += ' · ' + r;
    return out;
  }

  function fitCardStart() {
    // شيل أي فراغ كان بيتحط تحت شريط التابات قبل أول محتوى
    var main = document.querySelector('main');
    if (!main) return;
    main.style.paddingTop = '';
  }
  window.addEventListener('load', function () { fitCardStart(); setTimeout(fitCardStart, 900); setTimeout(fitCardStart, 2400); });
  window.addEventListener('resize', function () { fitCardStart(); });
  document.addEventListener('visibilitychange', function () { if (!document.hidden) fitCardStart(); });

  function setToday() {
    var d = new Date();
    todayEl.textContent = 'أخبار مصر والعالم';
    window.__todayLine = AR_DAYS[d.getDay()] + ' ' + d.getDate() + ' ' + AR_MONTHS[d.getMonth()];
  }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text != null) n.textContent = text;
    return n;
  }
  function isSaved(url) { return saved.some(function (s) { return s.url === url; }); }

  /* ===== theme + font size ===== */
  function applyTheme(opt) {
    var dark = opt === 'dark';
    if (opt === 'auto') dark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
    var meta = document.querySelector('meta[name=theme-color]');
    if (meta) meta.setAttribute('content', dark ? '#0a1216' : '#0c1a1d');
    Array.prototype.forEach.call(document.querySelectorAll('[data-theme-opt]'), function (b) {
      b.classList.toggle('on', b.getAttribute('data-theme-opt') === opt);
    });
  }

  function applyColor(v) {
    var val = v || 'teal';
    document.documentElement.setAttribute('data-color', val);
    Array.prototype.forEach.call(document.querySelectorAll('[data-color-opt]'), function (b) {
      b.classList.toggle('on', b.getAttribute('data-color-opt') === val);
    });
  }

  function applyFs(v) {
    document.documentElement.setAttribute('data-fs', v || 'm');
  
  Array.prototype.forEach.call(document.querySelectorAll('[data-color-opt]'), function (b) {
    b.addEventListener('click', function () { var v = b.getAttribute('data-color-opt'); writeJSON(K_COLOR, v); applyColor(v); });
  });

  Array.prototype.forEach.call(document.querySelectorAll('[data-fs]'), function (b) {
      b.classList.toggle('on', b.getAttribute('data-fs') === (v || 'm'));
    });
  }

  /* ===== cards ===== */

  function topicsFor(item) {
    var hay = (item.title || '') + ' ' + (item.summary || '') + ' ' + (item.khulasa || '');
    var out = [];
    TOPICS.forEach(function (t) {
      for (var i = 0; i < t.keys.length; i++) {
        if (hay.indexOf(t.keys[i]) !== -1) { out.push(t); return; }
      }
    });
    return out;
  }

  var SRC_PALETTE = ['#0f6f68', '#b4531a', '#7b3fa0', '#1f5fa8', '#a11d4a', '#2f7d32', '#8a6d0b', '#0b7285', '#5a3e9c', '#a63b1f', '#166a8f', '#7a4a12'];
  function srcColor(name) {
    var h = 0, str = String(name || '');
    for (var i = 0; i < str.length; i++) h = (h * 31 + str.charCodeAt(i)) % 1000003;
    return SRC_PALETTE[h % SRC_PALETTE.length];
  }

  function card(item, opts) {
    opts = opts || {};
    var c = el('article', 'card');
    if (item.tab) c.setAttribute('data-sec', item.tab);
    var cbody = el('div', 'card-body');
    var meta = el('div', 'meta');
    if (item.breaking) meta.appendChild(el('span', 'flag', 'عاجل'));
    var srcSpan = el('span', 'src', item.source);
    try { srcSpan.style.setProperty('--src', srcColor(item.source)); } catch (e) {}
    meta.appendChild(srcSpan);
    meta.appendChild(el('span', 'time', relTime(item.published)));
    if (opts.showTab && item.tab) meta.appendChild(el('span', 'tag', TAB_NAME[item.tab] || ''));
    if (view !== 'saved' && isSaved(item.url)) meta.appendChild(el('span', 'savedmark', 'محفوظ'));
    cbody.appendChild(meta);

    var head = el('div', 'card-head');
    var thumb = null;
    var srcIcon = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 5h12v14H6a2 2 0 0 1-2-2V5z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M16 8h4v9a2 2 0 0 1-2 2h-2" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M7 8h6M7 11h6M7 14h4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>';
    // صورة الكارت: لو مفيش صورة أصلًا مفيش مربع فاضي، ولو الصورة باظت بنشيلها
    if (item.image) {
      thumb = el('div', 'thumb');
      var im = el('img');
      var imgUrl = item.image;
      try { imgUrl = encodeURI(item.image); } catch (e) {}
      im.src = imgUrl; im.alt = ''; im.loading = 'lazy'; im.decoding = 'async';
      im.setAttribute('referrerpolicy', 'no-referrer');
      im.onerror = function () { if (thumb && thumb.parentNode) thumb.parentNode.removeChild(thumb); };
      thumb.appendChild(im);
      head.appendChild(thumb);
    }
    var h = el('h2', 'title'); h.setAttribute('dir', 'auto');
    var a = el('a'); a.href = item.url; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.textContent = item.title;
    h.appendChild(a); head.appendChild(h); cbody.appendChild(head);

    // راس الخبر هو الخلاصة: السطرين («نفهم إيه»/«الدلالة ليك») في شيت الكتاب بس
    function _cwSet(t) {
      return (String(t || '').replace(/[\u064B-\u0652\u0670\u0640]/g, '').replace(/[^\u0621-\u064Aa-zA-Z0-9 ]+/g, ' ')
        .split(/\s+/).filter(function (w) { return w.length > 1 && !_STOP[w]; }));
    }
    function _addsInfo(line, title) {
      var L = _cwSet(line); if (L.length < 6) return false;
      var T = {}; _cwSet(title).forEach(function (w) { T[w] = 1; });
      var extra = 0; L.forEach(function (w) { if (!T[w]) extra++; });
      return extra >= 2;
    }
    var _sum = (item.details || item.background || item.summary || '').trim();
    var _line = '';
    if (_sum && _sum !== (item.title || '').trim() && _addsInfo(_sum, item.title)) _line = _sum;
    else if (item.khulasa && _addsInfo(item.khulasa, item.title)) _line = item.khulasa;
    else if (_sum && _sum !== (item.title || '').trim()) _line = _sum;
    else if (item.khulasa) _line = item.khulasa;
    if (!_line) _line = (item.khulasa || item.summary || '').trim();
    if (_line) {
      var sp = el('p', 'summary', _line); sp.setAttribute('dir', 'auto'); cbody.appendChild(sp);
      /* (١/١ — طلب إيهاب) «المزيد» اتشال من الكارت: الكتاب هو المدخل الوحيد */
      if (_line.length > 150) { sp.classList.add('is-clamped'); }
    }

    var foot = el('div', 'card-foot');

    /* (١/١ — طلب إيهاب) «اقرأ من المصدر» اتشال من الكارت — مكانه جوه الشيت، والكتاب هو المدخل */
    foot.appendChild(el('span', 'foot-time', clock(item.published)));
    cbody.appendChild(foot);

    var tools = el('div', 'card-tools');

    var bSave = el('button', 'tool' + (isSaved(item.url) ? ' on' : ''), '');
    bSave.type = 'button';
    bSave.setAttribute('aria-label', 'حفظ الخبر');
    bSave.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 4h12v17l-6-4.2L6 21V4z" fill="' + (isSaved(item.url) ? 'currentColor' : 'none') + '" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/></svg><span>' + (isSaved(item.url) ? 'محفوظ' : 'حفظ') + '</span>';
    bSave.addEventListener('click', function () {
      if (isSaved(item.url)) saved = saved.filter(function (s) { return s.url !== item.url; });
      else saved.unshift({ url: item.url, title: item.title, source: item.source, summary: item.summary,
                           khulasa: item.khulasa, dalala: item.dalala, published: item.published, tab: item.tab,
                           image: item.image });
      writeJSON(K_SAVED, saved);
      if (view === 'saved') { render(); return; }
      var on = isSaved(item.url);
      bSave.classList.toggle('on', on);
      bSave.querySelector('span').textContent = on ? 'محفوظ' : 'حفظ';
      bSave.querySelector('path').setAttribute('fill', on ? 'currentColor' : 'none');
    });

    var bListen = el('button', 'tool', '');
    bListen.type = 'button';
    bListen.setAttribute('aria-label', 'استمع للخبر');
    bListen.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 10v4h3l4 3.5v-11L7 10H4z" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/><path d="M15 9.5a3.5 3.5 0 0 1 0 5M17.5 7a7 7 0 0 1 0 10" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg><span>استمع</span>';
    bListen.addEventListener('click', function () { speak(item, bListen); });

    var bShare = el('button', 'tool', '');
    bShare.type = 'button';
    bShare.setAttribute('aria-label', 'مشاركة الخبر');
    bShare.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 15V4m0 0L8 8m4-4l4 4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><path d="M5 13v6a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-6" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg><span>شارك</span>';
    bShare.addEventListener('click', function () {
      var text = item.title + '\n' + (item.summary || '') + '\n' + item.source + ' — ' + item.url;
      if (navigator.share) {
        navigator.share({ title: item.title, text: item.summary || '', url: item.url }).catch(function () {});
      } else {
        navigator.clipboard && navigator.clipboard.writeText(text);
        bShare.querySelector('span').textContent = 'اتنسخ';
        setTimeout(function () { bShare.querySelector('span').textContent = 'شارك'; }, 1800);
      }
    });

    tools.appendChild(bSave); tools.appendChild(bListen); tools.appendChild(bShare);
    cbody.appendChild(tools);
    c.appendChild(cbody);
    c.appendChild(explainPill(item));
    return c;
  }

  function openStory(id) {
    var t = TOPICS.filter(function (x) { return x.id === id; })[0];
    if (!t || !data) return;
    var box = document.getElementById('story');
    document.getElementById('story-title').textContent = t.name;
    document.getElementById('story-brief').textContent = t.brief;
    var listEl = document.getElementById('story-list');
    listEl.innerHTML = '';
    var rel = data.items.filter(function (i) { return topicsFor(i).some(function (x) { return x.id === id; }); })
      .sort(function (a, b) { return new Date(b.published) - new Date(a.published); })
      .slice(0, 5);
    if (!rel.length) listEl.appendChild(el('p', 'hint', 'مفيش تطورات جديدة في الموضوع ده دلوقتي.'));
    rel.forEach(function (i) {
      var row = el('a', 'story-row');
      row.href = i.url; row.target = '_blank'; row.rel = 'noopener noreferrer';
      row.appendChild(el('span', 'story-time', clock(i.published) + ' • ' + relTime(i.published)));
      row.appendChild(el('span', 'story-title-txt', i.title));
      row.appendChild(el('span', 'story-src', i.source));
      listEl.appendChild(row);
    });
    box.hidden = false;
  }

  var speaking = null;

  function speak(item, btn) {
    if (!('speechSynthesis' in window)) { btn.querySelector('span').textContent = 'مش مدعوم'; return; }
    if (speaking === btn) { window.speechSynthesis.cancel(); speaking = null; btn.classList.remove('on'); btn.querySelector('span').textContent = 'استمع'; return; }
    window.speechSynthesis.cancel();
    var text = item.title + '. ' + (item.summary || '') + '. ' + (item.khulasa ? 'نفهم إيه: ' + item.khulasa : '') + ' ' + (item.dalala ? 'الدلالة: ' + item.dalala : '');
    var u = new SpeechSynthesisUtterance(text);
    u.lang = 'ar-EG'; u.rate = 0.98;
    var ar = window.speechSynthesis.getVoices().filter(function (v) { return /ar/i.test(v.lang); })[0];
    if (ar) u.voice = ar;
    u.onend = function () { btn.classList.remove('on'); btn.querySelector('span').textContent = 'استمع'; if (speaking === btn) speaking = null; };
    speaking = btn; btn.classList.add('on'); btn.querySelector('span').textContent = 'إيقاف';
    window.speechSynthesis.speak(u);
  }

  /* ===== breaking strip ===== */
  function dayLabel(iso) {
    var d = new Date(iso); if (isNaN(d.getTime())) return '';
    var now = new Date();
    var day = 24 * 3600 * 1000;
    var a = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    var b = new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
    var diff = Math.round((a - b) / day);
    if (diff <= 0) return 'النهاردة';
    if (diff === 1) return 'أمس';
    if (diff === 2) return 'قبل أمس';
    return 'من ' + diff + ' أيام';
  }

  function shortLine(s, max) {
    s = (s || '').replace(/\s+/g, ' ').trim();
    if (s.length <= max) return s;
    var cut = s.slice(0, max);
    var sp = cut.lastIndexOf(' ');
    if (sp > max * 0.55) cut = cut.slice(0, sp);
    return cut.replace(/[،,.؛;:\s]+$/, '') + '…';
  }

  function railIndex(rail) {
    var c = rail.getBoundingClientRect(), mid = c.left + c.width / 2;
    var best = 0, bd = 1e9;
    Array.prototype.forEach.call(rail.children, function (ch, i) {
      var r = ch.getBoundingClientRect();
      var dd = Math.abs((r.left + r.width / 2) - mid);
      if (dd < bd) { bd = dd; best = i; }
    });
    return best;
  }

  function paintRail(rail, dots, countEl) {
    var i = railIndex(rail);
    railIdx = i;
    if (countEl) countEl.textContent = (i + 1) + ' من ' + rail.children.length;
    if (dots) {
      Array.prototype.forEach.call(dots.children, function (dt, k) {
        dt.className = 'ddot' + (k === i ? ' on' : '');
        dt.setAttribute('aria-current', k === i ? 'true' : 'false');
      });
    }
  }

  function renderDaily() {
    var box = document.getElementById('daily');
    if (!box) return;
    var d = data && data.daily;
    if (view !== 'feed' || activeTab === 'stocks') { box.hidden = true; return; }
    var cards = [];
    if (d && d.points && d.points.length) {
      d.points.slice(0, 3).forEach(function (pt, i) {
        cards.push({ title: pt, khulasa: (d.card_khulasa || [])[i] || '', dalala: (d.card_dalala || [])[i] || '', day: 'النهاردة', num: i + 1, source: 'نبض', published: data.generated_at });
      });
    }

    if (!cards.length) { box.hidden = true; return; }

    box.innerHTML = '';
    var title = el('div', 'daily-title');
    title.appendChild(el('span', 'daily-title-txt', 'معلومة اليوم'));
    title.appendChild(el('span', 'daily-title-sub', '٣ حاجات تفهم بيهم اللي حصل'));
    box.appendChild(title);
    var h = el('div', 'daily-h');
    h.appendChild(el('span', 'daily-dot'));
    h.appendChild(el('span', null, cards.length > 3 ? 'أهم الأخبار' : 'أهم 3 حاجات حصلت النهاردة'));
    var countEl = el('span', 'daily-count', '1 من ' + cards.length);
    h.appendChild(countEl);
    box.appendChild(h);

    var rail = el('div', 'drail');
    rail.id = 'drail';
    cards.forEach(function (c) {
      var art = el('article', 'dcard');
      var top = el('div', 'dcard-top');
      var chip = el('span', 'dchip' + (c.day === 'النهاردة' ? '' : ' old'), c.day || '');
      top.appendChild(chip);
      if (c.num) top.appendChild(el('span', 'dnum', String(c.num)));
      if (c.source) top.appendChild(el('span', 'dsrc', srcTime(c.source, c.published)));
      art.appendChild(top);
      var t = el('h3', 'dtitle');
      if (c.url) {
        var a = el('a'); a.href = c.url; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.textContent = c.title;
        t.appendChild(a);
      } else { t.textContent = c.title; }
      art.appendChild(t);
      var blocks = [];
      if (c.khulasa) blocks.push({ lbl: 'نفهم إيه', txt: c.khulasa });
      if (c.dalala) blocks.push({ lbl: 'الدلالة', txt: c.dalala });
      blocks.forEach(function (b) {
        var bd = el('div', 'dblock');
        bd.appendChild(el('span', 'lbl', b.lbl));
        var pp = el('p', 'dtext', b.txt);
        bd.appendChild(pp);
        art.appendChild(bd);
      });
      if (blocks.length) {
        var more = el('button', 'dmore-btn', 'اقرأ المزيد');
        more.type = 'button';
        more.onclick = function () {
          var open = art.classList.toggle('is-open');
          more.textContent = open ? 'أقل' : 'اقرأ المزيد';
        };
        art.appendChild(more);
      }
      rail.appendChild(art);
    });
    box.appendChild(rail);

    var dots = el('div', 'ddots');
    cards.forEach(function (c, i) {
      var dt = el('button', 'ddot' + (i === 0 ? ' on' : ''));
      dt.type = 'button';
      dt.setAttribute('aria-label', 'خبر ' + (i + 1));
      dt.onclick = function () {
        var ch = rail.children[i];
        if (ch) ch.scrollIntoView({ block: 'nearest', inline: 'center' });
      };
      dots.appendChild(dt);
    });
    box.appendChild(dots);

    if (d && d.dalala) {
      var det = document.createElement('details');
      det.className = 'dmore';
      var sm = document.createElement('summary'); sm.textContent = 'الدلالة العامة';
      det.appendChild(sm);
      det.appendChild(el('p', null, d.dalala));
      box.appendChild(det);
    }

    var tick = 0;
    rail.addEventListener('scroll', function () {
      if (tick) return;
      tick = requestAnimationFrame(function () { tick = 0; paintRail(rail, dots, countEl); });
    }, { passive: true });

    box.hidden = false;
    requestAnimationFrame(function () { paintRail(rail, dots, countEl); });
  }


  function nrmKey(t) {
    t = String(t || '').replace(/[\u064B-\u0652\u0670\u0640\u200e\u200f\u2066-\u2069]/g, '');
    t = t.replace(/[^\u0621-\u064Aa-zA-Z0-9 ]+/g, ' ');
    t = t.replace(/\s+/g, ' ').trim();
    t = t.replace(/^(?:(?:عاجل|عااااجل|breaking)\s+)+/i, '');
    return t;
  }
  function storyKey(it) {
    if (!it) return '';
    var u = String(it.url || '').split('#')[0];
    return u ? ('u:' + u) : ('t:' + nrmKey(it.title));
  }
  var _STOP = { 'في':1,'من':1,'على':1,'عن':1,'الى':1,'إلى':1,'مع':1,'بعد':1,'قبل':1,'بين':1,'أن':1,'ان':1,'إن':1,'هذا':1,'هذه':1,'التي':1,'الذي':1,'كما':1,'قد':1,'لا':1,'ما':1,'و':1,'او':1,'أو':1,'the':1,'of':1,'in':1,'to':1,'and':1,'a':1,'an':1,'for':1,'on':1,'at':1,'is':1,'as':1,'by':1,'with':1 };
  /* (١/١ — طلب الأب) عدد كلمات الملخص بيتحسب من نصه نفسه، مش من حقل متسجل يدوي */
  function summaryWords(sm) {
    if (!sm) return 0;
    var parts = [];
    function push(x) { if (typeof x === 'string') parts.push(x); }
    push(sm.oneLine); push(sm.intro); push(sm.why);
    (sm.sections || []).forEach(function (sec) {
      if (!sec) return;
      push(sec.heading); push(sec.text); push(sec.body);
      (sec.points || []).forEach(push);
    });
    (sm.keyIdeas || []).forEach(function (k) { push(k && (k.text || k.idea || k) || ''); });
    (sm.quotes || []).forEach(function (q) { push(q && (q.text || q) || ''); });
    var txt = parts.join(' ').replace(/\s+/g, ' ').trim();
    if (!txt) return sm.words || 0;
    return txt.split(' ').filter(function (w) { return w.length > 0; }).length;
  }
  function _words(t) {
    return nrmKey(t).split(' ').filter(function (x) { return x.length > 1 && !_STOP[x]; });
  }
  function titleSim(a, b) {
    var A = _words(a), B = _words(b);
    if (!A.length || !B.length) return 0;
    var sa = {}, sb = {}, inter = 0;
    A.forEach(function (w) { sa[w] = 1; });
    B.forEach(function (w) { sb[w] = 1; });
    var ua = Object.keys(sa), ub = Object.keys(sb);
    ua.forEach(function (w) { if (sb[w]) inter++; });
    if (inter < 3) return 0;
    var uni = ua.length + ub.length - inter;
    var jac = uni ? inter / uni : 0;
    var cont = inter / Math.min(ua.length, ub.length);
    return Math.max(jac, cont * 0.95);
  }
  var SAME_STORY_SIM = 0.6;
  var FEED_SAME_SIM = 0.78;
  function _tick(t) { var m = String(t || '').match(/\(([A-Z]{3,6})\)/); return m ? m[1] : ''; }
  /* بصمة الواقعة بالكيانات: أسماء مميزة مشتركة (٤ حروف+) — مش صياغة العنوان */
  var _GEN = { 'مصر':1,'اليوم':1,'أمس':1,'غدا':1,'عام':1,'خلال':1,'حول':1,'ضد':1,'بشأن':1,'مصادر':1,'أعلن':1,'أعلنت':1,'قال':1,'قالت':1,'أكد':1,'أكدت':1,'وزير':1,'رئيس':1 };
  function _names(t) {
    var out = {};
    _words(t).forEach(function (w) { if (w.length >= 4 && !_GEN[w]) out[w] = 1; });
    return out;
  }
  function entSame(a, b) {
    var A = _names(a), B = _names(b), n = 0;
    for (var k in A) { if (B[k]) n++; }
    return n >= 3;
  }
  function sameTitle(a, b, thr) {
    var ta = _tick(a), tb = _tick(b);
    if (ta && tb && ta !== tb) return false;
    if (entSame(a, b)) return true;
    return titleSim(a, b) >= (thr || SAME_STORY_SIM);
  }
  function sigKey(t) { return ''; }
  function shownAbove() {
    var seen = {};
    var titles = [];
    var sums = [];
    seen.__titles = titles;
    seen.__sums = sums;                 /* (٣١/١٢) الملخصات في قايمة لوحدها: مقارنتها بالعنوان بالاحتواء كانت بتخفي تابات كاملة */
    function add(it) {
      if (!it) return;
      var k = storyKey(it); if (k) seen[k] = 1;
      var t = nrmKey(it.title); if (t) seen['t:' + t] = 1;
      if (it.title) titles.push(String(it.title));
      if (it.summary) sums.push(String(it.summary));
    }
    top3Items().forEach(add);
    var _m = (data && data.breaking_manual) || [];
    var _b = _m.length ? _m.slice(0, 5) : brkPick(((data && data.breaking) || []).filter(function (b) { return (b.lang === 'en') === isEN(); }));
    _b.forEach(add);
    return seen;
  }
  function hiddenAbove(it, seen) {
    if (!it) return false;
    var k = storyKey(it); if (k && seen[k]) return true;
    var t = nrmKey(it.title); if (t && seen['t:' + t]) return true;
    var list = (seen && seen.__titles) || [];
    for (var i = 0; i < list.length; i++) {
      if (sameTitle(it.title, list[i], SAME_STORY_SIM)) return true;
    }
    /* (٣١/١٢) عنوان قصير جوه ملخص طويل كان بيتحسب «نفس الخبر» بالاحتواء ويختفي —
       هنا نقارن بـJaccard بس، فالملخص الطويل مش هيبلع عنوان مستقل */
    var sums = (seen && seen.__sums) || [];
    for (var j = 0; j < sums.length; j++) {
      if (_jacSim(it.title, sums[j]) >= SAME_STORY_SIM) return true;
    }
    return false;
  }
  function _jacSim(a, b) {
    var A = _words(a), B = _words(b);
    if (A.length < 3 || B.length < 3) return 0;
    var sa = {}, sb = {}, inter = 0;
    A.forEach(function (w) { sa[w] = 1; });
    B.forEach(function (w) { sb[w] = 1; });
    var ua = Object.keys(sa), ub = Object.keys(sb);
    ua.forEach(function (w) { if (sb[w]) inter++; });
    if (inter < 3) return 0;
    var uni = ua.length + ub.length - inter;
    return uni ? inter / uni : 0;
  }
  function top3Items() {
    if (!data || !data.items) return [];
    var byUrl = {};
    data.items.forEach(function (i) { byUrl[i.url] = i; });
    var urls = (data.top3 && data.top3[activeTab]) || [];
    var out = [], have = {}, usedTopic = {};
    function topicKey(it) {
      var t = (typeof topicsFor === 'function') ? topicsFor(it) : null;
      if (t && t.length) return t[0];
      return (it.tab || '') + ':' + (it.source || '');
    }
    urls.forEach(function (u) {
      var it = byUrl[u];
      if (!it || have[it.url] || !langOK(it) || it.tab !== activeTab) return;
      var k = topicKey(it);
      if (usedTopic[k]) return;
      out.push(it); have[it.url] = 1; usedTopic[k] = 1;
    });
    /* (١/١ — طلب إيهاب) أهم الأخبار: الأحدث أولاً — ممنوع بند عمره يومين يسبق بند النهاردة */
    out.sort(function (a, b) { return String(b.published || '').localeCompare(String(a.published || '')); });
    /* أهم الأخبار: الخبر مرة واحدة — لو كارتين لنفس الواقعة نمسك الأعلى ترتيب */
    function _dupTop(it) {
      for (var q = 0; q < out.length; q++) { if (sameTitle(it.title, out[q].title, SAME_STORY_SIM)) return true; }
      return false;
    }
    out = out.filter(function (it, idx) {
      for (var q = 0; q < idx; q++) { if (sameTitle(it.title, out[q].title, SAME_STORY_SIM)) return false; }
      return true;
    });
    if (out.length < 5) {
      data.items.filter(function (i) { return i.tab === activeTab && langOK(i); }).forEach(function (i) {
        if (out.length >= 5 || have[i.url]) return;
        if (_dupTop(i)) return;
        var k = topicKey(i);
        if (usedTopic[k]) return;
        out.push(i); have[i.url] = 1; usedTopic[k] = 1;
      });
    }
    return out.slice(0, 5);
  }

  /* ===== safety net: خلي السحب الأفقي يثبت على أقرب كارت ===== */
  function snapRail(rail) {
    var cards = rail.querySelectorAll('.t3card,.dcard');
    if (!cards.length) return;
    var rr = rail.getBoundingClientRect();
    var pad = parseFloat(getComputedStyle(rail).paddingInlineStart || getComputedStyle(rail).paddingRight) || 0;
    var edge = rr.right - pad;
    var best = null, bestD = 1e9;
    for (var i = 0; i < cards.length; i++) {
      var d = Math.abs(cards[i].getBoundingClientRect().right - edge);
      if (d < bestD) { bestD = d; best = cards[i]; }
    }
    if (!best || bestD < 8) return;
    try { best.scrollIntoView({ inline: 'start', block: 'nearest' }); } catch (e) {}
  }
  document.addEventListener('touchend', function (ev) {
    var t = ev.target && ev.target.closest ? ev.target.closest('.top3-rail,.drail') : null;
    if (!t) return;
    setTimeout(function () { snapRail(t); }, 260);
  }, { passive: true });

  function renderTop3() {
    if (!top3El) return;
    if (view !== 'feed') { top3El.hidden = true; top3El.innerHTML = ''; return; }
    var items = top3Items();
    if (!items.length) { top3El.hidden = true; top3El.innerHTML = ''; return; }
    top3El.innerHTML = '';
    var h = el('div', 'top3-h');
    h.appendChild(el('span', 'dot'));
    h.appendChild(el('strong', null, 'أهم الأخبار'));
    top3El.appendChild(h);
    var rail = el('div', 'top3-rail');
    items.forEach(function (it, i) {
      var c = el('article', 't3card');
      c.appendChild(el('span', 't3n', String(i + 1)));
      var body = el('div', 't3body');
      body.appendChild(el('div', 't3meta', srcTime(it.source, it.published)));
      var t = el('h3', 't3title');
      var a = el('a', null, it.title);
      a.href = it.url; a.target = '_blank'; a.rel = 'noopener noreferrer';
      t.appendChild(a); body.appendChild(t);
      c.appendChild(body);
      c.appendChild(explainPill(it));
      rail.appendChild(c);
    });
    top3El.appendChild(rail);
    top3El.hidden = false;
  }

  var BRK_TAB_AR = { egypt: 'مصر', world: 'عالم', sport: 'رياضة', markets: 'أسواق', stocks: 'البورصة المصرية', global: 'البورصة العالمية', weather: 'الطقس' };
  function brkTabs(b) {
    var t = (b && b.tabs) || [];
    if (!t.length && b && b.tab) t = [b.tab];
    return t;
  }
  function brkTabLabel(b) {
    var names = brkTabs(b).map(function (t) { return BRK_TAB_AR[t] || ''; }).filter(function (x) { return !!x; });
    return names.join(' و');
  }
  var BRK_WINDOW_MS = 6 * 3600 * 1000;   /* (٣١/١٢ — طلب إيهاب) «عاجل» = آخر ٦ ساعات بس */
  function brkFresh(b) {
    var t = new Date(b && b.published).getTime();
    if (isNaN(t)) return false;
    var age = Date.now() - t;
    return age >= -600000 && age <= BRK_WINDOW_MS;
  }
  function brkPick(all) {
    /* عاجل التاب من التاب بس — ممنوع نملّي من تابات تانية (طلب إيهاب ٢٢/١٢) */
    return all.filter(function (b) { return brkTabs(b).indexOf(activeTab) >= 0 && brkFresh(b); }).slice(0, 5);
  }

  function renderBreaking() {
    var manual = (data && data.breaking_manual) || [];
    var autoList = brkPick(((data && data.breaking) || []).filter(function (b) { return (b.lang === 'en') === isEN(); }));
    var list = manual.length ? manual.filter(function (b) { return brkTabs(b).indexOf(activeTab) >= 0; }).slice(0, 5) : autoList;
    // (٣١/١٢) لو قايمة العاجل اليدوية ملهاش بند في التاب ده، منسيبش الشريط فاضي — نرجع للعاجل التلقائي
    if (!list.length) list = autoList;
    list = list.filter(brkFresh);   /* (٣١/١٢) مفيش عاجل قديم: لو مفيش حاجة في النافذة الشريط يختفي */
    var _t3 = {};
    var _t3t = [];
    top3Items().forEach(function (i) { var k = storyKey(i); if (k) _t3[k] = 1; var t = nrmKey(i.title); if (t) _t3['t:' + t] = 1; if (i.title) _t3t.push(String(i.title)); });
    list = list.filter(function (b) {
      var k = storyKey(b); if (k && _t3[k]) return false;
      var t = nrmKey(b.title); if (t && _t3['t:' + t]) return false;
      for (var _i = 0; _i < _t3t.length; _i++) { if (sameTitle(b.title, _t3t[_i], SAME_STORY_SIM)) return false; }
      return true;
    });
    if (!list.length || view !== 'feed') { breakingEl.hidden = true; return; }
    breakingEl.innerHTML = '';
    var h = el('div', 'breaking-h');
    h.appendChild(el('span', 'dot'));
    h.appendChild(el('span', null, 'عاجل'));
    breakingEl.appendChild(h);
    var row = el('div', 'breaking-list');
    var all = (data && data.items) || [];
    list.forEach(function (b) {
      var src = null;
      for (var i = 0; i < all.length; i++) { if (all[i].url === b.url) { src = all[i]; break; } }
      var info = {
        title: b.title, source: b.source, published: b.published, url: b.url,
        khulasa: b.khulasa || (src && src.khulasa) || '',
        dalala: b.dalala || (src && src.dalala) || ''
      };
      var card = el('div', 'breaking-item');
      var a = el('a', 'bi-main');
      a.href = b.url; a.target = '_blank'; a.rel = 'noopener noreferrer';
      a.appendChild(el('span', null, tidy(b.title)));
      // (٢/١) لو الخبر موجود في بنود النشرة، تاب البند هو الحكم — شريط عاجل كان بيقول
      // «تاب مصر» على خبر إيراني لأن تاب البند اتنقل عالم بعد ما الشريط اتحسب.
      var tl = brkTabLabel(src ? { tab: src.tab } : (brkTabs(b).length ? b : b));
      a.appendChild(el('small', null, (tl ? 'تاب ' + tl + ' · ' : '') + srcTimeRel(b.source, b.published)));
      card.appendChild(a);
      {
        var bb = el('button', 'bi-btn');
        bb.type = 'button';
        bb.setAttribute('aria-label', 'نفهم إيه — الشرح');
        bb.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 6.5C10.5 5 8.5 4.4 5.5 4.4c-.6 0-1 .4-1 1v11.2c0 .6.4 1 1 1 3 0 5 .6 6.5 2.1 1.5-1.5 3.5-2.1 6.5-2.1.6 0 1-.4 1-1V5.4c0-.6-.4-1-1-1-3 0-5 .6-6.5 2.1Z" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round"/><path d="M12 6.5v13.2" fill="none" stroke="currentColor" stroke-width="1.6"/></svg>';
        bb.addEventListener('click', function (ev) { ev.preventDefault(); ev.stopPropagation(); openStorySheet(info); });
        card.appendChild(bb);
      }
      row.appendChild(card);
    });
    breakingEl.appendChild(row);
    breakingEl.hidden = false;
  }

  /* ===== numbers ticker: staged sequence (items scroll out → title pulses in the middle → next group) ===== */
  var numGroups = [], numGi = 0, numPhase = 'items', numPhaseStart = 0, numPhaseLimit = 0, numX = 0, numRowW = 0,
      numRow = null, numTitle = null, numHold = 0, numDragging = false, numRAF = 0, numSpeed = 35, numSpeedWeather = 55;
  var NUM_SECONDS_PER_ITEM = 6;   // ← سرعة شريط الأرقام: ثواني لكل خبر (زوّد الرقم = أبطأ)

  function numSpeedNow() {
    // one speed for every group: the ticker must not change shape or pace between sections
    return numSpeed;
  }
  function numStage() { return document.getElementById('nums-track'); }
  function numViewW() {
    var v = document.querySelector('.nums-view');
    return (v && v.clientWidth) || window.innerWidth || 360;
  }

  function numClear() {
    var st = numStage();
    if (st) st.innerHTML = '';
    numRow = null; numTitle = null;
  }

  function numItemEl(it, gi, ii) {
    var w = el('span', 'num-item');
    w.setAttribute('data-gi', gi);
    w.setAttribute('data-ii', ii);
    /* (١/١ — طلب الأب) الدولار رقم واحد: سعر البنك، ومكتوب جنبه «بنك» */
    var _lbl = it.label;
    if (/الدولار/.test(_lbl || '') && it.buy != null && it.sell != null) _lbl = 'الدولار — بنك';
    w.appendChild(el('span', 'num-label', _lbl));
    if (it.buy != null && it.sell != null) {
      [['شراء', it.buy], ['بيع', it.sell]].forEach(function (pr) {
        var box = el('span', 'num-pair');
        box.appendChild(el('span', 'num-k', pr[0]));
        box.appendChild(el('span', 'num-v', pr[1]));
        w.appendChild(box);
      });
    } else {
      w.appendChild(el('span', 'num-val', it.value));
    }
    w.appendChild(el('span', 'num-dot'));
    return w;
  }

  function numPatchRow() {
    // تحديث أرقام المجموعة الحالية في مكانها من غير ما الشريط يرجع لورا
    if (!numRow) return;
    var g = numGroups[numGi];
    if (!g || !g.items || !g.items.length) return;
    var nodes = numRow.querySelectorAll('.num-item');
    if (nodes.length !== g.items.length) return;   // عدد البنود اتغير → نسيبه يكمل عادي
    for (var i = 0; i < g.items.length; i++) {
      var it = g.items[i], node = nodes[i];
      if (!it || !node) continue;
      var v = node.querySelector('.num-val');
      if (v && it.value != null) v.textContent = it.value;
      var pairs = node.querySelectorAll('.num-pair .num-v');
      if (pairs.length === 2 && it.buy != null && it.sell != null) {
        pairs[0].textContent = it.buy;
        pairs[1].textContent = it.sell;
      }
      node.setAttribute('data-gi', String(numGi));
      node.setAttribute('data-ii', String(i));
    }
  }

  function _numSpeedNow() { return (typeof numPhaseWeather !== 'undefined' && numPhaseWeather ? numSpeedWeather : numSpeed) || 35; }

  function numStartItems() {
    numPhaseStart = performance.now();
    var st = numStage();
    if (!st || !numGroups.length) return;
    var oldTitle = st.querySelector('.nums-title');
    var oldRow = st.querySelector('.nums-run');
    if (oldRow) oldRow.remove();
    if (oldTitle) { oldTitle.classList.add('fade-out'); setTimeout(function () { if (oldTitle.parentNode) oldTitle.remove(); }, 260); }
    numRow = null; numTitle = null;
    var g = numGroups[numGi];
    var row = el('div', 'nums-run');
    row.setAttribute('data-group', g.title);
    g.items.forEach(function (it, ii) {
      row.appendChild(numItemEl(it, numGi, ii));
    });
    st.appendChild(row);
    numRow = row;
    numRowW = row.getBoundingClientRect().width || 1;
    // النص بيدخل من برّه الشاشة ويتكتب كلمة كلمة — مش بيظهر جاهز مرة واحدة
    numX = -numRowW;
    /* الحركة على الـcompositor بـCSS — مش كتابة transform كل إطار من الـJS */
    var _vw = numViewW();
    var _dist = _vw + numRowW;
    var _nItems = row.children.length || 1;
    var _speedPx = (_numSpeedNow() || 35);
    var _dur = Math.max(6, _dist / _speedPx);
    row.style.setProperty('--from', (-numRowW).toFixed(0) + 'px');
    row.style.setProperty('--to', _vw.toFixed(0) + 'px');
    row.style.setProperty('--dur', _dur.toFixed(2) + 's');
    row.classList.add('css-anim');
    row.style.transform = '';
    var _its = row.querySelectorAll('.num-item');
    for (var _k = 0; _k < _its.length; _k++) {
      (function (node, k) {
        node.classList.add('nin');
        setTimeout(function () { node.classList.add('on'); }, 110 * k);
      })(_its[_k], _k);
    }
    numPhaseLimit = performance.now() + (((numRowW / (row.children.length || 1)) / NUM_SECONDS_PER_ITEM ? (numViewW() + numRowW) / ((numRowW / (row.children.length || 1)) / NUM_SECONDS_PER_ITEM) : 14) + 1.2) * 1000;
    numPhase = 'items';
  }

  function numStartTitle() {
    var st = numStage();
    if (!st) return;
    numClear();
    var g = numGroups[numGi];
    var lag = '';
    for (var i = 0; i < g.items.length; i++) {
      var m = /متأخر[^ ]* *\d+ د/.exec((g.items[i] && g.items[i].short) || '');
      if (m) { lag = ' — ' + m[0]; break; }
    }
    var t = el('div', 'nums-title', g.title + lag);
    st.appendChild(t);
    numTitle = t;
    numPhase = 'title';
    numHold = performance.now() + 1800;   // 3 نبضات × 0.6 ثانية
  }

  function numNextGroup() {
    numGi = (numGi + 1) % Math.max(1, numGroups.length);
    numStartItems();
  }

  function numTick(t) {
    var now = t || performance.now();
    if (!numTick.last) numTick.last = now;
    var dt = Math.min(0.1, (now - numTick.last) / 1000);
    numTick.last = now;
    if (!numDragging) {
      if (numPhase === 'items' && numRow) {
        /* الحركة بقت CSS animation — هنا بس بنعدّي للمجموعة اللي بعدها في وقتها */
        if (numPhaseLimit && now > numPhaseLimit) {
          numGi = (numGi + 1) % Math.max(1, numGroups.length); numStartTitle();
        }
      } else if (numPhase === 'gap') {
        if (now >= numHold) numStartTitle();
      } else if (numPhase === 'title') {
        if (now >= numHold) numStartItems();
      }
    }
    numRAF = requestAnimationFrame(numTick);
  }

  function openNumSheet(gi, ii) {
    var g = numGroups[gi];
    if (!g || !g.items[ii]) return;
    var it = g.items[ii];
    var old = document.getElementById('numsheet');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var wrap = el('div', 'ss-backdrop'); wrap.id = 'numsheet';
    var card = el('div', 'ss-card');
    card.appendChild(el('div', 'ss-grab'));
    var closeBtn = el('button', 'ss-close', '×');
    closeBtn.type = 'button'; closeBtn.setAttribute('aria-label', 'إغلاق');
    card.appendChild(closeBtn);
    card.appendChild(el('h3', 'ss-title', it.label));
    card.appendChild(el('div', 'ss-meta', g.title));

    var tbl = el('div', 'fund-table');
    function row(k, v) {
      var r = el('div', 'fund-row');
      r.appendChild(el('span', 'fund-k', k));
      r.appendChild(el('span', 'fund-v', v));
      tbl.appendChild(r);
    }
    var matchItem = it.group === 'رياضة';
    if (it.buy != null && it.sell != null) {
      row('شراء', it.buy + ' ج');
      row('بيع', it.sell + ' ج');
    } else if (matchItem && it.home && it.away) {
      var sc = String(it.value || '').replace(/[\u2066\u2069]/g, '').split('-');
      row(it.home, (sc[0] || '—').trim());
      row(it.away, (sc[1] || '—').trim());
    } else if (matchItem) {
      /* kickoff time already shown in the التوقيت row below */
    } else {
      row('السعر', it.value || '—');
    }
    if (matchItem) {
      row('التاريخ', it.match_date || '—');
      row('التوقيت', it.kickoff_time ? it.kickoff_time + ' بتوقيت القاهرة' : '—');
      row('البطولة', it.comp || it.short || '—');
      row('الحالة', it.state || (it.kickoff ? 'لسه مابدأش' : 'انتهت'));
      row('المصدر', it.source || '—');
    } else {
      row('المصدر', it.source || '—');
      row('آخر قراءة', it.at || '—');
      if (it.note) row('التفاصيل', it.note);
    }
    card.appendChild(tbl);

    if (it.buy != null && it.sell != null) {
      var note = el('div', 'block meaning');
      note.appendChild(el('span', 'lbl', 'شراء / بيع'));
      note.appendChild(el('p', null, 'شراء وبيع زي ما البنك بينشرهم: شراء = سعر شراء البنك منك، بيع = سعر بيعه ليك. عشان كده الشراء أقل من البيع. الرقمين منشورين من المصدر، مش محسوبين.'));
      card.appendChild(note);
    }
    var isSport = it.group === 'رياضة' || it.kickoff;
    if (isSport) {
      if (it.scorers && it.scorers.length) {
        var gb = el('div', 'block meaning');
        gb.appendChild(el('span', 'lbl', 'الأهداف'));
        it.scorers.forEach(function (g) {
          var line = (g.player || '') + (g.minute ? ' ' + g.minute : '') + (g.own ? ' (عكسي)' : '') +
                     (g.team ? ' — ' + g.team : '');
          gb.appendChild(el('p', null, line.trim()));
        });
        gb.appendChild(el('p', null, 'الأهداف منشورة من 365scores مع الماتش، مش محسوبة عندنا.'));
        card.appendChild(gb);
      } else if (it.scorers) {
        card.appendChild(el('p', null, 'الماتش خلص من غير أهداف.'));
      }
    } else if (it.fact) {
      var f = el('div', 'block fact');
      f.appendChild(el('span', 'lbl', 'هل تعلم'));
      f.appendChild(el('p', null, it.fact));
      card.appendChild(f);
    }
    wrap.appendChild(card);
    document.body.appendChild(wrap);
    requestAnimationFrame(function () { wrap.classList.add('in'); });
    numDragging = true;          // freeze the ticker while the sheet is open

    function close() {
      wrap.classList.remove('in');
      numDragging = false; numTick.last = 0;
      setTimeout(function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); }, 220);
    }
    closeBtn.addEventListener('click', close);
    wrap.addEventListener('click', function (ev) { if (ev.target === wrap) close(); });
  }

  function openNumGroups() {
    var old = document.getElementById('numgroupsheet');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var wrap = el('div', 'ss-backdrop'); wrap.id = 'numgroupsheet';
    var card = el('div', 'ss-card');
    card.appendChild(el('div', 'ss-grab'));
    var closeBtn = el('button', 'ss-close', '×');
    closeBtn.type = 'button'; closeBtn.setAttribute('aria-label', 'إغلاق');
    card.appendChild(closeBtn);
    card.appendChild(el('h3', 'ss-title', 'أقسام الأرقام'));
    card.appendChild(el('div', 'ss-meta', 'دوس على القسم يظهر على طول'));
    var list = el('div', 'glist');
    numGroups.forEach(function (g, gi) {
      var b = el('button', 'gitem');
      b.type = 'button';
      b.appendChild(el('span', 'gname', g.title));
      b.appendChild(el('span', 'gnum', String(g.items.length)));
      b.addEventListener('click', function () {
        numGi = gi;
        numDragging = false; numTick.last = 0;
        numStartTitle();
        close();
      });
      list.appendChild(b);
    });
    card.appendChild(list);
    wrap.appendChild(card);
    document.body.appendChild(wrap);
    requestAnimationFrame(function () { wrap.classList.add('in'); });
    function close() {
      wrap.classList.remove('in');
      setTimeout(function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); }, 220);
    }
    closeBtn.addEventListener('click', close);
    wrap.addEventListener('click', function (ev) { if (ev.target === wrap) close(); });
  }

  function numBind() {
    var view = document.querySelector('.nums-view');
    if (!view || view._bound) return;
    view._bound = true;
    var startX = 0, startPos = 0, moved = 0;
    view.addEventListener('pointerdown', function (e) {
      numDragging = true; startX = e.clientX; startPos = numX; moved = 0;
      if (view.setPointerCapture) { try { view.setPointerCapture(e.pointerId); } catch (err) {} }
    });
    view.addEventListener('pointermove', function (e) {
      if (!numDragging || numPhase !== 'items' || !numRow) return;
      var dx = e.clientX - startX;
      if (Math.abs(dx) > moved) moved = Math.abs(dx);
      numX = startPos + dx;
      numRow.style.transform = 'translateX(' + numX + 'px)';
    });
    view.addEventListener('pointerup', function (ev) {
      numDragging = false; numTick.last = 0;
      if (moved > 8) return;                     // a drag, not a tap
      var el2 = document.elementFromPoint(ev.clientX, ev.clientY);
      var t = el2 && el2.closest ? el2.closest('.num-item') : null;
      if (!t) return;
      openNumSheet(parseInt(t.getAttribute('data-gi'), 10), parseInt(t.getAttribute('data-ii'), 10));
    });
    view.addEventListener('pointercancel', function () { numDragging = false; numTick.last = 0; });
    view.addEventListener('pointerleave', function () { numDragging = false; numTick.last = 0; });
  }

  var NUMS_AT = '', NEWS_AT = '';

  /* ===== نقطة «حي» — بتنفض مع تحديث السعر، وبتقف لو الرقم قديم أو الجهاز بيقلل الحركة ===== */
  var LIVE_FRESH_MS = 30 * 60000;
  function isFresh(iso) {
    if (!iso) return true;
    var t = new Date(iso).getTime();
    if (isNaN(t)) return true;
    return (Date.now() - t) < LIVE_FRESH_MS;
  }
  function priceDot(iso) {
    var d = el('span', 'live-dot' + (isFresh(iso) ? '' : ' dim'));
    d.setAttribute('aria-hidden', 'true');
    return d;
  }
  function matchDot(state) {
    var d = el('span', 'live-dot ' + (state === 'live' ? 'green' : 'dim'));
    d.setAttribute('aria-hidden', 'true');
    return d;
  }
  function matchState(m) {
    /* (٣١/١٢ — طلب الأب) حالة الماتش من المصدر الأول. قبل كده كانت بتتحسب من الساعة
       لوحدها بتاريخ النهاردة، فماتشات الجولة الجاية (٤–٦ يناير) كانت بتطلع «جارية»
       بعد ما وقت انطلاقها يعدّي النهاردة. */
    var _st = String((m && m.state) || '');
    var day = (m && m.date) || ((fixtures && fixtures.date) ? fixtures.date : '');
    var hm = String((m && m.time) || '').match(/(\d{1,2}):(\d{2})/);
    var byTime = 'upcoming';
    if (day && hm) {
      var k = new Date(day + 'T' + (hm[1].length < 2 ? '0' + hm[1] : hm[1]) + ':' + hm[2] + ':00');
      if (!isNaN(k.getTime())) {
        var now = Date.now(), start = k.getTime(), end = start + 130 * 60000;
        byTime = now < start ? 'upcoming' : (now < end ? 'live' : 'finished');
      }
    }
    if (_st.indexOf('انتهت') >= 0) return 'finished';
    if (_st.indexOf('جارية') >= 0) return 'live';
    if (_st.indexOf('لم تبدأ') >= 0) return byTime === 'live' ? 'live' : 'upcoming';
    return byTime;
  }
  function fmtAt(iso) {
    if (!iso) return '';
    try {
      var d = new Date(iso);
      if (isNaN(d.getTime())) return '';
      var h = d.getHours(), m = d.getMinutes();
      return (h < 10 ? '0' : '') + h + ':' + (m < 10 ? '0' : '') + m;
    } catch (e) { return ''; }
  }
  function refreshLine() {
    var box = el('div', 'refresh-line');
    var tab = activeTab;
    var txt = '';
    if (tab === 'markets') txt = 'الأسعار بتتجدد كل 5 دقايق' + (fmtAt(NUMS_AT) ? ' · آخر تحديث ' + fmtAt(NUMS_AT) : '');
    else if (tab === 'stocks') txt = 'أسعار البورصة بتتجدد كل 5 دقايق، وبيانات السوق متأخرة 15 دقيقة' + (fmtAt(NUMS_AT) ? ' · آخر تحديث ' + fmtAt(NUMS_AT) : '');
    else if (tab === 'weather') txt = 'درجات الحرارة بتتجدد كل 5 دقايق' + (fmtAt(NUMS_AT) ? ' · آخر تحديث ' + fmtAt(NUMS_AT) : '');
    else if (tab === 'info') txt = 'المعلومات بتتحدث كل يوم · كل معلومة مكتوب مصدرها جنبها';
    else txt = 'الأخبار بتتجدد كل ساعة تقريبًا' + (fmtAt(NEWS_AT) ? ' · آخر تحديث ' + fmtAt(NEWS_AT) : '');
    box.textContent = txt;
    return box;
  }
  function renderNumbers(n) {
    NUMS_AT = (n && n.generated_at) || NUMS_AT;
    /* لو الهيدر اترسم قبل ما الأرقام توصل، نعيد رسمه عشان «الأسعار متأخرة» تظهر فورًا */
    try {
      if (updatedEl && !updatedEl.hidden) showUpdated((data && data.generated_at) || NEWS_AT || NUMS_AT);
    } catch (e) {}
    numDoc = n || numDoc;
    var box = document.getElementById('nums');
    if (!box) return;
    var items = (n && n.items) || [];
    if (!items.length) { box.hidden = true; return; }
    /* (١/١ — قرار الأب) العملات في «أسواق» بس: تاب البورصة المصرية مافيهوش بلوك عملات */
    if (activeTab === 'stocks') { box.hidden = true; return; }
    var order = [], byTitle = {};
    items.forEach(function (it) {
      var t = it.group || '';
      if (!byTitle[t]) { byTitle[t] = { title: t, items: [] }; order.push(byTitle[t]); }
      byTitle[t].items.push(it);
    });
    var prev = numGroups, prevTitle = (prev[numGi] || {}).title || '';
    numGroups = order;
    // نفس المجموعات؟ نبدّل الأرقام في مكانها والشريط يكمل من حيث هو — مفيش reset.
    // الـreset بس لو المجموعات اتغيرت، أو المجموعة اللي عليها الدور مالهاش بيانات.
    var sameShape = prev.length === order.length && prev.every(function (g, i) {
      return order[i] && order[i].title === g.title;
    });
    var keep = -1;
    if (sameShape) {
      for (var _i = 0; _i < order.length; _i++) {
        if (order[_i].title === prevTitle && order[_i].items.length) { keep = _i; break; }
      }
    }
    box.hidden = false;
    if (keep >= 0) {
      numGi = keep;
      if (numPhase === 'items' && numRow) numPatchRow();
    } else {
      numGi = 0;
      numStartTitle();
    }
    numBind();
    bindNumTag();
    if (!numRAF) { numTick.last = 0; numRAF = requestAnimationFrame(numTick); }
      try { if (isEN()) translateNode(document.body); } catch (e) {}
  }

  function bindNumTag() {
    var tag = document.getElementById('nums-tag');
    if (!tag || tag._bound) return;
    tag._bound = true;
    tag.addEventListener('click', function (ev) { ev.stopPropagation(); openNumGroups(); });
  }

  var __numTimer = null;
  function startNumCycle() {
    if (__numTimer) return;
    __numTimer = setInterval(function () {
      if (document.hidden) return;
      loadNumbers();
    }, 60000);
    document.addEventListener('visibilitychange', function () { if (!document.hidden) loadNumbers(); });
  }
  function loadNumbers() {
    return fetch(DATA_BASE + 'numbers.json?t=' + Math.floor(Date.now() / 60000), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(renderNumbers)
      .catch(function () { /* keep the last numbers on screen; never hide the bar on a failed refresh */ });
  }

  var CHART_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 19V5M4 19h16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/><path d="M6.5 15.5l4-4.5 3 2.5 4.5-6" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/><circle cx="18" cy="7.5" r="1.4" fill="currentColor"/></svg>';

  /* بحث شامل: الأخبار + الأسهم (البند ٣) */
  function searchStockHits() {
    if (!stocksList) { loadStocksList(); return []; }
    var q = (query || '').trim().toLowerCase();
    if (q.length < 2) return [];
    var hits = stocksList.filter(function (x) {
      var ar = (x.name_ar || '').toLowerCase(), en = (x.name_en || '').toLowerCase(), sy = (x.sym || '').toLowerCase();
      return ar.indexOf(q) !== -1 || en.indexOf(q) !== -1 || sy === q || (q.length >= 2 && sy.indexOf(q) === 0);
    });
    return hits.slice(0, 6);
  }

  function renderSearchStocks() {
    var box = document.getElementById('search-stocks');
    if (!box) return;
    box.innerHTML = '';
    if (view !== 'search' || !query || query.trim().length < 2) { box.hidden = true; return; }
    var hits = searchStockHits();
    if (!hits.length) { box.hidden = true; return; }
    /* نجيب الأسعار لو لسه متحمّلة، عشان كل سهم مطابق يبان جنبه سعره */
    if (!marketDoc) loadMarket().then(function () { if (view === 'search') render(); });
    if (!fundamentals) loadFundamentals().then(function () { if (view === 'search') render(); });
    box.appendChild(el('div', 'ss-head', (isEN() ? 'Matching stocks (' : 'أسهم مطابقة (') + hits.length + ')'));
    var rows = el('div', 'ss-rows');
    hits.forEach(function (x) {
      var b = el('button', 'ss-row');
      b.type = 'button';
      b.appendChild(el('span', 'ss-sym', x.sym));
      b.appendChild(el('span', 'ss-nm', x.name_ar || x.name_en || x.sym));
      var pl = pxLine(x.sym, 'ss-px');
      if (pl) b.appendChild(pl);
      b.addEventListener('click', function () { openStockSheet(x.sym); });
      rows.appendChild(b);
    });
    box.appendChild(rows);
    box.hidden = false;
  }

  function renderStocksTop() {
    var box = document.getElementById('stocks-top');
    if (!box) return;
    box.innerHTML = '';
    if (activeTab !== 'stocks' || view !== 'feed') { box.hidden = true; return; }
    var tiles = stocksTiles();
    if (!tiles) { box.hidden = true; return; }
    var wrap = el('div', 'stocks-top-in');
    var chartBtn = el('button', 'chart-btn');
    chartBtn.type = 'button';
    chartBtn.setAttribute('aria-label', 'الشارت');
    chartBtn.innerHTML = CHART_SVG;
    chartBtn.addEventListener('click', function () { openChartSheet(); });
    wrap.appendChild(chartBtn);
    wrap.appendChild(tiles);
    box.appendChild(wrap);
    box.hidden = false;
  }

  var coQuery = '', coLimit = 20;

  /* بند 30: أربع بوكسات مؤشرات + أيقونة الشارت — في تاب البورصة المصرية */
  function indexRow(onChart) {
    var names = ['EGX30', 'EGX70', 'EGX100', 'EGX33 الشريعة'];
    var row = el('div', 'markets-row idx-row');
    var found = 0;
    names.forEach(function (nm) {
      var hit = findNum(nm);
      if (!hit) return;
      found++;
      var it = hit.it;
      var v = String(it.value || '');
      var mm = v.match(/^(.*?)\s*\(([+-]?[0-9.]+)%\)\s*$/);
      var t = el('div', 'idx-box');
      t.appendChild(el('span', 'idx-lbl', nm));
      var iv = el('span', 'idx-val', mm ? mm[1] : v); iv.appendChild(priceDot(NUMS_AT)); t.appendChild(iv);
      if (mm) {
        var ch = parseFloat(mm[2]);
        var mag = mm[2].replace(/^\+/, '');
        t.appendChild(el('span', 'idx-chg' + (ch < 0 ? ' down' : ''), (ch > 0 ? '+' : '') + mag + '%'));
      }
      t.addEventListener('click', function () { openIndexSheet(nm); });
      row.appendChild(t);
    });
    if (!found) return null;
    var cb = el('button', 'idx-chart');
    cb.type = 'button';
    cb.setAttribute('aria-label', 'ابحث عن سهم');
    cb.innerHTML = CHART_SVG;
    cb.addEventListener('click', onChart);
    row.appendChild(cb);
    return row;
  }

  function stocksListBox() {
    var b = document.getElementById('stocks-list');
    if (!b) {
      b = el('section', 'stocks-list');
      b.id = 'stocks-list';
      var mn = document.getElementById('main');
      if (mn) mn.appendChild(b);
    }
    return b;
  }

  var marketDoc = null;
  /* إفصاحات النهاردة/بكرة في تاب البورصة المصرية — أسهم إيهاب الأول */
  function loadDayEvents() {
    if (dayEvents) return Promise.resolve(dayEvents);
    return loadWithBackoff('dayEvents', 'day_events.json?t=' + Date.now(), function (d) { dayEvents = d; });
  }
  var CAT_AR = { 'Board Meeting Disclosure': 'قرارات مجلس الإدارة', 'Quarterly Report': 'قوائم ربع سنوية',
                 'Other Disclosures': 'إفصاح آخر', 'Annual Report': 'تقرير سنوي',
                 'Financial Statements': 'قوائم مالية', 'Disclosure': 'إفصاح' };
  /* المفكرة الاقتصادية (البند ٧) — أحداث الأسبوع الجاي من تقويم TradingView */
  function loadEconCal() {
    if (econCal) return Promise.resolve(econCal);
    return loadWithBackoff('econCal', 'econ_calendar.json?t=' + Date.now(), function (d) { econCal = d; });
  }
  var ECON_CC = { US: 'أمريكا', EU: 'أوروبا', GB: 'بريطانيا', CN: 'الصين', JP: 'اليابان', SA: 'السعودية', AE: 'الإمارات', EG: 'مصر' };
  function loadEgyCal() {
    if (egyCal) return Promise.resolve(egyCal);
    return loadWithBackoff('egyCal', 'egy_calendar.json?t=' + Date.now(), function (d) { egyCal = d; });
  }

  /* أداء المؤشرات لفترات (البند ٥) — محسوب من سلسلة المؤشر نفسه */
  function loadIndexPerf() {
    if (indexPerf) return Promise.resolve(indexPerf);
    return fetch(DATA_BASE + 'index_perf.json?t=' + Math.floor(Date.now() / 600000), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { indexPerf = d; return d; })
      .catch(function () { return null; });
  }
  function arDigits(x) { return String(x == null ? '' : x).replace(/[0-9]/g, function (dg) { return '٠١٢٣٤٥٦٧٨٩'[+dg]; }); }

  function openIndexSheet(name) {
    var key = name.indexOf('EGX33') === 0 ? 'EGX33' : name;
    loadIndexPerf().then(function (d) {
      var old = document.getElementById('idxsheet');
      if (old && old.parentNode) old.parentNode.removeChild(old);
      var wrap = el('div', 'ss-backdrop'); wrap.id = 'idxsheet';
      var card = el('div', 'ss-card');
      card.appendChild(el('div', 'ss-grab'));
      var closeBtn = el('button', 'ss-close', '×');
      closeBtn.type = 'button'; closeBtn.setAttribute('aria-label', 'إغلاق');
      closeBtn.addEventListener('click', function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); });
      card.appendChild(closeBtn);
      card.appendChild(el('h3', 'ss-title', 'مؤشر ' + name));
      var it = d && d.items && d.items[key];
      if (!it) {
        card.appendChild(el('p', 'tabnote', 'مفيش سلسلة تاريخية للمؤشر ده عندنا، فمش بنحسب أداء فترات — القيمة اللي في الشريط هي القيمة المنشورة من المصدر بس، ومش بنخترع أرقام.'));
      } else {
        var pr = el('div', 'stock-price');
        pr.appendChild(el('strong', null, fmtNum(it.last, 2)));
        card.appendChild(pr);
        card.appendChild(el('p', 'tabnote', 'آخر جلسة في السلسلة: ' + (it.last_date || '—')));
        var b = el('div', 'block meaning');
        b.appendChild(el('span', 'lbl', 'أداء المؤشر (محسوب)'));
        var f = el('div', 'co-facts');
        var pf = it.perf || {};
        var row = function (lbl, v) {
          var rw = el('div', 'co-fact');
          rw.appendChild(el('span', 'co-k', lbl));
          rw.appendChild(el('span', 'co-v', v == null ? '—' : ('\u2066' + (v > 0 ? '+' : '') + Number(v).toFixed(2) + '%\u2069')));
          f.appendChild(rw);
        };
        row('آخر شهر', pf.month);
        row('آخر ٣ شهور', pf.m3);
        row('من أول السنة', pf.ytd);
        row('آخر سنة', pf.year);
        b.appendChild(f);
        b.appendChild(el('p', 'src-note', (it.basis ? arDigits(it.basis) : '') + ' الأسعار من TradingView — قراءة ' + (it.at ? fmtAt(it.at) : '—') + '. الفترة اللي ملهاش جلسات كفاية بتطلع «—»، مش صفر.'));
        card.appendChild(b);
      }
      wrap.appendChild(card);
      wrap.addEventListener('click', function (ev) { if (ev.target === wrap && wrap.parentNode) wrap.parentNode.removeChild(wrap); });
      document.body.appendChild(wrap);
      requestAnimationFrame(function () { wrap.classList.add('in'); });
    });
  }

  /* الدعوم والمقاومات والوقف — محسوبة من نفس سلسلة الشموع (البند ٤) */
  function loadSupports() {
    if (supportsDoc) return Promise.resolve(supportsDoc);
    return fetch(DATA_BASE + 'supports.json?t=' + Math.floor(Date.now() / 600000), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { supportsDoc = d; return d; })
      .catch(function () { return null; });
  }
  function supOf(sym) {
    return (supportsDoc && supportsDoc.items && supportsDoc.items[sym]) || null;
  }

  function loadMarket() {
    if (marketDoc) return Promise.resolve(marketDoc);
    return fetch(DATA_BASE + 'market.json?t=' + Math.floor(Date.now() / 300000), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { marketDoc = d; try { checkAlerts(); } catch (e) {} return d; })
      .catch(function () { return null; });
  }
  function fundOf(sym) {
    var it = fundamentals && fundamentals.items && fundamentals.items[sym];
    if (!it || it.close == null) return null;
    return it;
  }
  function mkOf(sym) {
    var m = marketDoc && marketDoc.changes && marketDoc.changes[sym];
    return (m && m.close != null) ? m : null;
  }
  function chgTag(ch) {
    if (ch == null || isNaN(ch) || Math.abs(ch) <= 25) return null;
    return el('span', 'co-x', 'تغير استثنائي');
  }
  function pxLine(sym, cls) {
    var it = fundOf(sym), m = mkOf(sym);
    var close = (m && m.close != null) ? m.close : (it ? it.close : null);
    if (close == null) return null;
    var w = el('span', cls || 'co-px');
    w.appendChild(el('span', 'co-close', fmtNum(close, 2) + ' ج'));
    var ch = (m && m.chg != null) ? m.chg : (it ? it.change : null);
    if (ch != null && !isNaN(ch)) {
      w.appendChild(el('span', 'co-chg' + (ch < 0 ? ' down' : (ch > 0 ? ' up' : '')),
        '\u2066' + (ch > 0 ? '+' : '') + Number(ch).toFixed(2) + '%\u2069'));
      var tg = chgTag(ch);
      if (tg) w.appendChild(tg);
    }
    return w;
  }
  function marketTodayBlock() {
    if (!marketDoc || !marketDoc.counts) return null;
    var c = marketDoc.counts;
    var box = el('section', 'mt-box');
    var h = el('div', 'mt-head');
    h.appendChild(el('span', 'daily-dot'));
    h.appendChild(el('strong', null, 'السوق النهاردة'));
    h.appendChild(el('span', 'mt-sub', c.total + ' سهم'));
    box.appendChild(h);
    var row = el('div', 'mt-counts');
    [['صاعد', c.up, 'up'], ['هابط', c.down, 'down'], ['ثابت', c.flat, '']].forEach(function (x) {
      var b = el('div', 'mt-count');
      b.appendChild(el('span', 'mt-n' + (x[2] ? ' ' + x[2] : ''), String(x[1])));
      b.appendChild(el('span', 'mt-l', x[0]));
      row.appendChild(b);
    });
    box.appendChild(row);
    if (marketDoc.movers && marketDoc.movers.length) {
      box.appendChild(el('div', 'mt-h', 'أكثر حركة'));
      var mv = el('div', 'mt-mvlist');
      marketDoc.movers.forEach(function (m) {
        var b = el('button', 'mt-mvr');
        b.type = 'button';
        b.appendChild(el('span', 'mt-mvr-n', m.name || m.sym));
        b.appendChild(el('span', 'mt-mvr-p', fmtNum(m.close, 2) + ' ج'));
        b.appendChild(el('span', 'mt-mvr-c' + (m.change < 0 ? ' down' : ' up'), '\u2066' + (m.change > 0 ? '+' : '') + m.change + '%\u2069'));
        b.addEventListener('click', function () { openStockSheet(m.sym); });
        mv.appendChild(b);
      });
      box.appendChild(mv);
    }
    if (marketDoc.sectors && marketDoc.sectors.length) {
      box.appendChild(el('div', 'mt-h', 'القطاعات — متوسط تغير أسهم القطاع (بعد استبعاد التحركات الاستثنائية)'));
      var tb = el('div', 'mt-sec');
      marketDoc.sectors.forEach(function (s) {
        var r = el('div', 'mt-sec-r');
        r.appendChild(el('span', 'mt-sec-n', s.name));
        r.appendChild(el('span', 'mt-sec-c', s.count + ' سهم' + (s.excluded ? ' (استثناء ' + s.excluded + ')' : '')));
        if (s.change == null) {
          r.appendChild(el('span', 'mt-sec-v na', '—'));
        } else {
          r.appendChild(el('span', 'mt-sec-v' + (s.change < 0 ? ' down' : ' up'), '\u2066' + (s.change > 0 ? '+' : '') + s.change + '%\u2069'));
        }
        tb.appendChild(r);
      });
      box.appendChild(tb);
    }
    if (marketDoc.extraordinary && marketDoc.extraordinary.length) {
      var ex = el('div', 'mt-ex');
      ex.appendChild(el('span', 'mt-ex-h', 'تحركات استثنائية (ممكن تكون إجراء شركة مش حركة سوق):'));
      ex.appendChild(el('span', 'mt-ex-b', marketDoc.extraordinary.map(function (m) {
        return (m.name || m.sym) + ' ' + fmtNum(m.close, 2) + ' ج ' +
          '\u2066' + (m.change > 0 ? '+' : '') + m.change + '%\u2069';
      }).join(' · ')));
      box.appendChild(ex);
    }
    if (marketDoc.generated_at) box.appendChild(el('div', 'mt-foot', 'تحديث ' + fmtAt(marketDoc.generated_at)));
    return box;
  }

  function renderStocksTab() {
    hideNewsBlocks();
    top3El.hidden = false;
    renderTop3();
    feedEl.innerHTML = '';
    /* كروت أخبار البورصة — زي باقي التابات */
    var newsItems = currentItems();
    if (view === 'feed') {
      var seenAbove = shownAbove();
      newsItems = newsItems.filter(function (i) { return !hiddenAbove(i, seenAbove); });
      var _fseen = [];
      newsItems = newsItems.filter(function (i) {
        for (var _j = 0; _j < _fseen.length; _j++) { if (sameTitle(i.title, _fseen[_j], FEED_SAME_SIM)) return false; }
        _fseen.push(i.title); return true;
      });
    }
    if (newsItems.length) {
      var nfrag = document.createDocumentFragment();
      if (view === 'feed') nfrag.appendChild(feedSub('باقي الأخبار'));
      newsItems.forEach(function (i) { nfrag.appendChild(card(i, { showTab: false })); });
      feedEl.appendChild(nfrag);
      translateNode(feedEl);
    }
    /* (١/١ — طلب إيهاب) القسم السفلي (العنوان + البحث + النتايج) اتشال بالكامل.
       البحث بقى من المربع اللي فوق (المؤشرات) — بيفتح شيت فيه خانة بحث بس. */
    var lb = stocksListBox();
    lb.hidden = true;
    lb.innerHTML = '';
    var _skipLB = true;
    var head = el('div', 'tabhead');
    head.appendChild(el('strong', null, 'البورصة المصرية'));
    head.appendChild(el('span', 'tabhead-sub', (stocksList ? stocksList.length : '…') + (isEN() ? ' listed companies' : ' شركة مدرجة')));
    lb.appendChild(head);
    var oldIdx = document.querySelector('#main > .idx-row');
    if (oldIdx && oldIdx.parentNode) oldIdx.parentNode.removeChild(oldIdx);
    var oldMt = document.querySelector('#main > .mt-box');
    if (oldMt && oldMt.parentNode) oldMt.parentNode.removeChild(oldMt);
    /* «السوق النهاردة» اتشال بالكامل (طلب إيهاب ٢١/١٢ ٥:٥٣م): التاب يبدأ بالمؤشرات على طول */
    if (!marketDoc) loadMarket().then(function () { if (activeTab === 'stocks') render(); });
    if (!fundamentals) loadFundamentals().then(function () { if (activeTab === 'stocks') render(); });
    var irow = indexRow(function () { openStockSearch(); });
    /* (١/١ — طلب إيهاب) سطر آخر تحديث في التاب: الأرقام والسوق */
    var _upd = el('p', 'tabnote');
    _upd.textContent = 'آخر تحديث: الأرقام ' + (NUMS_AT ? clock(NUMS_AT) : '—') +
      ((marketDoc && marketDoc.generated_at) ? ' · حركة السوق ' + clock(marketDoc.generated_at) : '');
    if (irow) irow.parentNode && irow.parentNode.insertBefore(_upd, irow.nextSibling);
    if (irow) {
      var mn0 = document.getElementById('main');
      var dg0 = document.getElementById('digest-card');
      if (mn0) mn0.insertBefore(irow, dg0 || mn0.firstChild);
    }
    lb.appendChild(el('p', 'tabnote', 'دوس على أي شركة تفتح كارت الشركة، و«متابعة» تثبّتها عندك.'));

    var box = el('div', 'co-search');
    var inp = document.createElement('input');
    inp.type = 'search'; inp.className = 'sp-input'; inp.dir = 'rtl';
    inp.placeholder = isEN() ? 'Search by name or ticker…' : 'دوّر بالاسم أو بالرمز…';
    inp.value = coQuery;
    box.appendChild(inp);
    lb.appendChild(box);

    var list = el('div', 'co-list');
    lb.appendChild(list);
    var moreBox = el('div', 'co-more');
    lb.appendChild(moreBox);

    function paint() {
      list.innerHTML = ''; moreBox.innerHTML = '';
      if (!stocksList) { list.appendChild(el('p', 'tabnote', 'بنجيب قايمة الأسهم…')); return; }
      var q = coQuery.trim().toLowerCase();
      if (!q) {   /* (طلب إيهاب ١/١) مفيش قايمة أسهم ظاهرة غير لما هو يطلبها */
        list.appendChild(el('p', 'tabnote', 'اكتب اسم السهم أو رمزه، وهيظهر لك هو بس ببياناته.'));
        return;
      }
      var rows = stocksList.filter(function (x) {
        if (!q) return true;
        return (x.name_ar || '').toLowerCase().indexOf(q) !== -1 ||
               (x.name_en || '').toLowerCase().indexOf(q) !== -1 ||
               (x.sym || '').toLowerCase().indexOf(q) !== -1;
      });
      rows.slice(0, coLimit).forEach(function (x) {
        var row = el('div', 'co-row');
        var info = el('button', 'co-open');
        info.type = 'button';
        var nm = el('span', 'co-name', isEN() ? (x.name_en || x.sym) : (x.name_ar || x.name_en || x.sym));
        info.appendChild(nm);
        info.appendChild(el('span', 'co-sym', x.sym));
        var pl = pxLine(x.sym);
        if (pl) info.appendChild(pl);
        info.addEventListener('click', function () { openStockSheet(x.sym); });
        row.appendChild(info);
        var on = follow.indexOf(x.sym) !== -1;
        var f = el('button', 'co-follow' + (on ? ' on' : ''), tr(on ? 'متابع ✓' : 'متابعة'));
        f.type = 'button';
        f.setAttribute('aria-label', (on ? 'إلغاء متابعة ' : 'متابعة ') + (x.name_ar || x.sym));
        f.addEventListener('click', function (ev) { ev.stopPropagation(); toggleFollow(x.sym); paint(); });
        row.appendChild(f);
        list.appendChild(row);
      });
      if (!rows.length) list.appendChild(el('p', 'tabnote', 'مفيش شركة بالاسم ده.'));
      if (rows.length > coLimit) {
        var b = el('button', 'co-more-btn', (isEN() ? 'Show remaining companies (' : 'شوف باقي الشركات (') + (rows.length - coLimit) + ')');
        b.type = 'button';
        b.addEventListener('click', function () { coLimit += 40; paint(); });
        moreBox.appendChild(b);
      }
    }
    inp.addEventListener('input', function () { coQuery = inp.value; coLimit = 20; paint(); });
    paint();
    loadStocksList().then(paint);
    /* زرار «أخبار أقدم» للتاب */
    var mw = document.getElementById('more-wrap');
    var mbtn = document.getElementById('more');
    if (mw && mbtn) {
      mw.hidden = false;
      mbtn.textContent = 'أخبار أقدم';
      if (archive) {
        var nOld = archive.filter(function (i) { return i.tab === 'stocks'; }).length;
        mw.hidden = nOld === 0;
        if (nOld) mbtn.textContent = 'أخبار أقدم (' + nOld + ')';
      }
    }
    markSeen();
  }

  function openStockSearch() {
    var old = document.getElementById('stocksheet2');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var wrap = el('div', 'ss-backdrop'); wrap.id = 'stocksheet2';
    var card = el('div', 'ss-card');
    card.appendChild(el('div', 'ss-grab'));
    var closeBtn = el('button', 'ss-close', '×');
    closeBtn.type = 'button'; closeBtn.setAttribute('aria-label', 'إغلاق');
    card.appendChild(closeBtn);
    card.appendChild(el('h3', 'ss-title', 'الأسهم'));
    card.appendChild(el('div', 'ss-meta', 'دوّر على سهم بالعربي أو بالرمز، ودوس «تابع» يتحفظ على جهازك'));
    var inp = document.createElement('input');
    inp.type = 'search';
    inp.className = 'sp-input';
    inp.placeholder = 'دوّر على سهم بالعربي أو بالرمز…';
    inp.setAttribute('dir', 'rtl');
    card.appendChild(inp);
    var listBox = el('div', 'sp-list');
    card.appendChild(listBox);

    function paint() {
      listBox.innerHTML = '';
      if (!stocksList) { listBox.appendChild(el('p', 'sp-hint', 'بنجيب قايمة الأسهم…')); return; }
      var q = inp.value.trim().toLowerCase();
      if (!q) {   /* مفيش قايمة قبل البحث */
        listBox.appendChild(el('p', 'sp-hint', 'دوّر على السهم اللي عايزه بالاسم أو الرمز.'));
        return;
      }
      var rows = stocksList.filter(function (s) {
        if (!q) return true;
        return (s.name_ar || '').toLowerCase().indexOf(q) !== -1 ||
               (s.name_en || '').toLowerCase().indexOf(q) !== -1 ||
               (s.sym || '').toLowerCase().indexOf(q) !== -1;
      }).slice(0, q ? 60 : 25);
      rows.forEach(function (s) {
        var row = el('div', 'sp-row');
        var info = el('button', 'sp-info');
        info.type = 'button';
        info.appendChild(el('span', 'sp-name', s.name_ar || s.name_en || s.sym));
        info.appendChild(el('span', 'sp-sym', s.sym));
        var spl = pxLine(s.sym);
        if (spl) info.appendChild(spl);
        info.addEventListener('click', function () { close(); openStockSheet(s.sym); });
        row.appendChild(info);
        var on = follow.indexOf(s.sym) !== -1;
        var f = el('button', 'sp-follow' + (on ? ' on' : ''), on ? 'متابع' : 'تابع');
        f.type = 'button';
        f.addEventListener('click', function () { toggleFollow(s.sym); paint(); });
        row.appendChild(f);
        listBox.appendChild(row);
      });
      if (!rows.length) listBox.appendChild(el('p', 'sp-hint', 'مفيش سهم بالاسم ده.'));
    }
    inp.addEventListener('input', paint);
    paint();
    wrap.appendChild(card);
    document.body.appendChild(wrap);
    requestAnimationFrame(function () { wrap.classList.add('in'); });
    loadStocksList().then(function () { paint(); });
    function close() {
      wrap.classList.remove('in');
      setTimeout(function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); }, 220);
    }
    closeBtn.addEventListener('click', close);
    wrap.addEventListener('click', function (ev) { if (ev.target === wrap) close(); });
  }

  function stocksTiles() {
    var picks = [
      { label: 'EGX30', name: 'EGX30' },
      { label: 'EGX70', name: 'EGX70' },
      { label: 'EGX100', name: 'EGX100' },
      { label: 'EGX33 الشريعة', name: 'الشريعة EGX33' }
    ];
    var row = el('div', 'markets-row four stocks-row');
    var found = 0;
    picks.forEach(function (p) {
      var hit = findNum(p.label);
      if (!hit) return;
      found++;
      var t = el('div', 'tile');
      t.appendChild(el('span', 'lbl', p.name));
      var raw = String(hit.it.value);
      var mm = /\(([+-][\d.]+%)\)/.exec(raw);
      t.appendChild(el('span', 'val', raw.split(' ')[0]));
      if (mm) {
        var chgEl = el('span', 'sub', mm[1]);
        chgEl.setAttribute('dir', 'ltr');
        t.appendChild(chgEl);
      }
      t.appendChild(el('span', 'sub', hit.it.short || ''));
      t.addEventListener('click', function () { openNumSheet(hit.gi, hit.ii); });
      row.appendChild(t);
    });
    if (!found) return null;
    return row;
  }

  function findNum(label) {
    for (var gi = 0; gi < numGroups.length; gi++) {
      var items = numGroups[gi].items;
      for (var ii = 0; ii < items.length; ii++) {
        if (items[ii].label === label) return { gi: gi, ii: ii, it: items[ii] };
      }
    }
    return null;
  }

  function renderMarkets() {
    marketsEl.innerHTML = '';
    if (view !== 'feed' || activeTab !== 'markets') { marketsEl.hidden = true; return; }
    if (!numGroups.length) { marketsEl.hidden = true; return; }

    var picks = [
      { label: 'EGX30', name: 'EGX30' },
      { label: 'EGX70', name: 'EGX70' },
      { label: 'EGX100', name: 'EGX100' },
      { label: 'EGX33 الشريعة', name: 'الشريعة EGX33' }
    ];
    var row = el('div', 'markets-row four stocks-row');
    var found = 0;
    picks.forEach(function (p) {
      var hit = findNum(p.label);
      if (!hit) return;
      found++;
      var t = el('div', 'tile');
      t.appendChild(el('span', 'lbl', p.name));
      var raw = String(hit.it.value);
      var mm = /\(([+-][\d.]+%)\)/.exec(raw);
      t.appendChild(el('span', 'val', raw.split(' ')[0]));
      if (mm) {
        var chgEl = el('span', 'sub', mm[1]);
        chgEl.setAttribute('dir', 'ltr');
        t.appendChild(chgEl);
      }
      t.appendChild(el('span', 'sub', hit.it.short || ''));
      t.addEventListener('click', function () { openNumSheet(hit.gi, hit.ii); });
      row.appendChild(t);
    });
    if (!found) return null;
    return row;
  }

  function findNum(label) {
    for (var gi = 0; gi < numGroups.length; gi++) {
      var items = numGroups[gi].items;
      for (var ii = 0; ii < items.length; ii++) {
        if (items[ii].label === label) return { gi: gi, ii: ii, it: items[ii] };
      }
    }
    return null;
  }

  function renderMarkets() {
    marketsEl.innerHTML = '';
    if (view !== 'feed' || activeTab !== 'markets') { marketsEl.hidden = true; return; }
    if (!numGroups.length) { marketsEl.hidden = true; return; }

    var picks = [
      { label: 'الأونصة (عالمي)', name: 'الذهب عالميًا' },
      { label: 'الدولار', name: 'الدولار' },
      { label: 'ذهب عيار 21', name: 'الذهب عيار 21' }
    ];
    var row = el('div', 'markets-row three');
    var found = 0;
    picks.forEach(function (p) {
      var hit = findNum(p.label);
      if (!hit) return;
      found++;
      var it = hit.it;
      var t = el('div', 'tile');
      var _nm = p.name;
      if (p.label === 'الدولار' && it.buy != null && it.sell != null) _nm = 'الدولار — بنك';
      t.appendChild(el('span', 'lbl', _nm));
      if (it.buy != null && it.sell != null) {
        var v1 = el('span', 'val', it.buy + ' ج'); v1.appendChild(priceDot(NUMS_AT)); t.appendChild(v1);
        t.appendChild(el('span', 'sub', 'شراء ' + it.buy + ' · بيع ' + it.sell));
      } else {
        var v2 = el('span', 'val', it.value); v2.appendChild(priceDot(NUMS_AT)); t.appendChild(v2);
        t.appendChild(el('span', 'sub', 'الأونصة العالمية · ' + it.at));
      }
      t.addEventListener('click', function () { openNumSheet(hit.gi, hit.ii); });
      row.appendChild(t);
    });
    if (!found) { marketsEl.hidden = true; return; }
    marketsEl.appendChild(row);
    marketsEl.hidden = false;
  }

  function currentItems() {
    if (!data || !data.items) return [];
    if (view === 'saved') return saved;
    if (view === 'search' && query) {
      var q = query.trim().toLowerCase();
      var pool = data.items.slice();
      if (archive && archive.length) {
        var have = {};
        pool.forEach(function (i) { have[i.url] = 1; });
        archive.forEach(function (i) { if (!have[i.url]) pool.push(i); });
      }
      var have = {};
      pool.forEach(function (i) { have[i.url] = 1; });
      saved.forEach(function (i) { if (!have[i.url]) pool.push(i); });
      var hits = pool.filter(function (i) {
        return (i.title + ' ' + (i.summary || '') + ' ' + (i.khulasa || '') + ' ' + (i.dalala || '') + ' ' + i.source).toLowerCase().indexOf(q) !== -1;
      });
      hits.sort(function (a, b) { return (b.published || '').localeCompare(a.published || ''); });
      return hits;
    }
    var base = data.items.filter(function (i) { return i.tab === activeTab; });
    if (activeTab === 'stocks' && followFilter) {
      var st = stockBySym(followFilter);
      var needle = st ? st.name_ar : followFilter;
      base = base.filter(function (i) {
        var hay = (i.title + ' ' + (i.summary || '') + ' ' + (i.khulasa || '')).toLowerCase();
        return hay.indexOf(needle.toLowerCase()) !== -1 || hay.indexOf(followFilter.toLowerCase()) !== -1;
      });
    }
    return base;
  }


  function resetArchive() {
    archShown = 0;
    var w = document.getElementById('more-wrap');
    if (w) w.hidden = true;
  }

  var archiveLoading = false, archiveP = null, archiveOffline = false, archiveFailAt = 0;

  // حالة زرار «أخبار أقدم»: تحميل / محتاج نت
  function paintMoreState() {
    var wrap = document.getElementById('more-wrap');
    var btn = document.getElementById('more');
    if (!btn || !wrap) return;
    var note = document.getElementById('more-note');
    if (!note) {
      note = el('p', 'tabnote', '');
      note.id = 'more-note';
      note.hidden = true;
      wrap.appendChild(note);
    }
    if (archiveLoading) {
      btn.disabled = true;
      btn.textContent = 'بيتحمّل…';
    } else {
      btn.disabled = false;
      if (archive) {
        var n = archive.filter(function (i) { return i.tab === activeTab; }).length;
        btn.textContent = n ? 'أخبار أقدم (' + Math.max(0, n - archShown) + ')' : 'أخبار أقدم';
      } else if (btn.textContent === 'بيتحمّل…' || !btn.textContent) {
        btn.textContent = 'أخبار أقدم';
      }
    }
    if (archiveOffline && !archive) {
      note.textContent = 'محتاج نت عشان نحمّل الأخبار الأقدم. اتأكد من الاتصال وجرب تاني.';
      note.hidden = false;
      wrap.hidden = false;
    } else {
      note.hidden = true;
      note.textContent = '';
    }
  }

  function loadArchive() {
    if (archive) return Promise.resolve(archive);
    if (archiveP) return archiveP;
    if (archiveOffline && (Date.now() - archiveFailAt) < 15000) return Promise.resolve([]);
    archiveLoading = true; paintMoreState();
    archiveP = fetch(DATA_BASE + 'archive.json?t=' + Date.now(), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { fixTitles(d); archive = (d && d.items) || []; archiveOffline = false; return archive; })
      .catch(function () { archive = null; archiveOffline = true; archiveFailAt = Date.now(); return []; })
      .then(function (x) {
        archiveLoading = false; archiveP = null;
        paintMoreState();
        if (view === 'feed' || view === 'search') render();
        return x;
      });
    return archiveP;
  }

  function showMore() {
    var wrap = document.getElementById('more-wrap');
    var btn = document.getElementById('more');
    if (!wrap || !btn) return;
    loadArchive().then(function (list) {
      var mine = list.filter(function (i) { return i.tab === activeTab; });
      var slice = mine.slice(archShown, archShown + ARCH_PAGE);
      if (!slice.length) {
        if (archiveOffline) { paintMoreState(); return; }
        wrap.hidden = true; return;
      }
      var frag = document.createDocumentFragment();
      slice.forEach(function (i) { frag.appendChild(card(i, { showTab: false, fromArchive: true })); });
      feedEl.appendChild(frag);
      archShown += slice.length;
      wrap.hidden = archShown >= mine.length;
      btn.textContent = 'أخبار أقدم (' + (mine.length - archShown) + ')';
    });
  }



  function arDate(iso) {
    var d = new Date(iso);
    if (isNaN(d.getTime())) return '';
    if (isEN()) {
      try {
        return d.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' });
      } catch (e) {}
    }
    return AR_DAYS[d.getDay()] + ' ' + d.getDate() + ' ' + AR_MONTHS[d.getMonth()];
  }



  /* ===== صفحة ملخص أمس ===== */
  function openYesterday() {
    var old = document.getElementById('ypage');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var wrap = el('div', 'ypage'); wrap.id = 'ypage';
    var head = el('div', 'ypage-head');
    var back = el('button', 'ypage-back', '→');
    back.type = 'button';
    back.setAttribute('aria-label', 'رجوع');
    back.addEventListener('click', closeYesterday);
    head.appendChild(back);
    head.appendChild(el('h2', 'ypage-title', 'ملخص أمس — ' + (BRK_TAB_AR[activeTab] || '')));
    wrap.appendChild(head);

    var body = el('div', 'ypage-body');

    var hs = [];
    if (highlights) {
      if (highlights.by_tab && highlights.by_tab[activeTab]) hs = highlights.by_tab[activeTab];
      else hs = (highlights.items || []).filter(function (h) { return h.tab === activeTab; });
    }
    if (hs.length) {
      body.appendChild(el('h3', 'ypage-sub', 'أهم الأسبوع — ' + (BRK_TAB_AR[activeTab] || '')));
      var rail = el('div', 'drail');
      hs.slice(0, 12).forEach(function (h) {
        var c = { title: h.title, khulasa: h.khulasa, dalala: h.dalala, day: dayLabel(h.published), url: h.url, source: h.source, published: h.published };
        var art = el('article', 'dcard');
        var top = el('div', 'dcard-top');
        top.appendChild(el('span', 'dchip' + (c.day === 'النهاردة' ? '' : ' old'), c.day || ''));
        if (c.source) top.appendChild(el('span', 'dsrc', srcTime(c.source, c.published)));
        art.appendChild(top);
        var t = el('h3', 'dtitle');
        if (c.url) {
          var a = el('a'); a.href = c.url; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.textContent = c.title;
          t.appendChild(a);
        } else { t.textContent = c.title; }
        art.appendChild(t);
        art.appendChild(explainPill(c));
        if (art.firstElementChild && !art.querySelector('.dbody')) {
          var db = el('div', 'dbody');
          while (art.firstElementChild && art.firstElementChild !== art.lastElementChild) {
            db.appendChild(art.firstElementChild);
          }
          art.insertBefore(db, art.firstElementChild);
        }
        rail.appendChild(art);
      });
      body.appendChild(rail);
    }

    var dgItems = [];
    if (digest) {
      if (digest.by_tab && digest.by_tab[activeTab]) dgItems = digest.by_tab[activeTab];
      else dgItems = (digest.items || []).filter(function (i) { return i.tab === activeTab; });
    }
    if (dgItems.length) {
      body.appendChild(el('h3', 'ypage-sub', (dgItems[0] && dgItems[0].label) ? dgItems[0].label : ('أخبار أمس — ' + arDate(digest.date + 'T12:00:00'))));
      body.appendChild(el('p', 'ypage-note', 'الترتيب: أهمية المصدر + إن كان عاجل + حداثة الخبر'));
      var ol = el('ol', 'dg-list ypage-list');
      dgItems.forEach(function (it, i) {
        var li = document.createElement('li');
        li.appendChild(el('span', 'dg-n', String(i + 1)));
        var body = el('div', 'dg-body');
        var a = el('a', 'dg-h', it.title);
        a.href = it.url; a.target = '_blank'; a.rel = 'noopener noreferrer';
        body.appendChild(a);
        var metaRow = el('div', 'dg-meta');
        metaRow.appendChild(el('span', 'dg-s', srcTime(it.source, it.published)));
        body.appendChild(metaRow);
        li.appendChild(body);
        li.appendChild(explainPill(it));   // نفس زر الكتاب على حرف الكارت زي باقي الكروت
        ol.appendChild(li);
      });
      body.appendChild(ol);
    } else {
      body.appendChild(el('p', 'ypage-note', 'مفيش أخبار مسجلة من أمس في التاب ده لحد دلوقتي.'));
    }
    wrap.appendChild(body);
    var bar = el('div', 'ypage-bar');
    var backBtn = el('button', 'ypage-cta', 'رجوع');
    backBtn.type = 'button';
    backBtn.addEventListener('click', function () {
      wrap.style.opacity = '0';
      setTimeout(function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); }, 180);
    });
    bar.appendChild(backBtn);
    wrap.appendChild(bar);
    document.body.appendChild(wrap);
    document.body.classList.add('no-scroll');
    requestAnimationFrame(function () { wrap.classList.add('in'); });
  }

  function closeYesterday() {
    var w = document.getElementById('ypage');
    if (!w) return;
    w.classList.remove('in');
    document.body.classList.remove('no-scroll');
    setTimeout(function () { if (w.parentNode) w.parentNode.removeChild(w); }, 200);
  }

  /* ===== bottom sheet لأي خبر ===== */
  function explainPill(it) {
    var b = el('button', 'tool book-tool', '');
    b.type = 'button';
    b.setAttribute('aria-label', 'نفهم إيه — الشرح');
    b.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 6.5C10.5 5 8.5 4.4 5.5 4.4c-.6 0-1 .4-1 1v11.2c0 .6.4 1 1 1 3 0 5 .6 6.5 2.1 1.5-1.5 3.5-2.1 6.5-2.1.6 0 1-.4 1-1V5.4c0-.6-.4-1-1-1-3 0-5 .6-6.5 2.1Z" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/><path d="M12 6.5v13.2" fill="none" stroke="currentColor" stroke-width="1.7"/></svg>';
    b.addEventListener('click', function (ev) { ev.stopPropagation(); openStorySheet(it); });
    return b;
  }

  function fillExplain(it) {
    if (!it || (it.khulasa && it.dalala)) return it;
    var pool = [];
    try { if (data && data.digest) { Object.keys(data.digest).forEach(function (k) { pool.push(data.digest[k]); }); } } catch (e) {}
    try { if (digest && digest.items) pool = pool.concat(digest.items); } catch (e) {}
    for (var i = 0; i < pool.length; i++) {
      var c = pool[i];
      if (c && c.url === it.url) {
        if (!it.khulasa && c.khulasa) it.khulasa = c.khulasa;
        if (!it.dalala && c.dalala) it.dalala = c.dalala;
        break;
      }
    }
    return it;
  }

  function openStorySheet(it) {
    it = fillExplain(it) || it;
    var old = document.getElementById('storysheet');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var wrap = el('div', 'ss-backdrop'); wrap.id = 'storysheet';
    var card = el('div', 'ss-card');
    var grab = el('div', 'ss-grab');
    card.appendChild(grab);
    var closeBtn = el('button', 'ss-close', '×');
    closeBtn.type = 'button';
    closeBtn.setAttribute('aria-label', 'إغلاق');
    card.appendChild(closeBtn);
    var h = el('h3', 'ss-title', it.title);
    card.appendChild(h);
    var meta = el('div', 'ss-meta', srcTimeRel(it.source, it.published));
    card.appendChild(meta);
    if (it.details) {
      var bd = el('div', 'block details');
      bd.appendChild(el('span', 'lbl', 'التفاصيل'));
      var dp = el('p', null, it.details);
      bd.appendChild(dp);
      card.appendChild(bd);
    } else if (it.background) {
      /* (٣١/١٢) مفيش متن من المصدر → «خلفية» معرفة عامة عن الموضوع، مش بلوك فاضي ومش إحالة */
      var bb = el('div', 'block background');
      var bl = el('span', 'lbl', 'خلفية'); bl.style.color = 'var(--muted)'; bb.appendChild(bl);
      bb.appendChild(el('p', null, it.background));
      if (it.background_source) {
        var bs = el('span', null, 'المصدر: ' + it.background_source);
        bs.style.cssText = 'display:block;margin-top:4px;font-size:.68rem;color:var(--muted)';
        bb.appendChild(bs);
      }
      card.appendChild(bb);
    }
    if (it.khulasa) {
      var b1 = el('div', 'block explain');
      b1.appendChild(el('span', 'lbl', 'نفهم إيه'));
      b1.appendChild(el('p', null, it.khulasa));
      card.appendChild(b1);
    }
    if (it.dalala) {
      var b2 = el('div', 'block meaning');
      b2.appendChild(el('span', 'lbl', 'الدلالة ليك'));
      b2.appendChild(el('p', null, it.dalala));
      card.appendChild(b2);
    }
    // شيت الكتاب: بلوكين بس — «نفهم إيه» و«الدلالة ليك» + لينك الخبر الكامل
    if (!it.khulasa && !it.dalala) {
      var miss = el('div', 'block explain');
      miss.appendChild(el('span', 'lbl', 'نفهم إيه'));
      miss.appendChild(el('p', null, 'الشرح بيتجهز للخبر ده، وهتلاقيه هنا أول ما يخلص.'));
      card.appendChild(miss);
    }
    if (it.url) {
      var open = el('a', 'ss-open', 'فتح الخبر عند المصدر ↗');
      open.href = it.url; open.target = '_blank'; open.rel = 'noopener noreferrer';
      card.appendChild(open);
    }
    wrap.appendChild(card);
    document.body.appendChild(wrap);
    requestAnimationFrame(function () { wrap.classList.add('in'); });

    function close() {
      wrap.classList.remove('in');
      setTimeout(function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); }, 220);
    }
    closeBtn.addEventListener('click', close);
    wrap.addEventListener('click', function (ev) { if (ev.target === wrap) close(); });

    var startY = null;
    card.addEventListener('touchstart', function (ev) { startY = ev.touches[0].clientY; }, { passive: true });
    card.addEventListener('touchmove', function (ev) {
      if (startY == null) return;
      var dy = ev.touches[0].clientY - startY;
      if (dy > 0) card.style.transform = 'translateY(' + dy + 'px)';
    }, { passive: true });
    card.addEventListener('touchend', function () {
      var m = /translateY\(([0-9.]+)px\)/.exec(card.style.transform || '');
      var dy = m ? parseFloat(m[1]) : 0;
      card.style.transform = '';
      if (dy > 90) close();
      startY = null;
    });
  }

  /* ===== ملخص الصبح ===== */
  function renderDigest() {
    if (!digest || !digest.items || !digest.items.length) return;
    var det = document.createElement('details');
    det.className = 'digest';
    var sm = document.createElement('summary');
    var t = el('span', 'dg-title', 'ملخص أمس — أهم 5 أخبار');
    sm.appendChild(t);
    sm.appendChild(el('span', 'dg-date', arDate(digest.date + 'T12:00:00')));
    det.appendChild(sm);
    var idx = 0;
    function mkItem(it) {
      idx++;
      var li = document.createElement('li');
      li.appendChild(el('span', 'dg-n', String(idx) + '.'));
      var head = el('div', 'dg-line');
      var a = el('a', 'dg-h', it.title);
      a.href = it.url; a.target = '_blank'; a.rel = 'noopener noreferrer';
      head.appendChild(a);
      var info = el('button', 'dg-info', 'ℹ');
      info.type = 'button';
      info.setAttribute('aria-label', 'تفاصيل الخبر');
      info.addEventListener('click', function (ev) { ev.stopPropagation(); openStorySheet(it); });
      head.appendChild(info);
      li.appendChild(head);
      li.appendChild(el('span', 'dg-s', srcTime(it.source, it.published)));
      return li;
    }
    var top = digest.items.slice(0, 5);
    var rest = digest.items.slice(5);
    var ol = el('ol', 'dg-list');
    top.forEach(function (it) { ol.appendChild(mkItem(it)); });
    det.appendChild(ol);
    if (rest.length) {
      var more = el('div', 'dg-scroll');
      var ol2 = el('ol', 'dg-list dg-list-more');
      ol2.start = 6;
      rest.forEach(function (it) { ol2.appendChild(mkItem(it)); });
      more.appendChild(ol2);
      det.appendChild(more);
      det.appendChild(el('div', 'dg-fade'));
    }
    feedEl.appendChild(det);
  }

  /* ===== البورصة: متابعة الأسهم ===== */
  function loadStocksList() {
    if (stocksList) return Promise.resolve(stocksList);
    return fetch(STOCKS_URL + '?t=' + Date.now(), { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        stocksList = ((d && d.items) || []).filter(function (x) { return x && x.sym; });
        return stocksList;
      })
      .catch(function () { return []; });
  }

  function stockBySym(sym) {
    if (!stocksList) return null;
    for (var i = 0; i < stocksList.length; i++) { if (stocksList[i].sym === sym) return stocksList[i]; }
    return null;
  }

  function toggleFollow(sym) {
    var i = follow.indexOf(sym);
    if (i === -1) follow.push(sym); else follow.splice(i, 1);
    writeJSON(K_FOLLOW, follow);
    if (followFilter === sym && follow.indexOf(sym) === -1) followFilter = null;
    render();
  }

  var AR_MON = { jan: 'يناير', feb: 'فبراير', mar: 'مارس', apr: 'أبريل', may: 'مايو', jun: 'يونيو',
                 jul: 'يوليو', aug: 'أغسطس', sep: 'سبتمبر', oct: 'أكتوبر', nov: 'نوفمبر', dec: 'ديسمبر' };
  function arDiscDate(d) {
    var m = /^(\d{1,2})-([A-Za-z]{3})-(\d{4})$/.exec((d || '').trim());
    if (!m) return d || '';
    var mon = AR_MON[m[2].toLowerCase()] || m[2];
    return m[1] + ' ' + mon + ' ' + m[3];
  }
  var companyDoc = null, COMPANY_URL = 'company.json';
  var profileDoc = null, PROFILE_URL = 'companies_profile.json';
  var irDoc = null, IR_URL = 'ir.json';
  function loadIr() {
    if (irDoc) return Promise.resolve(irDoc);
    return fetch(IR_URL + '?t=' + Math.floor(Date.now() / 86400000), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { irDoc = d; return d; })
      .catch(function () { return null; });
  }
  var activityDoc = null, ACTIVITY_URL = 'activity.json';
  function loadActivity() {
    if (activityDoc) return Promise.resolve(activityDoc);
    return fetch(ACTIVITY_URL + '?t=' + Math.floor(Date.now() / 86400000), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { activityDoc = d; return d; })
      .catch(function () { return null; });
  }
  var indicesDoc = null, INDICES_URL = 'indices.json';
  function loadIndices() {
    if (indicesDoc) return Promise.resolve(indicesDoc);
    return fetch(INDICES_URL + '?t=' + Math.floor(Date.now() / 86400000), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { indicesDoc = d; return d; })
      .catch(function () { return null; });
  }
  function loadProfile() {
    if (profileDoc) return Promise.resolve(profileDoc);
    return fetch(PROFILE_URL + '?t=' + Math.floor(Date.now() / 86400000), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { profileDoc = d; return d; })
      .catch(function () { return null; });
  }
  function loadCompany() {
    if (companyDoc) return Promise.resolve(companyDoc);
    return fetch(COMPANY_URL + '?t=' + Math.floor(Date.now() / 3600000), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { companyDoc = d; return d; })
      .catch(function () { return null; });
  }
  function loadFundamentals() {
    if (fundamentals) return Promise.resolve(fundamentals);
    return fetch(FUND_URL + '?t=' + Math.floor(Date.now() / 600000), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { fundamentals = d; return d; })
      .catch(function () { return null; });
  }

  function fmtBig(n) {
    if (n == null || isNaN(n)) return null;
    if (n >= 1e9) return (n / 1e9).toFixed(2).replace(/\.00$/, '') + ' مليار';
    if (n >= 1e6) return (n / 1e6).toFixed(1).replace(/\.0$/, '') + ' مليون';
    if (n >= 1e3) return Math.round(n / 1e3) + ' ألف';
    return String(Math.round(n));
  }
  function fmtNum(n, dec) {
    if (n == null || isNaN(n)) return null;
    return Number(n).toLocaleString('en-US', { minimumFractionDigits: dec || 0, maximumFractionDigits: dec || 0 });
  }

  /* ===== الشارت: ملف لكل سهم في charts/SYM.json (شموع يومية من نفس مصدر الأسعار) ===== */
  var chartCache = {};
  function loadChart(sym) {
    if (chartCache[sym]) return Promise.resolve(chartCache[sym]);
    return fetch(DATA_BASE + 'charts/' + sym + '.json?t=' + Math.floor(Date.now() / 3600000), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { chartCache[sym] = d; return d; })
      .catch(function () { return null; });
  }
  var eventsCache = {};
  function loadEvents(sym) {
    if (eventsCache[sym]) return Promise.resolve(eventsCache[sym]);
    return fetch('events/' + sym + '.json?t=' + Math.floor(Date.now() / 86400000), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { eventsCache[sym] = d; return d; })
      .catch(function () { return null; });
  }
  /* عائد التوزيع وعدد الصفقات من مباشر (TradingView مش بينشرهم لـEGX) */
  function loadExtras() {
    if (extrasDoc) return Promise.resolve(extrasDoc);
    return loadWithBackoff('extras', 'extras.json?t=' + Date.now(), function (d) { extrasDoc = d; });
  }
  function extraOf(sym) {
    return (extrasDoc && extrasDoc.items && extrasDoc.items[sym]) || null;
  }
  /* عمر قراءة الحقلين (عائد التوزيع وعدد الصفقات): الرقم بيبان بتاريخه عشان ما يبقاش قديم شكله طازة */
  function extraAge(iso) {
    if (!iso) return '';
    try {
      var d = new Date(iso);
      if (isNaN(d.getTime())) return '';
      var mins = Math.round((Date.now() - d.getTime()) / 60000);
      if (mins < 0) mins = 0;
      if (mins < 60) return 'آخر تحديث ' + arDigits((d.getHours() < 10 ? '0' : '') + d.getHours() + ':' + (d.getMinutes() < 10 ? '0' : '') + d.getMinutes());
      var hrs = Math.round(mins / 60);
      if (hrs < 24) return 'آخر تحديث ' + arDigits(hrs) + ' ساعة';
      var days = Math.round(hrs / 24);
      return 'آخر تحديث ' + arDigits((d.getDate() < 10 ? '0' : '') + d.getDate()) + '/' + arDigits((d.getMonth() + 1 < 10 ? '0' : '') + (d.getMonth() + 1));
    } catch (e) { return ''; }
  }

  /* أحداث الشركات القادمة من تقويم FoudaLens (مبني على إفصاحات البورصة) */
  function loadCorpActions() {
    if (corpActions) return Promise.resolve(corpActions);
    return loadWithBackoff('corpActions', 'corporate_actions.json?t=' + Date.now(), function (d) { corpActions = d; });
  }
  function corpHorizon(days) {
    var lim = new Date(Date.now() + (days || 120) * 86400000);
    return lim.toISOString().slice(0, 10);
  }
  function upcomingOf(sym) {
    var up = (corpActions && corpActions.upcoming) || [];
    var lim = corpHorizon(120);
    return up.filter(function (x) { return x.sym === sym && x.date <= lim; });
  }

  function eventsBlock(sym) {
    var box = el('div', 'block events-block');
    box.appendChild(el('span', 'lbl', 'أحداث الشركات'));
    var host = el('div', 'ev-host');
    box.appendChild(host);
    Promise.all([loadEvents(sym), loadCorpActions()]).then(function (res) {
      var d = res[0];
      host.innerHTML = '';
      /* «قادم» فوق السجل التاريخي — من تقويم الأحداث المنشور */
      host.appendChild(el('div', 'ev-sub', 'قادم'));
      var up = upcomingOf(sym);
      if (!up.length) {
        host.appendChild(el('p', 'ev-empty', 'مفيش مواعيد قادمة منشورة للشركة دي على تقويم الأحداث.'));
      } else {
        up.slice(0, 4).forEach(function (u) {
          var row = el('div', 'ev-row ev-up');
          row.appendChild(el('span', 'ev-v', u.day_ar));
          row.appendChild(el('span', 'ev-k', (u.label ? u.label + ' · ' : '') + (u.type || '') + (u.value ? ' · ' + u.value : '')));
          host.appendChild(row);
        });
      }
      host.appendChild(el('div', 'ev-sub', 'السجل التاريخي'));
      var rows = (d && d.rows) || [];
      if (!rows.length) {
        host.appendChild(el('p', 'ev-empty', 'مفيش أحداث منشورة للشركة دي (توزيعات أو مواعيد).'));
      } else {
        rows.slice(0, 6).forEach(function (r) {
          var row = el('div', 'ev-row');
          row.appendChild(el('span', 'ev-v', r.v + ' ج'));
          row.appendChild(el('span', 'ev-k', 'استحقاق ' + r.ex + (r.pay && r.pay !== '—' ? ' · صرف ' + r.pay : '')));
          host.appendChild(row);
        });
      }
      host.appendChild(el('p', 'src-note', 'قادم: تقويم أحداث البورصة المصرية على FoudaLens (مبني على إفصاحات البورصة) — قراءة ' + ((corpActions && corpActions.generated_at) ? fmtAt(corpActions.generated_at) : '—') + '. السجل التاريخي: إفصاحات التوزيعات — ' + ((d && d.at) ? 'قراءة ' + String(d.at).slice(11, 16) : 'قراءة غير متاحة') + '. مفيش مواعيد مخترعة.'));
    });
    return box;
  }

  function chartBlock(sym) {
    var wrap = el('div', 'block chart-block');
    wrap.appendChild(el('span', 'lbl', 'الشارت'));
    var tabs = el('div', 'ch-tabs');
    var host = el('div', 'ch-host');
    var ranges = [['شهر', 22], ['٣ شهور', 66], ['سنة', 300]];
    var cur = 1;
    var doc = null;
    function draw() {
      host.innerHTML = '';
      if (!doc || !doc.c || !doc.c.length) {
        host.appendChild(el('p', 'ch-empty', 'مفيش شارت للسهم ده — المصدر مش منشر سلسلة أسعاره.'));
        return;
      }
      var n = ranges[cur][1];
      var o = (doc.o || []).slice(-n), h = (doc.h || []).slice(-n);
      var l = (doc.l || []).slice(-n), c = doc.c.slice(-n);
      var dts = (doc.d || []).slice(-n);
      var hi = Math.max.apply(null, h.length ? h : c), lo = Math.min.apply(null, l.length ? l : c);
      var W = 320, H = 150, padT = 6, padB = 6, padL = 2, padR = 2;
      var span = (hi - lo) || 1;
      var bw = (W - padL - padR) / Math.max(1, c.length);
      var bodyW = Math.max(1.1, bw * 0.62);
      var y = function (v) { return padT + (H - padT - padB) * (1 - (v - lo) / span); };
      var parts = [];
      for (var i = 0; i < c.length; i++) {
        var x = padL + bw * i + bw / 2;
        var oo = (o[i] != null ? o[i] : c[i]), cc = c[i];
        var hh = (h[i] != null ? h[i] : Math.max(oo, cc)), ll = (l[i] != null ? l[i] : Math.min(oo, cc));
        var up = cc >= oo;
        var col = up ? '#0a7d5a' : '#b42318';
        parts.push('<line x1="' + x.toFixed(1) + '" y1="' + y(hh).toFixed(1) + '" x2="' + x.toFixed(1) + '" y2="' + y(ll).toFixed(1) + '" stroke="' + col + '" stroke-width="1"/>');
        var y1 = y(Math.max(oo, cc)), y2 = y(Math.min(oo, cc));
        var bh = Math.max(1, y2 - y1);
        parts.push('<rect x="' + (x - bodyW / 2).toFixed(1) + '" y="' + y1.toFixed(1) + '" width="' + bodyW.toFixed(1) + '" height="' + bh.toFixed(1) + '" fill="' + col + '"/>');
      }
      var box = el('div', 'ch-canvas');
      box.innerHTML = '<svg viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="none" class="ch-svg">' + parts.join('') + '</svg>';
      var axis = el('div', 'ch-axis');
      [hi, Math.round(((hi + lo) / 2) * 100) / 100, lo].forEach(function (v) {
        axis.appendChild(el('span', 'ch-axis-v', fmtNum(v, 2)));
      });
      box.appendChild(axis);
      host.appendChild(box);
      var xax = el('div', 'ch-xaxis');
      var mid = dts[Math.floor(dts.length / 2)] || '';
      [dts[0] || '', mid, dts[dts.length - 1] || ''].forEach(function (t) {
        xax.appendChild(el('span', 'ch-xaxis-v', t));
      });
      host.appendChild(xax);
      var foot = el('div', 'ch-foot');
      foot.appendChild(el('span', 'ch-hi', 'أعلى ' + fmtNum(hi, 2) + ' ج'));
      foot.appendChild(el('span', 'ch-lo', 'أدنى ' + fmtNum(lo, 2) + ' ج'));
      host.appendChild(foot);
      host.appendChild(el('p', 'src-note', 'شموع يابانية (جسم = الإغلاق السابق والإغلاق الحالي، فتيل = أعلى وأدنى) من TradingView، متأخر ١٥ د — ' + c.length + ' جلسة، ومفيش أرقام محسوبة.'));
    }
    ranges.forEach(function (r, i) {
      var b = el('button', 'ch-tab' + (i === cur ? ' on' : ''), r[0]);
      b.type = 'button';
      b.addEventListener('click', function () {
        cur = i;
        [].forEach.call(tabs.children, function (x) { x.classList.remove('on'); });
        b.classList.add('on');
        draw();
      });
      tabs.appendChild(b);
    });
    wrap.appendChild(tabs);
    wrap.appendChild(host);
    loadChart(sym).then(function (d) { doc = d; draw(); });
    return wrap;
  }
  function openChartSheet(sym) {
    var old = document.getElementById('chartsheet');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var wrap = el('div', 'ss-backdrop'); wrap.id = 'chartsheet';
    var card = el('div', 'ss-card');
    card.appendChild(el('div', 'ss-grab'));
    var closeBtn = el('button', 'ss-close', '×');
    closeBtn.type = 'button'; closeBtn.setAttribute('aria-label', 'إغلاق');
    closeBtn.addEventListener('click', function () { wrap.parentNode && wrap.parentNode.removeChild(wrap); });
    card.appendChild(closeBtn);
    var body = el('div', 'ch-sheet-body');
    card.appendChild(body);
    wrap.appendChild(card);
    function show(s) {
      body.innerHTML = '';
      var st = stockBySym(s) || { sym: s, name_ar: s };
      body.appendChild(el('h3', 'ss-title', st.name_ar || s));
      var pl = pxLine(s, 'stock-price-line');
      if (pl) body.appendChild(pl);
      var chart = chartBlock(s);
      body.appendChild(chart);
      var inp = document.createElement('input');
      inp.type = 'search';
      inp.className = 'sp-input';
      inp.placeholder = 'دوّر على سهم تاني بالاسم أو الرمز';
      inp.value = '';
      body.appendChild(inp);
      var list = el('div', 'ch-pick');
      body.appendChild(list);
      var more = el('button', 'ch-openco', 'كارت الشركة كامل');
      more.type = 'button';
      more.addEventListener('click', function () {
        if (wrap.parentNode) wrap.parentNode.removeChild(wrap);
        openStockSheet(s);
      });
      body.appendChild(more);
      function paint() {
        var q = (inp.value || '').trim().toLowerCase();
        list.innerHTML = '';
        var src = (stocksList || []).filter(function (x) {
          if (!q) return (follow || []).indexOf(x.sym) !== -1;
          return (x.name_ar || '').toLowerCase().indexOf(q) !== -1 ||
                 (x.name_en || '').toLowerCase().indexOf(q) !== -1 ||
                 (x.sym || '').toLowerCase().indexOf(q) !== -1;
        }).slice(0, 8);
        if (!src.length) { list.appendChild(el('p', 'tabnote', q ? 'مفيش شركة بالاسم ده.' : 'دوّر على سهم أو اكتب كوده.')); return; }
        src.forEach(function (x) {
          var b = el('button', 'ch-pick-row');
          b.type = 'button';
          b.appendChild(el('span', 'ch-pick-n', isEN() ? (x.name_en || x.sym) : (x.name_ar || x.name_en || x.sym)));
          b.appendChild(el('span', 'ch-pick-s', x.sym));
          b.addEventListener('click', function () { show(x.sym); });
          list.appendChild(b);
        });
      }
      inp.addEventListener('input', paint);
      paint();
    }
    show(sym || (follow && follow[0]) || (stocksList && stocksList[0] && stocksList[0].sym) || 'COMI');
    document.body.appendChild(wrap);
    requestAnimationFrame(function () { wrap.classList.add('in'); });
  }

  /* ===== تنبيه سعر: بيتحفظ على الجهاز، وبيتفحص مع كل تحديث للأرقام ===== */
  function toastMsg(txt) {
    try {
      var t = document.getElementById('nabd-toast');
      if (!t) {
        t = el('div', 'nabd-toast'); t.id = 'nabd-toast';
        document.body.appendChild(t);
      }
      t.textContent = txt;
      t.classList.add('on');
      clearTimeout(t._tm);
      t._tm = setTimeout(function () { t.classList.remove('on'); }, 2600);
    } catch (e) {}
  }
  var ALERT_GAP_MS = 30 * 60 * 1000;
  function saveAlerts() { try { writeJSON(K_ALERTS, alerts); } catch (e) {} }
  function alertsOf(sym) {
    return (alerts || []).filter(function (a) { return a.sym === sym; });
  }
  /* (٣١/١٢) ممنوع يظهر كود التفعيل للمستخدم: سطر صغير بيختفي لوحده */
  function showSubSheet(sub) {
    try { localStorage.setItem('nabd.push.registered', JSON.stringify({at: new Date().toISOString(), dm: 'standalone', ua: navigator.userAgent})); } catch (e) {}
    var old = document.getElementById('subtoast');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var d = document.createElement('div');
    d.id = 'subtoast';
    d.textContent = 'الإشعارات اتفعلت ✓';
    d.style.cssText = 'position:fixed;left:50%;transform:translateX(-50%);bottom:80px;z-index:9999;background:#0f2b2f;color:#fff;padding:8px 16px;border-radius:999px;font-size:13px;box-shadow:0 6px 18px rgba(0,0,0,.25)';
    var host = document.getElementById('feed') || document.body;
    host.insertBefore(d, host.firstChild);
    setTimeout(function () { if (d.parentNode) d.parentNode.removeChild(d); }, 2000);
    try { paintPushStatus(); } catch (e) {}
    /* كود التفعيل مش بيظهر تلقائيًا. متاح بس من سطر صغير في الإعدادات لو احتجناه */
    window.__nabdSub = sub;
  }
  function showSubCodeFromSettings() {
    var sub = window.__nabdSub;
    if (!sub) { doSubscribe().then(function (x) { showSubCode(x); }).catch(function () {}); return; }
    showSubCode(sub);
  }
  function askNotify() {
    try {
      if (typeof Notification === 'undefined') return;
      if (Notification.permission === 'default') Notification.requestPermission();
    } catch (e) {}
  }
  function fireLocal(title, body) {
    try {
      if (typeof Notification === 'undefined' || Notification.permission !== 'granted') return;
      new Notification(title, { body: body, icon: 'icon-192.png', badge: 'icon-192.png', tag: 'nabd-price' });
    } catch (e) {}
    try { toastMsg(title + ' — ' + body); } catch (e) {}
  }
  function checkAlerts() {
    if (!alerts || !alerts.length || !marketDoc || !marketDoc.changes) return;
    var now = Date.now(), hit = 0;
    alerts.forEach(function (a) {
      var m = marketDoc.changes[a.sym];
      if (!m || m.close == null) return;
      var crossed = a.dir === 'above' ? (m.close >= a.price) : (m.close <= a.price);
      if (!crossed) return;
      if (a.lastFired && (now - a.lastFired) < ALERT_GAP_MS) return;
      if (hit >= 1) return;
      a.lastFired = now; hit++;
      var nm = (stockBySym(a.sym) || {}).name_ar || a.sym;
      fireLocal('نبض — تنبيه سعر', nm + ' وصل ' + fmtNum(m.close, 2) + ' ج (' + (a.dir === 'above' ? 'فوق' : 'تحت') + ' ' + fmtNum(a.price, 2) + ' ج)');
    });
    if (hit) saveAlerts();
  }
  function alertBlock(sym) {
    var box = el('div', 'block alert-block');
    box.appendChild(el('span', 'lbl', 'تنبيه سعر'));
    var row = el('div', 'al-row');
    var inp = document.createElement('input');
    inp.type = 'number';
    inp.step = '0.01';
    inp.className = 'al-input';
    inp.placeholder = 'السعر بالجنيه';
    row.appendChild(inp);
    [['فوق', 'above'], ['تحت', 'below']].forEach(function (d) {
      var b = el('button', 'al-btn', d[0]);
      b.type = 'button';
      b.addEventListener('click', function () {
        var v = parseFloat(inp.value);
        if (!v || v <= 0) { toastMsg('اكتب سعر صحيح'); return; }
        alerts.push({ sym: sym, dir: d[1], price: v, created: Date.now(), lastFired: 0 });
        saveAlerts(); askNotify(); inp.value = ''; paint();
        toastMsg('اتحفظ التنبيه: ' + (d[1] === 'above' ? 'فوق ' : 'تحت ') + fmtNum(v, 2) + ' ج');
      });
      row.appendChild(b);
    });
    box.appendChild(row);
    var list = el('div', 'al-list');
    box.appendChild(list);
    function paint() {
      list.innerHTML = '';
      var mine = alertsOf(sym);
      if (!mine.length) { list.appendChild(el('p', 'al-empty', 'مفيش تنبيه على السهم ده.')); return; }
      mine.forEach(function (a, i) {
        var r = el('div', 'al-item');
        r.appendChild(el('span', 'al-txt', (a.dir === 'above' ? 'فوق ' : 'تحت ') + fmtNum(a.price, 2) + ' ج'));
        var x = el('button', 'al-del', '×');
        x.type = 'button';
        x.setAttribute('aria-label', 'إلغاء التنبيه');
        x.addEventListener('click', function () {
          alerts = alerts.filter(function (b) { return b !== a; });
          saveAlerts(); paint();
        });
        r.appendChild(x);
        list.appendChild(r);
      });
    }
    paint();
    box.appendChild(el('p', 'al-hint', 'عايز التنبيه يوصل وانت قافل التطبيق؟ قول لنبض: «نبّهني لو ' + sym + ' فوق 130» — ونبض يبعتلك إشعار زي العاجل.'));
    return box;
  }

  function openStockSheet(sym) {
    var st = stockBySym(sym) || { sym: sym, name_ar: sym };
    Promise.all([loadFundamentals(), loadCompany(), loadProfile(), loadIndices(), loadActivity(), loadIr(), loadMarket(), loadSupports(), loadExtras()]).then(function (rr) {
      var f = rr[0];
      var old = document.getElementById('stocksheet');
      if (old && old.parentNode) old.parentNode.removeChild(old);
      var wrap = el('div', 'ss-backdrop'); wrap.id = 'stocksheet';
      var card = el('div', 'ss-card');
      card.appendChild(el('div', 'ss-grab'));
      var closeBtn = el('button', 'ss-close', '×');
      closeBtn.type = 'button'; closeBtn.setAttribute('aria-label', 'إغلاق');
      card.appendChild(closeBtn);
      var actName = null;
      try { actName = (activityDoc && activityDoc.companies && activityDoc.companies[sym] && activityDoc.companies[sym].name_ar) || null; } catch (e) {}
      card.appendChild(el('h3', 'ss-title', st.name_ar || actName || sym));
      card.appendChild(el('div', 'ss-meta', 'كود السهم: ' + sym));

      var d = (f && f.items && f.items[sym]) || null;
      var mkt0 = mkOf(sym);
      var sClose = (mkt0 && mkt0.close != null) ? mkt0.close : (d ? d.close : null);
      var sChg = (mkt0 && mkt0.chg != null) ? mkt0.chg : (d ? d.change : null);
      if (sClose != null) {
        var pr = el('div', 'stock-price');
        pr.appendChild(el('strong', null, fmtNum(sClose, 2) + ' ج'));
        if (sChg != null && !isNaN(sChg)) {
          pr.appendChild(el('span', 'stock-chg' + (sChg < 0 ? ' down' : (sChg > 0 ? ' up' : '')),
            '\u2066' + (sChg > 0 ? '+' : '') + Number(sChg).toFixed(2) + '%\u2069'));
          var tg0 = chgTag(sChg);
          if (tg0) pr.appendChild(tg0);
        }
        card.appendChild(pr);
      }

      /* نبذة الشركة: الاسم والنشاط والرمز والمؤشرات — اللي مش منشور بنقوله مش منشور */
      var comp0 = (companyDoc && companyDoc.companies && companyDoc.companies[sym]) || null;
      var prof0 = (rr[2] && rr[2].companies && rr[2].companies[sym]) || null;
      var about = el('div', 'block explain');
      about.appendChild(el('span', 'lbl', 'نبذة عن الشركة'));
      var facts0 = el('div', 'co-facts');
      var addFact = function (host, k, v) {
        var row = el('div', 'co-fact');
        row.appendChild(el('span', 'co-k', k));
        row.appendChild(el('span', 'co-v', v == null || v === '' ? '—' : String(v)));
        host.appendChild(row);
      };
      addFact(facts0, 'الاسم', st.name_ar || st.name_en || sym);
      addFact(facts0, 'الاسم بالإنجليزي', (prof0 && prof0.name) || st.name_en || '');
      addFact(facts0, 'الرمز', sym);
      addFact(facts0, 'القطاع', (prof0 && prof0.sector_ar) || '');
      var act0 = (rr[4] && rr[4].companies && rr[4].companies[sym]) || null;
      addFact(facts0, 'النشاط', (act0 && act0.activity) || (comp0 && comp0.activity) || '');
      var idxList = (rr[3] && rr[3].indices && rr[3].indices[sym]) || null;
      addFact(facts0, 'المؤشرات', idxList && idxList.length ? idxList.join(' · ') : ((comp0 && comp0.indices) || ''));
      about.appendChild(facts0);
      card.appendChild(about);

      card.appendChild(chartBlock(sym));
      card.appendChild(alertBlock(sym));

      /* بيانات التداول: ١٠ سطور، وكل خانة مش منشورة «—» */
      var numsB = el('div', 'block meaning');
      numsB.appendChild(el('span', 'lbl', 'بيانات التداول'));
      var facts1 = el('div', 'co-facts');
      var dd = (f && f.items && f.items[sym]) || {};
      var mk1 = mkOf(sym);
      var prev1 = mk1 && mk1.prev != null ? mk1.prev : null;
      var chg1 = mk1 && mk1.chg != null ? mk1.chg : (dd.change != null ? dd.change : null);
      addFact(facts1, 'آخر إغلاق (ج)', dd.close != null ? fmtNum(dd.close, 2) : (mk1 && mk1.close != null ? fmtNum(mk1.close, 2) : ''));
      addFact(facts1, 'الإغلاق السابق (ج)', prev1 != null ? fmtNum(prev1, 2) : '');
      addFact(facts1, 'التغير اليومي', chg1 != null ? '\u2066' + (chg1 > 0 ? '+' : '') + Number(chg1).toFixed(2) + '%\u2069' : '');
      addFact(facts1, 'حجم التداول (سهم)', dd.volume != null ? fmtNum(dd.volume, 0) : '');
      addFact(facts1, 'القيمة السوقية (ج)', dd.market_cap_basic != null ? fmtNum(dd.market_cap_basic, 0) : '');
      var eps1 = dd.earnings_per_share_basic_ttm;
      var pe1 = (eps1 != null && eps1 > 0 && dd.close != null) ? dd.close / eps1 : null;
      addFact(facts1, 'مكرر الربحية (محسوب على آخر ١٢ شهر)', pe1 != null ? pe1.toFixed(2) : '');
      addFact(facts1, 'ربحية السهم (ج) — آخر ١٢ شهر', dd.earnings_per_share_basic_ttm != null ? dd.earnings_per_share_basic_ttm.toFixed(2) : '');
      addFact(facts1, 'أعلى ٥٢ أسبوع (ج)', dd.price_52_week_high != null ? fmtNum(dd.price_52_week_high, 2) : '');
      addFact(facts1, 'أدنى ٥٢ أسبوع (ج)', dd.price_52_week_low != null ? fmtNum(dd.price_52_week_low, 2) : '');
      addFact(facts1, 'عدد الأسهم المصدرة', dd.total_shares_outstanding != null ? fmtNum(dd.total_shares_outstanding, 0) : '');
      addFact(facts1, 'نطاق اليوم (ج)', (dd.low != null && dd.high != null) ? fmtNum(dd.low, 2) + ' — ' + fmtNum(dd.high, 2) : '');
      addFact(facts1, 'قيمة التداول (ج)', dd['Value.Traded'] != null ? fmtNum(Math.round(dd['Value.Traded']), 0) : '');
      addFact(facts1, 'متوسط حجم ١٠ أيام', dd.average_volume_10d_calc != null ? fmtNum(Math.round(dd.average_volume_10d_calc), 0) : '');
      addFact(facts1, 'بيتا (سنة)', dd.beta_1_year != null ? Number(dd.beta_1_year).toFixed(2) : '');
      var ex1 = extraOf(sym);
      var tvDy = (dd.dividends_yield != null) ? Number(dd.dividends_yield)
                : (dd.dividend_yield_recent != null ? Number(dd.dividend_yield_recent) * 100 : null);
      var exDy = (ex1 && ex1.dy != null) ? Number(ex1.dy).toFixed(2) + '%' : '';
      var exTr = (ex1 && ex1.trades != null) ? fmtNum(ex1.trades, 0) : '';
      var exAge = (ex1 && ex1.at && (exDy || exTr)) ? extraAge(ex1.at) : '';
      addFact(facts1, 'عائد التوزيع' + (!(tvDy != null) && exDy && exAge ? ' · ' + exAge : ''), (tvDy != null) ? tvDy.toFixed(2) + '%' : exDy);
      addFact(facts1, 'عدد الصفقات' + (exTr && exAge ? ' · ' + exAge : ''), exTr);
      /* الدعوم والوقف: سهم في محفظة إيهاب → وقفه المعتمد من ملفه هو الحاكم. غيره → وقف محسوب بقاعدة الملف */
      var sup = supOf(sym);
      var supBasis = sup ? String(sup.basis || '').replace(/[0-9]/g, function (dg) { return '٠١٢٣٤٥٦٧٨٩'[+dg]; }) : '';
      var supNote = '';
      if (sup) {
        addFact(facts1, 'دعم (محسوب)', sup.support != null ? fmtNum(sup.support, 2) : '');
        addFact(facts1, 'مقاومة (محسوبة)', sup.resistance != null ? fmtNum(sup.resistance, 2) : '');
        addFact(facts1, 'وقف محسوب (مش وقفك)', sup.computed_stop != null ? fmtNum(sup.computed_stop, 2) : '');
        supNote = supBasis + (sup.atr14 != null ? ' · ATR١٤ = ' + fmtNum(sup.atr14, 2) : '')
          + ' — قراءة السلسلة ' + (sup.series_at ? fmtAt(sup.series_at) : '—')
          + '. السهم ده مش في محفظتك، فالرقم ده محسوب بقاعدة ملفك ومش وقفك.';
      } else {
        addFact(facts1, 'دعم (محسوب)', '');
        addFact(facts1, 'مقاومة (محسوبة)', '');
        addFact(facts1, 'وقف محسوب (مش وقفك)', '');
        supNote = 'مفيش سلسلة شموع للسهم ده عندنا، فمفيش دعوم ولا مقاومة ولا وقف محسوب — مش بنخترع أرقام.';
      }
      numsB.appendChild(facts1);
      numsB.appendChild(el('p', 'src-note', supNote));
      numsB.appendChild(el('p', 'src-note', 'الأساس: ربحية السهم على آخر ١٢ شهر من TradingView، والمكرر محسوب عليه. المواقع اللي بتستخدم آخر سنة مالية أو عدد أسهم مختلف بتطلع رقماً مختلفاً لنفس السهم — الأساس مكتوب هنا عشان المقارنة تبقى واضحة. الأسعار والتغير والتداول: TradingView (متأخر ١٥ د) — قراءة ' + (f && f.generated_at ? fmtAt(f.generated_at) : '—') + '. التغير ومكرر الربحية محسوبين عندنا من أرقام ظاهرة في نفس البلوك. «—» يعني المصدر مش بينشر الرقم، ومفيش تخمين. عائد التوزيع من TradingView (نسبة سنوية على آخر ١٢ شهر)، وعدد الصفقات من مباشر وكل رقم مكتوب جنبه وقت قراءته — مباشر بيتجمع على دفعات، فالسهم ممكن يبان «—» أو بتاريخ أقدم لحد ما دوره يجي.'));
      card.appendChild(numsB);
      card.appendChild(eventsBlock(sym));

      /* أخبار السهم: من الأخبار والأرشيف، بالاسم أو الرمز */
      var pool = [];
      try { if (data && data.items) pool = pool.concat(data.items); } catch (e) {}
      try { if (archive && archive.items) pool = pool.concat(archive.items); } catch (e) {}
      var nm = (st.name_ar || '').replace(/\s+/g, ' ').trim();
      var nmCore = nm.replace(/^(شركة|بنك|مجموعة)\s+/, '').split(' ').slice(0, 2).join(' ');
      var mine = pool.filter(function (it) {
        var t = (it.title || '') + ' ' + (it.summary || '');
        if (t.indexOf(sym) !== -1) return true;
        return nmCore.length > 3 && t.indexOf(nmCore) !== -1;
      });
      var seenU = {};
      mine = mine.filter(function (it) { if (seenU[it.url]) return false; seenU[it.url] = 1; return true; }).slice(0, 5);
      var nb = el('div', 'block explain');
      nb.appendChild(el('span', 'lbl', 'أخبار السهم'));
      if (mine.length) {
        var nl = el('div', 'stock-news');
        mine.forEach(function (it) {
          var aa = el('a', 'stock-news-item');
          aa.href = it.url; aa.target = '_blank'; aa.rel = 'noopener noreferrer';
          aa.textContent = it.title;
          nl.appendChild(aa);
        });
        nb.appendChild(nl);
      } else {
        nb.appendChild(el('p', null, 'مفيش خبر عن الشركة دي في آخر الأخبار. أي خبر جديد عنها هيظهر هنا أوتوماتيك.'));
      }
      card.appendChild(nb);


      var comp = (companyDoc && companyDoc.companies && companyDoc.companies[sym]) || null;
      if (comp) {
        var bd = el('div', 'block explain');
        bd.appendChild(el('span', 'lbl', 'إفصاحات الشركة الرسمية'));
        if (comp.disclosures && comp.disclosures.length) {
          var dl = el('div', 'stock-disc');
          comp.disclosures.slice(0, 5).forEach(function (x) {
            var a = el('a', 'stock-disc-item');
            a.href = x.url || '#';
            a.target = '_blank'; a.rel = 'noopener noreferrer';
            a.appendChild(el('span', 'sd-date', arDiscDate(x.date)));
            a.appendChild(el('span', 'sd-title', x.title || ''));
            if (x.cat) a.appendChild(el('span', 'sd-cat', x.cat));
            dl.appendChild(a);
          });
          bd.appendChild(dl);
          bd.appendChild(el('p', 'fund-src', 'ملفات الإفصاح الرسمية من مباشر (البورصة المصرية) — بتفتح ملف الشركة الأصلي.'));
        } else {
          bd.appendChild(el('p', 'stock-nodisc', 'مفيش إفصاحات منشورة على مباشر للشركة دي لحد دلوقتي. أول ما تنزل إفصاحات هتظهر هنا أوتوماتيك.'));
        }
        card.appendChild(bd);
      }

      /* «البيانات الأساسية» اتشالت: «بيانات التداول» فوق بيغطيها بأرقام منشورة أدق */

      /* سطر المصادر بيتبع اللي معروض فعلاً: مفيش أخبار = مفيش سطر مصادر (كان بيتناقض مع البلوك فوقه) */
      if (mine.length) {
        var srcs = {};
        mine.forEach(function (i) { if (i.source) srcs[i.source] = 1; });
        var srcList = Object.keys(srcs);
        if (srcList.length) card.appendChild(el('p', 'fund-src', 'مصادر الأخبار دي: ' + srcList.join(' • ')));
      }

      var sh = el('button', 'ss-open', 'مشاركة');
      sh.type = 'button';
      sh.addEventListener('click', function () {
        var txt = (st.name_ar || sym) + ' (' + sym + ')' + (d && d.close != null ? ' — ' + fmtNum(d.close, 2) + ' ج' : '');
        if (navigator.share) navigator.share({ title: st.name_ar || sym, text: txt }).catch(function () {});
        else if (navigator.clipboard) { navigator.clipboard.writeText(txt); sh.textContent = 'اتنسخ'; setTimeout(function () { sh.textContent = 'مشاركة'; }, 1600); }
      });
      var shareRow = el('div', 'stock-actions');
      shareRow.appendChild(sh);
      card.appendChild(shareRow);

      /* ثلاث بوكسات منفصلة: الإفصاحات / نتائج الأعمال / القوائم المالية — آخر حاجة في الكارت */
      var site = (act0 && act0.site) || null;
      var ir0 = (rr[5] && rr[5].companies && rr[5].companies[sym]) || null;
      var mub = 'https://www.mubasher.info/markets/EGX/stocks/' + encodeURIComponent(sym);
      var boxes = el('div', 'link-boxes');
      [
        ['الإفصاحات', (act0 && act0.disclosures) || (ir0 && ir0.disclosures), 'disclosures'],
        ['نتائج الأعمال', (act0 && act0.results) || (ir0 && ir0.results), 'results']
      ].forEach(function (bx) {
        var own = bx[1] || null;
        var a = el('a', 'link-box');
        a.href = own || site || mub + '/' + (bx[2] === 'disclosures' ? 'disclosures' : 'financial-statements');
        a.target = '_blank'; a.rel = 'noopener noreferrer';
        a.appendChild(el('span', 'lbx-title', bx[0]));
        a.appendChild(el('span', 'lbx-sub', own ? 'صفحة الشركة الرسمية' : (site ? 'موقع الشركة' : 'صفحة مباشر')));
        boxes.appendChild(a);
      });
      card.appendChild(boxes);

      // القوائم المالية: ملفات البورصة الرسمية (PDF) جوه التطبيق
      var stm = (ir0 && ir0.stm) || [];
      var stBox = el('div', 'stm-box');
      stBox.appendChild(el('div', 'stm-head', 'القوائم المالية'));
      if (stm.length) {
        stm.slice(0, 6).forEach(function (x) {
          var row = el('a', 'stm-row');
          row.href = x.url; row.target = '_blank'; row.rel = 'noopener noreferrer';
          var t = String(x.title || '');
          var yr = (t.match(/20\d{2}/) || [''])[0];
          var kind = /quarter/i.test(t) ? 'ربع سنوية' : (/annual/i.test(t) ? 'سنوية' : 'قوائم مالية');
          var basis = /non-\s*consolidated/i.test(t) ? 'منفصلة' : (/consolidated/i.test(t) ? 'مجمّعة' : '');
          row.appendChild(el('span', 'stm-t', 'قوائم مالية ' + kind + (yr ? ' ' + yr : '') + (basis ? ' — ' + basis : '')));
          var dd = String(x.date || '');
          var dm = dd.match(/^(\d{1,2})-([A-Za-z]{3})-(\d{4})/);
          var when = dm ? (dm[1] + ' ' + ({ Jan: 'يناير', Feb: 'فبراير', Mar: 'مارس', Apr: 'أبريل', May: 'مايو', Jun: 'يونيو', Jul: 'يوليو', Aug: 'أغسطس', Sep: 'سبتمبر', Oct: 'أكتوبر', Nov: 'نوفمبر', Dec: 'ديسمبر' }[dm[2]] || dm[2]) + ' ' + dm[3]) : '';
          row.appendChild(el('span', 'stm-d', when ? 'نُشرت ' + when : 'ملف PDF'));
          stBox.appendChild(row);
        });
        stBox.appendChild(el('p', 'fund-src', 'ملفات البورصة الرسمية — بتفتح المستند الأصلي'));
      } else {
        stBox.appendChild(el('p', 'fund-src', 'ملفات القوائم المالية للشركة دي مش متاحة دلوقتي — بتظهر أول ما تنشر البورصة تقرير جديد.'));
      }
      card.appendChild(stBox);

      wrap.appendChild(card);
      document.body.appendChild(wrap);
      requestAnimationFrame(function () { wrap.classList.add('in'); });
      function close() { wrap.classList.remove('in'); setTimeout(function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); }, 220); }
      closeBtn.addEventListener('click', close);
      wrap.addEventListener('click', function (ev) { if (ev.target === wrap) close(); });
    });
  }

  function renderStocksPanel() {
    var box = el('section', 'stocks-panel');
    var head = el('div', 'sp-head');
    head.appendChild(el('span', 'daily-dot'));
    head.appendChild(el('span', null, 'الأسهم'));
    box.appendChild(head);

    if (!stocksList) {
      box.appendChild(el('p', 'sp-hint', 'بنجيب قايمة الأسهم…'));
      feedEl.appendChild(box);
      loadStocksList().then(function () { render(); });
      return;
    }

    if (follow.length) {
      box.appendChild(el('p', 'sp-sub', 'متابعتي (' + follow.length + ')'));
      var chips = el('div', 'sp-chips');
      follow.forEach(function (sym) {
        var st = stockBySym(sym) || { name_ar: sym, sym: sym, name_en: '' };
        var ch = el('button', 'sp-chip' + (followFilter === sym ? ' on' : ''));
        ch.type = 'button';
        ch.appendChild(el('span', null, st.name_ar || st.name_en || sym));
        var cp = pxLine(sym, 'sp-chip-px');
        if (cp) ch.appendChild(cp);
        var x = el('span', 'sp-x', '×');
        ch.appendChild(x);
        ch.addEventListener('click', function (ev) {
          if (ev.target === x) { toggleFollow(sym); return; }
          followFilter = followFilter === sym ? null : sym;
          render();
        });
        chips.appendChild(ch);
      });
      box.appendChild(chips);
    } else {
      box.appendChild(el('p', 'sp-hint', 'لسه مش متابع سهم. دوّر على اسم الشركة أو رمزها تحت ودوس «تابع».'));
    }

    var inp = el('input', 'sp-input');
    inp.type = 'search'; inp.placeholder = 'دوّر على سهم بالعربي أو بالرمز';
    inp.value = stockQ;
    inp.addEventListener('input', function () {
      stockQ = inp.value; stockShown = 25; drawerOpen = true; render();
      var again = document.querySelector('.sp-input');
      if (again) { again.focus(); again.setSelectionRange(again.value.length, again.value.length); }
    });
    inp.addEventListener('focus', function () { if (!drawerOpen) { drawerOpen = true; render(); var a2 = document.querySelector('.sp-input'); if (a2) a2.focus(); } });
    box.appendChild(inp);

    var toggle = el('button', 'sp-toggle' + (drawerOpen ? ' on' : ''), 'الأسهم (' + stocksList.length + ')');
    toggle.type = 'button';
    toggle.addEventListener('click', function () { drawerOpen = !drawerOpen; render(); });
    box.appendChild(toggle);

    if (drawerOpen) {
      var drawer = el('div', 'sp-drawer');
      var q = stockQ.trim().toLowerCase();
      var matched = stocksList.filter(function (s) {
        if (!q) return true;
        return ((s.name_ar || '') + ' ' + s.sym + ' ' + (s.name_en || '')).toLowerCase().indexOf(q) !== -1;
      });
      var list = matched.slice(0, q ? 60 : stockShown);
      var wrapList = el('div', 'sp-list');
      list.forEach(function (s) {
        var row = el('div', 'sp-row');
        row.appendChild(el('span', 'sp-sym', s.sym));
        var hasAr = /[\u0600-\u06FF]/.test(s.name_ar || '');
        var nm = el('div', 'sp-name');
        if (hasAr) {
          nm.appendChild(el('strong', null, s.name_ar));
        } else if (s.name_en) {
          nm.appendChild(el('strong', 'sp-name-en', s.name_en));
        }
        row.appendChild(nm);
        row.addEventListener('click', function (ev) { if (ev.target.closest('.sp-follow')) return; openStockSheet(s.sym); });
        var on = follow.indexOf(s.sym) !== -1;
        var b = el('button', 'sp-follow' + (on ? ' on' : ''), on ? 'متابع' : 'تابع');
        b.type = 'button';
        b.addEventListener('click', function () {
          toggleFollow(s.sym);
          drawerOpen = false;
          render();
        });
        row.appendChild(b);
        wrapList.appendChild(row);
      });
      if (!list.length) wrapList.appendChild(el('p', 'sp-hint', 'مفيش سهم بالاسم ده. جرّب الرمز اللاتيني.'));
      drawer.appendChild(wrapList);
      if (!q && matched.length > list.length) {
        var moreBtn = el('button', 'sp-more', 'عرض المزيد (' + (matched.length - list.length) + ')');
        moreBtn.type = 'button';
        moreBtn.addEventListener('click', function () { stockShown += 25; render(); });
        drawer.appendChild(moreBtn);
      }
      box.appendChild(drawer);
    }
    if (followFilter) {
      var clr = el('button', 'sp-clear', 'عرض كل أخبار البورصة');
      clr.type = 'button';
      clr.addEventListener('click', function () { followFilter = null; render(); });
      box.appendChild(clr);
    }
    feedEl.appendChild(box);
  }

  var EG_SPORT = /الأهلي|الزمالك|بيراميدز|المصري|إنبي|انبي|سموحة|المقاولون|الاتحاد السكندري|الإسماعيلي|الاسماعيلي|الجونة|سيراميكا|فاركو|طلائع|غزل المحلة|البنك الأهلي|مودرن سبورت|بتروجت|الداخلية|أسوان|اسوان|المحلة|منتخب مصر|الدوري المصري|الجبلاية|اتحاد الكرة المصري|محمد صلاح|حسام حسن|القلعة البيضاء|المارد الأحمر/;
  function isEgSport(i) {
    var hay = ((i.title || '') + ' ' + (i.summary || '') + ' ' + (i.khulasa || ''));
    return EG_SPORT.test(hay);
  }
  function feedSub(t) {
    var h = el('div', 'feed-sub', t);
    return h;
  }
  function fixtureRail(list) {
    var rail = el('div', 'drail fixrail');
    var sorted = list.slice().sort(function (a, b) {
      if (!!b.eg !== !!a.eg) return a.eg ? -1 : 1;
      return String(a.time || '').localeCompare(String(b.time || ''));
    });
    sorted.forEach(function (m) {
      var c = el('div', 'fixcard');
      var top = el('div', 'fix-top');
      top.appendChild(el('span', 'fix-league', m.league || ''));
      if (m.eg) top.appendChild(el('span', 'fix-badge', 'مصري'));
      c.appendChild(top);
      c.appendChild(el('div', 'fix-teams', (m.home || '') + ' × ' + (m.away || '')));
      c.appendChild(el('div', 'fix-time', m.time || ''));
      c.appendChild(el('div', 'fix-note', 'النهاردة · بتوقيت القاهرة'));
      rail.appendChild(c);
    });
    return rail;
  }

  /* ===== «المزيد» لأي نص مقطوع (طلب إهاب 19 ديسمبر) ===== */
  function moreTarget(e) {
    var a = e.closest ? e.closest('a') : null;
    return a || e;
  }
  function enableMore(root) {
    var scope = root || document.body;
    if (!scope || !scope.querySelectorAll) return;
    /* (١/١ — طلب إيهاب) ممنوع «المزيد» جوه أي كارت خبر أو معلومة: الكتاب هو المدخل الوحيد */
    if (scope.closest && scope.closest('.card,article,.icard,.t3card,.daily,.dcard,.hcard')) return;
    var leaves = scope.querySelectorAll('h1,h2,h3,h4,p,span,strong,em,div,li');
    for (var i = 0; i < leaves.length; i++) {
      var e = leaves[i];
      if (e.children.length && !/^(A|B|EM|STRONG|SPAN|SMALL|I)$/.test(e.firstElementChild.tagName)) continue;
      if (e.getAttribute('data-more-ready')) continue;
      if (e.closest('.more-btn')) continue;
      /* (١/١ — طلب إيهاب) ممنوع «المزيد» جوه أي كارت خبر/معلومة: الكتاب هو المدخل الوحيد */
      if (e.closest('.card,article,.icard,.t3card,.daily,.dcard,.hcard,.daily-body,.daily-more')) { e.setAttribute('data-more-ready', '1'); continue; }
      if (e.classList.contains('is-clamped')) { e.setAttribute('data-more-ready', '1'); continue; }
      var host0 = e.parentNode;
      if (host0 && host0.querySelector && host0.querySelector(':scope > .more-btn')) { e.setAttribute('data-more-ready', '1'); continue; }
      if (e.closest('.breaking-item')) continue;   // «عاجل» ليه رابطه الكامل أصلاً
      if (e.closest('.co-row') || e.classList.contains('co-name')) continue;   // صف الشركة كله بيتداس عليه
      if (e.closest('.mt-mvr') || e.closest('.mt-ex') || e.closest('.mt-sec-r')) continue;   // بلوك السوق النهاردة: قص بالنقط بس
      var txt = (e.textContent || '').trim();
      if (txt.length < 24) { e.setAttribute('data-more-ready', '1'); continue; }
      var cs = getComputedStyle(e);
      var clamped = (cs.webkitLineClamp && cs.webkitLineClamp !== 'none') || cs.textOverflow === 'ellipsis' || cs.overflow === 'hidden';
      if (!clamped) { e.setAttribute('data-more-ready', '1'); continue; }
      var over = e.scrollWidth > e.clientWidth + 2 || e.scrollHeight > e.clientHeight + 2;
      // النص المقطوع بالـline-clamp مابيبانش دايمًا في scrollHeight، فبنحكم بالطول كمان
      if (!over && !(txt.length > 90)) { e.setAttribute('data-more-ready', '1'); continue; }
      e.setAttribute('data-more-ready', '1');
      var btn = el('button', 'more-btn', 'المزيد');
      btn.type = 'button';
      (function (node, button) {
        button.addEventListener('click', function (ev) {
          ev.preventDefault(); ev.stopPropagation();
          var open = node.classList.toggle('more-open');
          button.textContent = open ? 'أقل' : 'المزيد';
          if (!open) {
            var host = node.closest('article,.icard,.t3card,.dcard,.card,.ss-card,.hcard');
            if (host) { try { host.scrollIntoView({ block: 'nearest' }); } catch (err) {} }
          }
        });
      })(e, btn);
      var t = moreTarget(e);
      if (t.parentNode) t.parentNode.insertBefore(btn, t.nextSibling);
    }
  }
  var _moreTimer = 0;
  function scheduleMore() {
    if (_moreTimer) return;
    _moreTimer = setTimeout(function () {
      _moreTimer = 0;
      try { enableMore(document.body); } catch (e) {}
    }, 180);
  }
  try {
    new MutationObserver(scheduleMore).observe(document.body, { childList: true, subtree: true });
  } catch (e) {}
  window.addEventListener('load', scheduleMore);

  /* ===== المحفوظات: تقسيم بالتاريخ + فلتر تاب + البحث فوقها ===== */
  var K_SAVED_TAB = 'nabd.savedtab.v1';
  var K_SEARCHLOG = 'nabd.searches.v1';
  var K_WANTED = 'nabd.wanted.v1';
  var savedTabFilter = readJSON(K_SAVED_TAB, 'all');
  var SAVED_GROUPS = [['today', 'النهاردة'], ['yesterday', 'أمس'], ['week', 'آخر أسبوع'], ['older', 'أقدم']];

  function savedDayGroup(iso) {
    var d = new Date(iso || 0), now = new Date();
    var t0 = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
    var t = d.getTime();
    if (t >= t0) return 'today';
    if (t >= t0 - 86400000) return 'yesterday';
    if (t >= t0 - 6 * 86400000) return 'week';
    return 'older';
  }

  function logSearch(q, n) {
    q = (q || '').trim();
    if (q.length < 2) return;
    var log = readJSON(K_SEARCHLOG, []);
    var last = log[log.length - 1];
    if (last && last.q === q && (Date.now() - last.t) < 10000) { last.n = n; last.t = Date.now(); }
    else log.push({ q: q, n: n, t: Date.now() });
    if (log.length > 200) log = log.slice(-200);
    writeJSON(K_SEARCHLOG, log);
    if (n === 0) {
      var w = readJSON(K_WANTED, {});
      var k = q.toLowerCase();
      if (!w[k]) w[k] = { q: q, c: 0, t: 0 };
      w[k].c++; w[k].t = Date.now();
      writeJSON(K_WANTED, w);
    }
  }

  function wantedList() {
    var w = readJSON(K_WANTED, {}), out = [];
    Object.keys(w).forEach(function (k) { out.push(w[k]); });
    out.sort(function (a, b) { return (b.c - a.c) || (b.t - a.t); });
    return out;
  }

  function renderSaved() {
    feedEl.innerHTML = '';
    stateEl.hidden = true;
    var all = saved.slice();
    var counts = {};
    all.forEach(function (s) { if (s.tab) counts[s.tab] = (counts[s.tab] || 0) + 1; });
    var bar = el('div', 'sv-filters');
    var chips = [['all', 'الكل', all.length]];
    Object.keys(counts).forEach(function (t) { chips.push([t, TAB_NAME[t] || t, counts[t]]); });
    chips.forEach(function (c) {
      var b = el('button', 'sv-chip' + (savedTabFilter === c[0] ? ' on' : ''), c[1] + ' · ' + c[2]);
      b.type = 'button';
      b.addEventListener('click', function () { savedTabFilter = c[0]; writeJSON(K_SAVED_TAB, savedTabFilter); render(); });
      bar.appendChild(b);
    });
    feedEl.appendChild(bar);
    var list = savedTabFilter === 'all' ? all : all.filter(function (s) { return s.tab === savedTabFilter; });
    if (!list.length) {
      showState('مفيش محفوظات في القسم ده', 'دوس على أيقونة الحفظ في أي خبر، وهتلاقيه هنا — والمحفوظ بيفضل على جهازك حتى بعد ما يخرج من الفيد.', 'كل المحفوظات', function () { savedTabFilter = 'all'; writeJSON(K_SAVED_TAB, 'all'); render(); });
      return;
    }
    SAVED_GROUPS.forEach(function (g) {
      var items = list.filter(function (s) { return savedDayGroup(s.published) === g[0]; })
        .sort(function (a, b) { return (b.published || '').localeCompare(a.published || ''); });
      if (!items.length) return;
      var h = el('div', 'sv-head');
      h.appendChild(el('strong', null, g[1]));
      h.appendChild(el('span', 'sv-n', String(items.length)));
      feedEl.appendChild(h);
      items.forEach(function (i) { feedEl.appendChild(card(i, { showTab: true })); });
    });
    try { enableMore(feedEl); } catch (e) {}
  }


  /* ===== شريط الأرقام الحية تحت صف الأقسام (بندان 28 و29) ===== */
  function liveBox(kind) {
    var b = el('div', 'lbox' + (kind ? ' lbox-' + kind : ''));
    return b;
  }
  function liveStrip(tab) {
    var rail = el('div', 'lstrip');
    rail.setAttribute('aria-label', 'أرقام حية');
    if (tab === 'sport') {
      var scores = {};
      ((numDoc && numDoc.items) || []).forEach(function (x) {
        if (x.group === 'رياضة' && x.label) scores[x.label] = x;
      });
      var seenPair = {};
      function pairKey(h, a) { return (h || '') + '×' + (a || ''); }
      function mRow(m, showLeague) {
        var sc = scores[pairKey(m.home, m.away)];
        /* (٣١/١٢ — طلب الأب) صف مفيهوش وقت ولا حالة ولا نتيجة = صف مكسور، يتشال */
        if (!sc && !String(m.time || '').trim() && !String(m.state || '').trim() && !String(m.score || '').trim()) return null;
        var started = !!(sc && sc.value && !sc.kickoff && !/مابدأش/.test(sc.state || '') && !/مابدأش/.test(sc.note || ''));
        var row = el('div', 'lb-match');
        row.appendChild(el('div', 'lb-main', teamEN(m.home) + ' × ' + teamEN(m.away)));
        var meta = el('div', 'lb-mrow');
        /* (٣١/١٢ — طلب الأب) «خانة الحالة» تبان نص مش نقطة بس:
           جارية/انتهت + النتيجة من المصدر، ولو مفيش نتيجة يبان الوقت زي ما هو */
        var _ms = matchState(m);
        var _mtxt = (_ms === 'live' ? 'جارية' : (_ms === 'finished' ? 'انتهت' : ''));
        var _sc = String(m.score || '').replace(/\s*-\s*/, '-');
        var _val = started ? sc.value : (m.time || '');
        if (!started && _mtxt) {
          _val = ((m.time || '') ? (m.time + ' · ') : '') + _mtxt + (_sc ? ' ' + _sc : '');
        }
        var mv = el('span', 'lb-val', _val);
        if (_mtxt) { try { mv.classList.add('lb-sm'); } catch (e) {} }   /* حالة+نتيجة في سطر واحد */
        mv.appendChild(matchDot(_ms));
        meta.appendChild(mv);
        var sub;
        if (started) {
          sub = (sc.state || (/انتهت/.test(sc.note || '') ? 'انتهت' : 'جارية')) || 'النتيجة';
          if (sc.note && /·/.test(sc.note)) sub += ' · ' + sc.note.split('·')[1].trim();
        } else if (m.date && m.date !== (egFix && egFix.date)) {
          var dd = new Date(m.date + 'T00:00:00');
          var MM = ['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر'];
          sub = 'بتوقيت القاهرة · ' + (isNaN(dd.getTime()) ? m.date : dd.getDate() + ' ' + MM[dd.getMonth()]);
        } else {
          sub = (showLeague && m.league ? m.league + ' · ' : '') + 'بتوقيت القاهرة';
        }
        meta.appendChild(el('span', 'lb-sub', sub));
        row.appendChild(meta);
        if (started && sc && sc.scorers && sc.scorers.length) {
          var byTeam = {};
          sc.scorers.forEach(function (g0) {
            var k = g0.team || '';
            byTeam[k] = byTeam[k] || [];
            byTeam[k].push((g0.player || '') + ' ' + (g0.minute || ''));
          });
          var line = isEN()
            ? Object.keys(byTeam).map(function (k) { return teamEN(k) + ' ' + byTeam[k].length; }).join(' · ')
            : Object.keys(byTeam).map(function (k) { return k + ': ' + byTeam[k].join('، '); }).join(' · ');
          row.appendChild(el('div', 'lb-scorers', (isEN() ? 'Scorers — ' : 'الهدافين — ') + line));
        }
        return row;
      }
      function mBox(title, badge, items, subtitle) {
        var c = el('div', 'lbox lbox-match');
        var head = el('div', 'lb-top lb-comp', title);
        if (badge) head.appendChild(el('span', 'lb-badge', badge));
        c.appendChild(head);
        if (subtitle) c.appendChild(el('div', 'lb-sub lb-comp-sub', subtitle));
        var list = el('div', 'lb-matches');
        items.forEach(function (m) { var _r = mRow(m, !!badge); if (_r) list.appendChild(_r); });
        if (!list.children.length) return null;
        c.appendChild(list);
        return c;
      }
      // (٢/١ — قرار إيهاب ٢١/١٢) today = كل ماتشات النهاردة، وtoday_eg = الأندية المصرية بس
      // فالخانة الذهبية بتاخد today_eg، والباقي بيتوزع على البطولات بترتيب الوقت.
      var egToday = (egFix && (egFix.today_eg || egFix.today)) ? (egFix.today_eg || egFix.today).slice() : [];
      var egNext = (egFix && egFix.matches) ? egFix.matches.slice() : [];
      var allToday = (egFix && egFix.all && egFix.all.length) ? egFix.all.slice() : ((fixtures && fixtures.matches) || []).slice();
      var groups = [], gmap = {};
      var egKeys = {};
      egToday.forEach(function (m) { egKeys[pairKey(m.home, m.away)] = 1; seenPair[pairKey(m.home, m.away)] = 1; });
      allToday.forEach(function (m) {
        if (!m.home || !m.away) return;
        var k = pairKey(m.home, m.away);
        if (egKeys[k] || seenPair[k]) return;
        seenPair[k] = 1;
        var lg = m.league || 'ماتشات';
        if (!gmap[lg]) { gmap[lg] = { league: lg, items: [] }; groups.push(gmap[lg]); }
        gmap[lg].items.push(m);
      });
      function _finLast(m) { return matchState(m) === 'finished' ? 1 : 0; }
      groups.forEach(function (g) { g.items.sort(function (a, b) { return (_finLast(a) - _finLast(b)) || String(a.time || '').localeCompare(String(b.time || '')); }); });
      groups.sort(function (a, b) { return String(a.items[0].time || '').localeCompare(String(b.items[0].time || '')); });
      if (!egToday.length && !egNext.length && !groups.length) return null;
      var head0 = el('div', 'lstrip-head');
      var dstr = '';
      var dref = (egFix && egFix.date) || (fixtures && fixtures.date) || '';
      if (dref) {
        var d0 = new Date(dref + 'T00:00:00');
        if (!isNaN(d0.getTime())) {
          var M0 = ['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر'];
          dstr = d0.getDate() + ' ' + M0[d0.getMonth()] + ' ' + d0.getFullYear();
        }
      }
      var nToday = egToday.length + groups.reduce(function (a, g) { return a + g.items.length; }, 0);
      head0.textContent = 'ماتشات ' + (dstr || 'النهاردة') + ' · ' + nToday + ' ماتش · بتوقيت القاهرة';
      var _bx;
      if (egToday.length) {
        _bx = mBox('الأندية المصرية', 'مصري', egToday);
        if (_bx) rail.appendChild(_bx);
      } else if (egNext.length) {
        var near = egNext.slice(0, 3);
        _bx = mBox('الدوري المصري', 'الجولة الجاية', near,
          (egNext[0].round || '') + ' — أقرب ' + near.length + ' ماتشات');
        if (_bx) rail.appendChild(_bx);
      }
      groups.forEach(function (g) { var _b = mBox(g.league, '', g.items); if (_b) rail.appendChild(_b); });
      if (!rail.children.length) return null;
      var wrapS = el('div', 'lstrip-wrap');
      wrapS.appendChild(head0);
      wrapS.appendChild(rail);
      return wrapS;
    }
    if (tab === 'markets' || tab === 'stocks') {
      if (!numDoc || !numDoc.items) return null;
      var want = (tab === 'markets') ? ['عملات', 'ذهب وفضة', 'بورصة ونفط'] : ['بورصة ونفط', 'عملات'];
      var put = 0;
      numDoc.items.forEach(function (it) {
        if (want.indexOf(it.group) < 0) return;
        var c = liveBox(it.group === 'عملات' ? 'fx' : 'gold');
        c.appendChild(el('div', 'lb-top', it.label || ''));
        var val = it.value != null ? String(it.value) : ((it.buy != null ? it.buy : '') + (it.sell != null ? ' / ' + it.sell : ''));
        c.appendChild(el('div', 'lb-val', val || '—'));
        if (it.time || it.at) c.appendChild(el('div', 'lb-sub', it.time || ('تحديث ' + it.at)));
        c.appendChild(el('div', 'lb-src', 'مصدر: ' + (it.source || '') + (it.at ? ' · ' + it.at : '')));
        rail.appendChild(c);
        put++;
      });
      return put ? rail : null;
    }
    if (tab === 'global') {
      if (!worldDoc || !worldDoc.regions) return null;
      var want = ['أمريكا', 'أوروبا', 'الخليج', 'آسيا'];
      var picked = [];
      want.forEach(function (rn) {
        var reg = worldDoc.regions.filter(function (r) { return r.name === rn; })[0];
        if (reg && reg.items && reg.items.length) picked.push(reg.items[0]);
      });
      if (!picked.length) return null;
      picked.forEach(function (it) {
        var c = liveBox('index');
        c.appendChild(el('div', 'lb-top', it.name || ''));
        var v = (it.value == null) ? 'غير منشور' : Number(it.value).toLocaleString('en-US', { maximumFractionDigits: 2 });
        c.appendChild(el('div', 'lb-val', v));
        if (it.change != null) {
          var ch = Number(it.change);
          c.appendChild(el('div', 'lb-chg' + (ch < 0 ? ' down' : ''), (ch > 0 ? '+' : '') + ch.toFixed(2) + '%'));
        }
        c.appendChild(el('div', 'lb-sub', 'مصدر: ' + (it.source || '') + ' · ' + (it.at || '')));
        rail.appendChild(c);
      });
      return rail;
    }
    if (tab === 'weather') {
      if (!weatherDoc || !weatherDoc.places) return null;
      // (٣١/١٢) الشريط لازم يلف على الـ27 محافظة كلها، مش محافظتين بس
      var list = weatherDoc.places.slice();
      if (!list.length) return null;
      list.forEach(function (pl) {
        var c = liveBox('weather');
        c.appendChild(el('div', 'lb-top', pl.name));
        c.appendChild(el('div', 'lb-val', (pl.temp == null ? '—' : pl.temp + '°')));
        c.appendChild(el('div', 'lb-sub', (pl.cond || '') + (pl.max == null ? '' : ' · ' + pl.min + '° / ' + pl.max + '°')));
        c.appendChild(el('div', 'lb-src', 'مصدر: ' + (pl.source || 'open-meteo.com') + ' · ' + (pl.at || '')));
        rail.appendChild(c);
      });
      return rail;
    }
    return null;
  }


  /* ترتيب موحّد لأول التاب: الشريط الحي، بعده «ملخص أمس»، وبعده باقي المحتوى */
  function orderMain() {
    var mn = document.getElementById('main');
    if (!mn) return;
    var dg = document.getElementById('digest-card');
    if (dg && dg.parentNode === mn && activeTab === 'info') dg.hidden = true;
    /* ترتيب أعلى التاب (طلب إيهاب ٢٢/١٢): عاجل ← أهم الأخبار ← ملخص أمس ← المربعات المثبتة ← باقي الأخبار */
    var seq = [];
    var bk = document.getElementById('breaking');
    /* شريط التابات فوق، وعاجل أول حاجة جوه المحتوى (تحت التابات مباشرة) */
    if (bk && bk.parentNode && bk.parentNode !== mn) { mn.insertBefore(bk, mn.firstChild); }
    if (bk && bk.parentNode === mn) seq.push(bk);
    ['top3'].forEach(function (id) {
      var e = document.getElementById(id);
      if (e && e.parentNode === mn) seq.push(e);
    });
    var ix = mn.querySelector(':scope > .idx-row');
    if (ix) seq.push(ix);
    var st = mn.querySelector(':scope > .lstrip') || mn.querySelector(':scope > .lstrip-wrap');
    if (st) seq.push(st);
    ['markets', 'wboxes', 'stocks-top', 'search-stocks', 'updated', 'feed', 'more-wrap', 'stocks-list', 'state'].forEach(function (id) {
      var e = document.getElementById(id);
      if (e && e.parentNode === mn && e !== dg && seq.indexOf(e) === -1) seq.push(e);
    });
    /* «ملخص أمس» آخر عنصر في التاب — بعد «باقي الأخبار» (طلب إيهاب ٢٢/١٢) */
    if (dg && dg.parentNode === mn) seq.push(dg);
    seq.forEach(function (e) { mn.appendChild(e); });
  }

  /* منع تكرار نفس الخبر في نفس التاب (حتى لو جاي من مصدرين بعنوانين قريبين) */
  function _dupWords(t) {
    return (t || '').replace(/[أإآ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه')
      .replace(/[^\w\s\u0600-\u06FF]/g, ' ').split(/\s+/).filter(function (w) { return w.length > 2; });
  }
  function dedupeList(list) {
    var out = [], seen = [];
    (list || []).forEach(function (it) {
      if (it && (it.corp_event || it.econ_event ||
          /foudalens\.com|tradingview\.com/.test(it.url || '') ||
          /فودا|TradingView|البنك المركزي/.test(it.source || ''))) { out.push(it); return; }
      var k = _dupWords(it && it.title);
      if (!k.length) { out.push(it); return; }
      var mine = {};
      k.forEach(function (w) { mine[w] = 1; });
      for (var i = 0; i < seen.length; i++) {
        var inter = 0;
        for (var w in mine) if (seen[i][w]) inter++;
        var denom = Math.max(1, Math.min(k.length, seen[i].__n || k.length));
        if (inter / denom >= 0.7) return;
      }
      mine.__n = k.length;
      seen.push(mine);
      out.push(it);
    });
    return out;
  }
  function langOK(it) { return !(it && it.lang === 'en'); }
  var _curRaw = currentItems;
  currentItems = function () { return dedupeList(_curRaw().filter(langOK)); };

  /* (٣١/١٢) تاب الطقس كان من غير أي محافظة — إيهاب طلب 27 محافظة بدرجاتها */
  function renderWeatherGrid() {
    var old = document.getElementById('wxgrid');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    /* (١/١ — طلب إيهاب) شبكة «الطقس في ٢٧ محافظة» كانت مكررة مع مربعات السكرول تحت — اتشالت */
    return;
    var box = document.createElement('section');
    box.id = 'wxgrid';
    box.style.cssText = 'margin:10px 0 14px;padding:12px;border-radius:14px;background:var(--card,#fff);box-shadow:0 1px 2px rgba(0,0,0,.06)';
    var h = document.createElement('div');
    h.textContent = 'الطقس في ' + weatherDoc.places.length + ' محافظة';
    h.style.cssText = 'font-weight:700;margin-bottom:8px;font-size:15px';
    box.appendChild(h);
    var g = document.createElement('div');
    g.style.cssText = 'display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px';
    weatherDoc.places.forEach(function (pl) {
      var c = document.createElement('div');
      c.style.cssText = 'padding:7px 8px;border-radius:10px;background:rgba(0,0,0,.03);font-size:12px;line-height:1.5';
      var n = document.createElement('div');
      n.textContent = pl.name || '';
      n.style.cssText = 'font-weight:600';
      var t = document.createElement('div');
      t.textContent = (pl.temp == null ? '—' : pl.temp + '°') + ' · ' + (pl.cond || '');
      var mm = document.createElement('div');
      mm.textContent = (pl.min == null ? '' : pl.min + '° / ') + (pl.max == null ? '' : pl.max + '°');
      mm.style.cssText = 'opacity:.7';
      c.appendChild(n); c.appendChild(t); c.appendChild(mm);
      g.appendChild(c);
    });
    box.appendChild(g);
    var src = document.createElement('div');
    src.textContent = 'المصدر: ' + (weatherDoc.source || 'open-meteo.com') + (weatherDoc.generated_at ? ' · ' + String(weatherDoc.generated_at).slice(11, 16) : '');
    src.style.cssText = 'margin-top:8px;font-size:11px;opacity:.65';
    box.appendChild(src);
    var mn = document.getElementById('main');
    var t3 = document.getElementById('top3');
    if (mn) mn.insertBefore(box, (t3 && t3.nextSibling) || mn.firstChild);
  }

  function render() {
    feedEl.innerHTML = '';
    stateEl.hidden = true;
    try { paintDigestCard(); } catch (e) {}
    renderBody();
    try { orderMain(); } catch (e) {}
    try { paintUpdLine(); } catch (e) {}
    try { if (isEN()) translateNode(document.body); } catch (e) {}
  }
  function renderBody() {
    // شريط الماتشات يخص تاب الرياضة بس: بنشيله الأول قبل أي تاب (حتى اللي بيرجع بدري زي البورصة)
    var _os = document.querySelector('#main > .lstrip');
    if (_os && _os.parentNode) _os.parentNode.removeChild(_os);
    var _ow = document.querySelector('#main > .lstrip-wrap');
    if (_ow && _ow.parentNode) _ow.parentNode.removeChild(_ow);
    /* (٣١/١٢) شبكة الطقس بتتشال مع أي تاب تاني — كانت بتفضل معلّقة في تاب «معلومات عامة»
       لأن renderInfo() بيرجع قبل renderWeatherGrid() فالصندوق ماكانش بيتنضف */
    var _wx = document.getElementById('wxgrid');
    if (_wx && _wx.parentNode) _wx.parentNode.removeChild(_wx);
    var oldW = document.getElementById('wboxes');
    if (oldW && oldW.parentNode) oldW.parentNode.removeChild(oldW);
    if (activeTab !== 'stocks') {
      var oix = document.querySelector('#main > .idx-row');
      if (oix && oix.parentNode) oix.parentNode.removeChild(oix);
      var slb = document.getElementById('stocks-list');
      if (slb) { slb.innerHTML = ''; slb.hidden = true; }
      /* (١/١ — طلب الأب) بلوك مؤشرات مصر مايفضلش معلّق في تاب البورصة العالمية */
      var stp = document.getElementById('stocks-top');
      if (stp) { stp.hidden = true; stp.innerHTML = ''; }
    }
    /* (١/١ — قرار الأب) العملات في تاب «أسواق» بس: أي تاب تاني مايشوفش بلوك العملات */
    if (activeTab !== 'markets') {
      var mk = document.getElementById('markets');
      if (mk) { mk.hidden = true; mk.innerHTML = ''; }
    }
    /* (١/١ — قرار الأب) تاب البورصة المصرية للمؤشرات والإفصاحات والأسهم — مفيش عملات فيه */
    if (activeTab === 'stocks') {
      var nb = document.getElementById('nums');
      if (nb) nb.hidden = true;
    }
    if (activeTab === 'books') { renderInfoBlocksOff(); renderBooks(); return; }
    if (activeTab === 'info') { renderInfoBlocksOff(); renderInfo(); return; }
    renderBreaking();
    if (activeTab === 'stocks') {
      renderStocksTab();
      try {
        var stS = liveStrip('stocks');
        var mnS = document.getElementById('main');
        if (stS && mnS) mnS.insertBefore(stS, mnS.firstChild);
      } catch (e) {}
      return;
    }
    if (activeTab === 'global') { renderWorld(); }
    if (view === 'saved') { renderSaved(); return; }
    var oldStrip = document.querySelector('#main > .lstrip');
    if (oldStrip && oldStrip.parentNode) oldStrip.parentNode.removeChild(oldStrip);
    // حاوية شريط الماتشات: لازم تتشال لما نغيّر التاب، وإلا تفضل فوق كل التابات
    var oldWrap = document.querySelector('#main > .lstrip-wrap');
    if (oldWrap && oldWrap.parentNode) oldWrap.parentNode.removeChild(oldWrap);
    var _stripTabs = ['sport', 'markets', 'stocks', 'global', 'weather'];
    if (view === 'feed' && _stripTabs.indexOf(activeTab) >= 0) {
      var sTop = liveStrip(activeTab);
      var mn = document.getElementById('main');
      var dg = document.getElementById('digest-card');
      if (sTop && mn) mn.insertBefore(sTop, (dg && dg.parentNode === mn) ? dg : mn.firstChild);
    }
    renderTop3();
    try { renderWeatherGrid(); } catch (e) {}
    renderMarkets();
    renderStocksTop();
    renderSearchStocks();

    var items = currentItems();
    if (view === 'feed') {
      var seenAbove2 = shownAbove();
      items = items.filter(function (i) { return !hiddenAbove(i, seenAbove2); });
      var _fseen2 = [];
      items = items.filter(function (i) {
        for (var _j = 0; _j < _fseen2.length; _j++) { if (sameTitle(i.title, _fseen2[_j], FEED_SAME_SIM)) return false; }
        _fseen2.push(i.title); return true;
      });
    }
    if (view === 'saved' && !items.length) {
      showState('مفيش محفوظات لسه', 'دوس على أيقونة الحفظ في أي خبر يتحفظ هنا، وهتلاقيه في الصفحة دي.', 'رجوع للأخبار', function () { view = 'feed'; render(); });
      return;
    }
    if (view === 'search' && !items.length && searchStockHits().length) {
      /* فيه أسهم مطابقة للكلمة: نعرضها فوق بدل رسالة «مفيش نتايج» اللي كانت بتتناقض معاها */
      feedEl.innerHTML = '';
      feedEl.appendChild(el('p', 'tabnote', 'مفيش أخبار بالكلمة دي، بس فيه أسهم مطابقة فوق — دوس على أي سهم يفتح كارت الشركة.'));
      stateEl.hidden = true;
      var w3 = document.getElementById('more-wrap');
      if (w3) w3.hidden = true;
      orderMain(); markSeen();
      return;
    }
    if (view === 'search' && !items.length) {
      if (archiveOffline && !archive && query.trim().length >= 2) {
        showState('محتاج نت للبحث في الأرشيف', 'البحث في أخبار النهاردة شغال، لكن أرشيف الأيام اللي فاتت محتاج نت عشان يتحمّل. اتأكد من الاتصال وجرب تاني.', 'جرب تاني', function () { archiveFailAt = 0; loadArchive(); });
        return;
      }
      var wl = wantedList().slice(0, 5).map(function (x) { return x.q; });
      var msg = 'ضفناه لقايمة «مطلوب» وهنجهزه وننزله في التاب المناسب.';
      if (wl.length) msg += ' أكتر اللي مطلوب دلوقتي: ' + wl.join(' · ');
      msg += ' دوس «انسخ المطلوب» وابعتلي القايمة، وأنا ببحثها وأضيفها.';
      showState('مفيش نتايج للبحث ده', msg, 'انسخ المطلوب', function () {
        var all = wantedList();
        var txt = all.map(function (x) { return x.q + ' (' + x.c + ')'; }).join('\n');
        var done = function (title) {
          showState(title, txt || 'مفيش قايمة لسه.', 'رجوع', function () { view = 'feed'; render(); });
        };
        try {
          if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(txt).then(function () { done('اتنسخت القايمة'); }).catch(function () { done('قايمة المطلوب'); });
          else done('قايمة المطلوب');
        } catch (e) { done('قايمة المطلوب'); }
      });
      return;
    }
    if (!items.length) { showState('لا أخبار في القسم ده دلوقتي', 'جرّب تحديث بعد شوية.'); return; }
    var frag = document.createDocumentFragment();
    if (view === 'feed') frag.appendChild(feedSub('باقي الأخبار'));
    if (activeTab === 'sport' && view === 'feed') {
      var egS = items.filter(isEgSport), wS = items.filter(function (i) { return !isEgSport(i); });
      egS.forEach(function (i) { frag.appendChild(card(i, { showTab: false })); });
      wS.forEach(function (i) { frag.appendChild(card(i, { showTab: false })); });
    } else {
      items.forEach(function (i) { frag.appendChild(card(i, { showTab: view !== 'feed' })); });
    }
    feedEl.appendChild(frag);
    orderMain();
    translateNode(feedEl);
    markSeen();
    if (view === 'feed') {
      var wrap = document.getElementById('more-wrap');
      var btn0 = document.getElementById('more');
      if (wrap) wrap.hidden = false;
      if (btn0 && !archive) btn0.textContent = 'أخبار أقدم';
      if (btn0 && archive) {
        var n0 = archive.filter(function (i) { return i.tab === activeTab; }).length;
        if (wrap) wrap.hidden = n0 === 0;
        if (n0) btn0.textContent = 'أخبار أقدم (' + n0 + ')';
      }
      paintMoreState();
    } else {
      var w2 = document.getElementById('more-wrap');
      if (w2) w2.hidden = true;
    }
  }

  function showState(title, body, actionLabel, actionFn) {
    stateEl.innerHTML = '';
    stateEl.appendChild(el('strong', null, title));
    if (body) stateEl.appendChild(el('p', null, body));
    var retry = el('button', 'primary', actionLabel || 'حدّث دلوقتي');
    retry.type = 'button';
    retry.style.maxWidth = '240px';
    retry.style.margin = '14px auto 0';
    retry.addEventListener('click', actionFn || function () { load(true); });
    stateEl.appendChild(retry);
    stateEl.hidden = false;
  }

  function markSeen() {
    if (view !== 'feed' || !data) return;
    seen[activeTab] = new Date().toISOString();
    writeJSON(K_SEEN, seen);
    paintBadges();
  }

  function paintBadges() {
    if (!data) return;
    tabs.forEach(function (b) {
      var t = b.getAttribute('data-tab');
      var badge = b.querySelector('.badge');
      if (!badge) return;
      if (!seen[t]) { badge.hidden = true; return; }
      var last = new Date(seen[t]).getTime();
      var n = data.items.filter(function (i) { return i.tab === t && new Date(i.published).getTime() > last; }).length;
      if (t === activeTab && view === 'feed') n = 0;
      badge.textContent = n > 9 ? '9+' : String(n);
      badge.hidden = n === 0;
    });
  }


  /* ===== عدّاد الزوار المخفي (5 دوسات على رقم الإصدار) ===== */
  var ABACUS = 'https://abacus.jasoncameron.dev', AB_NS = 'nabd-akhbar-news';

  function abDayKey() {
    var d = new Date();
    var p = function (n) { return (n < 10 ? '0' : '') + n; };
    return d.getFullYear() + '-' + p(d.getMonth() + 1) + '-' + p(d.getDate());
  }

  function abDailyCounter() { return 'nabd_daily_' + abDayKey(); }
  var AB_TOTAL = 'nabd_total_unique';
  function abViewsDaily() { return 'nabd_views_' + abDayKey(); }
  var AB_VIEWS_TOTAL = 'nabd_views_total';

  function deviceId() {
    try {
      var id = localStorage.getItem('nabd.device');
      if (!id) {
        id = 'd' + Math.random().toString(36).slice(2, 10) + Date.now().toString(36);
        localStorage.setItem('nabd.device', id);
      }
      return id;
    } catch (e) { return null; }
  }

  function countPageView() {
    [abViewsDaily(), AB_VIEWS_TOTAL].forEach(function (k) {
      try { fetch(ABACUS + '/hit/' + AB_NS + '/' + k, { mode: 'cors', keepalive: true }).catch(function () {}); } catch (e) {}
    });
  }

  function countUniqueVisit() {
    if (!deviceId()) return;
    try {
      if (localStorage.getItem('nabd.counted.day') !== abDayKey()) {
        localStorage.setItem('nabd.counted.day', abDayKey());
        fetch(ABACUS + '/hit/' + AB_NS + '/' + abDailyCounter(), { mode: 'cors', keepalive: true }).catch(function () {});
      }
      if (!localStorage.getItem('nabd.counted.ever')) {
        localStorage.setItem('nabd.counted.ever', '1');
        fetch(ABACUS + '/hit/' + AB_NS + '/' + AB_TOTAL, { mode: 'cors', keepalive: true }).catch(function () {});
      }
    } catch (e) {}
  }

  function fmtNum(n) {
    try { return Number(n).toLocaleString('en-US'); } catch (e) { return String(n); }
  }

  function abGet(k) {
    return fetch(ABACUS + '/get/' + AB_NS + '/' + k, { mode: 'cors' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { return (d && d.value != null) ? Number(d.value) : null; })
      .catch(function () { return null; });
  }

  var AR_MONTHS = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
  function dayTime(iso) {
    if (!iso) return '';
    var d = new Date(iso);
    if (isNaN(d.getTime())) return '';
    return d.getDate() + ' ' + AR_MONTHS[d.getMonth()] + ' · ' + fmtAt(iso);
  }
  function statSec(title, sub) {
    var s = el('div', 'stats-sec');
    var h = el('div', 'stats-sec-h');
    h.appendChild(el('span', null, title));
    if (sub) h.appendChild(el('em', null, sub));
    s.appendChild(h);
    return s;
  }
  function statLine(parent, label, value, cap, ltr) {
    var r = el('div', 'stats-line');
    var l = el('span', 'stats-lbl');
    l.appendChild(document.createTextNode(label));
    if (cap) l.appendChild(el('em', 'stats-cap', cap));
    r.appendChild(l);
    var b = el('b', 'stats-num', (value == null || value === '') ? '—' : String(value));
    if (ltr) b.setAttribute('dir', 'ltr');
    r.appendChild(b);
    parent.appendChild(r);
    return b;
  }

  function openStats() {
    var old = document.getElementById('stats');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var wrap = el('div', 'stats-overlay'); wrap.id = 'stats';
    var card = el('div', 'stats-card stats-wide');
    card.appendChild(el('h3', null, 'بيانات نبض'));
    card.appendChild(el('p', 'stats-note stats-lead', 'كل رقم هنا جاي من مصدره — مفيش رقم محسوب.'));

    /* المحتوى */
    var secC = statSec('المحتوى');
    var items = (data && data.items) || [];
    statLine(secC, 'أخبار في الفيد', fmtNum(items.length));
    var feedSrc = {};
    items.forEach(function (i) { if (i.source) feedSrc[i.source] = 1; });
    var srcVal = statLine(secC, 'مصادر', fmtNum(Object.keys(feedSrc).length));
    statLine(secC, 'آخر تحديث للفيد', dayTime(data && data.generated_at) || 'مش متاح');
    var openStatsBtn = el('button', 'stats-link');
    openStatsBtn.type = 'button';
    openStatsBtn.appendChild(el('span', null, 'الأكتر فتحًا'));
    openStatsBtn.appendChild(el('span', 'stats-link-go', 'افتح'));
    openStatsBtn.addEventListener('click', function () {
      if (wrap.parentNode) wrap.parentNode.removeChild(wrap);
      openInfoStats();
    });
    secC.appendChild(openStatsBtn);
    card.appendChild(secC);

    /* الزوار */
    var secV = statSec('الزوار', 'أجهزة مختلفة');
    var vD = statLine(secV, 'النهاردة', '…');
    var vT = statLine(secV, 'الإجمالي', '…');
    var vP = statLine(secV, 'مشاهدات الصفحة', '…', 'النهاردة / الإجمالي');
    card.appendChild(secV);

    /* الإصدار */
    var secR = statSec('الإصدار');
    var verMeta = (document.querySelector('meta[name="site-version"]') || {}).content || '';
    var builtMeta = (document.querySelector('meta[name="site-built"]') || {}).content || '';
    statLine(secR, 'النسخة', verMeta || '—');
    statLine(secR, 'آخر نشر', builtMeta ? dayTime(builtMeta) : '—');
    card.appendChild(secR);

    card.appendChild(el('p', 'stats-note', 'الزوار عدّاد على المتصفح — التقدير مش دقيق لو المستخدم مسح بياناته.'));

    var close = el('button', 'stats-close', 'تم');
    close.type = 'button';
    close.addEventListener('click', function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); });
    card.appendChild(close);
    wrap.appendChild(card);
    wrap.addEventListener('click', function (ev) { if (ev.target === wrap && wrap.parentNode) wrap.parentNode.removeChild(wrap); });
    document.body.appendChild(wrap);

    function paintVisitors(v) {
      vD.textContent = (v[0] == null) ? 'مش متاح' : fmtNum(v[0]);
      vT.textContent = (v[1] == null) ? 'مش متاح' : fmtNum(v[1]);
      if (v[2] == null && v[3] == null) vP.textContent = 'مش متاح';
      else vP.textContent = ((v[2] == null ? '—' : fmtNum(v[2])) + ' / ' + (v[3] == null ? '—' : fmtNum(v[3])));
    }
    Promise.all([abGet(abDailyCounter()), abGet(AB_TOTAL), abGet(abViewsDaily()), abGet(AB_VIEWS_TOTAL)])
      .then(paintVisitors)
      .catch(function () { paintVisitors([]); });
    setTimeout(function () {
      [vD, vT, vP].forEach(function (x) { if (x && x.textContent === '…') x.textContent = 'مش متاح'; });
    }, 3500);

    if (srcDoc) {
      srcVal.textContent = fmtNum(Object.keys(feedSrc).length) + ' من ' + fmtNum((srcDoc.groups || []).reduce(function (a, g) { return a + (g.items || []).length; }, 0));
    } else {
      fetch(SRC_URL + '?t=' + Math.floor(Date.now() / 600000), { cache: 'no-store' })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) {
          if (!d) return;
          srcDoc = d;
          var tot = (d.groups || []).reduce(function (a, g) { return a + (g.items || []).length; }, 0);
          srcVal.textContent = fmtNum(Object.keys(feedSrc).length) + ' من ' + fmtNum(tot);
        })
        .catch(function () {});
    }
  }

  var STATS_CODE = '5432';

  function askCode() {
    var old = document.getElementById('codebox');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var wrap = el('div', 'stats-overlay'); wrap.id = 'codebox';
    var card = el('div', 'stats-card');
    card.appendChild(el('h3', null, 'كود الدخول'));
    var inp = el('input', 'code-input');
    inp.type = 'tel';
    inp.inputMode = 'numeric';
    inp.autocomplete = 'off';
    inp.placeholder = '••••';
    card.appendChild(inp);
    var msg = el('p', 'code-msg', '');
    card.appendChild(msg);
    var ok = el('button', 'stats-close', 'دخول');
    ok.type = 'button';
    var cancel = el('button', 'code-cancel', 'إلغاء');
    cancel.type = 'button';
    card.appendChild(ok);
    card.appendChild(cancel);
    wrap.appendChild(card);
    document.body.appendChild(wrap);
    setTimeout(function () { try { inp.focus(); } catch (e) {} }, 60);

    function close() { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); }
    function submit() {
      if (inp.value.trim() === STATS_CODE) {
        try { localStorage.setItem(K_STATS, '1'); } catch (e) {}
        close();
        openStats();
      } else {
        msg.textContent = 'كود غلط';
        inp.value = '';
        setTimeout(close, 1200);
      }
    }
    ok.addEventListener('click', submit);
    inp.addEventListener('keydown', function (ev) { if (ev.key === 'Enter') submit(); });
    cancel.addEventListener('click', close);
    wrap.addEventListener('click', function (ev) { if (ev.target === wrap) close(); });
  }

  function bindVersionTaps() {
    var taps = 0, timer = null;
    function tap(ev) {
      var unlocked = false;
      try { unlocked = localStorage.getItem(K_STATS) === '1'; } catch (e) {}
      if (unlocked) { if (ev.cancelable) ev.preventDefault(); openStats(); return; }
      if (ev.cancelable) ev.preventDefault();
      taps++;
      clearTimeout(timer);
      timer = setTimeout(function () { taps = 0; }, 3000);
      if (taps >= 3) { taps = 0; clearTimeout(timer); askCode(); }
    }
    updatedEl.addEventListener('touchend', function (ev) {
      var t = ev.target;
      if (!t || !t.classList || !t.classList.contains('ver')) return;
      tap(ev);
    }, { passive: false });
    updatedEl.addEventListener('click', function (ev) {
      var t = ev.target;
      if (!t || !t.classList || !t.classList.contains('ver')) return;
      if (ev.detail && ev.detail > 1) return;
      tap(ev);
    });
  }

  var STALE_MIN = 20;
  function _ageMin(iso) {
    var t = Date.parse(iso || '');
    if (isNaN(t)) return null;
    return (Date.now() - t) / 60000;
  }
  /* وقت السوق: الأحد–الخميس ١٠:٠٠–١٦:٠٠ بتوقيت القاهرة.
     جوه الوقت ده أي رقم أقدم من ١٥ دقيقة يتحوّل لـ«متأخر»، وبره الوقت ٢٥ دقيقة. */
  function _marketHours() {
    try {
      var parts = new Intl.DateTimeFormat('en-US', { timeZone: 'Africa/Cairo', weekday: 'short', hour: '2-digit', minute: '2-digit', hour12: false }).formatToParts(new Date());
      var o = {};
      for (var i = 0; i < parts.length; i++) o[parts[i].type] = parts[i].value;
      var wd = { Sun: 0, Mon: 1, Tue: 2, Wed: 3, Thu: 4, Fri: 5, Sat: 6 }[o.weekday];
      var mins = (parseInt(o.hour, 10) % 24) * 60 + parseInt(o.minute, 10);
      return wd >= 0 && wd <= 4 && mins >= 600 && mins < 960;
    } catch (e) { return false; }
  }
  function _staleLimit() { return _marketHours() ? 20 : 180; }
  function showUpdated(iso) {
    if (!iso) { updatedEl.hidden = true; return; }
    updatedEl.innerHTML = '';
    var stale = (_ageMin(iso) !== null && _ageMin(iso) > _staleLimit());
    updatedEl.classList.toggle('stale', stale);
    updatedEl.appendChild(el('span', 'live'));
    var verEl = document.querySelector('meta[name=site-version]');
    updatedEl.appendChild(el('span', null, (window.__todayLine ? window.__todayLine + ' • ' : '') +
      (stale ? 'متأخر — آخر تحديث ' : 'آخر تحديث ') + clock(iso) + ' • '));
    if (verEl) updatedEl.appendChild(el('span', 'ver', verEl.content));
    /* الأسعار: لو أقدم من الحد (١٥ دقيقة وقت السوق، ٢٥ بره) يبان عليها إنها متأخرة */
    var na = _ageMin(NUMS_AT);
    if (na !== null && na > _staleLimit()) {
      updatedEl.appendChild(el('span', 'stale-note', 'الأسعار متأخرة — آخر تحديث ' + clock(NUMS_AT)));
    }
    // (٣١/١٢) لو البيانات متأخرة: زرار تحديث واضح جنب السطر
    if (stale) {
      var b = document.createElement('button');
      b.type = 'button';
      b.textContent = 'حدّث';
      b.style.cssText = 'margin-inline-start:8px;padding:2px 10px;border-radius:999px;border:1px solid currentColor;background:transparent;color:inherit;font:inherit;font-size:12px;cursor:pointer';
      b.addEventListener('click', function (ev) { ev.preventDefault(); ev.stopPropagation(); try { if (refreshBtn) refreshBtn.click(); else location.reload(); } catch (e) { try { location.reload(); } catch (e2) {} } });
      updatedEl.appendChild(b);
    }
    updatedEl.hidden = false;
  }

  try { window.__showUpdated = showUpdated; } catch (e) {}

  /* (٣١/١٢) اسحب لتحت من أول الصفحة = تحديث */
  (function pullToRefresh() {
    var startY = null, pulled = 0, hint = null;
    function mk() {
      if (hint) return hint;
      hint = document.createElement('div');
      hint.style.cssText = 'position:fixed;top:0;left:0;right:0;height:0;overflow:hidden;display:flex;align-items:center;justify-content:center;font-size:12px;background:rgba(12,26,29,.9);color:#fff;z-index:9999;transition:height .15s';
      hint.textContent = 'اسحب للتحديث';
      document.body.appendChild(hint);
      return hint;
    }
    window.addEventListener('touchstart', function (e) {
      if (window.scrollY <= 0 && e.touches && e.touches.length === 1) { startY = e.touches[0].clientY; pulled = 0; }
      else { startY = null; }
    }, { passive: true });
    window.addEventListener('touchmove', function (e) {
      if (startY === null || !e.touches || e.touches.length !== 1) return;
      pulled = e.touches[0].clientY - startY;
      if (pulled > 0 && window.scrollY <= 0) {
        var h = Math.min(56, pulled / 2);
        mk().style.height = h + 'px';
        hint.textContent = pulled > 90 ? 'سيب للتحديث' : 'اسحب للتحديث';
      }
    }, { passive: true });
    window.addEventListener('touchend', function () {
      /* (٣١/١٢) اتشال: السحب لتحت مش بيعمل reload ولا بيعيد الافتتاحية */
      if (hint) hint.style.height = '0px';
      startY = null; pulled = 0;
    }, { passive: true });
  })();

  function skeletons() {
    feedEl.innerHTML = '';
    for (var i = 0; i < 4; i++) {
      var s = el('div', 'skeleton');
      s.appendChild(el('div', 'sk-line w40'));
      s.appendChild(el('div', 'sk-line w90'));
      s.appendChild(el('div', 'sk-line w70'));
      feedEl.appendChild(s);
    }
  }

  function applyTabs() {
    tabs.forEach(function (b) {
      var on = enabled.indexOf(b.getAttribute('data-tab')) !== -1;
      b.hidden = !on;
    });
    if (enabled.indexOf(activeTab) === -1) activeTab = enabled[0] || 'egypt';
  }

  /* ===== تاب الطقس ===== */
  /* (٣١/١٢) تابات «معلومات/كتب» مالهاش أخبار: لازم نطفي بلوكات الأخبار
     وإلا «أهم الأخبار» بتاعة التاب اللي قبله (زي الطقس) تفضل معلّقة جواها */
  function renderInfoBlocksOff() {
    try { hideNewsBlocks(); } catch (e) {}
    if (top3El) { top3El.innerHTML = ''; top3El.hidden = true; }
    if (breakingEl) { breakingEl.innerHTML = ''; breakingEl.hidden = true; }
    if (marketsEl) { marketsEl.hidden = true; }
    if (feedEl) { feedEl.innerHTML = ''; }
  }

  function hideNewsBlocks() {
    if (breakingEl) { breakingEl.hidden = true; }
    top3El.hidden = true; marketsEl.hidden = true; updatedEl.hidden = true;
    var mw = document.getElementById('more-wrap'); if (mw) mw.hidden = true;
  }


  function weatherCard(p) {
    var c = el('div', 'wcard');
    var body = el('div', 'wbody');
    var top = el('div', 'wtop');
    top.appendChild(el('span', 'wname', p.name));
    top.appendChild(el('span', 'wtemp', p.temp == null ? '—' : p.temp + '°'));
    body.appendChild(top);
    body.appendChild(el('div', 'wcond', p.cond || '—'));
    if (p.max != null && p.min != null) body.appendChild(el('div', 'wmeta', 'عليا ' + p.max + '° · دنيا ' + p.min + '°'));
    var m2 = [];
    if (p.humidity != null) m2.push('رطوبة ' + p.humidity + '%');
    if (p.wind != null) m2.push('رياح ' + p.wind + ' كم/س');
    if (m2.length) {
      var mline = el('div', 'wmeta');
      m2.forEach(function (t, i) {
        if (i) mline.appendChild(document.createTextNode(' · '));
        mline.appendChild(el('span', 'nw', t));
      });
      body.appendChild(mline);
    }
    body.appendChild(el('div', 'wsrc', p.source + ' · ' + p.at));
    c.appendChild(body);
    var b = el('button', 'wbook');
    b.type = 'button'; b.setAttribute('aria-label', 'تفاصيل الطقس');
    b.innerHTML = BOOK_SVG;
    b.addEventListener('click', function (ev) { ev.stopPropagation(); openWeatherSheet(p); });
    c.appendChild(b);
    return c;
  }

  function openWeatherSheet(p) {
    var rows = [];
    rows.push(['الحالة', p.cond || '—']);
    rows.push(['الحرارة دلوقتي', p.temp == null ? '—' : p.temp + '°']);
    if (p.feels != null) rows.push(['بيتحس كأنه', p.feels + '°']);
    if (p.max != null && p.min != null) rows.push(['عليا / دنيا', p.max + '° / ' + p.min + '°']);
    if (p.humidity != null) rows.push(['الرطوبة', p.humidity + '%']);
    if (p.wind != null) rows.push(['الرياح', p.wind + ' كم/س']);
    rows.push(['المصدر', p.source]);
    rows.push(['آخر قراءة', p.at]);
    openInfoSheet('weathersheet', p.name, 'الطقس', rows, p.fact || null, null, 'هل تعلم');
  }

  /* ===== تاب البورصة العالمية: مربعات بلاد بسكرول جوه كل مربع ===== */
  function countryBox(title, rows) {
    var box = el('div', 'wbox');
    box.appendChild(el('div', 'wbox-h', title));
    var list = el('div', 'wbox-list');
    rows.forEach(function (r) {
      var row = el('div', 'wbox-row');
      row.appendChild(el('span', 'wbox-n', r.name));
      var right = el('span', 'wbox-r');
      var wv = el('b', 'wbox-v', r.val);
      if (r.live !== false) wv.appendChild(priceDot(r.atIso));
      right.appendChild(wv);
      if (r.chg != null && !isNaN(r.chg)) {
        var cEl = el('span', 'wbox-c' + (r.chg < 0 ? ' down' : ''), (r.chg >= 0 ? '+' : '') + Number(r.chg).toFixed(2) + '%');
        cEl.setAttribute('dir', 'ltr');
        right.appendChild(cEl);
      }
      row.appendChild(right);
      if (r.tap) row.addEventListener('click', r.tap);
      list.appendChild(row);
    });
    box.appendChild(list);
    return box;
  }

  function egIndexBox() {
    var rows = [];
    [['EGX30', 'EGX30'], ['EGX70', 'EGX70'], ['EGX100', 'EGX100'], ['EGX33 الشريعة', 'EGX33 الشريعة']].forEach(function (p) {
      var hit = findNum(p[1]);
      if (!hit) return;
      var v = String(hit.it.value || '');
      var m = v.match(/^(.*?)\s*\(([+-]?[0-9.]+)%\)\s*$/);
      rows.push({
        name: p[0], val: m ? m[1] : v, chg: m ? parseFloat(m[2]) : null, atIso: NUMS_AT,
        tap: (function (gi, ii) { return function () { openNumSheet(gi, ii); }; })(hit.gi, hit.ii)
      });
    });
    return countryBox('مصر', rows);
  }

  function renderWorld() {
    var mn = document.getElementById('main');
    if (!mn) return;
    var boxes = el('div', 'wboxes');
    boxes.id = 'wboxes';
    boxes.appendChild(egIndexBox());
    if (worldDoc) {
      worldDoc.regions.forEach(function (r) {
        boxes.appendChild(countryBox(r.name, r.items.map(function (it) {
          return {
            name: it.name, val: idxVal(it.value), chg: it.change, atIso: worldDoc.generated_at,
            tap: (function (x) { return function () { openWorldSheet(x); }; })(it)
          };
        })));
      });
    }
    mn.appendChild(boxes);
  }

  function idxVal(v) {
    var dec = Math.abs(v) >= 1000 ? 2 : (Math.abs(v) >= 10 ? 2 : 3);
    try { return Number(v).toLocaleString('en-US', { minimumFractionDigits: dec, maximumFractionDigits: dec }); }
    catch (e) { return String(v); }
  }

  function worldRow(it) {
    var row = el('div', 'mrow');
    var body = el('div', 'mbody');
    var top = el('div', 'mtop');
    top.appendChild(el('span', 'mname', it.name));
    top.appendChild(el('span', 'mval', idxVal(it.value)));
    body.appendChild(top);
    var meta = el('div', 'mmeta');
    var up = (it.change || 0) >= 0;
    var chgEl = el('span', 'mchg' + (up ? '' : ' down'), (it.change == null ? '—' : (up ? '+' : '') + it.change.toFixed(2) + '%'));
    chgEl.setAttribute('dir', 'ltr');
    meta.appendChild(chgEl);
    meta.appendChild(el('span', 'mdelay', it.delay + ' · ' + it.at));
    body.appendChild(meta);
    row.appendChild(body);
    var b = el('button', 'wbook');
    b.type = 'button'; b.setAttribute('aria-label', 'مصدر الرقم');
    b.innerHTML = BOOK_SVG;
    b.addEventListener('click', function (ev) { ev.stopPropagation(); openWorldSheet(it); });
    row.appendChild(b);
    return row;
  }

  function openWorldSheet(it) {
    var rows = [
      ['القيمة', idxVal(it.value)],
      ['التغيير', (it.change == null ? '—' : (it.change >= 0 ? '+' : '') + it.change.toFixed(2) + '%')],
      ['التأخير', it.delay],
      ['المصدر', it.source],
      ['آخر قراءة', it.at]
    ];
    openInfoSheet('worldsheet', it.name, 'البورصة العالمية', rows, it.fact || null, null, 'هل تعلم');
  }

  function openInfoSheet(id, title, sub, rows, note, link, noteLabel, fact) {
    var old = document.getElementById(id);
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var wrap = el('div', 'ss-backdrop'); wrap.id = id;
    var card = el('div', 'ss-card');
    card.appendChild(el('div', 'ss-grab'));
    var closeBtn = el('button', 'ss-close', '×');
    closeBtn.type = 'button'; closeBtn.setAttribute('aria-label', 'إغلاق');
    card.appendChild(closeBtn);
    card.appendChild(el('h3', 'ss-title', title));
    card.appendChild(el('div', 'ss-meta', sub));
    var tbl = el('div', 'fund-table');
    rows.forEach(function (r) {
      var line = el('div', 'fund-row');
      line.appendChild(el('span', 'fund-k', r[0]));
      line.appendChild(el('span', 'fund-v', r[1] == null ? '—' : r[1]));
      tbl.appendChild(line);
    });
    card.appendChild(tbl);
    if (note) {
      var b = el('div', 'block meaning');
      b.appendChild(el('span', 'lbl', noteLabel || 'التفاصيل'));
      b.appendChild(el('p', null, note));
      card.appendChild(b);
    }
    if (fact) {
      var fb = el('div', 'block fact');
      fb.appendChild(el('span', 'lbl', 'هل تعلم'));
      fb.appendChild(el('p', null, fact + '\u200F'));
      card.appendChild(fb);
    }
    if (link && link.url) {
      var a = el('a', 'ss-open', link.label || 'افتح المصدر');
      a.href = link.url; a.target = '_blank'; a.rel = 'noopener noreferrer';
      card.appendChild(a);
    }
    wrap.appendChild(card);
    document.body.appendChild(wrap);
    requestAnimationFrame(function () { wrap.classList.add('in'); });
    function close() {
      wrap.classList.remove('in');
      setTimeout(function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); }, 220);
    }
    closeBtn.addEventListener('click', close);
    wrap.addEventListener('click', function (ev) { if (ev.target === wrap) close(); });
  }

  function loadWeather() {
    return fetch(WEATHER_URL + '?t=' + Date.now(), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { weatherDoc = d; if (activeTab === 'weather') render(); })
      .catch(function () {
        if (activeTab === 'weather' && !weatherDoc) {
          feedEl.innerHTML = ''; hideNewsBlocks();
          showState('مش قادر يجيب الطقس', 'اتأكد من الاتصال وجرّب تحديث.');
        }
      });
  }

  function loadWorld() {
    return fetch(WORLD_URL + '?t=' + Date.now(), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { worldDoc = d; if (activeTab === 'global') render(); })
      .catch(function () {
        if (activeTab === 'global' && !worldDoc) {
          feedEl.innerHTML = ''; hideNewsBlocks();
          showState('مش قادر يجيب البورصات العالمية', 'اتأكد من الاتصال وجرّب تحديث.');
        }
      });
  }

  /* ===== تاب معلومات عامة ===== */
  /* ===== tab: books - accordion sections (arabic open by default, english closed) ===== */
  var booksDocs = {}, booksOpen = { ar: false, en: false }, bookCats = { ar: {}, en: {} };
  var BK_CHEV = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';
  function loadBooks(lang) {
    if (booksDocs[lang]) return Promise.resolve(booksDocs[lang]);
    return loadOffline('books-' + lang + '.json')
      .then(function (res) { var d = res.d; if (d && d.books && d.books.length) booksDocs[lang] = d; return booksDocs[lang]; })
      .catch(function () { return null; });
  }
  var bookSums = {}, bookSumsLoad = {};
  function loadBookSums(lang) {
    var L = lang === 'en' ? 'en' : 'ar';
    if (bookSums[L]) return Promise.resolve(bookSums[L]);
    if (bookSumsLoad[L]) return bookSumsLoad[L];
    bookSumsLoad[L] = loadOffline('books-summaries-' + L + '.json')
      .then(function (res) { var d = res.d; bookSums[L] = (d && d.summaries) || {}; return bookSums[L]; })
      .catch(function () { bookSums[L] = {}; return bookSums[L]; });
    return bookSumsLoad[L];
  }
  function bookLink(b) {
    if (!b) return '#';
    if (b.url) return b.url;
    if (b.pdf) return b.pdf;
    var q = encodeURIComponent(String(b.title || '') + ' ' + String(b.author || ''));
    return 'https://www.google.com/search?tbm=bks&q=' + q;
  }
  function openBookSheet(b, en) {
    var old = document.getElementById('booksheet');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var wrap = el('div', 'ss-backdrop'); wrap.id = 'booksheet';
    var card = el('div', 'ss-card bks-card');
    card.setAttribute('dir', 'rtl');
    card.appendChild(el('div', 'ss-grab'));
    var closeBtn = el('button', 'ss-close', '\u00d7');
    closeBtn.type = 'button'; closeBtn.setAttribute('aria-label', 'إغلاق');
    card.appendChild(closeBtn);
    var ttl = el('h3', 'ss-title', b.title || '');
    if (en) ttl.setAttribute('dir', 'ltr');
    card.appendChild(ttl);
    var meta = (b.author || '') + (b.year ? ' \u00b7 ' + b.year : '');
    if (meta) { var mEl = el('div', 'ss-meta', meta); if (en) mEl.setAttribute('dir', 'ltr'); card.appendChild(mEl); }
    var body = el('div', 'bks-body');
    body.setAttribute('dir', 'rtl');
    body.appendChild(el('p', 'bks-note', 'بنجيب الملخص…'));
    card.appendChild(body);
    var foot = el('div', 'bks-foot');
    var bookA = document.createElement('a');
    bookA.className = 'bk-btn bk-btn-main';
    bookA.href = bookLink(b); bookA.target = '_blank'; bookA.rel = 'noopener noreferrer';
    bookA.textContent = 'الكتاب';
    foot.appendChild(bookA);
    var done = el('button', 'primary', 'تمام'); done.type = 'button';
    foot.appendChild(done);
    card.appendChild(foot);
    wrap.appendChild(card);
    function close() { wrap.classList.remove('in'); setTimeout(function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); }, 200); }
    done.addEventListener('click', close);
    closeBtn.addEventListener('click', close);
    wrap.addEventListener('click', function (ev) { if (ev.target === wrap) close(); });
    document.body.appendChild(wrap);
    requestAnimationFrame(function () { wrap.classList.add('in'); });
    loadBookSums(en ? 'en' : 'ar').then(function (map) {
      var sm = map && map[b.slug || b.title];
      body.innerHTML = '';
      if (sm) {
        if (sm.oneLine) body.appendChild(el('p', 'bks-one', sm.oneLine));
        var chips = el('div', 'bks-chips');
        if (sm.readingTime) {
          var _rt = String(sm.readingTime);
          var _ar = /[\u0600-\u06FF]/.test(_rt);
          chips.appendChild(el('span', 'bks-chip', _ar ? _rt : ('حوالي ' + _rt)));
        }
        if (en) chips.querySelectorAll('span').forEach(function (e) { e.setAttribute('dir', 'auto'); });
        var _w = summaryWords(sm);
        if (_w > 0) chips.appendChild(el('span', 'bks-chip', (_w >= 900 ? 'ملخص كامل ✓ · ' : 'ملخص مختصر · ') + _w + ' كلمة'));
        if (chips.childNodes.length) body.appendChild(chips);
        if (sm.whoFor) body.appendChild(el('p', 'bks-who', sm.whoFor));
        (sm.sections || []).forEach(function (sec) {
          if (!sec) return;
          var _pts = (sec.points || []).filter(function (x) { return String(x || '').trim(); });
          var _txt = String(sec.text || sec.body || '').trim();
          if (!_txt && !_pts.length) return; // قسم فاضي: مايتعرضش
          if (sec.heading) body.appendChild(el('h4', 'bks-h', sec.heading));
          if (_txt) body.appendChild(el('p', 'bks-para', _txt));
        });
        (sm.paras || []).forEach(function (t) { body.appendChild(el('p', 'bks-para', t)); });
        var ideas = sm.keyIdeas || [];
        if (ideas.length) {
          body.appendChild(el('h4', 'bks-h', 'أهم الأفكار'));
          var ARN = ['١', '٢', '٣', '٤', '٥', '٦', '٧', '٨', '٩'];
          var list = el('div', 'bks-ideas');
          ideas.forEach(function (t, i) {
            var row = el('div', 'bks-idea');
            row.appendChild(el('span', 'bks-num', en ? String(i + 1) : (ARN[i] || String(i + 1))));
            row.appendChild(el('span', 'bks-idea-t', t));
            list.appendChild(row);
          });
          body.appendChild(list);
        }
        if ((sm.quotes || []).length) {
          body.appendChild(el('h4', 'bks-h', 'اقتباسات'));
          sm.quotes.forEach(function (q) {
            var qq = el('p', 'bks-quote', '«' + q + '»');
            qq.style.cssText = 'border-inline-start:3px solid var(--accent,#0f766e);padding-inline-start:10px;margin:6px 0;font-style:normal;opacity:.95';
            body.appendChild(qq);
          });
        }
        if (sm.take) {
          body.appendChild(el('h4', 'bks-h', 'الخلاصة'));
          body.appendChild(el('div', 'bks-take', sm.take));
        }
        body.appendChild(el('p', 'bks-src', 'الملخص مكتوب لنبض من أفكار الكتاب الأساسية.'));
        if (en) {
          body.querySelectorAll('h4,p,li,div,span').forEach(function (e) { e.setAttribute('dir', 'auto'); });
        }
      } else {
        body.appendChild(el('p', 'bks-empty', 'الملخص لسه'));
        body.appendChild(el('p', 'bks-note', 'بنكتبه، وهيظهر هنا أول ما يبقى جاهز.'));
      }
    });
  }
  function bookLevelKey(l) {
    var v = String(l || '');
    if (/مبتدئ|Beginner/i.test(v)) return 'beg';
    if (/متقدم|Advanced/i.test(v)) return 'adv';
    return 'mid';
  }
  function renderBooks() {
    hideNewsBlocks();
    try {
      if (breakingEl) breakingEl.hidden = true;
      var _d = document.getElementById('daily'); if (_d) _d.hidden = true;
      var _dg = document.getElementById('digest-card'); if (_dg) _dg.hidden = true;
    } catch (e) {}
    feedEl.innerHTML = '';
    feedEl.hidden = false;

    var page = el('section', 'books-page');
    page.id = 'books-page';
    var head = el('div', 'bk-head');
    head.appendChild(el('h2', 'bk-h', 'كتب'));
    head.appendChild(el('p', 'bk-sub', 'دليل قراءة: افتح القسم اللي تحبه، وكل قسم متقسم بتخصصاته بترتيب القراءة.'));
    var _bu = updTime((booksDocs.ar && booksDocs.ar.generated_at) || (booksDocs.en && booksDocs.en.generated_at));
    if (_bu) head.appendChild(updLine((booksDocs.ar && booksDocs.ar.generated_at) || (booksDocs.en && booksDocs.en.generated_at), '', 'updline bk-upd'));
    var totalEl = el('p', 'bk-total', '');
    totalEl.style.cssText = 'margin:2px 0 10px;font-size:.78rem;color:var(--muted)';
    head.appendChild(totalEl);
    function fullCount() {
      var n = 0, tot = 0;
      ['ar', 'en'].forEach(function (l) {
        var doc = booksDocs[l]; if (!doc) return;
        tot += doc.books.length;
        var sums = bookSums[l] || {};
        doc.books.forEach(function (b) { var s2 = sums[b.slug || b.title]; if (s2 && summaryWords(s2) >= 900) n++; });
      });
      return { n: n, tot: tot };
    }
    function paintTotal() {
      var a = booksDocs.ar ? booksDocs.ar.books.length : 0;
      var e = booksDocs.en ? booksDocs.en.books.length : 0;
      if (!a && !e) return;
      var f = fullCount();
      totalEl.textContent = (a + e) + ' كتاب · ' + a + ' عربي · ' + e + ' إنجليزي' +
        (f.tot ? ' · ملخصات كاملة: ' + f.n + ' من ' + f.tot : '');
    }
    if (offNow()) page.appendChild(offBadge());
    page.appendChild(head);
    feedEl.appendChild(page);

    var countEls = {};
    ['ar', 'en'].forEach(function (lang) {
      var en = lang === 'en';
      var open = !!booksOpen[lang];
      var sec = el('section', 'bk-sec' + (open ? ' is-open' : ''));
      var btn = el('button', 'bk-sec-h');
      btn.type = 'button';
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      btn.appendChild(el('span', 'bk-sec-t', en ? 'English' : 'عربي'));
      var n = el('span', 'bk-sec-n', booksDocs[lang] ? booksDocs[lang].books.length + (en ? ' books' : ' كتاب') : '');
      if (en) n.setAttribute('dir', 'ltr');
      countEls[lang] = n;
      btn.appendChild(n);
      var chev = el('span', 'bk-chev');
      chev.innerHTML = BK_CHEV;
      btn.appendChild(chev);
      btn.addEventListener('click', function () {
        booksOpen[lang] = !booksOpen[lang];
        renderBooks();
      });
      sec.appendChild(btn);

      var holder = el('div', 'bk-lang');
      if (en) holder.setAttribute('dir', 'ltr');
      holder.hidden = !open;
      sec.appendChild(holder);

      var search = document.createElement('input');
      search.type = 'search';
      search.className = 'bk-search';
      search.dir = en ? 'ltr' : 'rtl';
      search.placeholder = en ? 'Search by title or author…' : 'دوّر بالعنوان أو المؤلف…';
      holder.appendChild(search);
      var body = el('div', 'bk-body');
      holder.appendChild(body);
      page.appendChild(sec);

      function paint(q) {
        body.innerHTML = '';
        var doc = booksDocs[lang];
        if (!doc) { body.appendChild(el('p', 'bk-note', en ? 'Loading the list…' : 'بنجيب قايمة الكتب…')); return; }
        var cats = doc.categories || [];
        var books = doc.books || [];
        var qq = String(q || '').trim().toLowerCase();
        var shown = 0;
        cats.forEach(function (cat) {
          var list = books.filter(function (b) {
            if (b.cat !== cat) return false;
            if (!qq) return true;
            return (((b.title || '') + ' ' + (b.author || ''))).toLowerCase().indexOf(qq) !== -1;
          });
          if (!list.length) return;
          var box = el('div', 'bk-cat');
          var openMap = bookCats[lang] || (bookCats[lang] = {});
          var catOpen = qq ? true : !!openMap[cat];
          var ch = el('button', 'bk-cat-h' + (catOpen ? ' is-open' : ''));
          ch.type = 'button';
          ch.setAttribute('aria-expanded', catOpen ? 'true' : 'false');
          ch.appendChild(el('span', 'bk-cat-t', cat));
          ch.appendChild(el('span', 'bk-cat-n', list.length + (en ? ' books' : ' كتب')));
          var cchev = el('span', 'bk-chev');
          cchev.innerHTML = BK_CHEV;
          ch.appendChild(cchev);
          (function (c) {
            ch.addEventListener('click', function () {
              var m = bookCats[lang] || (bookCats[lang] = {});
              m[c] = !m[c];
              paint(search.value);
            });
          })(cat);
          box.appendChild(ch);
          if (catOpen) list.forEach(function (b, i) {
            shown++;
            var card = el('article', 'bk-item');
            var top = el('div', 'bk-top');
            top.appendChild(el('span', 'bk-step', String(i + 1)));
            top.appendChild(el('h5', 'bk-title', b.title || ''));
            if (i === 0) top.appendChild(el('span', 'bk-start', en ? 'Start here' : 'ابدأ من هنا'));
            if (b.top) {
              var tb = el('span', 'bk-top', en ? 'Top pick' : 'من أقوى الكتب');
              tb.style.cssText = 'display:inline-block;margin-inline-start:6px;padding:1px 8px;border-radius:999px;font-size:.64rem;font-weight:800;background:#7c2d12;color:#fff';
              top.appendChild(tb);
            }
            card.appendChild(top);
            var meta = (b.author || '') + (b.year ? ' · ' + b.year : '');
            if (meta) card.appendChild(el('p', 'bk-meta', meta));
            if (b.why) card.appendChild(el('p', 'bk-why', b.why));
            var _sm = (bookSums[lang] || {})[b.slug || b.title];
            if (_sm && summaryWords(_sm) > 0) {
              var _sw = summaryWords(_sm);
              var fb = el('span', 'bk-full', (_sw >= 900 ? 'ملخص كامل ✓ · ' : 'ملخص مختصر · ') + _sw + ' كلمة');
              fb.style.cssText = 'display:inline-block;margin:2px 0 4px;font-size:.68rem;font-weight:800;color:#0f766e';
              card.appendChild(fb);
            }
            if (b.level) card.appendChild(el('span', 'bk-lvl lvl-' + bookLevelKey(b.level), b.level));
            var acts = el('div', 'bk-acts');
            var bA = document.createElement('a');
            bA.className = 'bk-btn bk-btn-main';
            bA.href = bookLink(b);
            bA.target = '_blank';
            bA.rel = 'noopener noreferrer';
            bA.textContent = en ? 'The book' : 'الكتاب';
            acts.appendChild(bA);
            var bS = el('button', 'bk-btn', en ? 'Summary' : 'ملخص');
            bS.type = 'button';
            (function (bb) { bS.addEventListener('click', function () { openBookSheet(bb, en); }); })(b);
            acts.appendChild(bS);
            card.appendChild(acts);
            var freeU = b.pdf || b.free;
            if (freeU) {
              var fA = document.createElement('a');
              fA.className = 'bk-free';
              fA.href = freeU;
              fA.target = '_blank';
              fA.rel = 'noopener noreferrer';
              fA.textContent = b.pdf ? (en ? 'Free full PDF' : 'PDF كامل مجاني') : (en ? 'Free full copy' : 'نسخة كاملة مجانية');
              card.appendChild(fA);
            }
            box.appendChild(card);
          });
          body.appendChild(box);
        });
        if (!shown) body.appendChild(el('p', 'bk-note', en ? 'No book matches that search.' : 'مفيش كتاب بالاسم ده.'));
        n.textContent = booksDocs[lang] ? booksDocs[lang].books.length + (en ? ' books' : ' كتاب') : '';
      }

      if (open) {
        paint('');
        loadBooks(lang).then(function () { paint(search.value); });
        search.addEventListener('input', function () { paint(search.value); });
      } else {
        body.appendChild(el('p', 'bk-note', en ? 'Loading the list…' : 'بنجيب قايمة الكتب…'));
      }
    });
    ['ar', 'en'].forEach(function (l) {
      loadBookSums(l).then(function () { paintTotal(); });
      loadBooks(l).then(function () {
        var cx = countEls[l];
        if (cx && booksDocs[l]) cx.textContent = booksDocs[l].books.length + (l === 'en' ? ' books' : ' كتاب');
        paintTotal();
        /* (٢/١) البيانات بتوصل بعد أول رسم — سطر «آخر تحديث» يتزود لما تيجي */
        if (booksDocs[l] && booksDocs[l].generated_at && !head.querySelector('.bk-upd')) {
          head.appendChild(updLine(booksDocs[l].generated_at, '', 'updline bk-upd'));
        }
      });
    });
  }

  function renderInfo() {
    hideNewsBlocks();
    if (!infoDoc) { feedEl.appendChild(el('div', 'tabnote', 'بنجيب المعلومات…')); return; }
    var head = el('div', 'tabhead tabhead-info');
    head.appendChild(el('strong', null, 'معلومات عامة'));
    var total = 0;
    infoDoc.sections.forEach(function (s) {
      total += s.topics.length;
      (s.branches || []).forEach(function (b) { total += (b.topics || []).length; });
    });
    var ihMeta = el('div', 'ih-meta');
    ihMeta.appendChild(el('span', 'tabhead-sub', total + ' موضوع · ' + infoDoc.sections.length + ' أقسام'));
    var bl = batchLine();
    if (bl) {
      ihMeta.appendChild(el('span', 'ih-dot', '·'));
      ihMeta.appendChild(el('span', 'info-batch', bl));
    }
    var _ut = updTime(infoDoc.generated_at);
    if (_ut) {
      ihMeta.appendChild(el('span', 'ih-dot', '·'));
      ihMeta.appendChild(el('span', 'upd-inline', 'آخر تحديث ' + _ut));
    }
    head.appendChild(ihMeta);
    feedEl.appendChild(head);
    if (offNow()) feedEl.appendChild(offBadge());
    feedEl.appendChild(el('div', 'tabnote', 'كل موضوع مكتوب من المصدر المكتوب جنبه، ومترتّب من الأساسي للأعمق.'));
    feedEl.appendChild(achieveCard());
    var rl = el('div', 'readline');
    rl.id = 'readcount';
    rl.textContent = readLine();
    feedEl.appendChild(rl);
    var rb = recentBar();
    if (rb) feedEl.appendChild(rb);

    infoDoc.sections.forEach(function (s) {
      var open = (s.id === infoOpen);
      var secCount = s.topics.length + (s.branches || []).reduce(function (a, b) { return a + (b.topics || []).length; }, 0);
      var h = el('button', 'wsec wsec-btn' + (open ? ' on' : ''));
      h.type = 'button';
      h.setAttribute('data-sec', s.id);
      h.appendChild(el('span', 'wsec-dot'));
      var _nm = el('span', 'wsec-name');
      _nm.appendChild(el('strong', null, s.name));
      h.appendChild(_nm);
      h.appendChild(el('span', 'wsec-n', String(secCount)));
      h.appendChild(el('span', 'wsec-chev', open ? '▲' : '▼'));
      h.addEventListener('click', function () {
        infoOpen = open ? '' : s.id;
        render();
        if (infoOpen) {
          var card = document.querySelector('.isec-card.on');
          if (card) {
            // مفيش هيدر مثبّت خلاص، فالمحتوى بيتظبط على حرف الشاشة
            var off = 8;
            var y = card.getBoundingClientRect().top + window.pageYOffset - off;
            try { window.scrollTo({ top: Math.max(0, y) }); } catch (e) { window.scrollTo(0, Math.max(0, y)); }
          }
        }
      });
      var wrap = el('div', 'isec-card' + (open ? ' on' : ''));
      wrap.appendChild(h);
      if (open) {
        var box = el('div', 'isec-body');
        s.topics.forEach(function (tp) { box.appendChild(infoCard(s.name, tp)); });
        (s.branches || []).forEach(function (b) {
          var bOpen = (infoBranchOpen === b.id);
          var bh = el('button', 'wsec wsec-btn bsec-btn' + (bOpen ? ' on' : ''));
          bh.type = 'button';
          bh.setAttribute('data-branch', b.id);
          bh.appendChild(el('span', 'wsec-dot'));
          bh.appendChild(el('strong', null, b.name));
          bh.appendChild(el('span', 'wsec-n', String((b.topics || []).length)));
          bh.appendChild(el('span', 'wsec-chev', bOpen ? '▲' : '▼'));
          bh.addEventListener('click', function (ev) {
            ev.stopPropagation();
            infoBranchOpen = (infoBranchOpen === b.id) ? '' : b.id;
            render();
            var nc = document.querySelector('.bsec-card.on');
            if (nc) {
              var off = 74;
              var y = nc.getBoundingClientRect().top + window.pageYOffset - off;
              try { window.scrollTo({ top: Math.max(0, y) }); } catch (e) { window.scrollTo(0, Math.max(0, y)); }
            }
          });
          var bw = el('div', 'isec-card bsec-card' + (bOpen ? ' on' : ''));
          bw.appendChild(bh);
          if (bOpen) {
            var bb = el('div', 'isec-body');
            (b.topics || []).forEach(function (tp) { bb.appendChild(infoCard(b.name, tp)); });
            bw.appendChild(bb);
          }
          box.appendChild(bw);
        });
        wrap.appendChild(box);
      }
      feedEl.appendChild(wrap);
    });
  }


  function dayKey(d) {
    d = d || new Date();
    return d.getFullYear() + '-' + ('0' + (d.getMonth() + 1)).slice(-2) + '-' + ('0' + d.getDate()).slice(-2);
  }

  function _readIdsFor(k) { return (readDays && readDays[k]) || []; }
  function todayReadCount() { return _readIdsFor(dayKey()).length; }
  function weekReadCount() {
    var seen = {}, n = 0;
    for (var i = 0; i < 7; i++) {
      var d = new Date(); d.setDate(d.getDate() - i);
      _readIdsFor(dayKey(d)).forEach(function (id) { if (!seen[id]) { seen[id] = 1; n++; } });
    }
    return n;
  }
  function readStreak() {
    var n = 0, d = new Date();
    if (!_readIdsFor(dayKey(d)).length) d.setDate(d.getDate() - 1);
    while (_readIdsFor(dayKey(d)).length) { n++; d.setDate(d.getDate() - 1); if (n > 400) break; }
    return n;
  }
  function infoTotal() {
    var total = 0;
    if (infoDoc) infoDoc.sections.forEach(function (s) {
      total += (s.topics || []).length;
      (s.branches || []).forEach(function (b) { total += (b.topics || []).length; });
    });
    return total;
  }
  function didToday() { return todayReadCount() > 0 || dailyDays.indexOf(dayKey()) >= 0; }

  function markDailyDone() {
    if (didToday()) return;
    dailyDays.push(dayKey());
    if (dailyDays.length > 400) dailyDays = dailyDays.slice(-400);
    writeJSON(K_DAILY, dailyDays);
    renderDaily();
    if (activeTab === 'info') render();
  }

  function streakDays() {
    var n = 0, d = new Date();
    if (!didToday()) d.setDate(d.getDate() - 1);
    while (dailyDays.indexOf(dayKey(d)) >= 0) { n++; d.setDate(d.getDate() - 1); }
    return n;
  }

  function weekDays() {
    var d = new Date(), n = 0;
    var back = (d.getDay() + 1) % 7; // Egypt week starts Saturday
    for (var i = 0; i <= back; i++) {
      var x = new Date(); x.setDate(d.getDate() - i);
      if (dailyDays.indexOf(dayKey(x)) >= 0) n++;
    }
    return n;
  }

  function dayWord(n) {
    if (n === 1) return 'يوم';
    if (n === 2) return 'يومين';
    if (n <= 10) return n + ' أيام';
    return n + ' يوم';
  }

  function achieveCard() {
    var c = el('div', 'achv' + (didToday() ? ' done' : ''));
    var top = el('div', 'achv-top');
    top.appendChild(el('strong', 'achv-t', didToday() ? 'خلصت النهارده ✓' : 'إنجازك النهارده'));
    top.appendChild(el('span', 'achv-hint', didToday() ? 'شوفك بكرة' : 'اقرا معلومة اليوم'));
    c.appendChild(top);
    var row = el('div', 'achv-row');
    [['النهارده', todayReadCount() + ' موضوع'],
     ['الأسبوع ده', weekReadCount() + ' موضوع'],
     ['السلسلة', dayWord(readStreak())]].forEach(function (p) {
      var b = el('div', 'achv-cell');
      b.appendChild(el('span', 'achv-v', p[1]));
      b.appendChild(el('span', 'achv-k', p[0]));
      row.appendChild(b);
    });
    c.appendChild(row);
    return c;
  }

  function isRead(id) { return readTopics.indexOf(id) >= 0; }

  function updateAchieve() {
    var old = document.querySelector('.achv');
    if (old && old.parentNode) old.parentNode.replaceChild(achieveCard(), old);
    var cnt = document.getElementById('readcount');
    if (cnt) cnt.textContent = readLine();
  }

  function markRead(id) {
    /* (٣١/١٢) كل فتح موضوع يتسجل في يومه — نفس الموضوع مرتين في يوم = قراءة واحدة لليوم */
    try {
      var k = dayKey();
      if (!readDays) readDays = {};
      if (!readDays[k]) readDays[k] = [];
      if (readDays[k].indexOf(id) < 0) readDays[k].push(id);
      var keys = Object.keys(readDays).sort();
      if (keys.length > 60) keys.slice(0, keys.length - 60).forEach(function (x) { delete readDays[x]; });
      writeJSON(K_READDAY, readDays);
    } catch (e) {}
    if (isRead(id)) { updateAchieve(); return; }
    readTopics.push(id);
    writeJSON(K_READ, readTopics);
    var c = document.querySelector('.icard[data-tid="' + id + '"]');
    if (c) {
      c.classList.add('is-read');
      var t = c.querySelector('.ititle');
      if (t && !t.querySelector('.itick')) t.appendChild(el('span', 'itick', '✓ قريت'));
    }
    updateAchieve();
  }

  function readLine() {
    var total = 0, got = 0;
    if (infoDoc) infoDoc.sections.forEach(function (s) {
      s.topics.forEach(function (x) { total++; if (isRead(x.id)) got++; });
      (s.branches || []).forEach(function (b) {
        (b.topics || []).forEach(function (x) { total++; if (isRead(x.id)) got++; });
      });
    });
    /* (٢/١ — طلب إيهاب) السطر ده عدّاد قراية، مش «أقرب إضافة»: لازم يقول كده بوضوح،
       ولو صفر مايقولش «قريت 0» — يقول جملة عادية. */
    if (!got) return 'لسه ماقريتش حاجة — افتح أي موضوع وهو بيتحسب لك';
    return 'قريت ' + got + ' من ' + total + ' موضوع';
  }

  function nextFriday() {
    var d = new Date(); d.setHours(0, 0, 0, 0);
    var add = (5 - d.getDay() + 7) % 7;
    if (add === 0) add = 7;
    d.setDate(d.getDate() + add);
    return d;
  }

  /* (٣١/١٢) «أضيف حديثًا» بيتحسب من generated_at الحقيقي وعدد recent — مش أرقام مكتوبة بالإيد */
  function batchLine() {
    if (!infoDoc) return '';
    var g = infoDoc.generated_at || (infoDoc.batch && infoDoc.batch.date);
    var bd = g ? new Date(g) : null;
    if (!bd || isNaN(bd.getTime())) return '';
    var months = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
    var stamp = bd.getDate() + ' ' + months[bd.getMonth()];
    var age = (Date.now() - bd.getTime()) / 86400000;
    var n = (infoDoc.recent || []).length;
    if (age <= 7 && n > 0) return n + ' أضيف حديثًا · آخر إضافة ' + stamp;
    return 'آخر إضافة ' + stamp;
  }

  function renderDaily() {
    if (!dailyEl || !infoDoc) return;
    if (isEN()) { dailyEl.hidden = true; return; }
    var pool = [];
    infoDoc.sections.forEach(function (s) {
      s.topics.forEach(function (x) { if (x.fact) pool.push({ sec: s.name, tp: x }); });
    });
    if (!pool.length) { dailyEl.hidden = true; return; }
    var day = Math.floor(Date.now() / 86400000);
    // نفس المعلومة طول اليوم: بنحفظ اختيار اليوم، ولو الملف كبر الاختيار مايتغيرش
    var K_DAILYFACT = 'akhbar.dailyfact.v1';
    var savedDaily = readJSON(K_DAILYFACT, null);
    var byId = {};
    pool.forEach(function (p) { byId[p.tp.id] = p; });
    if (savedDaily && savedDaily.day === day && byId[savedDaily.id]) {
      dailyPick = byId[savedDaily.id];
    } else {
      dailyPick = pool[day % pool.length];
      writeJSON(K_DAILYFACT, { day: day, id: dailyPick.tp.id });
    }
    dailyEl.innerHTML = '';
    var dtitle = el('div', 'daily-title');
    dtitle.appendChild(el('span', 'daily-title-txt', 'معلومة اليوم'));
    dtitle.appendChild(el('span', 'daily-title-sub', 'حاجة تتعلمها في دقيقة'));
    dailyEl.appendChild(dtitle);
    var row = el('div', 'edge-row');
    var btn = el('button', 'daily-btn');
    btn.type = 'button';
    btn.appendChild(el('span', 'daily-k', didToday() ? 'خلصت النهارده ✓' : 'دقيقة واحدة'));
    var dailyBody = el('div', 'daily-body');
    /* (٣١/١٢) إيهاب: النص الطويل ظاهر أوي في تاب المعلومات — سطرين بس، والتفصيل ورا أيقونة الكتاب */
    var _dv = el('span', 'daily-v', dailyPick.tp.fact);
    _dv.style.cssText = 'display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;text-overflow:ellipsis';
    dailyBody.appendChild(_dv);
    dailyBody.appendChild(el('span', 'daily-src', 'المصدر: ' + (dailyPick.tp.fact_source || dailyPick.tp.source_name || 'نبض') + ' · التفصيل من أيقونة الكتاب'));
    /* (١/١ — طلب إيهاب) اتشال لينك «اقرأ التفصيل ›»: الكتاب هو المدخل الوحيد للتفاصيل */
    btn.appendChild(dailyBody);
    btn.addEventListener('click', function () { markDailyDone(); openTopic(dailyPick.sec, dailyPick.tp); });
    row.appendChild(btn);
    var dbk = el('button', 'wbook daily-book');
    dbk.type = 'button'; dbk.setAttribute('aria-label', 'اقرا المعلومة كاملة');
    dbk.innerHTML = BOOK_SVG;
    dbk.addEventListener('click', function (ev) { ev.stopPropagation(); markDailyDone(); openTopic(dailyPick.sec, dailyPick.tp); });
    row.appendChild(dbk);
    dailyEl.appendChild(row);
    dailyEl.hidden = false;
  }

  function renderTabBadge() {
    var b = tabs.filter(function (x) { return x.getAttribute('data-tab') === 'info'; })[0];
    if (!b || !infoDoc || !infoDoc.batch) return;
    var bd = new Date(infoDoc.batch.date + 'T00:00:00');
    var fresh = (Date.now() - bd.getTime()) / 86400000 <= 7 && infoDoc.batch.size > 0;
    var old = b.querySelector('.tab-badge');
    if (!fresh) { if (old) old.remove(); return; }
    if (!old) { old = el('span', 'tab-badge'); b.appendChild(old); }
    old.textContent = String(infoDoc.batch.size);
  }

  // تصفير العدادات مرة واحدة (طلب إهاب 19 ديسمبر): يبدأ العد من الأول على الجهاز
  try {
    var K_RESET = 'akhbar.reset.v1', RESET_TAG = '2026-12-19-r1';
    if (localStorage.getItem(K_RESET) !== RESET_TAG) {
      localStorage.removeItem('akhbar.info.hits.v1');
      localStorage.removeItem('akhbar.read.v1');
      localStorage.removeItem('akhbar.daily.v1');
      localStorage.removeItem('akhbar.dailyfact.v1');
      localStorage.setItem(K_RESET, RESET_TAG);
    }
  } catch (e) {}

  var K_HITS = 'akhbar.info.hits.v1';
  var infoHits = readJSON(K_HITS, {});
  function bumpHit(id) {
    try {
      infoHits[id] = (infoHits[id] || 0) + 1;
      writeJSON(K_HITS, infoHits);
    } catch (e) {}
  }
  function openInfoStats() {
    var old = document.getElementById('infostats');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var all = [];
    (infoDoc ? infoDoc.sections : []).forEach(function (s) {
      s.topics.forEach(function (tp) { all.push({ id: tp.id, title: tp.title, sec: s.name, n: infoHits[tp.id] || 0 }); });
    });
    var opened = all.filter(function (x) { return x.n > 0; });
    opened.sort(function (a, b) { return b.n - a.n || a.title.localeCompare(b.title); });
    var wrap = el('div', 'ss-backdrop'); wrap.id = 'infostats';
    var card = el('div', 'ss-card');
    card.appendChild(el('div', 'ss-grab'));
    var closeBtn = el('button', 'ss-close', '×');
    closeBtn.type = 'button'; closeBtn.setAttribute('aria-label', 'إغلاق');
    card.appendChild(closeBtn);
    card.appendChild(el('h3', 'ss-title', 'الأكتر فتحًا'));
    card.appendChild(el('div', 'ss-meta', 'العدّ على الجهاز ده بس — ' + opened.length + ' موضوع مفتوح من ' + all.length));
    if (!opened.length) {
      card.appendChild(el('p', 'horo-hint', 'لسه مفتحتش أي موضوع. افتح أي كارت برمز الكتاب وهتلاقي الترتيب هنا.'));
    } else {
      var list = el('div', 'hitlist');
      opened.slice(0, 30).forEach(function (x, i) {
        var row = el('div', 'hitrow');
        row.appendChild(el('span', 'hitrank', String(i + 1)));
        var b2 = el('div', 'hitbody');
        b2.appendChild(el('span', 'hittitle', x.title));
        b2.appendChild(el('span', 'hitsub', x.sec));
        row.appendChild(b2);
        row.appendChild(el('span', 'hitn', String(x.n)));
        list.appendChild(row);
      });
      card.appendChild(list);
    }
    card.appendChild(el('p', 'horo-note', 'الأرقام دي محفوظة على جهازك انت بس، مش مجمّعة من كل الزوار — التجميع محتاج خدمة عدّ على السيرفر لسه مش متفعّلة.'));
    var done = el('button', 'primary', 'تمام'); done.type = 'button';
    card.appendChild(done);
    wrap.appendChild(card);
    function close() { wrap.classList.remove('in'); setTimeout(function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); }, 200); }
    done.addEventListener('click', close);
    closeBtn.addEventListener('click', close);
    wrap.addEventListener('click', function (ev) { if (ev.target === wrap) close(); });
    document.body.appendChild(wrap);
    requestAnimationFrame(function () { wrap.classList.add('in'); });
  }

  function openTopic(sectionName, tp) {
    markRead(tp.id);
    bumpHit(tp.id);
    var rows = [['المصدر', tp.source_name]];
    if (tp.fact_source) rows.push(['مصدر المعلومة', tp.fact_source]);
    openInfoSheet('infosheet', tp.title, sectionName, rows, tp.body,
      { label: 'افتح المصدر', url: tp.url }, 'الموضوع', tp.fact);
  }

  function infoCard(sectionName, tp) {
    // collapsed: title only. النص والمصدر و«هل تعلم» كلهم جوه شيت رمز الكتاب
    var c = el('div', 'icard is-closed' + (isRead(tp.id) ? ' is-read' : ''));
    c.setAttribute('data-tid', tp.id);
    c.setAttribute('role', 'button');
    c.tabIndex = 0;
    var body = el('div', 'ibody');
    var h4 = el('h4', 'ititle', tp.title);
    if (tp.seq) {
      var _sq = el('span', 'iseq', String(tp.seq));
      _sq.style.cssText = 'display:inline-block;min-width:22px;margin-inline-end:6px;font-size:11px;font-weight:700;color:#0f766e;opacity:.85';
      h4.insertBefore(_sq, h4.firstChild);
    }
    if (isRead(tp.id)) h4.appendChild(el('span', 'itick', '✓ قريت'));
    body.appendChild(h4);
    c.appendChild(body);
    var b = el('button', 'wbook');
    b.type = 'button'; b.setAttribute('aria-label', 'افتح الموضوع والمصدر');
    b.innerHTML = BOOK_SVG;
    b.addEventListener('click', function (ev) { ev.stopPropagation(); openTopic(sectionName, tp); });
    c.appendChild(b);
    c.addEventListener('click', function () { openTopic(sectionName, tp); });
    return c;
  }

  function recentBar() {
    if (!infoDoc.recent || !infoDoc.recent.length) return null;
    var bar = el('div', 'inew');
    bar.appendChild(el('span', 'inew-t', 'أضيف حديثًا'));
    var list = el('div', 'inew-list');
    infoDoc.recent.forEach(function (r) {
      var sec = null, tp = null;
      infoDoc.sections.forEach(function (s) {
        if (s.name !== r.section) return;
        s.topics.forEach(function (x) { if (x.id === r.id) { sec = s; tp = x; } });
      });
      if (!tp) return;
      var chip = el('button', 'inew-chip');
      chip.type = 'button';
      /* (٢/١ — طلب إيهاب) الشريحة عنوان بس: مفيش ليبل قسم فوقه */
      chip.appendChild(el('span', 'inew-name', String(r.title || '')));
      chip.addEventListener('click', function () { openTopic(sec.name, tp); });
      list.appendChild(chip);
    });
    bar.appendChild(list);
    return bar;
  }



  var horoDoc = null, HORO_URL = 'horoscope.json';


  var SIGNS = {
    'الحمل': {from: '21 مارس', to: '19 أبريل', element: 'نار',
      meaning: 'أول برج في دايرة الأبراج، واسمه من خراف الربيع. بيرمز للبداية والاندفاع والجرأة.',
      significance: 'بيتقال إن الحمل بيبدأ الحاجة بسرعة وبيسأل بعدين، وده بيخليه كويس في اللي محتاج قرار سريع، وأقل صبر في اللي محتاج استنى.',
      fact: 'الشمس بتدخل برج الحمل يوم الاعتدال الربيعي (حوالي 21 مارس)، وهو اليوم اللي بيتساوى فيه الليل والنهار في أغلب الكوكب.'},
    'الثور': {from: '20 أبريل', to: '20 مايو', element: 'أرض',
      meaning: 'برج أرضي بيرمز للثبات والاستقرار والحواس — الأكل واللمس والراحة.',
      significance: 'الثور بيتحرك ببطء بس مابيرجعش في قراره بسهولة. بيفضّل اللي يعرفه، وده بيخليه مستقر في الشغل والفلوس وأقل مرونة في التغيير المفاجئ.',
      fact: 'في برج الثور عنقود الثريا، وهو عنقود نجوم بيتشاف بالعين المجردة من مكان مظلم، والبابليون رسموه من آلاف السنين.'},
    'الجوزاء': {from: '21 مايو', to: '20 يونيو', element: 'هواء',
      meaning: 'برج هوائي بيرمز للتواصل والكلام والفضول وتغيير الرأي.',
      significance: 'الجوزاء سريع في التعلم وبيعرف حاجات كتير عن مواضيع مختلفة، بس ممكن يتشتت. بيفيده إنه يختار موضوع ويخلصه.',
      fact: 'ألمع نجمين في الجوزاء هما «كاستور» و«بولوكس»، ودول نجمين بيلفوا حوالين بعض في نظام نجمي مزدوج.'},
    'السرطان': {from: '21 يونيو', to: '22 يوليو', element: 'ماء',
      meaning: 'برج مائي بيرمز للبيت والعيلة والمشاعر والذكريات.',
      significance: 'السرطان بيربط الأمان باللي حواليه من ناس ومكان. بيهتم بالتفاصيل اللي بتريّح، وممكن يتضايق من التغيير اللي بيهدد استقراره.',
      fact: 'السرطان هو أبهت برج في دايرة الأبراج؛ ألمع نجم فيه مش ساطع كفاية إنه يتشاف من وسط مدينة مليانة إضاءة.'},
    'الأسد': {from: '23 يوليو', to: '22 أغسطس', element: 'نار',
      meaning: 'برج ناري بيرمز للظهور والقيادة والكرم والثقة.',
      significance: 'الأسد بيحب اللي يشوف شغله، وبيتحرك أحسن لما يبقى في مكانه الصحيح. نقطه الضعف إنه ممكن يزعل من النقد قدام الناس.',
      fact: 'ألمع نجم في الأسد هو «قلب الأسد» (Regulus)، وكان من النجوم اللي استخدمها البحّارة قديمًا في تحديد الاتجاهات.'},
    'العذراء': {from: '23 أغسطس', to: '22 سبتمبر', element: 'أرض',
      meaning: 'برج أرضي بيرمز للتفاصيل والتنظيم والخدمة والعمل اليدوي المتقن.',
      significance: 'العذراء بتشوف الغلط اللي حد ما شافهوش، وده بيخليها ممتازة في المراجعة والتنظيم، وممكن يخليها قاسية على نفسها.',
      fact: 'في اتجاه برج العذراء عنقود مجرات ضخم فيه أكتر من ألف مجرة، وده من أكبر التجمعات المعروفة في الكون.'},
    'الميزان': {from: '23 سبتمبر', to: '22 أكتوبر', element: 'هواء',
      meaning: 'برج هوائي بيرمز للتوازن والعلاقات والعدل والجمال.',
      significance: 'الميزان بيوزن قبل ما يقرر، وده بيخليه منصف في الخلافات، بس ممكن يطول في الاختيار لأنه شايف كل ناحية صح.',
      fact: 'الميزان هو البرج الوحيد في الدايرة اللي رمزه أداة مش كائن حي، ونجومه كانت زمان جزء من برج العقرب.'},
    'العقرب': {from: '23 أكتوبر', to: '21 نوفمبر', element: 'ماء',
      meaning: 'برج مائي بيرمز للعمق والتحول والسرية والتركيز.',
      significance: 'العقرب بيدخل للموضوع من جواه ومابيحبش السطحية. بيعرف يسيب اللي مابقاش ينفعه، وده اللي بيتقال عنه «تحوّل».',
      fact: 'ألمع نجم في العقرب هو «قلب العقرب» (Antares)، وقطره أكبر من قطر الشمس بمئات المرات — لو حط مكانها هيغطي مدار المريخ.'},
    'القوس': {from: '22 نوفمبر', to: '21 ديسمبر', element: 'نار',
      meaning: 'برج ناري بيرمز للسفر والمعنى والتوسع والأسئلة الكبيرة.',
      significance: 'القوس بيسأل «ليه» و«فين»، وده بيخليه فضولي ومتفائل، بس ممكن ينسى التفاصيل العملية اللي بتخلص الشغل.',
      fact: 'اتجاه برج القوس بيشاور على مركز مجرة درب التبانة، وفيه «القوس A*» اللي هو ثقب أسود ضخم في قلب المجرة.'},
    'الجدي': {from: '22 ديسمبر', to: '19 يناير', element: 'أرض',
      meaning: 'برج أرضي بيرمز للطموح والانضباط والصبر على المدى الطويل.',
      significance: 'الجدي بيشتغل على خطة طويلة بدل النتيجة السريعة، وده اللي بيخليه يوصل لحاجات بتاخد سنين. التكلفة إنه ممكن ينسى يستمتع.',
      fact: 'مدار الجدي اللي على الخرايط اسمه من برج الجدي، وهو أقصى خط عرض بتوصل له الشمس في نص الكورة الجنوبي.'},
    'الدلو': {from: '20 يناير', to: '18 فبراير', element: 'هواء',
      meaning: 'برج هوائي بيرمز للجماعة والأفكار الجديدة والاختلاف عن السائد.',
      significance: 'الدلو بيفكر في «إحنا» أكتر من «أنا»، وده بيخليه كويس في العمل الجماعي، وممكن يبان بعيد عاطفيًا في العلاقات القريبة.',
      fact: 'في برج الدلو «سديم الحلزون» (Helix Nebula)، وهو من أقرب السدم الكوكبية للأرض، وشكله بيشبه دايرة ملوّنة.'},
    'الحوت': {from: '19 فبراير', to: '20 مارس', element: 'ماء',
      meaning: 'آخر برج في الدايرة، بيرمز للخيال والتعاطف والحدس.',
      significance: 'الحوت بيحس باللي حواليه قبل ما حد يتكلم، وده بيخليه داعم ومتفهم، وممكن يخليه يتحمل أكتر من طاقته.',
      fact: 'في اتجاه برج الحوت مجرة «M74» اللي شغلها الحلزوني واضح جدًا، وبتشبه دايرة كاملة لما تتشاف بتلسكوب.'}
  };

  function openSignSheet(name, todayText, source) {
    var old = document.getElementById('signsheet');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var sd = SIGNS[name];
    var wrap = el('div', 'ss-backdrop'); wrap.id = 'signsheet';
    var card = el('div', 'ss-card');
    card.appendChild(el('div', 'ss-grab'));
    var closeBtn = el('button', 'ss-close', '×');
    closeBtn.type = 'button'; closeBtn.setAttribute('aria-label', 'إغلاق');
    card.appendChild(closeBtn);
    card.appendChild(el('h3', 'ss-title', 'برج ' + name));
    if (sd) card.appendChild(el('div', 'ss-meta', 'من ' + sd.from + ' لـ ' + sd.to + ' · عنصره ' + sd.element));
    if (todayText) {
      card.appendChild(el('p', 'sheet-sub', 'حظ النهاردة'));
      card.appendChild(el('div', 'sign-today', todayText));
    }
    if (sd) {
      card.appendChild(el('p', 'sheet-sub', 'معناه إيه'));
      card.appendChild(el('p', 'sign-p', sd.meaning));
      card.appendChild(el('p', 'sheet-sub', 'دلالته'));
      card.appendChild(el('p', 'sign-p', sd.significance));
      card.appendChild(el('div', 'ifact', 'هل تعلم: ' + sd.fact + '\u200F'));
    }
    if (source) card.appendChild(el('p', 'sign-src', 'حظ اليوم من: ' + source));
    card.appendChild(el('p', 'horo-note', 'حظ اليوم ترفيه، ملوش أساس علمي. تواريخ الأبراج والمعلومات الفلكية معلومات عامة.'));
    var done = el('button', 'primary', 'تمام'); done.type = 'button';
    card.appendChild(done);
    wrap.appendChild(card);
    function close() { wrap.classList.remove('in'); setTimeout(function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); }, 200); }
    done.addEventListener('click', close);
    closeBtn.addEventListener('click', close);
    wrap.addEventListener('click', function (ev) { if (ev.target === wrap) close(); });
    document.body.appendChild(wrap);
    requestAnimationFrame(function () { wrap.classList.add('in'); });
  }

  var srcDoc = null, SRC_URL = 'sources.json';
  function openSources() {
    var old = document.getElementById('srcsheet');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var wrap = el('div', 'ss-backdrop'); wrap.id = 'srcsheet';
    var card = el('div', 'ss-card');
    card.appendChild(el('div', 'ss-grab'));
    var closeBtn = el('button', 'ss-close', '×');
    closeBtn.type = 'button'; closeBtn.setAttribute('aria-label', 'إغلاق');
    card.appendChild(closeBtn);
    card.appendChild(el('h3', 'ss-title', 'المصادر'));
    card.appendChild(el('div', 'ss-meta', 'كل المصادر اللي بنسحب منها فعلًا — دوس على أي مصدر يفتح موقعه'));
    var list = el('div', 'srclist');
    list.appendChild(el('p', 'horo-hint', 'بنجيب المصادر…'));
    card.appendChild(list);
    wrap.appendChild(card);
    function close() { wrap.classList.remove('in'); setTimeout(function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); }, 200); }
    closeBtn.addEventListener('click', close);
    wrap.addEventListener('click', function (ev) { if (ev.target === wrap) close(); });
    document.body.appendChild(wrap);
    requestAnimationFrame(function () { wrap.classList.add('in'); });
    var paint = function (d) {
      list.innerHTML = '';
      if (!d || !d.groups) { list.appendChild(el('p', 'horo-hint', 'مش عارفين نجيب قايمة المصادر دلوقتي. جرّب تاني بعد شوية.')); return; }
      var SECMAP = { 'مصر': 'egypt', 'عالم': 'world', 'رياضة': 'sport', 'أسواق': 'markets', 'ذهب': 'markets',
                     'البورصة المصرية': 'stocks', 'البورصة العالمية': 'global', 'الطقس': 'weather', 'معلومات': 'info', 'البورصة': 'stocks' };
      d.groups.forEach(function (g) {
        var sub = el('p', 'sheet-sub', g.name);
        var sec = '';
        Object.keys(SECMAP).forEach(function (k) { if (!sec && (g.name || '').indexOf(k) !== -1) sec = SECMAP[k]; });
        if (sec) sub.setAttribute('data-sec', sec);
        list.appendChild(sub);
        if (g.note) list.appendChild(el('p', 'src-note', g.note));
        g.items.forEach(function (it) {
          var a = document.createElement('a');
          a.className = 'srcrow';
          a.href = it.url;
          a.target = '_blank';
          a.rel = 'noopener noreferrer';
          var body = el('span', 'srcbody');
          body.appendChild(el('span', 'srcname', it.name));
          var sub = it.domain || '';
          if (it.tabs && it.tabs.length >= 4) sub += ' · بيغذي كل التابات';
          else if (it.tabs && it.tabs.length > 1) sub += ' · بيغذي: ' + it.tabs.join('، ');
          body.appendChild(el('span', 'srcdom', sub));
          a.appendChild(body);
          a.appendChild(el('span', 'srcgo', '↗'));
          list.appendChild(a);
        });
      });
      list.appendChild(el('p', 'horo-note', 'مفيش مصدر في القايمة دي مش مستخدم في التطبيق. المصادر اللي مش بنسحب منها مابتظهرش.'));
    };
    if (srcDoc) { paint(srcDoc); return; }
    fetch(SRC_URL + '?t=' + Math.floor(Date.now() / 600000), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { srcDoc = d; paint(d); })
      .catch(function () { paint(null); });
  }

  function openHoroscope() {
    var old = document.getElementById('horosheet');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var wrap = el('div', 'ss-backdrop'); wrap.id = 'horosheet';
    var card = el('div', 'ss-card');
    card.appendChild(el('div', 'ss-grab'));
    var closeBtn = el('button', 'ss-close', '×');
    closeBtn.type = 'button'; closeBtn.setAttribute('aria-label', 'إغلاق');
    card.appendChild(closeBtn);
    card.appendChild(el('h3', 'ss-title', 'حظك اليوم'));
    card.appendChild(el('div', 'ss-meta', 'تسلية مش أخبار — محتوى منشور في مواقع مصرية، وبيتجدد كل يوم'));
    var list = el('div', 'horo-list');
    list.appendChild(el('p', 'horo-hint', 'بنجيب حظك اليوم…'));
    card.appendChild(list);
    wrap.appendChild(card);
    document.body.appendChild(wrap);
    requestAnimationFrame(function () { wrap.classList.add('in'); });
    function close() {
      wrap.classList.remove('in');
      setTimeout(function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); }, 220);
    }
    closeBtn.addEventListener('click', close);
    wrap.addEventListener('click', function (ev) { if (ev.target === wrap) close(); });

    var paint = function (d) {
      list.innerHTML = '';
      var items = (d && d.items) || [];
      if (!items.length) { list.appendChild(el('p', 'horo-hint', 'حظك اليوم لسه ما نزلش النهاردة. جرّب بعد شوية.')); return; }
      items.forEach(function (x) {
        var row = el('div', 'horo-row');
        row.setAttribute('role', 'button'); row.tabIndex = 0;
        var body = el('div', 'horo-body');
        var head = el('div', 'horo-head');
        head.appendChild(el('span', 'horo-sign', 'برج ' + (x.sign || '')));
        var sd = SIGNS[x.sign];
        if (sd) head.appendChild(el('span', 'horo-range', sd.from + ' – ' + sd.to));
        body.appendChild(head);
        body.appendChild(el('span', 'horo-text', x.text || ''));
        if (x.source) body.appendChild(el('span', 'horo-src', x.source));
        row.appendChild(body);
        var bk = el('button', 'wbook');
        bk.type = 'button'; bk.setAttribute('aria-label', 'تفاصيل البرج');
        bk.innerHTML = BOOK_SVG;
        bk.addEventListener('click', function (ev) { ev.stopPropagation(); openSignSheet(x.sign, x.text, x.source); });
        row.appendChild(bk);
        row.addEventListener('click', function () { openSignSheet(x.sign, x.text, x.source); });
        list.appendChild(row);
      });
      list.appendChild(el('p', 'horo-note', 'المحتوى ده ترفيهي وملوش أساس علمي — القرارات الحقيقية بتتاخد بالمعلومات والأرقام.'));
    };
    if (horoDoc) { paint(horoDoc); return; }
    fetch(HORO_URL + '?t=' + Math.floor(Date.now() / 3600000), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { horoDoc = d; paint(d); })
      .catch(function () { paint(null); });
  }

  function aboutPage() {
    var old = document.getElementById('aboutpage');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var wrap = el('div', 'ypage'); wrap.id = 'aboutpage';
    var head = el('div', 'ypage-head');
    var back = el('button', 'ypage-back', '→');
    back.type = 'button'; back.setAttribute('aria-label', 'رجوع');
    back.addEventListener('click', function () {
      wrap.style.opacity = '0';
      setTimeout(function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); }, 180);
    });
    head.appendChild(back);
    head.appendChild(el('h2', 'ypage-title', 'عن التطبيق'));
    wrap.appendChild(head);

    var body = el('div', 'ypage-body ab-body');

    body.appendChild(el('p', 'ab-lead', 'نبض تطبيق أخبار عربي بسيط، بيعرض لك اللي بيحصل في مصر والعالم، والأرقام اللي بتتحرك، وحاجات تفهم منها الدنيا — في شاشة واحدة سريعة، من غير حساب ولا تسجيل.'));

    body.appendChild(el('h3', 'ypage-sub', 'لمين؟'));
    body.appendChild(el('p', 'ab-p', 'لأي حد عايز يعرف الدنيا حواليه، وخصوصًا الشباب: تفتحه في المواصلات أو قبل النوم، تقرا خبر، تشوف سعر، تتعلم حاجة، وتقفل. من غير ما تغرق في مواقع ومصادر.'));

    body.appendChild(el('h3', 'ypage-sub', 'بيهدف لإيه؟'));
    body.appendChild(el('p', 'ab-p', 'إنك تلاقي في مكان واحد: خبر محلي وعالمي، وأرقام لحظية بمصدرها، وبورصة، ومعلومات عامة مكتوبة بلغة سهلة. وكل خبر وراه مصدره، وكل رقم مكتوب جنبه مصدره ووقت قراءته — مفيش رقم بنخترعه.'));

    body.appendChild(el('h3', 'ypage-sub', 'اللي جواه'));
    var list = el('div', 'ab-tabs');
    [['مصر', 'أخبار البلد من مصادر مصرية.'],
     ['عالم', 'أخبار العالم اللي بتأثر علينا.'],
     ['أسواق وذهب', 'الدولار والذهب والفضة بأسعار البيع والشراء.'],
     ['البورصة المصرية', 'مؤشرات البورصة وأسعار الأسهم.'],
     ['البورصة العالمية', 'أسواق أمريكا وأوروبا وآسيا والسلع.'],
     ['الطقس', 'حرارة كل محافظة، العليا والدنيا.'],
     ['معلومات', 'مواضيع بسيطة تشرح الدنيا، ومعاها «معلومة اليوم» وإنجاز يومي.']].forEach(function (x) {
      var row = el('div', 'ab-row');
      row.appendChild(el('strong', 'ab-k', x[0]));
      row.appendChild(el('span', 'ab-v', x[1]));
      list.appendChild(row);
    });
    body.appendChild(list);

    body.appendChild(el('h3', 'ypage-sub', 'بياخد منين؟'));
    body.appendChild(el('p', 'ab-p', 'من وكالات وصحف ومصادر رسمية وموسوعات: مواقع الأخبار المصرية والعالمية، وبيانات البنك المركزي والبنوك، ومنصات أسعار السوق، وهيئة الأرصاد والطقس، وويكيبيديا وناسا وموسوعة بريتانيكا للتبسيط العلمي. وكل حاجة معروض في التطبيق مكتوب جنبها مصدرها.'));

    body.appendChild(el('h3', 'ypage-sub', 'سياسة النشر'));
    var pol = el('div', 'ab-tabs');
    [['مفيش خبر من غير مصدر', 'أي خبر من غير لينك للأصل مابينشرش.'],
     ['«نفهم إيه» شرح', 'ملخص من نص الخبر نفسه، من غير رأي.'],
     ['«الدلالة ليك» رأي', 'رأي تحريري واضح إنه رأي، مش خبر.'],
     ['الأرقام بمصدرها', 'كل سعر أو مؤشر مكتوب جنبه مصدره ووقت قراءته.'],
     ['تنويع المصادر', 'حد أقصى 3 أخبار من نفس المصدر في الدورة.']].forEach(function (x) {
      var row = el('div', 'ab-row');
      row.appendChild(el('strong', 'ab-k', x[0]));
      row.appendChild(el('span', 'ab-v', x[1]));
      pol.appendChild(row);
    });
    body.appendChild(pol);

    body.appendChild(el('h3', 'ypage-sub', 'خصوصيتك'));
    body.appendChild(el('p', 'ab-p', 'مفيش حساب ومفيش تسجيل. المحفوظات وعلامة «قريت» وإنجاز اليوم بيتحفظوا على جهازك انت بس، ومش بيتبعتوا لأي مكان.'));

    body.appendChild(el('h3', 'ypage-sub', 'وبيكبر'));
    body.appendChild(el('p', 'ab-p', 'المحتوى بيتوسّع كل أسبوع: دفعة مواضيع جديدة بمصادرها في تاب المعلومات، والأخبار والأرقام بتتحدث على مدار اليوم.'));

    body.appendChild(el('h3', 'ypage-sub', 'ثبّته على شاشتك'));
    body.appendChild(el('p', 'ab-p', 'على الآيفون: افتح اللينك في Safari، دوس زرار المشاركة (المربع اللي فيه سهم طالع)، اختار «إضافة إلى الشاشة الرئيسية»، وبعدها «إضافة». هتلاقي أيقونة «نبض» على شاشتك، وتفتح التطبيق على طول من غير شريط المتصفح.'));
    body.appendChild(el('p', 'ab-p', 'على أندرويد: من Chrome دوس على النقط الثلاثة فوق، واختار «تثبيت التطبيق» أو «إضافة إلى الشاشة الرئيسية».'));
    var installBtn = null;
    if (window.__nabdInstall) {
      installBtn = el('button', 'ab-btn', 'ثبّت التطبيق');
      installBtn.type = 'button';
      installBtn.addEventListener('click', function () {
        var d = window.__nabdInstall;
        if (!d) return;
        try { d.prompt(); } catch (e) {}
        window.__nabdInstall = null;
        installBtn.textContent = 'اتثبّت ✓';
        installBtn.disabled = true;
      });
      body.appendChild(installBtn);
    }
    var updBtn = el('button', 'ab-btn ab-btn-ghost', 'حدّث التطبيق دلوقتي');
    updBtn.type = 'button';
    updBtn.addEventListener('click', function () {
      updBtn.textContent = 'بيحدّث…';
      updBtn.disabled = true;
      var jobs = [];
      try {
        if (window.caches && caches.keys) jobs.push(caches.keys().then(function (ks) {
          return Promise.all(ks.map(function (k) { return caches.delete(k); }));
        }));
      } catch (e) {}
      try { if (window.__nabdSW && window.__nabdSW.update) jobs.push(window.__nabdSW.update()); } catch (e) {}
      var done = function () { try { location.reload(); } catch (e) {} };
      Promise.all(jobs).then(done, done);
    });
    body.appendChild(updBtn);
    body.appendChild(el('p', 'ab-note', 'لو لسه شايف نسخة قديمة: اقفل التطبيق من قائمة التطبيقات المفتوحة وافتحه تاني، أو دوس «حدّث التطبيق دلوقتي».'));

    body.appendChild(el('p', 'ab-note', 'الإصدار ' + (document.querySelector('meta[name=site-version]') ? document.querySelector('meta[name=site-version]').content : '')));

    wrap.appendChild(body);
    var bar = el('div', 'ypage-bar');
    var backBtn = el('button', 'ypage-cta', 'رجوع');
    backBtn.type = 'button';
    backBtn.addEventListener('click', function () {
      wrap.style.opacity = '0';
      setTimeout(function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); }, 180);
    });
    bar.appendChild(backBtn);
    wrap.appendChild(bar);
    document.body.appendChild(wrap);
    requestAnimationFrame(function () { wrap.style.opacity = '1'; wrap.style.transform = 'none'; });
  }

  function loadInfo() {
    return loadOffline('info.json')
      .then(function (res) { infoDoc = res.d; renderDaily(); renderTabBadge(); if (activeTab === 'info') render(); })
      .catch(function () {
        if (activeTab === 'info' && !infoDoc) {
          feedEl.innerHTML = ''; hideNewsBlocks();
          showState('محتاج نت عشان نحمّل المعلومات', 'القسم ده بيتحمّل عند الطلب، فمحتاج اتصال أول مرة. اتأكد من النت وجرب تاني.');
        }
      });
  }

  function paintDigestCardSafe() { try { paintDigestCard(); } catch (e) {} }
  function setTab(tab) {
    activeTab = tab; view = 'feed'; resetArchive();
    paintDigestCardSafe();
    if (tab === 'stocks') loadStocksList().then(function () { if (activeTab === 'stocks') render(); });
    if (tab === 'sport') loadEg();
    if (tab === 'weather') loadWeather();
    if (tab === 'global') loadWorld();
    if (tab === 'info') loadInfo();
    searchBar.hidden = true; qEl.value = ''; query = '';
    tabs.forEach(function (b) {
      var on = b.getAttribute('data-tab') === tab;
      b.classList.toggle('is-active', on);
      b.setAttribute('aria-current', on ? 'page' : 'false');
    });
    try { history.replaceState(null, '', '#' + tab); } catch (e) {}
    var activeBtn = tabs.filter(function (b) { return b.getAttribute('data-tab') === tab; })[0];
    if (activeBtn && activeBtn.scrollIntoView) {
      try { activeBtn.scrollIntoView({ block: 'nearest', inline: 'nearest' }); } catch (err) {}
    }
    render(); window.scrollTo(0, 0);
  }


  function digestFromItems(tab) {
    if (!data || !data.items) return null;
    var today = new Date(); today.setHours(0, 0, 0, 0);
    var best = null, bestDay = null, anyBest = null;
    data.items.forEach(function (i) {
      if (i.tab !== tab || !i.khulasa || !i.dalala || !i.published) return;
      var d = new Date(i.published);
      if (isNaN(d.getTime())) return;
      var day = new Date(d.getFullYear(), d.getMonth(), d.getDate());
      if (!anyBest || day > new Date(anyBest.published)) anyBest = i;
      if (day >= today) return;
      if (!bestDay || day > bestDay) { bestDay = day; best = i; }
    });
    var it = best || anyBest;
    if (!it) return null;
    var out = { title: it.title, khulasa: it.khulasa, dalala: it.dalala, summary: it.summary,
                source: it.source, url: it.url, published: it.published, tab: tab, image: it.image };
    if (bestDay && bestDay.getTime() !== today.getTime() - 86400000) {
      var M = ['يناير', 'فبراير', 'مارس', 'أبريل', 'مايو', 'يونيو', 'يوليو', 'أغسطس', 'سبتمبر', 'أكتوبر', 'نوفمبر', 'ديسمبر'];
      out.label = 'ملخص ' + bestDay.getDate() + ' ' + M[bestDay.getMonth()];
    }
    return out;
  }

  function paintDigestCard() {
    if (isEN()) {
      var el0e = document.getElementById('digest-card');
      if (!el0e) return;
      var mine = ((data && data.items) || []).filter(function (i) { return i.lang === 'en' && i.tab === activeTab; });
      mine.sort(function (a, b) { return String(b.published || '').localeCompare(String(a.published || '')); });
      var it0 = mine[0];
      if (!it0) { el0e.hidden = true; return; }
      el0e.hidden = false;
      el0e.innerHTML = '';
      el0e.appendChild(el('span', 'dchip', 'Latest'));
      var t = el('h3', 'dtitle');
      if (it0.url) { var a = el('a'); a.href = it0.url; a.target = '_blank'; a.rel = 'noopener noreferrer'; a.textContent = it0.title; t.appendChild(a); }
      else t.textContent = it0.title;
      el0e.appendChild(t);
      el0e.appendChild(el('span', 'dsrc', (it0.source || '') + (it0.published ? ' · ' + arDate(it0.published) : '')));
      return;
    }
    var el0 = document.getElementById('digest-card');
    if (!el0) return;
    var mine = [];
    if (data && data.digest && data.digest[activeTab]) mine = [data.digest[activeTab]];
    if (!mine.length && digest && digest.items) mine = digest.items.filter(function (i) { return i.tab === activeTab; });
    if (!mine.length) {
      var pick = digestFromItems(activeTab);
      if (pick) mine = [pick];
    }
    if (!mine.length) { el0.innerHTML = ''; el0.hidden = true; return; }
    var top = mine[0];
    el0.innerHTML = '';
    var row = document.createElement('div');
    row.className = 'edge-row';
    var b = document.createElement('button');
    b.type = 'button';
    b.className = 'dcard-btn';
    var k = document.createElement('span'); k.className = 'dcard-k'; k.textContent = top.label || 'ملخص أمس';
    var v = document.createElement('span'); v.className = 'dcard-v'; v.textContent = top.title || '';
    var go = document.createElement('span'); go.className = 'dcard-go'; go.textContent = '›';
    b.appendChild(k); b.appendChild(v); b.appendChild(go);
    row.appendChild(b);
    var bk = document.createElement('button');
    bk.type = 'button'; bk.className = 'wbook digest-book';
    bk.setAttribute('aria-label', 'نفهم إيه — الشرح');
    bk.innerHTML = BOOK_SVG;
    bk.addEventListener('click', function (ev) { ev.stopPropagation(); openStorySheet(top); });
    row.appendChild(bk);
    el0.appendChild(row);
    el0.hidden = false;
  }

  function loadEg() {
    if (egFix) return Promise.resolve(egFix);
    return fetch(DATA_BASE + 'egfixtures.json?b=969&t=' + Date.now(), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('HTTP'); return r.json(); })
      .then(function (d) { egFix = d; if (activeTab === 'sport' && view === 'feed') render(); })
      .catch(function () {});
  }

  function load(force) {
    if (!feedEl.children.length) skeletons();
    if (refreshBtn) refreshBtn.classList.add('is-loading');
    var dgPromise = fetch(DIGEST_URL + '?t=' + Date.now(), { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { fixTitles(d); if (d && d.items && d.items.length) digest = d; paintDigestCard(); })
      .catch(function () {});
    var egPromise = loadEg() || Promise.resolve();
    var fxPromise = fetch(FIX_URL + '?t=' + Math.floor(Date.now() / 300000), { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (d && d.matches && d.matches.length) { fixtures = d; if (activeTab === 'sport' && view === 'feed') render(); } })
      .catch(function () {});
    var hlPromise = fetch(HIGHLIGHTS_URL + '?t=' + Date.now(), { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (h) { if (h && h.items && h.items.length) highlights = h; })
      .catch(function () {});
    return Promise.all([dgPromise, hlPromise, fxPromise, egPromise, fetch(DATA_URL + '?t=' + Date.now(), { cache: 'no-store' })])
      .then(function (res) { var r = res[4]; if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) {
        fixTitles(d); data = d; NEWS_AT = d.generated_at || ''; writeJSON(K_DATA, d);
        showUpdated(d.generated_at); render(); paintBadges(); paintSources(); paintDigestCard();
      })
      .catch(function () {
        var c = readJSON(K_DATA, null);
        if (c) { fixTitles(c); data = c; showUpdated(c.generated_at); render(); }
        else { feedEl.innerHTML = ''; showState('مش قادر يجيب الأخبار', 'اتأكد من الاتصال وجرّب تاني.'); }
      })
      .then(function () {
        if (refreshBtn) refreshBtn.classList.remove('is-loading');
        if (weatherDoc) loadWeather();
        if (worldDoc) loadWorld();
      });
  }

  function paintSources() {
    var box = document.getElementById('about-src');
    if (!box || !data) return;
    var names = {};
    (data.items || []).forEach(function (i) { names[i.source] = (names[i.source] || 0) + 1; });
    var list = Object.keys(names).sort();
    box.textContent = list.join(' • ');
  }

  /* ===== events ===== */
  var brandEl = document.querySelector('.topbar .brand');
  if (brandEl) {
    brandEl.style.cursor = 'pointer';
    brandEl.addEventListener('click', function () {
      if (typeof window.__replaySplash === 'function') window.__replaySplash();
    });
  }

  var srcBtn = document.getElementById('btn-src');
  if (srcBtn) srcBtn.addEventListener('click', openSources);
  var horoBtn = document.getElementById('btn-horo');
  if (horoBtn) horoBtn.addEventListener('click', openHoroscope);
  var aboutBtn = document.getElementById('btn-about2');
  if (aboutBtn) aboutBtn.addEventListener('click', aboutPage);
  var aboutBtn2 = document.getElementById('btn-about');
  if (aboutBtn2) aboutBtn2.addEventListener('click', function (ev) {
    ev.preventDefault(); ev.stopPropagation();
    var sh = document.querySelector('#about');
    if (sh) sh.hidden = true;
    var st = document.getElementById('sheet');
    if (st) st.hidden = true;
    var done = document.getElementById('sheet-done');
    if (done) done.click();
    aboutPage();
  }, true);

  var digestCardEl = document.getElementById('digest-card');
  if (digestCardEl) digestCardEl.addEventListener('click', openYesterday);

  bindVersionTaps();
  loadNumbers(); startNumCycle();
  // معلومات عامة في باندل منفصل: بنجيبها بعد أول رسم عشان ما تتأخرش أول شاشة
  var _infoBoot = function () { loadInfo().then(function () { renderDaily(); renderTabBadge(); }); };
  setTimeout(_infoBoot, 600);
  setInterval(loadNumbers, 3 * 60 * 1000);
  if ('requestIdleCallback' in window) {
    requestIdleCallback(function () { countUniqueVisit(); countPageView(); }, { timeout: 4000 });
  } else {
    setTimeout(function () { countUniqueVisit(); countPageView(); }, 2500);
  }
  tabs.forEach(function (b) { b.addEventListener('click', function () { setTab(b.getAttribute('data-tab')); }); });
  if (refreshBtn) refreshBtn.addEventListener('click', function () { load(true); });

  document.getElementById('btn-search').addEventListener('click', function () {
    if (!searchBar.hidden) { searchBar.hidden = true; qEl.value = ''; query = ''; view = 'feed'; render(); return; }
    searchBar.hidden = false; view = 'search'; query = ''; qEl.focus(); render();
  });
  var _logTimer = 0;
  qEl.addEventListener('input', function () {
    query = qEl.value; view = 'search'; render();
    if (_logTimer) clearTimeout(_logTimer);
    _logTimer = setTimeout(function () { try { logSearch(query, currentItems().length); } catch (e) {} }, 700);
    if (!archive && query.trim().length >= 2) loadArchive().then(function () { if (view === 'search') render(); });
  });
  document.getElementById('q-clear').addEventListener('click', function () {
    qEl.value = ''; query = ''; searchBar.hidden = true; view = 'feed'; render();
  });
  document.getElementById('btn-saved').addEventListener('click', function () {
    view = view === 'saved' ? 'feed' : 'saved';
    searchBar.hidden = true; paintSavedIcon(); render(); window.scrollTo(0, 0);
  });
  function paintSavedIcon() {
    var b = document.getElementById('btn-saved');
    if (b) b.classList.toggle('on', view === 'saved');
  }
  function hardRefresh() {
    var btn = document.getElementById('btn-update');
    if (btn) { btn.disabled = true; btn.textContent = 'بيحدّث…'; }
    var done = function () { try { location.reload(); } catch (e) {} };
    var jobs = [];
    if ('serviceWorker' in navigator) {
      jobs.push(navigator.serviceWorker.getRegistrations().then(function (rs) {
        return Promise.all(rs.map(function (r) { return r.unregister().catch(function () {}); }));
      }).catch(function () {}));
    }
    if (window.caches) {
      jobs.push(caches.keys().then(function (ks) {
        return Promise.all(ks.map(function (k) { return caches.delete(k).catch(function () {}); }));
      }).catch(function () {}));
    }
    Promise.all(jobs).then(function () {
      try { sessionStorage.clear(); } catch (e) {}
      setTimeout(done, 150);
    }).catch(done);
  }
  var upBtn = document.getElementById('btn-update');
  if (upBtn) upBtn.addEventListener('click', hardRefresh);
  var verNum = document.getElementById('ver-num');
  var _verMeta = (document.querySelector('meta[name="site-version"]') || {}).content || '';
  if (verNum) verNum.textContent = RUN_VERSION || _verMeta || '—';
  document.getElementById('btn-settings').addEventListener('click', function () {
    if (verNum) verNum.textContent = RUN_VERSION || '—';
    sheet.hidden = false;
    sheet.querySelectorAll('input[type=checkbox]').forEach(function (cb) { cb.checked = enabled.indexOf(cb.value) !== -1; });
  });
  document.getElementById('sheet-done').addEventListener('click', function () {
    var picked = [];
    sheet.querySelectorAll('input[type=checkbox]').forEach(function (cb) { if (cb.checked) picked.push(cb.value); });
  var sheetX = document.getElementById('sheet-x');
  if (sheetX) sheetX.addEventListener('click', function () { document.getElementById('sheet').hidden = true; });

    if (!picked.length) picked = [activeTab];
    enabled = picked; writeJSON(K_TABS, enabled); applyTabs();
    if (enabled.indexOf(activeTab) === -1) activeTab = enabled[0];
    sheet.hidden = true; setTab(activeTab);
  });
  sheet.addEventListener('click', function (e) { if (e.target === sheet) sheet.hidden = true; });

  Array.prototype.forEach.call(document.querySelectorAll('[data-theme-opt]'), function (b) {
    b.addEventListener('click', function () { var v = b.getAttribute('data-theme-opt'); writeJSON(K_THEME, v); applyTheme(v); });
  });
  Array.prototype.forEach.call(document.querySelectorAll('[data-fs]'), function (b) {
    b.addEventListener('click', function () { var v = b.getAttribute('data-fs'); writeJSON(K_FS, v); applyFs(v); });
  });

  document.getElementById('btn-about').addEventListener('click', function () {
    paintSources(); sheet.hidden = true; aboutEl.hidden = false;
  });
  document.getElementById('more').addEventListener('click', function () { showMore(); });
  document.getElementById('about-close').addEventListener('click', function () { aboutEl.hidden = true; });
  aboutEl.addEventListener('click', function (e) { if (e.target === aboutEl) aboutEl.hidden = true; });

  function notifyHint(msg) { var h = document.getElementById('notify-hint'); if (h && msg) h.textContent = msg; }
  function notifyBtnLabel(txt) {
    ['btn-notify', 'btn-notify-2'].forEach(function (id) {
      var b = document.getElementById(id); if (b) b.textContent = txt;
    });
  }
  function notifyCtx() {
    var ios = /iPad|iPhone|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
    var standalone = window.navigator.standalone === true ||
      (window.matchMedia && (window.matchMedia('(display-mode: standalone)').matches ||
                             window.matchMedia('(display-mode: fullscreen)').matches ||
                             window.matchMedia('(display-mode: minimal-ui)').matches)) ||
      /standalone/i.test(location.search);
    return { ios: ios, standalone: standalone };
  }
  var IOS_STEPS = 'خطوات التثبيت: ١) اضغط زرار المشاركة في سفاري (المربع اللي فيه سهم لفوق). ٢) اختار «إضافة إلى الشاشة الرئيسية». ٣) افتح «نبض» من الأيقونة اللي على الشاشة، وبعدين ارجع هنا ودوس الزرار تاني.';
  function notifyState() {
    var ctx = notifyCtx();
    if (typeof window.Notification === 'undefined') return 'unsupported';
    if (!ctx.standalone) return 'ios-not-installed';   /* (٣١/١٢) الاشتراك مسموح في وضع standalone بس، على أي جهاز */
    var perm = window.Notification.permission;
    if (perm === 'granted') return 'granted';
    if (perm === 'denied') return 'denied';
    return 'ask';
  }
  function paintNotify() {
    var st = notifyState();
    if (st === 'unsupported') {
      notifyBtnLabel('المتصفح ده مش بيدعم الإشعارات');
      notifyHint('المتصفح اللي فاتح بيه «نبض» مش بيدعم الإشعارات. افتح التطبيق من سفاري أو كروم (آيفون iOS 16.4 أو أحدث) وسيبك من المتصفحات اللي جوه تطبيقات تانية.');
      return;
    }
    if (st === 'ios-not-installed') { notifyBtnLabel('الإشعارات'); notifyHint('مش مسجّل (السبب: مش مضاف للشاشة الرئيسية). ' + IOS_STEPS); return; }
    if (st === 'granted') { notifyBtnLabel('الإشعارات'); notifyHint('مسجّل ✓ — الإذن ممنوح والاشتراك محفوظ على جهازك. جرّب زرار «جرّب إشعار» تحت.'); return; }
    if (st === 'denied') {
      notifyBtnLabel('الإشعارات');
      notifyHint('الجهاز رافض الإشعارات لـ«نبض». افتح إعدادات الآيفون ← الإشعارات ← نبض ← «اسمح بالإشعارات»، وبعدين ارجع افتح التطبيق ودوس الزرار.');
      return;
    }
    notifyBtnLabel('فعّل تنبيه الأخبار المهمة');
    notifyHint('دوس الزرار، وهتلاقي رسالة من الجهاز بتسألك تسمح بالإشعارات — دوس «سماح».');
  }
  function refreshNotifyState() { paintNotify(); }
  /* ===== Web Push قياسي بـVAPID ===== */
  var VAPID_PUBLIC = 'BCb_mP2VvWAMRHZTVAX2Z_ZjQk1KDTGU541jhHIVDuSJ4Dfph-DEYhqSZfUCnCmhFWyA135lyk-8d7sDA509SCk';
  function b64ToU8(b64) {
    var pad = '='.repeat((4 - b64.length % 4) % 4);
    var raw = atob((b64 + pad).replace(/-/g, '+').replace(/_/g, '/'));
    var out = new Uint8Array(raw.length);
    for (var i = 0; i < raw.length; i++) out[i] = raw.charCodeAt(i);
    return out;
  }
  function swReady() {
    if (!('serviceWorker' in navigator)) return Promise.reject(new Error('no sw'));
    return navigator.serviceWorker.ready;
  }
  function doSubscribe() {
    return swReady().then(function (reg) {
      return reg.pushManager.getSubscription().then(function (sub) {
        if (sub) return sub;
        return reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64ToU8(VAPID_PUBLIC) });
      });
    });
  }
  /* مفتاح عام لتشفير كود التفعيل قبل ما يظهر للمستخدم — المفتاح الخاص في الخزنة بس */
  var ENROLL_PUB_B64 = 'MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAk5Da4Ns9cw0tIIaOzdaG5ibeIn/DsGRAokmh9dmm6bCUOJplR52JTtjbe7p8B5M6Q4iWY/UcqQnX8WB1HkNtXjUg4ZAH00t7QnokEHdd5cau7OeHxKbqRDVM+1RyCjlUcuVWiZzdjJGFwKWRcBPjVVswatLq+g0E0AtCChmTpHtphtXtgR10wFVGzlHJCajjMCgxp5WYW1+rsTkq/FEXZcpXirhMFhOSlwn1fuosodxm/LAHpCxUd+kMZAPfVpjIi9DjK7VRXoudqQsFqINjsIlEzPX86fs973yNifIHx0rpBDpMaXTB4EDWudj2rcN3K5/TruknCumMXsZmotwySwIDAQAB';
  function _b64(buf) {
    var b = new Uint8Array(buf), o = '';
    for (var i = 0; i < b.length; i++) o += String.fromCharCode(b[i]);
    return btoa(o);
  }
  function enrollEncrypt(txt) {
    var bin = atob(ENROLL_PUB_B64);
    var buf = new Uint8Array(bin.length);
    for (var i = 0; i < bin.length; i++) buf[i] = bin.charCodeAt(i);
    var rsaKey = crypto.subtle.importKey('spki', buf, { name: 'RSA-OAEP', hash: 'SHA-256' }, false, ['encrypt']);
    var aesKey = crypto.subtle.generateKey({ name: 'AES-GCM', length: 256 }, true, ['encrypt']);
    var iv = crypto.getRandomValues(new Uint8Array(12));
    return Promise.all([rsaKey, aesKey]).then(function (keys) {
      return crypto.subtle.encrypt({ name: 'AES-GCM', iv: iv }, keys[1], new TextEncoder().encode(txt))
        .then(function (ct) {
          return crypto.subtle.exportKey('raw', keys[1]).then(function (raw) {
            return crypto.subtle.encrypt({ name: 'RSA-OAEP' }, keys[0], raw);
          }).then(function (ek) {
            return btoa(JSON.stringify({ k: _b64(ek), iv: _b64(iv), d: _b64(ct) }));
          });
        });
    });
  }
  function showSubCode(sub) {
    var old = document.getElementById('subsheet');
    if (old && old.parentNode) old.parentNode.removeChild(old);
    var wrap = el('div', 'stats-overlay'); wrap.id = 'subsheet';
    var card = el('div', 'stats-card');
    card.appendChild(el('h3', null, 'الإشعارات اتفعّلت'));
    /* (١/١ — طلب الأب) الـendpoint كامل + تاريخ الإنشاء + الـscope ظاهرين دايماً */
    try {
      var _ep = el('div', 'stats-note');
      _ep.style.cssText = 'direction:ltr;text-align:left;word-break:break-all;font-size:.62rem;opacity:.75';
      _ep.textContent = 'endpoint: ' + (sub.endpoint || '');
      card.appendChild(_ep);
      var _meta = el('div', 'stats-note');
      _meta.textContent = 'اتعمل: ' + new Date().toISOString().slice(0, 19).replace('T', ' ');
      card.appendChild(_meta);
      swReady().then(function (r) {
        try { _meta.textContent += ' · scope: ' + (r.scope || ''); } catch (e) {}
      }).catch(function () {});
    } catch (e) {}
    card.appendChild(el('p', 'stats-note', 'آخر خطوة: انسخ الكود ده والصقه في مستند «نبض — مفتاح الإشعارات» على جوجل درايف. الكود مشفّر، ومحدش يقدر يستخدمه غير التطبيق.'));
    var code = el('textarea', 'sub-code');
    code.readOnly = true;
    code.rows = 5;
    code.dir = 'ltr';
    code.value = 'بنجهّز الكود…';
    card.appendChild(code);
    var btn = el('button', 'stats-close', 'انسخ الكود');
    btn.type = 'button';
    btn.disabled = true;
    var _sj = sub.toJSON();
    _sj.ua = navigator.userAgent;                                    /* (٣١/١٢) بنسجل نوع الجهاز وقت الاشتراك */
    _sj.dm = (window.matchMedia && window.matchMedia('(display-mode: standalone)').matches) || window.navigator.standalone === true ? 'standalone' : 'browser';
    _sj.at = new Date().toISOString();
    _sj.ver = (document.querySelector('meta[name=site-version]') || {}).content || '';
    var payload = JSON.stringify(_sj);
    var encrypted = '';
    enrollEncrypt(payload).then(function (c) {
      encrypted = 'NABD1:' + c;
      code.value = encrypted;
      btn.disabled = false;
      /* (٣١/١٢) مفيش فوكس تلقائي: الكيبورد كان بيغطي زرار الإغلاق */
    }).catch(function () {
      code.value = 'مش قادرين نجهّز الكود دلوقتي. اقفل التطبيق وافتحه تاني وجرّب.';
    });
    btn.addEventListener('click', function () {
      if (!encrypted) return;
      var done = function () { btn.textContent = 'اتنسخ ✓'; };
      try {
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(encrypted).then(done).catch(function () { try { code.select(); document.execCommand('copy'); done(); } catch (e) {} });
        } else { code.select(); document.execCommand('copy'); done(); }
      } catch (e) { try { code.select(); } catch (e2) {} }
    });
    card.appendChild(btn);
    var done2 = el('button', 'code-cancel', 'تمام');
    done2.type = 'button';
    done2.addEventListener('click', function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); });
    card.appendChild(done2);
    var xb = el('button', 'ss-close', '×');
    xb.type = 'button'; xb.setAttribute('aria-label', 'إغلاق');
    xb.addEventListener('click', function () { if (wrap.parentNode) wrap.parentNode.removeChild(wrap); });
    card.appendChild(xb);
    wrap.addEventListener('click', function (ev) { if (ev.target === wrap && wrap.parentNode) wrap.parentNode.removeChild(wrap); });
    wrap.appendChild(card);
    document.body.appendChild(wrap);
  }
  function askNotify() {
    var st = notifyState();
    if (st === 'unsupported' || st === 'ios-not-installed' || st === 'denied') { paintNotify(); return; }
    notifyBtnLabel('بفتح إذن الإشعارات…');
    notifyHint('استنى ثانية… لازم توافق على الرسالة اللي هتطلع من الجهاز.');
    var settle = function (granted) {
      if (!granted) {
        notifyBtnLabel('الإشعارات مرفوضة');
        notifyHint('رفضت الإشعارات. لو غيّرت رأيك: إعدادات الجهاز ← الإشعارات ← نبض ← «اسمح بالإشعارات».');
        setTimeout(paintNotify, 2500);
        return;
      }
      doSubscribe().then(function (sub) {
        try { localStorage.setItem('nabd.push.registered', JSON.stringify({at: new Date().toISOString(), dm: 'standalone', ua: navigator.userAgent})); } catch (e) {}
        notifyBtnLabel('الإشعارات مفعّلة ✓');
        notifyHint('الإشعارات مفعّلة ✓ — ابعت كود التفعيل مرة واحدة وهتلاقي التنبيهات شغالة.');
        showSubSheet(sub);
        setTimeout(paintNotify, 3000);
      }).catch(function () {
        notifyBtnLabel('الإشعارات محتاجة تثبيت التطبيق');
        notifyHint('الإشعارات على الآيفون بتشتغل بس بعد ما تضيف «نبض» للشاشة الرئيسية وتفتحه من الأيقونة. ' + IOS_STEPS);
      });
    };
    var ask = function () {
      try {
        var r = window.Notification.requestPermission(function (res) { settle(res === 'granted'); });
        if (r && r.then) r.then(function (res) { settle(res === 'granted'); }).catch(function () { settle(false); });
      } catch (e) { settle(false); }
    };
    if (st === 'granted') { doSubscribe().then(function (sub) { showSubSheet(sub); paintNotify(); }).catch(function () { ask(); }); return; }
    ask();
  }
  /* (٣١/١٢) زرار «جرّب إشعار»: بيبعت إشعار محلي من الـSW — يتأكد إن الإذن والـSW شغالين على الجهاز */
  function testNotify() {
    swReady().then(function (reg) {
      return reg.showNotification('نبض — تجربة', {
        body: 'لو شفت الرسالة دي، الإشعارات شغالة على جهازك.',
        icon: 'icon-192.png', badge: 'icon-192.png', tag: 'nabd-test'
      });
    }).then(function () { notifyHint('اتبعت إشعار تجربة ✓ لو مش شايفه، الإشعارات مقفولة من إعدادات الجهاز.'); })
      .catch(function () { notifyHint('مش قادرين نبعت إشعار تجربة — الإذن أو الـService Worker مش جاهز.'); });
  }
  /* سطر صغير في الإعدادات: كود التفعيل للمراجعة بس (مش بيظهر لوحده) */
  (function () {
    var host = document.getElementById('push-status');
    if (!host || document.getElementById('sub-code-link')) return;
    var a = document.createElement('a');
    a.id = 'sub-code-link'; a.href = '#'; a.textContent = 'كود التفعيل (للمراجعة)';
    a.style.cssText = 'display:inline-block;margin-top:4px;font-size:.7rem;opacity:.55;color:inherit;text-decoration:underline';
    /* (١/١ — طلب الأب) الكود بقى متاح من الإعدادات: من غيره مفيش طريقة نسجّل اشتراك جديد */
    a.addEventListener('click', function (ev) { ev.preventDefault(); try { showSubCodeFromSettings(); } catch (e) {} });
  })();
  ['btn-notify-test', 'btn-notify-test-2'].forEach(function (id) {
    var b = document.getElementById(id);
    if (b) b.addEventListener('click', testNotify);
  });
  /* (٣١/١٢) بانر التثبيت: بيظهر بس لما التطبيق مفتوح في متصفح مش مضاف للشاشة الرئيسية */
  function paintInstallBanner() {
    var old = document.getElementById('instbanner');
    var ctx = notifyCtx();
    /* (٣١/١٢) يظهر بس لو مش standalone ومفيش اشتراك مسجّل — وبيختفي أول ما يتسجل */
    var reg = null;
    try { reg = localStorage.getItem('nabd.push.registered'); } catch (e) {}
    if (ctx.standalone || reg || sessionStorage.getItem('nabd.instbanner.off') === '1') {
      if (old && old.parentNode) old.parentNode.removeChild(old);
      return;
    }
    if (old) return;
    var d = document.createElement('div'); d.id = 'instbanner';
    d.style.cssText = 'position:relative;margin:8px 10px 10px;background:#0f2b2f;color:#fff;border-radius:14px;padding:10px 12px;font-size:12.5px;line-height:1.6;display:flex;gap:8px;align-items:flex-start';
    var tx = document.createElement('div');
    tx.innerHTML = '<b>عشان الإشعارات توصلك:</b> ضيف «نبض» للشاشة الرئيسية وافتحه من الأيقونة.<br><span style="opacity:.8">مشاركة ← إضافة إلى الشاشة الرئيسية ← افتح من الأيقونة ← دوس «الإشعارات».</span>';
    var x = document.createElement('button');
    x.type = 'button'; x.textContent = '×';
    x.style.cssText = 'background:transparent;border:0;color:#fff;font-size:18px;line-height:1;padding:0 2px;cursor:pointer';
    x.setAttribute('aria-label', 'إغلاق');
    x.addEventListener('click', function () { try { sessionStorage.setItem('nabd.instbanner.off', '1'); } catch (e) {} if (d.parentNode) d.parentNode.removeChild(d); });
    d.appendChild(tx); d.appendChild(x);
    document.body.appendChild(d);
  }
  try { paintInstallBanner(); } catch (e) {}
  /* (٣١/١٢) سطر حالة صريح في الإعدادات: إذن الإشعارات · هل مفتوح من الأيقونة · هل فيه اشتراك */
  function paintPushStatus() {
    var box = document.getElementById('push-status');
    if (!box) return;
    var ctx = notifyCtx();
    var perm = (typeof window.Notification === 'undefined') ? 'unsupported' : window.Notification.permission;
    var permAr = perm === 'granted' ? 'مسموح ✓' : (perm === 'denied' ? 'مرفوض ✗' : (perm === 'unsupported' ? 'المتصفح مش بيدعم' : 'لسه ما اتسألش'));
    var reg = null;
    try { reg = JSON.parse(localStorage.getItem('nabd.push.registered') || 'null'); } catch (e) {}
    var subTxt = reg ? ('مسجّل ✓ (' + (reg.at || '').slice(0, 10) + ')') : 'مش مسجّل';
    box.innerHTML = '';
    var lines = [
      'الإشعارات على الجهاز: ' + permAr,
      'مفتوح من الأيقونة (standalone): ' + (ctx.standalone ? 'أيوه ✓' : 'لأ — مفتوح في متصفح'),
      'الاشتراك: ' + subTxt
    ];
    lines.forEach(function (t) { var d = document.createElement('div'); d.textContent = t; box.appendChild(d); });
  }
  try { paintPushStatus(); } catch (e) {}
  document.addEventListener('visibilitychange', function () { if (!document.hidden) { try { paintPushStatus(); } catch (e) {} } });
  /* (٣١/١٢) إعادة اشتراك تلقائي: لو مفتوح standalone والإذن ممنوح ومفيش اشتراك مسجّل على الجهاز */
  (function autoResub() {
    var ctx = notifyCtx();
    if (!ctx.standalone) return;
    if (typeof window.Notification === 'undefined' || window.Notification.permission !== 'granted') return;
    var reg = null;
    try { reg = JSON.parse(localStorage.getItem('nabd.push.registered') || 'null'); } catch (e) {}
    if (reg && reg.dm === 'standalone') return;
    doSubscribe().then(function (sub) { showSubSheet(sub); }).catch(function () {});
  })();
  /* (١/١ — طلب الأب) تفاصيل الاشتراك نص ظاهر في الواجهة: endpoint + تاريخ + scope + النسخة */
  function paintPushDetails() {
    var host = document.getElementById('push-details');
    if (!host) return;
    var ver = (document.querySelector('meta[name=site-version]') || {}).content || '?';
    var ep = '', at = '', sc = '';
    swReady().then(function (reg) {
      sc = reg.scope || '';
      return reg.pushManager.getSubscription();
    }).then(function (sub) {
      if (!sub) { host.textContent = 'النسخة ' + ver + ' · مفيش اشتراك على الجهاز'; return; }
      ep = String(sub.endpoint || '');
      var short = ep.length > 70 ? (ep.slice(0, 40) + '…' + ep.slice(-20)) : ep;
      var regd = '';
      try { regd = (JSON.parse(localStorage.getItem('nabd.push.registered') || '{}').at || ''); } catch (e) {}
      host.textContent = 'النسخة ' + ver + ' · endpoint: ' + short +
        (regd ? ' · اتسجل: ' + String(regd).slice(0, 19).replace('T', ' ') : '') +
        (sc ? ' · scope: ' + sc : '');
    }).catch(function () {
      host.textContent = 'النسخة ' + ver + ' · مش قادرين نقرا الاشتراك';
    });
  }
  try { setTimeout(paintPushDetails, 1200); } catch (e) {}
  /* (١/١ — طلب الأب) إعادة تسجيل: unsubscribe ثم subscribe جديد، وبعدها الشيت بيوري الـendpoint الجديد */
  function _rs(txt) {
    try { var d = document.getElementById('push-reset-status'); if (d) d.textContent = txt; } catch (e) {}
  }
  function resetSubscription() {
    notifyBtnLabel('بنعيد التسجيل…');
    notifyHint('بنشيل الاشتراك القديم ونسجّل واحد جديد…');
    _rs('بنعيد التسجيل…');
    swReady().then(function (reg) {
      return reg.pushManager.getSubscription().then(function (sub) {
        return (sub ? sub.unsubscribe() : Promise.resolve(true)).then(function (ok) {
          _rs('unsubscribed ' + (ok ? 'ok' : 'failed'));
          return reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: b64ToU8(VAPID_PUBLIC) });
        });
      }).then(function (sub) {
        _rs('subscribe ok · endpoint: …' + String(sub.endpoint || '').slice(-20));
        try { paintPushDetails(); } catch (e) {}
        try { localStorage.setItem('nabd.push.registered', JSON.stringify({ at: new Date().toISOString(), dm: 'standalone', ua: navigator.userAgent })); } catch (e) {}
        notifyBtnLabel('الإشعارات مفعّلة ✓');
        notifyHint('اتسجل من جديد ✓ — انسخ الكود من الشيت وابعته.');
        showSubCode(sub);
        setTimeout(paintNotify, 2000);
      });
    }).catch(function (err) {
      notifyBtnLabel('إعادة التسجيل فشلت');
      notifyHint('مش قادرين نعيد التسجيل — اقفل التطبيق وافتحه من الأيقونة وجرّب تاني.');
      _rs('error: ' + ((err && (err.message || err.name)) || 'unknown'));
    });
  }
  (function () {
    var b = document.getElementById('btn-notify-reset');
    if (b) b.addEventListener('click', function (ev) { ev.preventDefault(); resetSubscription(); });
  })();
  ['btn-notify', 'btn-notify-2'].forEach(function (id) {
    var b = document.getElementById(id);
    if (b) b.addEventListener('click', askNotify);
  });
  paintNotify();
  document.addEventListener('visibilitychange', function () { if (!document.hidden) paintNotify(); });
  bindLang();
  if (LANG === 'en') { document.documentElement.setAttribute('lang', 'en'); document.documentElement.setAttribute('dir', 'ltr'); document.documentElement.classList.add('lang-en'); }
  new MutationObserver(function (muts) {
    if (!isEN()) return;
    muts.forEach(function (m) { Array.prototype.forEach.call(m.addedNodes, function (n) {
      if (n.nodeType === 1) translateNode(n); else if (n.nodeType === 3 && n.parentNode) translateNode(n.parentNode);
    }); });
  }).observe(document.body, { childList: true, subtree: true });


  document.getElementById('story-close').addEventListener('click', function () { document.getElementById('story').hidden = true; });
  document.getElementById('story').addEventListener('click', function (e) { if (e.target === this) this.hidden = true; });

  /* ===== pull to refresh ===== */
  var startY = null, pulling = false;
  window.addEventListener('touchstart', function (e) {
    if (window.scrollY <= 0 && e.touches.length === 1) { startY = e.touches[0].clientY; pulling = true; }
  }, { passive: true });
  window.addEventListener('touchmove', function (e) {
    if (!pulling || startY === null) return;
    var dy = e.touches[0].clientY - startY;
    if (dy > 24 && window.scrollY <= 0) pullEl.hidden = false, pullEl.classList.add('on');
  }, { passive: true });
  window.addEventListener('touchend', function () {
    if (pulling && pullEl.classList.contains('on')) {
      pullEl.querySelector('.pull-txt').textContent = 'بيحدّث…';
      load(true).then(function () {
        setTimeout(function () { pullEl.classList.remove('on'); pullEl.hidden = true; pullEl.querySelector('.pull-txt').textContent = 'اسحب للتحديث'; }, 400);
      });
    }
    startY = null; pulling = false;
  });

  window.addEventListener('hashchange', function () {
    var t = (location.hash || '').replace('#', '');
    if (t && t !== activeTab && enabled.indexOf(t) !== -1) setTab(t);
  });
  document.addEventListener('visibilitychange', function () {
    if (!document.hidden && data && data.generated_at && (Date.now() - new Date(data.generated_at).getTime()) > 3 * 60 * 1000) load(false);
  });
  setInterval(function () { if (!document.hidden) load(false); }, REFRESH_MS);
  /* ===== splash v2: كل الحركة تطلع من مركز كلمة «نبض» ===== */
  function splashFromWord() {
    var sp = document.getElementById('splash');
    if (!sp || !sp.classList.contains('v2')) return;
    var word = sp.querySelector('.splash-mark b');
    if (!word) return;
    var wr = word.getBoundingClientRect();
    var cx = wr.left + wr.width / 2, cy = wr.top + wr.height / 2;
    var els = sp.querySelectorAll('.sp-c,.sp2-chip');
    for (var i = 0; i < els.length; i++) {
      var r = els[i].getBoundingClientRect();
      var ex = r.left + r.width / 2, ey = r.top + r.height / 2;
      els[i].style.setProperty('--dx', (cx - ex) + 'px');
      els[i].style.setProperty('--dy', (cy - ey) + 'px');
    }
    var tags = sp.querySelector('.splash-tags');
    if (tags) {
      var tr = tags.getBoundingClientRect();
      tags.style.setProperty('--dy', (cy - (tr.top + tr.height / 2)) + 'px');
    }
  }
  window.addEventListener('beforeinstallprompt', function (e) {
    e.preventDefault();
    window.__nabdInstall = e;
  });
  var RUN_VERSION = (document.querySelector('meta[name="site-version"]') || {}).content || '';
  function reloadOnce(tag) {
    try {
      if (sessionStorage.getItem('nabd.reload') === tag) return;
      sessionStorage.setItem('nabd.reload', tag);
    } catch (e) {}
    try { location.reload(); } catch (e) {}
  }
  function checkFresh() {
    if (document.hidden) return;
    fetch('./index.html?ts=' + Date.now(), { cache: 'no-store' }).then(function (r) { return r.text(); }).catch(function () { return ''; }).then(function (t) {
      var m = /<meta name="site-version" content="([^"]+)"/.exec(t || '');
      if (!m || !RUN_VERSION || m[1] === RUN_VERSION) return;
      /* (٣١/١٢) مفيش reload تلقائي ولا SKIP_WAITING — بس نعلّم إن فيه نسخة جديدة */
      try { document.documentElement.setAttribute('data-fresh', '1'); } catch (e) {}
    }).catch(function () {});
  }
  window.__nabdCheckFresh = checkFresh;
  if ('serviceWorker' in navigator) {
    window.addEventListener('load', function () {
      // زائر جديد: مفيش controller قبل التسجيل. أي NABD_UPDATED/controllerchange بعد كده
      // مش لازم يعمل reload تاني — ده كان بيخلي أول فتح يحمّل الصفحة مرتين.
      var hadCtl = !!navigator.serviceWorker.controller;
      navigator.serviceWorker.register('sw.js?v=' + ((document.querySelector('meta[name=site-version]') || {}).content || '0'), { updateViaCache: 'none' }).then(function (reg) {
        window.__nabdSW = reg;
        var chk = function () { if (!document.hidden) { try { reg.update(); } catch (e) {} checkFresh(); } };
        chk();
        setInterval(chk, 45 * 1000);
        document.addEventListener('visibilitychange', chk);
        window.addEventListener('pageshow', chk);
        window.addEventListener('focus', chk);
        window.addEventListener('online', chk);
      }).catch(function () {});
      navigator.serviceWorker.addEventListener('message', function (e) {
        if (e.data && e.data.type === 'NABD_UPDATED') {
          try { window.__nabdSW && window.__nabdSW.update(); } catch (err) {}
          /* (٣١/١٢) ممنوع reload تلقائي — التحديث يتطبق في الفتحة الجاية */
          try { document.documentElement.setAttribute('data-fresh', '1'); } catch (err) {}
        }
      });
      var reloaded = false;
      navigator.serviceWorker.addEventListener('controllerchange', function () {
        /* (٣١/١٢) مفيش reload في وش المستخدم */
      });
    });
  }

  applyColor(readJSON(K_COLOR, 'teal'));
  applyTheme(readJSON(K_THEME, 'light'));
  applyFs(readJSON(K_FS, 'm'));
  if (window.matchMedia) {
    var mq = window.matchMedia('(prefers-color-scheme: dark)');
    if (mq.addEventListener) mq.addEventListener('change', function () { if (readJSON(K_THEME, 'light') === 'auto') applyTheme('auto'); });
  }
  setToday(); applyTabs(); setTab(activeTab); load(false);
  /* (٢/١) حالة الشبكة: المؤشر يظهر/يختفي فورًا من غير ما إيهاب يعمل reload */
  window.addEventListener('online', function () { if (activeTab === 'info' || activeTab === 'books') render(); });
  window.addEventListener('offline', function () { if (activeTab === 'info' || activeTab === 'books') render(); });
  window.__nabdOff = {
    load: loadOffline, get: offGet, meta: offMeta, now: offNow,
    reset: function () { infoDoc = null; booksDocs = {}; bookSums = {}; bookSumsLoad = {}; return 'ok'; }
  };

  // ---- فتح خبر من إشعار: deep link ----
  function normUrl(u) { return String(u || '').split('#')[0].replace(/\?.*$/, '').replace(/\/+$/, ''); }
  function findItemByUrl(u) {
    var want = normUrl(u);
    if (!want) return null;
    var pools = [];
    try { if (data && data.items) pools.push(data.items); } catch (e) {}
    try { if (archive && archive.length) pools.push(archive); } catch (e) {}
    try { if (saved && saved.length) pools.push(saved); } catch (e) {}
    for (var p = 0; p < pools.length; p++) {
      for (var i = 0; i < pools[p].length; i++) {
        if (normUrl(pools[p][i].url) === want) return pools[p][i];
      }
    }
    return null;
  }
  var pendingDeep = null, deepTries = 0;
  function retryDeep() {
    if (!pendingDeep) return;
    var it = findItemByUrl(pendingDeep);
    if (it) { pendingDeep = null; try { sessionStorage.removeItem('nabd.deep'); } catch (e) {} try { openStorySheet(it); } catch (e) {} return; }
    if (++deepTries > 25) { var u = pendingDeep; pendingDeep = null; try { location.href = u; } catch (e) {} return; }
    setTimeout(retryDeep, 400);
  }
  function openDeep(url) {
    if (!url) return;
    var it = findItemByUrl(url);
    if (it) { try { sessionStorage.removeItem('nabd.deep'); } catch (e) {} try { openStorySheet(it); } catch (e) {} return; }
    pendingDeep = url; deepTries = 0; retryDeep();
  }
  function deepFromQuery() {
    if (DEEP_URL) { try { openDeep(DEEP_URL); } catch (e) {} }
  }
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.addEventListener('message', function (e) {
      if (e.data && e.data.type === 'nabd-open' && e.data.url) {
        openDeep(e.data.url);
        try { if (e.ports && e.ports[0]) e.ports[0].postMessage('ok'); } catch (err) {}
      }
    });
  }
  /* متابعة تنبيهات السعر وانت فاتح التطبيق: تحديث الأرقام كل ٥ دقايق وفحص التنبيهات */
  function refreshMarket() {
    return fetch(DATA_BASE + 'market.json?t=' + Date.now(), { cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) { if (d) { marketDoc = d; } return d; })
      .catch(function () { return null; });
  }
  function startAlertWatch() {
    if (!alerts || !alerts.length) return;
    loadMarket().then(function () { try { checkAlerts(); } catch (e) {} });
    setInterval(function () {
      if (document.hidden) return;
      refreshMarket().then(function () { try { checkAlerts(); } catch (e) {} });
    }, 5 * 60 * 1000);
  }
  window.addEventListener('nabd:unlocked', startAlertWatch);
  window.addEventListener('focus', function () {
    if (!alerts || !alerts.length) return;
    refreshMarket().then(function () { try { checkAlerts(); } catch (e) {} });
  });
  window.__nabdStock = function(sym){ try { openStockSheet(sym); return 'ok'; } catch(e){ return String(e.message||e); } };
  window.__nabdDeep = { open: openDeep, find: findItemByUrl, q: function(){ return location.search; }, sample: function(){ try { return (data && data.items || []).slice(0,3).map(function(i){ return i.url; }); } catch(e){ return []; } } };
  window.addEventListener('nabd:unlocked', deepFromQuery);
  deepFromQuery();

  /* ===== فحص النسخة (١/١ — طلب الأب): سطر «فيه تحديث» بدل reload فجائي ===== */
  (function versionWatch() {
    var meta = document.querySelector('meta[name=site-version]');
    var mine = meta ? String(meta.content || '').replace(/^v/, '') : '';
    if (!mine) return;
    var shown = false, barEl = null, shownAt = 0;
    function sheetOpen() {
      return !!(document.querySelector('.ss-backdrop') || document.getElementById('stocksheet2') ||
                document.getElementById('numgroupsheet') || document.querySelector('.ss-card'));
    }
    function showBar() {
      if (shown || barEl) return;
      shown = true; shownAt = Date.now();
      barEl = el('div', 'upd-bar');
      barEl.id = 'upd-bar';
      var b = el('button', 'upd-btn', 'فيه تحديث — دوس للتحديث');
      b.type = 'button';
      b.addEventListener('click', function () { location.reload(); });
      barEl.appendChild(b);
      document.body.appendChild(barEl);
    }
    function check() {
      if (document.hidden) return;
      fetch('version.txt?t=' + Date.now(), { cache: 'no-store' })
        .then(function (r) { return r.ok ? r.text() : ''; })
        .then(function (t) {
          t = String(t || '').trim();
          if (t && t !== mine) showBar();
        })
        .catch(function () {});
    }
    setInterval(check, 60 * 1000);
    setTimeout(check, 20 * 1000);
    /* reload تلقائي بس لو على أول الصفحة ومفيش شيت مفتوح، وبعد ٣٠ ثانية من ظهور السطر */
    setInterval(function () {
      if (!shown || !barEl) return;
      if (Date.now() - shownAt < 30 * 1000) return;
      if (sheetOpen()) return;
      if ((window.pageYOffset || 0) > 40) return;
      location.reload();
    }, 10 * 1000);
  })();
})();
