"""Generate the overhead mill layout from the E07 conductor and ribbon schedules.
Run with Python 3.11 and PyMuPDF. Grid coordinates describe placement, not dimensions.
"""
import csv, heapq, html, re, sys, json
from collections import defaultdict
from pathlib import Path
import pymupdf as pdf

base = Path(__file__).resolve().parents[1] / 'docs/hardware/schematics'
sys.path.insert(0, str(base))
import power

def read(name):
    with (base/(name+'.csv')).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))

W,H=420,318
N,T,G,B,R,D,P='#142F46','#00685D','#486479','#155AAD','#A34C16','#D1E8E1','#EDF2F5'
white='#FFFFFF'
palette=[B,'#008173','#7A4396','#B34462','#1D7493','#624AB1']
def norm(s):
    return ' '.join(s.split()).replace('–','-').replace('·','/').replace('—','-')
paths={r['Path']:[norm(v) for v in r.values()] for r in read('paths')}
ends=defaultdict(list)
for r in read('wire-ends'):
    ends[r['Drawing ID']].append(r)
ribbons=read('ribbons')
jobs=[]
used=defaultdict(list)
def job(w,a,b,p,status='wire'):
    jobs.append((w,a,b,p,status))
    for pin in [a,b]:
        used[pin].append(w)

def key(raw):
    s=norm(raw)
    if s.startswith('EMI1 '): return s.replace('LINE ','LINE_').replace('LOAD ','LOAD_')
    if s.startswith('VFD run'): return s
    if s.startswith('XT'):
        return s
    a=s.split()
    if a[0] in ['A1','A2','A3','PS1','PS2','PS3','XAC','XPE','X5','X24A','X24B','XDRV','VFD','D1','D2','D3'] or a[0].startswith(('LS','HW','RV','SW','SB')):
        return a[0]+' '+a[1]
    return s

inline={}
for w,(a,b) in ends.items():
    p=a['Path']
    split=w!=p
    x,y=key(a['Review point']),key(b['Review point'])
    if split:
        inline[p]=paths[p][3]
        if w.endswith('a'):
            y=p+' in'
        else:
            x=p+' out'
    job(w,x,y,p)

open_only=set('L07 R03 R04 I15 O04 O05 I00 I02 I04 I06 I07 I08 C07 P05.5 P05.6 P06.5 P06.6 SB1L SB2L'.split())
for p,(sh,_,a,v,b,status) in paths.items():
    if status!='HOLD' or p in open_only:
        continue
    x,y=key(a),key(b)
    if p.startswith('P0'):
        x=a.split()[0]+' V+'
    if p in ['O01','O02','O03','R01']:
        for side in ['-','+']:
            prefix=a.split('.')[0]
            num=re.findall(r'(\d+)\(',a)[int(side=='+')]
            job(p+side,prefix+'.'+num,y+side if p!='R01' else y,p,'hold')
        continue
    if p in ['AC1','AC4','AC5','AC2','AC3']:
        q=v.split()[0]
        job(p+'/1',x,q+' in',p,'hold')
        job(p+'/2',q+' out',y,p,'hold')
    else:
        job(p,x,y,p,'hold')
job('LAN','PC NIC','A1 Ethernet','LAN','link')
for r in ribbons:
    name=r['cable']+'.'+r['socket'].split('.')[1]
    job(name,'A3 '+r['socket'],r['expected_terminal'],r['path'],'ribbon')

# Geometry is shared between the editable SVG, browser view and vector PDF.
items=[]
blocked=set()
ports={}
def rect(x,y,w,h,c=white,k=None):
    items.append(('rect',x,y,w,h,c,k))
def circle(x,y,r,c=white,k=G):
    items.append(('circle',x,y,r,c,k))
def label(x,y,t,w,z=1.08,c=N,b=False):
    t=norm(str(t))
    size=min(z,w/max(.01,pdf.get_text_length(t,fontname='hebo' if b else 'helv',fontsize=1)*1.05))
    items.append(('text',x,y,t,size,c,b))
def stop(x,y,w,h):
    blocked.update((a,v) for a in range(x,x+w+1) for v in range(y,y+h+1))
def unit(x,y,w,h,t,sub='',color=T):
    stop(x,y,w,h)
    rect(x+.45,y+.5,w,h,'#CBD8DF')
    rect(x,y,w,h,white,G)
    rect(x,y,w,2.6,color)
    label(x+.7,y+1.3,t,w-1.4,1.38,white,True)
    if sub:
        label(x+.7,y+3.75,sub,w-1.4,1.06,G)
def port(id,x,y,side,desc='',width=12,ref=True):
    assert id not in ports,id
    ports[id]=(x,y,side)
    ids='/'.join(used[id]) if ref else ''
    if id.startswith('XT') and ids:
        ids=ids.split('/')[0] if len(used[id])>1 else ''
    a=x+.95 if side<0 else x-width-.95
    rect(a-.25,y-.92,width+.5,1.84,D if ids else P)
    circle(x,y,.72,white,T)
    circle(x,y,.27,G,G)
    if ids:
        label(a,y,(desc or id).replace('_',' '),width*.56,1.01,N,True)
        label(a+width*.58,y,ids,width*.42,1.02,R if any(i.split('/')[0] in paths and paths[i.split('/')[0]][5]=='HOLD' for i in used[id]) else B,True)
    else:
        label(a,y,desc or id,width,1.04,G)
def strip(x,y,w,title,sub,left,right=(),color=T,space=3):
    h=max(len(left),len(right))*space+5
    unit(x,y,w,h,title,sub,color)
    for side,seq in [(-1,left),(1,right)]:
        for i,row in enumerate(seq):
            if not row:
                continue
            name,desc=row if isinstance(row,tuple) else (row,row)
            port(name,x if side<0 else x+w,y+6+i*space,side,desc,(w/2 if left and right else w)-2)
def bar(x,y,tag):
    rails,count=power.BUSES[tag]
    names={'XAC':'Filtered 120 V','XPE':'Protective earth','X5':'5 V auxiliary','X24A':'24 V limits','X24B':'24 V controls','XDRV':'Drive DC'}
    rows=[[(tag+' '+r.strip()+f'{i:02}',r.strip()+f'{i:02}') for i in range(count+1)] for r in rails]
    strip(x,y,32,tag+'   /   '+names[tag],'Rotated face    /    00 feed',*rows,color=G if tag in ['XPE','XAC','XDRV'] else T)
def relay(p,x,y,name,sub,labels=('IN','OUT'),color=T):
    strip(x,y,24,name,sub,[(p+' in',labels[0])],[(p+' out',labels[1])],color)
def row(tag,names):
    return [(tag+' '+k,k) for k in names.split()]
def rail(x,y,w):
    rect(x,y,w,3,'#D8E1E7','#B0C2CF')
    for j in range(x+1,x+w-2,4):
        rect(j,y+.9,2,1.2,white)

stop(10,206,36,78)
stop(10,288,79,22)
rect(0,0,W,H,'#F5F8FA')
for x,y,w,h,t in [(3,3,414,61,'01     INCOMING POWER     /     DISTRIBUTION     /     PROTECTION UNDER REVIEW'),
                  (3,67,414,120,'02     MOTION     /     FEEDBACK     /     FIELD INPUTS'),
                  (3,190,414,125,'03     OPERATOR STATION     /     BACK OF PANEL     /     BREAKOUTS AND FIELD CONTROLS')]:
    rect(x,y,w,h,'#F0F4F6','#BBCBD3')
    rect(x,y,w,3.5,N)
    label(x+2,y+1.75,t,145,1.52,white,True)
    stop(x,y,147,3)
for y in [24,49,94,144,219,274]:
    rail(7,y,405)

strip(10,13,18,'120 V inlet','HOLD',[],['Inlet L','Inlet N','Inlet PE'],R)
relay('QF0',37,10,'QF0   /   Main','Disconnect TBD',color=R)
strip(70,12,30,'EMI1   /   Inlet filter','Line and load',row('EMI1','LINE_L LINE_N PE'),row('EMI1','LOAD_L LOAD_N'),R)
bar(112,12,'XAC')
bar(60,31,'XPE')
strip(10,35,29,'Bonding points','HOLD',['Cabinet bond','Door bond','Backplate bond','Machine frame'],color=R)
for i,name in enumerate(['PS1','PS2','PS3','VFD']):
    relay('QF'+str(i+1),157,10+12*i,'QF'+str(i+1)+'    /    '+name,'DIN breaker TBD',color=R)
for i,(tag,model) in enumerate([('PS1','HDR-60-5'),('PS2','HDR-150-24')]):
    x=197+i*65
    strip(x,11,38,tag+'    /    '+model,'Candidate    /    terminal key',[(tag+' 5','5   L'),(tag+' 6','6   N')],
          [(tag+' '+str(k),str(k)+'   '+v) for k,v in enumerate(['0V','0V','+5V' if i==0 else '+24V','+5V' if i==0 else '+24V'],1)])
strip(325,10,39,'PS3    /    NDR-480-24','Footprint only',row('PS3','TB1.1 TB1.2 TB1.3'),row('PS3','TB2.1 TB2.2 TB2.3 TB2.4'),R)
bar(376,11,'XDRV')
for p,x,y in [('L01',195,39),('L05',228,39),('F01',265,39),('F03',297,39),('L03',112,48)]:
    relay(p,x,y,inline[p].split()[0]+'   /   Inline fuse',inline[p].split('/')[-1])
bar(157,75,'X5')
bar(263,76,'X24A')
bar(322,76,'X24B')
strip(373,43,34,'MK100   /   VFD','1S2.2G-DK    /    verify',row('VFD','L N PE GND AI1 10V'),[('VFD X1','X1 / COM'),('VFD motor','Motor PE'),('VFD U','U ?'),('VFD V','V ?'),('VFD W','W ?')],R)
strip(330,40,31,'GDZ-80-2.2B','Spindle    /    phasing TBD',[],['Spindle frame PE','Motor U ?','Motor V ?','Motor W ?'],R)

# The Mesa rows are separated by wiring channels. Numbers increase upwards.
rect(100,113,179,67,'#CEE7E0',T)
for x in [102,277]:
    for y in [115,178]:
        circle(x,y,.85)
unit(104,118,23,55,'Mesa   /   7I95T','A1    /    top side')
port('A1 Ethernet',104,130,-1,'Ethernet',18)
strip(60,130,22,'LinuxCNC PC','Dedicated Ethernet',[],[('PC NIC','RJ45')])
label(106,137,'PC network link',19,1.14,T,True)
label(106,141,'P2    /    JTAG open',19)
label(106,145,'P1    /    spare',19)
for i in range(26):
    circle(121+(i%2)*2.2,149+(i//2)*1.7,.79)
    label(120.45+(i%2)*2.2,149+(i//2)*1.7,i+1,1.16,.83,N,True)
for i in range(10):
    circle(107+i//2*2.1,150+i%2*2,.82)
    label(106.55+i//2*2.1,150+i%2*2,i+1,1.13,.84,N,True)
port('A1 P3.1',104,162,-1,'P3.1    +5V')
port('A1 P3.2',104,166,-1,'P3.2    GND')

def signal(i,n):
    if i<3:
        a=(i-1)*3+n//8
        return [f'QA{a}',f'/QA{a}','GND',f'QB{a}',f'/QB{a}','+5V',f'IDX{a}',f'/IDX{a}'][n%8]
    if i==4 and n>=12:
        a=n//6-2
        return ['GND',f'RX{a}+',f'RX{a}-',f'TX{a}+',f'TX{a}-','+5VP'][n%6]
    if i<=4:
        a=n//6+(i-3)*4
        return ['GND',f'STEP{a}-',f'STEP{a}+',f'DIR{a}-',f'DIR{a}+','+5VP'][n%6]
    if i==5 and n>=12:
        return 'OUT'+str(n//2-6)+'-+'[n%2]
    a=n//3*2+(16 if i==5 else 0)
    return [f'IN{a}',f'IN{a+1}',f'COM{a}/{a+1}'][n%3]
for i in range(1,7):
    x=[139,156,184,214,242,264][i-1]
    k='TB'+str(i)
    rr=[('A1 '+k+'.'+str(j),str(j)+'  '+signal(i,j-1)) for j in range(24,0,-1)]
    strip(x,119,16,k,['ENC 0-2','ENC 3-5','STEP 0-3','STEP / SS','I/O','INPUTS'][i-1],rr if i<6 else [],rr if i==6 else [],space=2)
for i,axis in enumerate('XYZ'):
    tag='LS'+axis
    y=151-i*34
    strip(11,y,37,tag+'    /    TOAUTO   '+axis,'5 um   /   DE9 contact key',[],
          [(tag+' DE9.'+str(n),str(n)+'    '+v) for n,v in enumerate(['+5V','0V','A','B']+['open']*5,1)],space=2)
    tag='D'+str(i+1)
    strip(61+i*31,78,23,tag+'    /    '+axis+' drive','Motor phases TBD',
          [(tag+' '+k,k) for k in ['VIN+','VIN-','ENA-','ENA+','PUL-','DIR-','+5']],space=3)
strip(201,74,44,'A2    /    Mesa SPINX1A','TB1 down    /    TB2 up',
      [('A2 TB1.'+str(j),str(j)+'   '+v) for j,v in enumerate('GND GND PWM ENABLE DIR +5V'.split(),1)],
      [('A2 TB2.'+str(10-j),str(10-j)+'   '+v) for j,v in enumerate('CCW+ CCW- CW+ CW- ENA+ ENA- NC SP+ SPV SP-'.split())],space=2)
strip(374,81,32,'K1    /    run interface','HOLD    /    isolation TBD',['K1 interface input','K1 isolated NO contact'],color=R)
for i,p in enumerate(['I01','I03','I05']):
    relay(p,304,155-i*13,'XYZ'[i]+'+   /   Home limit','Contact to verify',('C','NC'))
for p,x,y,t in [('I09',344,150,'Stop status'),('I17',344,164,'Ready option')]:
    relay(p,x,y,t,'Indication only',('C','NO'))
for i,p in enumerate(['I10','I11']):
    x,y=310+i*36,198
    strip(x,y,30,'SB'+str(i+1)+'   /   '+['Cycle Start','Cycle Pause'][i],'Gebildet   /   19 mm',[(p+' in','C green'),('SB'+str(i+1)+' NC','NC white')],[(p+' out','NO yellow'),('SB'+str(i+1)+' LED+','LED+ red'),('SB'+str(i+1)+' LED-','LED- black')])
    circle(x+28.5,y+1.25,.9,'#6EE0B9' if not i else '#FF7068',white)
strip(378,107,32,'Probes and drive fault','Adapters unresolved',['Work probe','Tool setter','Matched sensor return','Drive fault'],color=R)
strip(377,141,34,'Stop hardware','Interruption TBD',['Existing hardware stop','Existing reset path'],['Axis power / inhibit','VFD run / energy removal','Machine permissive'],R)
strip(377,171,34,'Coolant    /    manual','Independent of Mesa',['Pump supply unknown'],['Spindle cooling','Tool coolant'],R)
# Cable fan-outs. Expanded rows allow tracing one conductor at a time.
rect(188,202,44,99,'#C8E6DD',T)
unit(203,206,14,88,'7I73','Mesa   A3')
for i in range(8):
    label(205,213+i*2,'W'+str(i+1),5,1.05)
    rect(211,212.4+i*2,3,1.1,G)
unit(203,294,15,21,'J1   /   C1')
for j,v in enumerate(['RX-','RX+','TX-','GND','GND','TX+','+5V','+5V']):
    port(f'A3 J1.{j+1}',203,298+j*2,-1,str(j+1)+' '+v,12)
for i,n in enumerate([40,34]):
    x=[188,232][i]
    xt=[135,285][i]
    sign=[-1,1][i]
    y=213
    name=['XT1','XT2'][i]
    unit(x if not i else x-13,y-6,13,2*n+6,'P'+str(i+1),'Unfolded')
    unit(xt-18 if not i else xt,y-6,18,2*n+6,name+'   /   IDC'+str(n),'Odd + even unfolded')
    for j in range(n):
        r=ribbons[40*i+j]
        pin=r['expected_terminal']
        v=y+j*2
        port('A3 '+r['socket'],x,v,sign,str(j+1)+'   '+r['signal'],11,False)
        port(pin,xt+18*sign,v,sign,str(j+1)+'   '+('open' if len(used[pin])==1 else r['signal']),16)
        ports[pin+' IDC']=(xt,v,-sign)
        circle(xt,v,.65)
        for k in range(len(jobs)):
            w,a,b,p,state=jobs[k]
            if b==pin and state=='ribbon':
                jobs[k]=(w,a,pin+' IDC',p,state)
    stop(min(x,xt),y-1,abs(x-xt),n*2)
    for j in range(n):
        label(min(x,xt)+21,y+j*2-0.62,'C'+str(i+2)+'.'+str(j+1),10,.91,G,True)
for i in range(2):
    x=55
    y=213+i*48
    tag='SW'+str(i+1)
    strip(x,y,33,tag+'   /   '+['Rapid selector','Jog selector'][i],'uxcell   /   1P6T',[],row(tag,'C 1 2 3 4 5 6'))
    circle(x+8,y+15,6,N,T)
    circle(x+8,y+15,4,G)
    rect(x+7.5,y+10,1,5,white)
    label(x+1,y+24,'5, 6 open',12,1.05,R)
for i in range(2):
    tag='RV'+str(i+1)
    strip(329,234+20*i,24,tag+'    /   '+['Feed','Spindle'][i],'Override',row(tag,'CCW Wiper CW'))
for i,axis in enumerate('XYZ'):
    tag='HW'+str(i+1)
    y=208+i*32
    unit(380,y,30,23,tag+'   /   '+axis+' handwheel','Walfront    /    100 PPR')
    for j,k in enumerate(['A','B','V+','0','?1','?2']):
        port(tag+' '+k,380,y+6+j*3,-1,'0 V' if k=='0' else k,15)
    circle(403,y+14,6,N)
    circle(400,y+14,4,G)
    circle(405,y+16,1.4)
missing={v for w,a,b,p,s in jobs for v in [a,b] if v not in ports}
assert not missing,missing

# Route orthogonal wires around actual component faces. A crossing has a white
# bridge and never represents a splice. Do not share trace segments.
reserved={(x+d,y) for x,y,d in ports.values()}
edges=set()
occupied=set()
corners=set()
def route(a,b):
    x,y,d=ports[a]
    u,v,e=ports[b]
    start=(x+d,y)
    goal=(u+e,v)
    heap=[(0,0,start,0)]
    dist={(start,0):0}
    prev={}
    while heap:
        _,cost,pt,axis=heapq.heappop(heap)
        if cost!=dist[pt,axis]:
            continue
        if pt==goal:
            pts=[(u,v)]
            while True:
                pts.append(pt)
                if (pt,axis) not in prev:
                    break
                pt,axis=prev[pt,axis]
            pts.append((x,y))
            pts.reverse()
            for l,r in zip(pts,pts[1:]):
                edges.add((l,r))
                edges.add((r,l))
            occupied.update(pts)
            result=[pts[0]]
            for l,m,r in zip(pts,pts[1:],pts[2:]):
                if l[0]!=r[0] and l[1]!=r[1]:
                    corners.add(m)
                    result.append(m)
            return result+[pts[-1]]
        i,j=pt
        for q,ax in [((i+1,j),0),((i-1,j),0),((i,j+1),1),((i,j-1),1)]:
            l,m=q
            if (q in reserved and q!=goal) or q in blocked or not(2<=l<W-1 and 2<=m<H-1) or (pt,q) in edges or (q in corners and q!=goal):
                continue
            if pt in occupied and axis!=ax and pt!=start:
                continue
            val=cost+1+8*(axis!=ax)+10*(q in occupied)
            if val<dist.get((q,ax),1e9):
                dist[q,ax]=val
                prev[q,ax]=(pt,axis)
                heapq.heappush(heap,(val+1.9*(abs(l-goal[0])+abs(m-goal[1])),val,q,ax))
    raise ValueError((a,b,start,goal))
routes=[]
def length(j):
    w,a,b,p,status=j
    x,y,_=ports[a]
    u,v,_=ports[b]
    return (['ribbon','wire','hold','link'].index(status),0 if w=='DVYR' else abs(x-u)+abs(y-v))
for i,(w,a,b,p,status) in enumerate(sorted(jobs,key=length)):
    if status=='ribbon':
        pts=[ports[a][:2],ports[b][:2]]
        assert pts[0][1]==pts[1][1]
    else:
        pts=route(a,b)
    color=R if status=='hold' else palette[i%6]
    routes.append((w,a,b,p,status,pts,color))
print(len(routes),'routes')

assert len(routes)==len(jobs)
assert {p for w,a,b,p,state,pts,c in routes if state in ['wire','hold']}|open_only==set(paths)
assert {w for w,a,b,p,state,pts,c in routes if state=='wire'}==set(ends)
for w,a,b,p,state,pts,c in routes:
    assert pts[0]==ports[a][:2] and pts[-1]==ports[b][:2]
    assert all(x==u or y==v for (x,y),(u,v) in zip(pts,pts[1:]))
    if state=='wire':
        assert all(r['Path']==p for r in ends[w])
    if state=='ribbon':
        assert int(a.split('.')[-1])==int(b.split()[0].split('.')[-1])
assert len(ends)==96 and len(ribbons)==74
# Unallocated or deliberately absent functions have no wire.
unit(10,206,36,78,'Open positions','Do not cable these points',R)
for i,p in enumerate(sorted(open_only)):
    sh,_,a,v,b,status=paths[p]
    y=213+i*3.6
    label(11,y,p,6,1.05,R,True)
    label(18,y,a+'   /   '+b,27,1.03,N,True)
    label(18,y+1.35,v,27,.96,G)
unit(10,288,79,22,'Field review    /    schematic placement','',N)
for i,t in enumerate(['Solid traces show proposed wires. Dashes show HOLD routes only.',
    'Colors separate adjacent paths. Crossings without terminal circles do not join.',
    'Terminal numbers govern. Verify connector handedness and selected hardware.',
    'Motor phases, VFD leads and hardware stop topology are unresolved.',
    'C1.4 / C1.5 and C1.7 / C1.8 need a verified fan-out at TB4.13 and TB4.18.',
    'C2 and C3 are unfolded in pin order. Both pumps remain manual.']):
    label(11,293+i*2.65,t,76,1.2,G)
def draw():
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{W*16}" height="{H*16}" viewBox="0 0 {W} {H}" font-family="Arial,Helvetica,sans-serif">']
    for typ,*args in items:
        if typ=='text':
            x,y,t,z,c,b=args
            svg.append(f'<text x="{x}" y="{y+z*.34:.3f}" font-size="{z:.3f}" font-weight="{700 if b else 400}" fill="{c}">{html.escape(t)}</text>')
        else:
            if typ=='circle':
                x,y,r,c,k=args
                start=f'circle cx="{x}" cy="{y}" r="{r}"'
            else:
                x,y,w,h,c,k=args
                start=f'rect x="{x}" y="{y}" width="{w}" height="{h}"'
            svg.append(f'<{start} fill="{c}" stroke="{k or "none"}" stroke-width=".10"/>')
    for w,a,b,p,state,pts,c in routes:
        desc=w+'   /   '+a+'   to   '+b+'   /   '+state.upper()
        if state in ['wire','hold']:
            desc+='   /   '+paths[p][3]
        elif p in ['—','-']:
            p=w
        svg.append(f'<g id="wire-{w}" data-path="{p}"><title>{html.escape(desc)}</title>')
        coords=' '.join(f'{i},{j}' for i,j in pts)
        svg.append(f'<polyline points="{coords}" fill="none" stroke="white" stroke-width=".61" stroke-linejoin="round"/>')
        if state=='hold':
            # Explicit gaps survive SVG importers that ignore dash arrays.
            marks=[]
            for (i,j),(l,m) in zip(pts,pts[1:]):
                dx,dy=l-i,m-j
                n=max(abs(dx),abs(dy))
                for k in range(n):
                    marks.append(f'M{i+k*dx/n} {j+k*dy/n}l{.64*dx/n} {.64*dy/n}')
            svg.append(f'<path d="{"".join(marks)}" stroke="{c}" fill="none" stroke-width=".19"/>')
        else:
            svg.append(f'<polyline points="{coords}" fill="none" stroke="{c}" stroke-width=".23" stroke-linejoin="round"/>')
        for x,y in [pts[0],pts[-1]]:
            svg.append(f'<circle cx="{x}" cy="{y}" r=".32" fill="{c}"/>')
        svg.append('</g>')
    return '\n'.join(svg+['</svg>'])
svg=draw()
out=base/'overhead'
out.mkdir(exist_ok=True)
(out/'3040-Overhead.svg').write_text(svg,encoding='utf8')
drawing=pdf.open(stream=svg.encode(),filetype='svg')
src=pdf.open(stream=drawing.convert_to_pdf(),filetype='pdf')
print(src[0].rect,len(src[0].get_text()))


# Each detail page includes overlap, with identical scale and origin spacing.
doc=pdf.open()
toc=[]
def ink(h):
    return tuple(i/255 for i in bytes.fromhex(h[1:]))
def text(x,y,t,size=11,c=N,b=False):
    pg.insert_text((x,y),t,fontsize=size,fontname='hebo' if b else 'helv',color=ink(c))
def sheet(code,title,note):
    global pg
    pg=doc.new_page(width=1190.55,height=841.89)
    toc.append([1,code+'   '+title,len(doc)])
    pg.draw_rect((0,0,1191,44),fill=ink(N),color=None)
    text(23,29,code+'     /     '+title,18,white,True)
    text(850,27,'3040     /     PANEL OVERHEAD     /     REVIEW ONLY',12,white,True)
    text(24,65,note,11,G)
    text(24,827,'PROPOSED     Solid = conductor or cable     /     Orange dashes = HOLD, leave open     /     Crossings do not join     /     Confirm component faces before wiring.',10,R,True)
    text(1121,827,f'{len(doc):02d}',11,G,True)
def tile(i,j):
    return 'ABCD'[j]+str(i+1) if 0<=i<4 and 0<=j<4 else 'edge'
sheet('00','Continuous wiring map','Zoom into this page for uninterrupted traces. Detail sheets A1 through D4 follow in reading order. The route index lists the sheets crossed by each wire.')
pg.show_pdf_page(pdf.Rect(18,79,1002,806),src,0)
text(1000,111,'Tile key',15,T,True)
for i in range(4):
    for j in range(4):
        x,y=1000+41*i,130+31*j
        pg.draw_rect((x,y,x+39,y+29),color=None,fill=ink(D if j%2==0 else P))
        text(x+10,y+19,tile(i,j),11,T,True)
for j,t in enumerate(['01   Cabinet power','02   Motion and feedback','03   Operator station','','Follow the same wire ID','at both terminals. Breakout','numbers link the field wire','to its ribbon conductor.','','96 proposed conductors','74 ribbon positions','1 PC network cable','','Orange routes are pending.','Open positions are on C1','and D1. Motor phase wiring','remains unconfirmed.','','Layout is diagrammatic.','No mounting dimensions.']):
    text(1000,304+j*19,t,11,N,j in [0,1,2])
for j in range(4):
    for i in range(4):
        code=tile(i,j)
        neighbors='     /     '.join(d+' '+tile(i+dx,j+dy) for d,dx,dy in [('Left',-1,0),('Right',1,0),('Above',0,-1),('Below',0,1)])
        sheet(code,['Supply and protection','Cabinet and interfaces','Controller and operator panel','Operator wiring'][j],neighbors+'        |        Match the overlapping strips on adjacent sheets. Use page 1 for the continuous path.')
        x,y=i*105,j*79.5
        # Equal zoom even at the outer edges.
        x0,y0=max(0,x-4),max(0,y-3)
        x1,y1=min(W,x+109),min(H,y+82.5)
        factor=7.85
        l,t=595-56.5*factor+(x0-x+4)*factor,110+(y0-y+3)*factor
        dest=pdf.Rect(l,t,l+(x1-x0)*factor,t+(y1-y0)*factor)
        pg.show_pdf_page(dest,src,0,clip=pdf.Rect(x0*16,y0*16,x1*16,y1*16))
        # Reference the actual clipping edge so every continuing line can be
        # followed on loose sheets, even where it bends inside the overlap.
        seen=set()
        for w,a,b,p,state,pts,c in routes:
            for (xx,yy),(uu,vv) in zip(pts,pts[1:]):
                for side,cut in enumerate((x0,x1,y0,y1)):
                    horiz=side<2
                    lo,hi=sorted((xx,uu) if horiz else (yy,vv))
                    q=yy if horiz else xx
                    if not (lo<cut<=hi if side%2==0 else lo<=cut<hi):
                        continue
                    if (side,q) in seen or not ((y0<q<y1) if horiz else (x0<q<x1)):
                        continue
                    seen.add((side,q))
                    if horiz:
                        px=dest.x0-35 if side==0 else dest.x1+5
                        text(px,t+(q-y0)*factor+2.2,w,6.8,c,True)
                    else:
                        px=l+(q-x0)*factor+2.2
                        py=dest.y0-4 if side==2 else dest.y1+32
                        pg.insert_text((px,py),w,fontsize=6.8,fontname='hebo',color=ink(c),rotate=90)
        for vr in [0,1]:
            xcut=x+105*vr
            ycut=y+79.5*vr
            for xx in [x,x+105]:
                u=l+(xx-x0)*factor
                v=t+(ycut-y0)*factor
                pg.draw_line((u,v),(u+(-9 if xx==x else 9),v),color=ink(T))
                pg.draw_line((u,v),(u,v+(9 if vr else -9)),color=ink(T))
def trace(pts):
    keys=[]
    for (x,y),(u,v) in zip(pts,pts[1:]):
        count=max(abs(x-u),abs(y-v))
        for i in range(count+1):
            tag=tile(int((x+(u-x)*i/count)//105),int((y+(v-y)*i/count)//79.5))
            if not keys or keys[-1]!=tag:
                keys.append(tag)
    return ' > '.join(keys)
def point(s):
    match=re.match(r'^(\w+) (in|out)$',s)
    if match and match[1] in inline:
        tag,side=match.groups()
        if tag.startswith('I'):
            return inline[tag].split(' C-NO')[0].split('/')[0].strip()+' '+('C' if side=='in' else inline[tag].split()[-1])
        return inline[tag].split('/')[0].strip()+' '+side
    return s
index=[]
for w,a,b,p,state,pts,c in routes:
    if state=='ribbon':
        info=next(r for r in ribbons if r['expected_terminal']==b.split()[0])
        via=info['signal']+' / '+norm(info['field_use'])
    elif state=='link':
        via='Factory cable / internal pinout excluded'
    else:
        via=paths[p][3]
    index.append((state,w,point(a),point(b),via,trace(pts)))
for p in open_only:
    sh,_,a,v,b,_=paths[p]
    index.append(('open',p,a,b,v,'See '+sh+' in original atlas'))
for state,title in [('wire','Proposed conductors'),('ribbon','Ribbon continuity'),('link','PC connection'),('hold','HOLD routes'),('open','No separate wire')]:
    rows=sorted([r for r in index if r[0]==state],key=lambda r:[int(v) if v.isdigit() else v for v in re.split(r'(\d+)',r[1])])
    for j,(_,w,a,b,v,tiles) in enumerate(rows):
        n=j%30
        if n==0:
            sheet('INDEX',title+'    /    '+str(j//30+1),'Tile sequence follows the conductor from the first terminal to the second. The same terminal number on a breakout joins the field side and ribbon side.')
            for x,k in zip([28,119,343,569,852],['ID','First terminal','Second terminal','Function or device','Sheets in order']):
                text(x,94,k,12,T,True)
        y=118+n*23
        if n%2==0:
            pg.draw_rect((22,y-15,1168,y+6),fill=ink(P),color=None)
        for x,t,limit in zip([28,119,343,569,852],[w,a,b,v,tiles],[83,218,218,276,309]):
            size=min(10.7,limit/max(.01,pdf.get_text_length(t,fontname='hebo',fontsize=1)))
            text(x,y,t,size,R if state in ('hold','open') else B if x==28 else N,x==28)
doc.set_toc(toc)
doc.save(out/'3040-Overhead.pdf',garbage=4,deflate=True,no_new_id=True)
print(len(doc),'sheets')
browser="""<!doctype html><meta charset=utf-8><title>3040 | Overhead wiring</title>
<style>
body{margin:0;font:15px Arial;background:#eef3f6}header{padding:12px 20px;background:#142f46;color:white;position:sticky;top:0;left:0;width:100vw;box-sizing:border-box;z-index:2}
button,select{padding:7px;margin:0 3px;border:none;border-radius:3px}button{cursor:pointer}small{display:block;margin-top:8px;color:#b5e9da}
svg{width:100%;height:auto;display:block}g{cursor:pointer}g:hover polyline:last-of-type{stroke-width:.55}
.dim{opacity:.09}.lit polyline:last-of-type,.lit path{stroke-width:.49}
</style>
<header><b>3040 &nbsp; OVERHEAD</b> <select id="pick"><option value="">All routes</option></select>
<button id="less">-</button><button id="more">+</button><button id="reset">Fit all</button>
<small id="msg">Select a wire or click a trace. Orange dashes are unresolved. Review only.</small></header>
<main>"""+svg+"""</main>
<script>
const pick=document.getElementById('pick'), msg=document.getElementById('msg'),main=document.querySelector('main');
const gs=Array.from(document.querySelectorAll('g[data-path]')).sort((a,b)=>a.id.localeCompare(b.id,'en',{numeric:true}));
const desc=g=>g.querySelector('title').textContent;
for(let g of gs){pick.add(new Option(desc(g).split('   /   ').slice(0,2).join('   /   '),g.id));g.onclick=()=>{pick.value=g.id;focusWire()}}
function zoom(z){main.style.width=Math.max(innerWidth,Math.min(16000,z))+'px'}
function focusWire(){
const g=document.getElementById(pick.value);
if(!g){fit();return}
let active=gs.filter(x=>x.dataset.path===g.dataset.path);
let x=420,y=318,u=0,v=0;
for(let h of gs){
 const show=active.includes(h);h.classList.toggle('dim',!show);h.classList.toggle('lit',show);
 if(show){let r=h.getBBox();x=Math.min(x,r.x);y=Math.min(y,r.y);u=Math.max(u,r.x+r.width);v=Math.max(v,r.y+r.height)}
}
msg.textContent=active.map(desc).join('   |   ');
zoom(Math.min(innerWidth/(u-x+32),(innerHeight-120)/(v-y+20))*420);
const k=main.offsetWidth/420;scrollTo((x+u)*k/2-innerWidth/2,(y+v)*k/2-innerHeight/2+60)
}
function fit(){pick.value='';for(let g of gs)g.classList.remove('dim','lit');main.style.width='100%';msg.textContent='Select a wire or click a trace. Orange dashes are unresolved. Review only.';scrollTo(0,0)}
pick.onchange=focusWire;document.getElementById('reset').onclick=fit;
for(let [id,n] of [['more',1.5],['less',1/1.5]])document.getElementById(id).onclick=()=>{let w=main.offsetWidth;zoom(w*n);let k=main.offsetWidth/w;scrollTo((scrollX+innerWidth/2)*k-innerWidth/2,(scrollY+innerHeight/2)*k-innerHeight/2)};
</script>"""
(out/'3040-Overhead.html').write_text(browser,encoding='utf8')
