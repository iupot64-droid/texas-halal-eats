// Turns the Buzz baseline in localStorage hdtBZ into a small per-place summary that
// buzz.py can score, so only ~30 KB has to leave the browser instead of ~450 KB.
// Trust weights follow anti_gaming.score_review_authenticity (short 5-star blurb x0.2,
// account with <=2 reviews x0.35, cliche or staff name-drop without food words x0.3,
// long detailed review from an experienced reviewer x1.5).
//   HDTBZF.show()  -> writes JSON lines into a <pre>
(() => {
const DISH = /chapli kabab|bun kabab|seekh kabab|goat chops|lamb chops|halwa puri|pani puri|nihari|biry?ani|karahi|haleem|chaat|kabab|kebab|kabob|seekh|tikka|boti|chapli|paya|brisket|shawarma|mandi|kunafa|chai|karak|paratha|falafel|gyro|burger|wings|samosa|golgappa|dosa|momo/gi;
const FOOD = new Set('beef biriyani biryani bone boti broth bun chaat chai chicken chops chutney curry daal dal falafel fries ginger goat gravy haleem halwa hummus kabab kabob karahi karhai kebab keema kheer korma kunafa lamb lassi mandi marrow masala meat mutton naan nalli nehari nihari pakora paratha paya pulao puri qeema qorma raita rice roti salan samosa seekh shawarma spice spices spicy tikka'.split(' '));
const CLICHE = ['hidden gem','culinary masterpiece','bursting with flavor','bursting with flavour','10/10 recommend','10/10 would recommend','symphony of flavors','a must-visit','must visit','explosion of flavor','culinary journey','delightful experience','exceeded my expectations','taste buds dancing','elevate','impeccable service'];
const STAFF = /\b(?:[Aa]sk for|[Ss]hout ?out to|[Tt]hanks to|[Tt]hank you)\s+([A-Z][a-z]+)|\b([A-Z][a-z]{2,})\s+(?:was|is|were)\s+(?:so\s+|very\s+|super\s+)?(?:great|amazing|awesome|nice|helpful|friendly|the best|wonderful|sweet|kind)/g;
const STAFFX = new Set('The Food Service It This Everything Nihari Biryani Karahi Haleem Chaat Naan Staff Owner Place Price Ambiance Atmosphere Wait Order Delivery Everyone He She They We Our My Their Portion Meat Chicken'.split(' '));
const DW = /nihari|biry?ani|karahi|haleem|chaat|kabab|kebab|bbq|shawarma|mandi|kunafa|chai|tikka/i;
const GEN=new Set("restaurant restaurants catering caterers and & llc inc co grill cafe café kitchen food truck houston tx sugar land katy the house".split(' '));
const fold=s=>s.normalize('NFD').replace(/[̀-ͯ]/g,'').replace(/[’'`]/g,'').toLowerCase();
function strip(text,name){const full=fold(name).replace(/[^a-z0-9 ]/g,' ').split(/\s+/).filter(Boolean);const core=full.filter(w=>!GEN.has(w));if(!core.length)return text;
 const idx=full.indexOf(core[0]);const glued=core.join('');const toks=text.split(/(\s+)/);const f=toks.map(t=>fold(t).replace(/[^a-z0-9]/g,''));
 for(let i=0;i<toks.length;i++){if(!f[i])continue;let last=-1,m=0;
  if(f[i]===glued&&core.length>1){last=i;m=core.length}
  else if(f[i]===core[0]){let c=idx;for(let j=i;j<toks.length&&c<full.length;j++){if(!f[j])continue;if(f[j]===full[c]){c++;last=j;if(!GEN.has(f[j]))m++}else break}}
  else continue;
  if(m<core.length&&(m<1||core.length>1&&DW.test(core[0])&&m<2))continue;
  for(let k=i;k<=last;k++)toks[k]=' ';i=last}
 return toks.join('')}
function weight(s, rc, len, t) {
  let w = 1;
  if (s === 5 && len < 45) w *= 0.2;
  if (rc != null && rc <= 2) w *= 0.35;
  if (t) {
    const words = fold(t).split(/[^a-z]+/), foods = words.filter(x => FOOD.has(x)).length, low = fold(t);
    if (!foods) {
      for (const m of t.matchAll(STAFF)) { if (!STAFFX.has(m[1] || m[2])) { w *= 0.3; break; } }
      if (CLICHE.some(c => low.includes(c))) w *= 0.3;
    }
    if (len >= 150 && (rc || 0) >= 15 && foods >= 2) w *= 1.5;
  }
  return Math.max(0.05, Math.min(2, w));
}
function features(v) {
  const txt = {};
  for (const r of v.T || []) (txt[r.d + '|' + r.s + '|' + r.rc] ||= []).push(r.t);
  const rows = (v.B || []).map(([d, s, rc, len]) => { const p = txt[d + '|' + s + '|' + rc]; const t = p && p.length ? p.pop() : ''; return { d, s, rc, len, t, w: weight(s, rc, len, t) }; });
  const wk = rows.filter(r => r.d < 7), base = rows.filter(r => r.d >= 7 && r.d < 63);
  const dishes = {};
  for (const r of rows.filter(r => r.d < 14 && r.s >= 4 && r.t)) for (const m of strip(r.t, v.name || '').matchAll(DISH)) { const k = m[0].toLowerCase(); dishes[k] = (dishes[k] || 0) + 1; }
  const top = Object.entries(dishes).sort((a, b) => b[1] - a[1])[0];
  const tw = rows.reduce((a, r) => a + r.w, 0);
  // burst check: share of all 63-day reviews that landed on the single busiest day, short 5-stars only
  const byDay = {}; for (const r of rows) if (r.s === 5 && r.len < 45 && r.d < 7) byDay[r.d] = (byDay[r.d] || 0) + 1;
  const r2 = x => Math.round(x * 100) / 100;
  return { g: v.name, wk: wk.length, wkw: r2(wk.reduce((a, r) => a + r.w, 0)), real: wk.filter(r => r.w >= 0.5).length,
    basew: r2(base.reduce((a, r) => a + r.w, 0) / 8), pos: wk.length ? r2(wk.filter(r => r.s >= 4).length / wk.length) : 0,
    dish: top ? top[0] : '', n63: rows.length, tw: r2(tw), tavg: tw ? r2(rows.reduce((a, r) => a + r.w * r.s, 0) / tw) : 0,
    low: rows.length ? r2(rows.filter(r => r.s <= 2).length / rows.length) : 0, r14: rows.filter(r => r.d < 14).length,
    burst: Math.max(0, ...Object.values(byDay)) };
}
function lines() {
  const s = JSON.parse(localStorage.getItem('hdtBZ') || '{}');
  return Object.entries(s).map(([k, v]) => JSON.stringify([k, v.err || !(v.B || []).length ? null : features(v)])).join('\n');
}
function show() { const l = lines(); document.body.innerHTML = '<pre id=o></pre>'; document.getElementById('o').textContent = l; return l.length; }
window.HDTBZF = { features, lines, show };
})();
