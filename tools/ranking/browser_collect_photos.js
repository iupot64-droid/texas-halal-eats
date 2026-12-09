// Collects REAL photos for each restaurant from its own Google Maps listing:
// the listing's cover photo and the dish photos shown on the listing. Never generates or
// substitutes images. Needs browser_collect_reviews.js loaded first (HDT.open).
//   HDTPHOTO.run([{key, q}], "hdtPX")
// Result: localStorage[storeKey][key] = {name, gid, cover, dishes:[{label,url}], err}
// URLs are lh3.googleusercontent.com images; size is set later by photos.py.
(() => {
  // Timers run in a Web Worker so Chrome does not slow them down when the tab is in the background.
  const sleep = ms => (window.HDT_SLEEP || (m => new Promise(r => setTimeout(r, m))))(ms);
  if (!window.HDT_SLEEP && window.Worker) { try { const w = new Worker(URL.createObjectURL(new Blob(["onmessage=e=>setTimeout(()=>postMessage(e.data[0]),e.data[1])"]))); const cb = {}; let id = 0; w.onmessage = e => { cb[e.data](); delete cb[e.data]; }; window.HDT_SLEEP = ms => new Promise(r => { cb[++id] = r; w.postMessage([id, ms]); }); } catch (e) {} }
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const clean = u => (u || '').replace(/=[^=/]*$/, '');
  const isPhoto = u => /googleusercontent\.com\/(p|gps-cs-s|gps-proxy|grass-cs)\//.test(u || '');
  async function waitFor(fn, ms = 8000, step = 250) { for (let t = 0; t < ms; t += step) { const v = fn(); if (v) return v; await sleep(step); } return null; }
  const gid = () => (location.href.match(/!1s(0x[0-9a-f]+:0x[0-9a-f]+)/) || [])[1] || '';

  async function photos() {
    const ov = $$('button[role=tab]').find(b => /overview/i.test(b.textContent));
    if (ov) { ov.click(); await sleep(1500); }
    const heroImg = await waitFor(() => { const b = $$('button[aria-label^="Photo of"]').find(x => x.querySelector('img')); return b && b.querySelector('img'); }, 6000);
    const cover = heroImg && isPhoto(heroImg.src) ? clean(heroImg.src) : '';
    // dish photos shown on the listing itself ("Beef Haleem · Photo 2 of 12")
    const dishes = $$('button[aria-label*="· Photo "] img')
      .map(i => ({ label: i.closest('button').getAttribute('aria-label').split(' · ')[0], url: clean(i.src) }))
      .filter(x => isPhoto(x.url) && !/^menu$/i.test(x.label)).slice(0, 4);
    return { gid: gid(), cover, dishes };
  }

  async function run(queue, storeKey) {
    window.HDTP_D = 0; window.HDTP_P = 0; window.HDTP_N = queue.length;
    for (const item of queue) {
      const store = JSON.parse(localStorage[storeKey] || '{}');
      if (store[item.key]) { window.HDTP_P++; continue; }
      try { const head = await window.HDT.open(item.q); store[item.key] = { q: item.q, name: head.name, ...(await photos()) }; }
      catch (e) { store[item.key] = { q: item.q, err: String(e).slice(0, 120) }; }
      localStorage[storeKey] = JSON.stringify(store); window.HDTP_P++;
    }
    window.HDTP_D = 1;
  }
  window.HDTPHOTO = { run, photos };
})();
