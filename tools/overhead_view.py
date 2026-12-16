"""Add Diagnostics routing and deep links to the offline overhead viewer."""
import csv
import json
import xml.etree.ElementTree as ET

from wire_finder import ROOT, diagnostic_index, diagnostic_paths


def signal_map(svg):
    with (ROOT / "paths.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.reader(stream))[1:]
    states = {row[1]: row[-1] for row in rows}
    traces = {}
    diagnostic_index(rows, (ROOT.parent / "io-register.md").read_text(encoding="utf8"), {}, traces)
    related = diagnostic_paths(traces)
    registered = json.loads((ROOT / "diagnostic-wiring.json").read_text(encoding="utf8"))["signals"]
    if set(registered) != set(traces):
        raise ValueError("Diagnostics registry differs from overhead selector")
    groups = ET.fromstring(svg).findall("{*}g[@data-path]")
    routed = {g.attrib["data-path"] for g in groups
              if not g.attrib["id"].startswith(("wire-C2.", "wire-C3."))}
    data = {}
    for sid, (role, _) in sorted(traces.items()):
        keys = [p for p, ids in related.items() if sid in ids]
        if not keys or registered[sid]["signal"] != role:
            raise ValueError(f"Unmatched signal {sid}")
        if any(states[p] == "Proposed" and p not in routed for p in keys):
            raise ValueError(f"Missing scheduled wire for {sid}")
        data[sid] = dict(role=role, paths=keys, held=[p for p in keys if states[p] == "HOLD"],
                         unwired=[p for p in keys if p not in routed])
    return data


def viewer(svg):
    registry = json.dumps(signal_map(svg), sort_keys=True).replace("<", "\\u003c")
    return TEMPLATE.replace("@REGISTRY@", registry).replace("@SVG@", svg)


TEMPLATE = """<!doctype html><meta charset=utf-8><meta name="viewport" content="width=device-width,initial-scale=1"><title>3040 | Overhead wiring</title>
<style>
html,body{margin:0;height:100%;overflow:hidden}
body{display:flex;flex-direction:column;font:15px Arial;background:#eef3f6}
header{flex:none;padding:10px 16px;background:#142f46;color:white;display:flex;align-items:center;gap:8px;flex-wrap:wrap}
header b{white-space:nowrap}
nav{display:flex;gap:6px;margin-left:auto;align-items:center}
button,select{padding:8px;border:none;border-radius:4px;min-width:0}
select{flex:1 1 130px;max-width:320px}
button{cursor:pointer;font-weight:bold;min-width:36px}
button:hover{background:#b5e9da}
output{min-width:56px;text-align:center;font-variant-numeric:tabular-nums}
small{flex:1 0 100%;color:#b5e9da;overflow:auto;max-height:12vh;overflow-wrap:anywhere}
main{flex:1;min-height:0;overflow:auto;overscroll-behavior:contain;direction:ltr}
@media(max-width:760px){header{padding:6px;gap:5px}header b{display:none}nav{order:-1;margin:0;flex-basis:100%;justify-content:center}select{flex-basis:40%;max-width:none}}
svg{width:100%;height:auto;display:block}g{cursor:pointer}g:hover polyline:last-of-type{stroke-width:.55}
.dim{opacity:.09}.lit polyline:last-of-type,.lit path{stroke-width:.49}
</style>
<header><b>3040 &nbsp; OVERHEAD</b> <select id="signal" aria-label="Diagnostics"><option value="">Diagnostics ID</option></select> <select id="pick" aria-label="Wire"><option value="">All routes</option></select>
<nav aria-label="Map zoom"><button id="less" aria-label="Zoom out">−</button><output id="level">100%</output><button id="more" aria-label="Zoom in">+</button><button id="reset">Fit all</button></nav>
<small id="msg">Select a wire or click a trace. Orange dashes are unresolved. Review only.</small></header>
<main tabindex="0" aria-label="Scrollable panel drawing">@SVG@</main>
<script>
const pick=document.getElementById('pick'), msg=document.getElementById('msg'),main=document.querySelector('main');
const gs=Array.from(document.querySelectorAll('g[data-path]')).sort((a,b)=>a.id.localeCompare(b.id,'en',{numeric:true}));
const registry=@REGISTRY@;
const signal=document.getElementById('signal');
for(const [id,entry] of Object.entries(registry))signal.add(new Option(id+' / '+entry.role,id));
const desc=g=>g.querySelector('title').textContent;
for(let g of gs){pick.add(new Option(desc(g).split('   /   ').slice(0,2).join('   /   '),g.id));g.onclick=()=>{pick.value=g.id;focusWire()}}
const map=main.querySelector('svg'),level=document.getElementById('level');
function updateLevel(){level.textContent=Math.round(100*map.clientWidth/main.clientWidth)+'%'}
function zoom(z){
 map.style.width=z<=main.clientWidth?'100%':Math.min(16000,z)+'px';
 updateLevel()
}
function resetView(){map.style.width='100%';main.scrollTo(0,0);updateLevel()}
window.addEventListener('resize',updateLevel);
function focusWire(){
if(location.hash)setHash("");
signal.value="";
const g=document.getElementById(pick.value);
if(!g){fit();return}
let active=gs.filter(x=>x.dataset.path===g.dataset.path);
highlight(active,active.map(desc).join('   |   '));
}
function focusSignal(){
 const id=signal.value;
 if(!id){fit();return}
 pick.value='';
 const {role,paths,held,unwired}=registry[id];
 const active=gs.filter(g=>paths.includes(g.dataset.path));
 let note=id+' / '+role+'    •    '+paths.join(', ');
 if(held.length)note+='    •    HOLD: '+held.join(', ');
 if(unwired.length)note+='    •    No field wire: '+unwired.join(', ');
 highlight(active,note);
}
function highlight(active,note){
let x=420,y=318,u=0,v=0;
for(let h of gs){
 const show=active.includes(h);h.classList.toggle('dim',!show);h.classList.toggle('lit',show);
 if(show){let r=h.getBBox();x=Math.min(x,r.x);y=Math.min(y,r.y);u=Math.max(u,r.x+r.width);v=Math.max(v,r.y+r.height)}
}
const hints={
 I12:'WP500 3 V cell | XPR 1 red COM, 2 black signal → isolated IF12 only',
 I13:'Setter NC | XPR 3 yellow, 4 green → IF13 | 5 red, 6 black overtravel parked separately',
 C13:'TB6.21 field return only | keep both sensor circuits isolated'
};
const details=[...new Set(active.map(g=>hints[g.dataset.path]).filter(Boolean))];
msg.textContent=[note,...details].join('   •   ');
if(!active.length){resetView();return}
zoom(Math.min(main.clientWidth/(u-x+32),main.clientHeight/(v-y+20))*420);
const k=map.clientWidth/420;main.scrollTo((x+u)*k/2-main.clientWidth/2,(y+v)*k/2-main.clientHeight/2)
}
function fit(){signal.value='';pick.value='';for(let g of gs)g.classList.remove('dim','lit');msg.textContent='Select a wire or click a trace. Orange dashes are unresolved. Review only.';resetView()}
function openHash(){
 const id=new URLSearchParams(location.hash.slice(1)).get('signal');
 if(!id){fit();return}
 signal.value=id;
 if(!signal.value){fit();msg.textContent='Unknown Diagnostics ID. Select an ID from the list.';return}
 focusSignal()
}
function setHash(id){try{history.replaceState(null,'',id?'#signal='+encodeURIComponent(id):location.href.split('#')[0])}catch{ /* Local browser policy may disable history updates. */ }}
signal.onchange=()=>{setHash(signal.value);focusSignal()};
window.addEventListener('hashchange',openHash);
openHash();
pick.onchange=focusWire;document.getElementById('reset').onclick=()=>{if(location.hash)setHash("");fit()};
for(let [id,n] of [['more',1.5],['less',1/1.5]])document.getElementById(id).onclick=()=>{
 const w=map.clientWidth;
 const cx=(main.scrollLeft+main.clientWidth/2)/w,cy=(main.scrollTop+main.clientHeight/2)/w;
 zoom(w*n);
 main.scrollTo(cx*map.clientWidth-main.clientWidth/2,cy*map.clientWidth-main.clientHeight/2)
};
</script>"""


if __name__ == "__main__":
    stem = ROOT / "overhead/3040-Overhead"
    stem.with_suffix(".html").write_bytes(viewer(stem.with_suffix(".svg").read_text(encoding="utf8")).encode())
