// Collects REAL photos for each restaurant from its own Google Maps listing:
// the cover photo and photos uploaded "By owner". Never generates or
// substitutes images. Needs browser_collect_reviews.js loaded first (HDT.open).
//   HDTPHOTO.run([{key, q}], "hdtPX")
// Result: localStorage[storeKey][key] = {name, gid, cover, owner:[urls], err}
// URLs are lh3.googleusercontent.com images; size is set later by photos.py.
(() => {
  const sleep = ms => new Promise(r => setTimeout(r, ms));
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const clean = u => (u || '').replace(/=[^=/]*$/, '');
  const isPhoto = u => /googleusercontent\.com\/(p|gps-cs-s|gps-proxy)\//.test(u || '');
  async function waitFor(fn, ms = 8000, step = 250) { for (let t = 0; t < ms; t += step) { const v = fn(); if (v) return v; await sleep(step); } return null; }
  const gid = () => (location.href.match(/!1s(0x[0-9a-f]+:0x[0-9a-f]+)/) || [])[1] || '';

  async function photos() {
    const ov = $$('button[role=tab]').find(b => /overview/i.test(b.textContent));
    if (ov) { ov.click(); await sleep(1200); }
    const heroImg = await waitFor(() => { const b = $$('button[aria-label^="Photo of"]').find(x => x.querySelector('img')); return b && b.querySelector('img'); }, 5000);
    const cover = heroImg && isPhoto(heroImg.src) ? clean(heroImg.src) : '';
    let owner = [];
    if (heroImg) {
      heroImg.closest('button').click();
      const tab = await waitFor(() => $$('button[role=tab], button').find(b => /^\s*by owner\s*$/i.test(b.textContent)), 6000);
      if (tab) {
        tab.click(); await sleep(2500);
        owner = [...new Set($$('a[data-photo-index] div[role=img], div[role=img]')
          .map(d => ((d.style.backgroundImage || '').match(/url\("?([^")]+)/) || [])[1])
          .filter(isPhoto).map(clean))].slice(0, 8);
      }
      const back = $('button[aria-label="Back"]'); if (back) { back.click(); await sleep(1000); }
    }
    return { gid: gid(), cover, owner };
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
