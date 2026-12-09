(()=>{const L={"DISHES": {"nihari": "ni+ha+ri|nehari|nalli|nali\\b", "biryani": "biry?ani|biriyani|briyani|biriani", "karahi": "karahi|karhai|kadai|karai|kadhai", "bbq": "\\bbbq\\b|barbe?cue|seekh|kabab|kebab|kabob|\\bboti\\b|tikka|gola|bihari|malai", "chaat": "chaat|\\bchat\\b|pani ?puri|dahi puri|\\bbhel|gappa|bhalla|papri|papdi", "haleem": "haleem|daleem"}, "DETAIL": {"nihari": "nalli|marrow|shorba|gravy|shank|ginger|adrak|green chil|lemon|kulcha|naan|taftan|sheermal|masala|spice", "biryani": "rice|chawal|aloo|potato|raita|masala|spice|basmati|layer|meat|boti|aroma|saffron", "karahi": "gravy|tomato|ginger|green chil|ghee|masala|naan|mutton|goat|chicken|spice|butter", "bbq": "char|smok|grill|marinat|juicy|tender|coal|seekh|boti|chutney|raita|naan|spice", "chaat": "chutney|tamarind|imli|yogurt|dahi|crisp|crunch|chickpea|chana|sev|potato|spice|tangy", "haleem": "lentil|daal|wheat|shredded|fried onion|ginger|lemon|thick|spice|naan|masala|garnish"}, "POS": "\\b(best|amazing|delicious|excellent|great|good|love|loved|tender|flavou?rful|perfect|fantastic|awesome|tasty|yummy|authentic|must try|on point|rich|juicy|soft|fresh|recommend|favou?rite|incredible|outstanding|superb|bomb|fire|top notch|spot on|well cooked|melt|phenomenal|legit|solid|wow|hit the spot|addictive)\\b", "NEG": "\\b(bland|tough|chewy|cold|too salty|salty|oily|greasy|bad|worst|disappoint\\w*|not good|wasn'?t good|not great|wasn'?t great|stale|overpriced|dry|watery|tasteless|no flavou?r|lacked|lacking|rubbery|burnt|undercooked|sick|food poisoning|smell\\w*|not fresh|mediocre|average|meh|nothing special|not worth|small portion|hard|not the same|used to be|went downhill|gone downhill|horrible|terrible|awful|inedible|too much oil|too spicy|not like before)\\b", "VALUE": "\\b(deal|price[sd]?|cheap|affordable|value|worth it|budget|\\$\\d+|for \\d+ dollars|2 for)\\b"};
const T=JSON.parse(localStorage.hdtDX),V={};
const GEN=new Set("restaurant restaurants catering caterers and & llc inc co grill cafe café kitchen food truck houston tx sugar land katy the house".split(' '));
const DW=new RegExp(Object.values(L.DISHES).join('|'),'i');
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
const POS=new RegExp(L.POS,'gi'),NEG=new RegExp(L.NEG,'gi'),VAL=new RegExp(L.VALUE,'i');
const SPLIT=/(?<=[.!?\n])\s+|\s+(?:but|however|though)\s+/i;
function auth(r){const t=(r.t||'').trim();let w=1;if(r.s==5&&t.length<45)w*=0.2;if(r.rc!=null&&r.rc<=2)w*=0.35;return w}
const out={};
for(const [k,p] of Object.entries(T)){const v=V[k]||{};const name=p.name||v.name||k;const R=p.R||[];
 if(p.err)continue;const chips=String(p.chips||'');
 const P={q:p.q,name,rating:+(p.rating||0),rc:+(p.rc||0),n:p.n,avg:p.avg,short5:p.short5,span:p.span,new2:p.new2,new2five:p.new2five,d:{}};
 for(const [dish,pat] of Object.entries(L.DISHES)){const rx=new RegExp(pat,'i'),drx=new RegExp(L.DETAIL[dish],'gi');
  let a={pr:0,co:0,P:0,N:0,Pr:0,Nr:0,val:0,allm:0};
  for(const c of chips.split(';')){const m=c.trim().match(/(.+), mentioned in ([\d,]+) review/);if(m&&rx.test(m[1]))a.allm+=+m[2].replace(/,/g,'')}
  for(const r of R){const text=strip(r.t||'',name);const hits=text.split(SPLIT).filter(s=>s&&rx.test(s));if(!hits.length)continue;
   let pos=0,neg=0,val=false;for(const s of hits){pos+=(s.match(POS)||[]).length;neg+=(s.match(NEG)||[]).length;if(VAL.test(s))val=true}
   let lab=neg>pos?'c':pos>neg?'p':r.s>=4?'p':(r.s&&r.s<=2)?'c':'m';if(lab=='m')continue;
   const dec=Math.pow(2,-r.d/90),dep=1+0.1*Math.min(3,new Set((text.match(drx)||[]).map(x=>x.toLowerCase())).size),w=auth(r);
   if(lab=='p'){a.pr++;a.P+=dec*w*dep;a.Pr+=dec*dep;if(val)a.val++}else{a.co++;a.N+=1.25*dec*w*dep;a.Nr+=1.25*dec*dep}}
  if(a.pr+a.co||a.allm){for(const x of ['P','N','Pr','Nr'])a[x]=+a[x].toFixed(3);P.d[dish]=a}}
 out[k]=P}
window.AGG=out;document.body.innerHTML='<pre id=o></pre>';document.getElementById('o').textContent=JSON.stringify(out);
return JSON.stringify(out).length})()
