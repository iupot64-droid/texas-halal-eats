// Prints the Buzz baseline (localStorage hdtBZ) as compact JSON lines into a <pre>,
// one chunk at a time, so it can be copied out of the browser and saved in the repo.
//   HDTBZX.chunk(0)  -> shows chunk 0 of N (each about 45 KB); returns N
(() => {
  const rows = () => {
    const s = JSON.parse(localStorage.getItem('hdtBZ') || '{}');
    return Object.entries(s).map(([k, v]) => JSON.stringify([k, v.err ? null : {
      name: v.name, B: v.B,
      T: (v.T || []).slice(0, 15).map(r => ({ d: r.d, s: r.s, rc: r.rc, t: r.t.slice(0, 160).replace(/[<>]/g, ' ') })),
    }]));
  };
  function chunks(max = 45000) {
    const out = []; let cur = '';
    for (const r of rows()) { if (cur.length + r.length > max && cur) { out.push(cur); cur = ''; } cur += r + '\n'; }
    if (cur) out.push(cur);
    return out;
  }
  function chunk(i) {
    const c = chunks();
    document.body.innerHTML = '<pre id=o></pre>';
    document.getElementById('o').textContent = c[i] || '';
    return c.length;
  }
  window.HDTBZX = { chunks, chunk };
})();
