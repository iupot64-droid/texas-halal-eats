// Frame driver for browser_collect_reviews.js (added 2026-12-10).
// Google Maps stopped reacting to the in-page search box after the reviews view,
// so each place now loads in a same-origin iframe from /maps/search/<q>.
// Usage, in a google.com/maps tab (keep it in front):
//   window._src = await fetch(RAW_URL_OF_browser_collect_reviews.js).then(r => r.text());
//   new Function(_src)();                // parent copy gives HDT_SLEEP
//   new Function(await fetch(RAW_URL_OF_this_file).then(r => r.text()))();
//   HDTF(queue, 'hdtBZ')                 // same queue items as HDT.run
// Progress: HDT_P (done), HDT_D (1 when finished). Errors are retried on a rerun.
(() => {
  let f = document.getElementById('hdtf');
  if (!f) {
    f = document.createElement('iframe'); f.id = 'hdtf';
    f.style.cssText = 'position:fixed;left:0;top:0;width:1100px;height:900px;z-index:99999;background:#fff';
    document.body.appendChild(f);
  }
  window.HDTF = async function (queue, key) {
    window.HDT_D = 0; window.HDT_P = 0;
    for (const it of queue) {
      const store = JSON.parse(localStorage[key] || '{}');
      if (store[it.key] && !store[it.key].err) { HDT_P++; continue; }
      try {
        f.src = 'about:blank'; await HDT_SLEEP(300);
        f.src = '/maps/search/' + encodeURIComponent(it.q) + '?hl=en';
        let d, ok = false;
        for (let t = 0; t < 40; t++) {
          await HDT_SLEEP(500);
          try { d = f.contentDocument; if (d && (d.querySelector('h1.DUwDvf') || d.querySelectorAll('a.hfpxzc').length)) { ok = true; break; } } catch (e) {}
        }
        if (!ok) throw new Error('no result for ' + it.q);
        if (!d.querySelector('h1.DUwDvf')) { d.querySelector('a.hfpxzc').click(); for (let t = 0; t < 30 && !d.querySelector('h1.DUwDvf'); t++) await HDT_SLEEP(500); }
        await HDT_SLEEP(1500);
        const w = f.contentWindow; if (!w.HDT) w.eval(window._src);
        w.HDT_STILL = 14; // reviews load slower inside the frame
        // Open the reviews tab and wait until reviews and the sort button are there,
        // otherwise reviews() starts too early and stops at the first 10.
        const tab = [...d.querySelectorAll('button[role=tab]')].find(b => /reviews/i.test(b.textContent));
        if (tab) { tab.click(); for (let t = 0; t < 30; t++) { await HDT_SLEEP(500); if (d.querySelector('div.jftiEf') && d.querySelector('button[aria-label="Sort reviews"]')) break; } }
        const name = (d.querySelector('h1.DUwDvf') || {}).textContent || '';
        const fx = (d.querySelector('div.F7nice') || {}).textContent || '';
        const head = { name, rating: parseFloat(fx) || 0, rc: +((fx.match(/\(([\d,]+)\)/) || [])[1] || '0').replace(/,/g, '') };
        const rv = await w.HDT.reviews(it.maxN || 900, it.maxDays || 63, !!it.buzz);
        store[it.key] = { q: it.q, ...head, ...rv };
      } catch (e) { store[it.key] = { q: it.q, err: String(e).slice(0, 120) }; window.HDT_ERR = String(e); }
      localStorage[key] = JSON.stringify(store); HDT_P++;
    }
    HDT_D = 1;
  };
})();
