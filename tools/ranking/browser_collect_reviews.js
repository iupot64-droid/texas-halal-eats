// Collects recent Google Maps reviews for a list of restaurants, inside a
// normal Chrome tab on google.com/maps (run through the Claude in Chrome
// extension). Paste this whole file into the page, then call:
//   HDT.run([{key:"some-id", q:"Javed Nihari Houston TX"}, ...], "hdtDX")
// Progress: window.HDT_P (done count), window.HDT_D (1 when finished),
// window.HDT_ERR (last error). Results go to localStorage[storeKey] as
// {key: {name, rating, rc, n, span, avg, short5, new2, new2five, chips, R:[{d,s,rc,t}]}}
// Keep the Maps tab in front: Chrome slows background tabs a lot.
(() => {
  // Timers run in a Web Worker so Chrome does not slow them down when the tab is in the background.
  const sleep = ms => (window.HDT_SLEEP || (m => new Promise(r => setTimeout(r, m))))(ms);
  if (!window.HDT_SLEEP && window.Worker) { try { const w = new Worker(URL.createObjectURL(new Blob(["onmessage=e=>setTimeout(()=>postMessage(e.data[0]),e.data[1])"]))); const cb = {}; let id = 0; w.onmessage = e => { cb[e.data](); delete cb[e.data]; }; window.HDT_SLEEP = ms => new Promise(r => { cb[++id] = r; w.postMessage([id, ms]); }); } catch (e) {} }
  // D is the document being read: the page itself, or (frame mode) a same-origin
  // iframe that loads each place from /maps/search/<q>. Frame mode is the default
  // since Dec 2026: the in-page search box only worked for the first place.
  let D = document;
  const $ = (s, el = D) => el.querySelector(s);
  const $$ = (s, el = D) => [...el.querySelectorAll(s)];
  const DISH = /nihari|nehari|nalli|biry?ani|briyani|karahi|karhai|kadai|bbq|barbe?cue|seekh|kaba?b|kebab|kabob|boti|tikka|chaat|pani ?puri|gol ?gapp?a|haleem|daleem|chapli|paya|brisket|shawarma|mandi|kunafa|chai|karak|paratha|bun kabab|goat chops|lamb chops|falafel|samosa|halwa puri|korma|qorma|pulao|kacchi|tehari|momo|tandoori|naan|curry|chicken|goat|mutton|beef|lamb|food|dish|meal|flavou?r|spic/i;

  async function waitFor(fn, ms = 8000, step = 250) {
    for (let t = 0; t < ms; t += step) { const v = fn(); if (v) return v; await sleep(step); }
    return null;
  }
  function days(txt) {
    const s = (txt || '').replace(/^Edited\s*/i, '').toLowerCase();
    const m = s.match(/(a|an|\d+)\s+(minute|hour|day|week|month|year)/);
    if (!m) return 0;
    const n = m[1] === 'a' || m[1] === 'an' ? 1 : +m[1];
    return Math.round(n * { minute: 0, hour: 0, day: 1, week: 7, month: 30, year: 365 }[m[2]]);
  }
  async function openFrame(q) {
    let f = document.getElementById('hdtf');
    if (!f) { f = document.createElement('iframe'); f.id = 'hdtf'; f.style.cssText = 'width:1200px;height:900px;position:fixed;left:0;top:0;z-index:9999;background:#fff'; document.body.appendChild(f); }
    f.src = '/maps/search/' + encodeURIComponent(q) + '?hl=en';
    await sleep(2000);
    const ready = await waitFor(() => { try { const d = f.contentDocument; return d && (d.querySelector('h1.DUwDvf') || d.querySelector('a.hfpxzc')) ? d : null; } catch (e) { return null; } }, 20000, 500);
    if (!ready) throw new Error('frame did not load for ' + q);
    D = ready;
    if (!$('h1.DUwDvf')) { const first = $('a.hfpxzc'); if (first) { first.click(); await waitFor(() => $('h1.DUwDvf'), 15000, 500); } }
    if (!$('h1.DUwDvf')) throw new Error('no result for ' + q);
    await sleep(1500);
    const name = $('h1.DUwDvf').textContent || '';
    const f2 = ($('div.F7nice') || {}).textContent || '';
    return { name, rating: parseFloat(f2) || 0, rc: +((f2.match(/\(([\d,]+)\)/) || [])[1] || '0').replace(/,/g, '') };
  }
  async function open(q) {
    if (window.HDT_FRAME !== false) return openFrame(q);
    D = document;
    const box = $('#searchboxinput') || $('input[name=q]');
    if (!box) throw new Error('no search box');
    const oldH = ($('h1.DUwDvf') || {}).textContent || '';
    box.focus(); box.value = q; box.dispatchEvent(new Event('input', { bubbles: true }));
    box.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true }));
    // either a place page opens or a results list appears
    await waitFor(() => { const h = $('h1.DUwDvf'); return (h && h.textContent && h.textContent !== oldH) || $$('a.hfpxzc').length; }, 10000);
    if (!$('h1.DUwDvf') || $('h1.DUwDvf').textContent === oldH) {
      const first = $('a.hfpxzc');
      if (!first && !$('h1.DUwDvf')) throw new Error('no result for ' + q);
      if (first) {
      first.click();
      await waitFor(() => { const h = $('h1.DUwDvf'); return h && h.textContent && h.textContent !== oldH; }, 10000);
      }
    }
    await sleep(1200);
    const name = ($('h1.DUwDvf') || {}).textContent || '';
    const f = ($('div.F7nice') || {}).textContent || '';
    const rating = parseFloat(f) || 0;
    const rc = +((f.match(/\(([\d,]+)\)/) || [])[1] || '0').replace(/,/g, '');
    return { name, rating, rc };
  }
  async function reviews(maxN = 900, maxDays = 210, buzzMode = false) {
    const tab = $$('button[role=tab]').find(b => /reviews/i.test(b.textContent));
    if (!tab) throw new Error('no reviews tab');
    tab.click(); await sleep(1800);
    const chips = $$('button[aria-label*="mentioned in"]').map(b => b.getAttribute('aria-label')).join(';');
    const sortB = await waitFor(() => $('button[aria-label="Sort reviews"],button[aria-label*="Sort"]'), 5000);
    if (sortB) {
      sortB.click();
      const newest = await waitFor(() => $$('div[role=menuitemradio],[role=menuitem]').find(x => /newest/i.test(x.textContent)), 4000);
      if (newest) { newest.click(); await sleep(2000); }
    }
    let lastCount = 0, still = 0;
    for (let i = 0; i < 140; i++) {
      const r0 = $('div[data-review-id]'); let pane = r0;
      while (pane && !(pane.scrollHeight > pane.clientHeight + 50 && /auto|scroll/.test(getComputedStyle(pane).overflowY))) pane = pane.parentElement;
      if (!pane) { const panes = $$('div.m6QErb.DxyBCb'); pane = panes[panes.length - 1]; }
      if (!pane) break;
      pane.scrollTop = pane.scrollHeight; await sleep(700);
      const rs = $$('div.jftiEf'); const last = rs[rs.length - 1];
      const d = last ? days(($('span.rsqaWe', last) || {}).textContent) : 0;
      if (rs.length >= maxN || d > maxDays + 30) break;
      if (rs.length === lastCount) { if (++still >= (window.HDT_STILL || 6)) break; } else still = 0;
      lastCount = rs.length;
    }
    $$('button.w8nwRe').forEach(b => { try { b.click(); } catch (e) {} });
    await sleep(500);
    const all = $$('div.jftiEf').map(el => {
      const st = $('span.kvMYJc', el); const s = st ? parseInt(st.getAttribute('aria-label')) || 0 : 0;
      const t = (($('span.wiI7pd', el) || {}).textContent || '').trim();
      const who = (($('div.RfnDt', el) || {}).textContent || '');
      const rc = +((who.match(/([\d,]+)\s+review/) || [])[1] || '1').replace(/,/g, '');
      return { d: days(($('span.rsqaWe', el) || {}).textContent), s, rc, t };
    }).filter(r => r.d <= maxDays);
    const n = all.length;
    return {
      n, chips,
      span: n ? Math.max(...all.map(r => r.d)) : 0,
      avg: n ? +(all.reduce((a, r) => a + r.s, 0) / n).toFixed(2) : 0,
      short5: all.filter(r => r.s === 5 && r.t.length < 45).length,
      new2: all.filter(r => r.d <= 14).length,
      new2five: all.filter(r => r.d <= 14 && r.s === 5).length,
      R: buzzMode ? undefined : all.filter(r => r.t && DISH.test(r.t)).map(r => ({ ...r, t: r.t.slice(0, 400) })),
      // Buzz baseline: every review in the window as [daysAgo, stars, reviewerCount, textLength],
      // plus the text of the newest 40 from the last 14 days (for dish words and trust checks).
      B: buzzMode ? all.map(r => [r.d, r.s, r.rc, r.t.length]) : undefined,
      T: buzzMode ? all.filter(r => r.d < 14 && r.t).slice(0, 40).map(r => ({ ...r, t: r.t.slice(0, 220) })) : undefined,
    };
  }
  async function run(queue, storeKey) {
    window.HDT_D = 0; window.HDT_P = 0;
    for (const item of queue) {
      const store = JSON.parse(localStorage[storeKey] || '{}');
      if (store[item.key]) { window.HDT_P++; continue; }
      try {
        const head = await open(item.q);
        const rv = await reviews(item.maxN || 900, item.maxDays || 210, !!item.buzz);
        store[item.key] = { q: item.q, ...head, ...rv };
      } catch (e) { store[item.key] = { q: item.q, err: String(e).slice(0, 120) }; window.HDT_ERR = String(e); }
      localStorage[storeKey] = JSON.stringify(store);
      window.HDT_P++;
    }
    window.HDT_D = 1;
  }
  window.HDT = { open, openFrame, reviews, run, days };
})();
