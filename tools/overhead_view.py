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


TEMPLATE = """<!doctype html><meta charset=utf-8><title>3040 | Overhead wiring</title>
<style>
body{margin:0;font:15px Arial;background:#eef3f6}header{padding:12px 20px;background:#142f46;color:white;position:sticky;top:0;left:0;width:100vw;box-sizing:border-box;z-index:2}
button,select{padding:7px;margin:0 3px;border:none;border-radius:3px}button{cursor:pointer}small{display:block;margin-top:8px;color:#b5e9da}
svg{width:100%;height:auto;display:block}g{cursor:pointer}g:hover polyline:last-of-type{stroke-width:.55}
.dim{opacity:.09}.lit polyline:last-of-type,.lit path{stroke-width:.49}
</style>
<header><b>3040 &nbsp; OVERHEAD</b> <select id="signal" aria-label="Diagnostics"><option value="">Diagnostics ID</option></select> <select id="pick" aria-label="Wire"><option value="">All routes</option></select>
<button id="less">-</button><button id="more">+</button><button id="reset">Fit all</button>
<small id="msg">Select a wire or click a trace. Orange dashes are unresolved. Review only.</small></header>
<main>@SVG@</main>
<script>
const pick=document.getElementById('pick'), msg=document.getElementById('msg'),main=document.querySelector('main');
const gs=Array.from(document.querySelectorAll('g[data-path]')).sort((a,b)=>a.id.localeCompare(b.id,'en',{numeric:true}));
const registry=@REGISTRY@;
const signal=document.getElementById('signal');
for(const [id,entry] of Object.entries(registry))signal.add(new Option(id+' / '+entry.role,id));
const desc=g=>g.querySelector('title').textContent;
for(let g of gs){pick.add(new Option(desc(g).split('   /   ').slice(0,2).join('   /   '),g.id));g.onclick=()=>{pick.value=g.id;focusWire()}}
function zoom(z){main.style.width=Math.max(innerWidth,Math.min(16000,z))+'px'}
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
msg.textContent=note;
if(!active.length){main.style.width='100%';scrollTo(0,0);return}
zoom(Math.min(innerWidth/(u-x+32),(innerHeight-120)/(v-y+20))*420);
const k=main.offsetWidth/420;scrollTo((x+u)*k/2-innerWidth/2,(y+v)*k/2-innerHeight/2+60)
}
function fit(){signal.value='';pick.value='';for(let g of gs)g.classList.remove('dim','lit');main.style.width='100%';msg.textContent='Select a wire or click a trace. Orange dashes are unresolved. Review only.';scrollTo(0,0)}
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
for(let [id,n] of [['more',1.5],['less',1/1.5]])document.getElementById(id).onclick=()=>{let w=main.offsetWidth;zoom(w*n);let k=main.offsetWidth/w;scrollTo((scrollX+innerWidth/2)*k-innerWidth/2,(scrollY+innerHeight/2)*k-innerHeight/2)};
</script>"""


if __name__ == "__main__":
    stem = ROOT / "overhead/3040-Overhead"
    stem.with_suffix(".html").write_bytes(viewer(stem.with_suffix(".svg").read_text(encoding="utf8")).encode())
