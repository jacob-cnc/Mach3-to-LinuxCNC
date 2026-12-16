"""Run with Python 3.10+ and PyMuPDF. All coordinates are on a 1680 x 1188 grid."""
import csv, sys, re, html, json
from pathlib import Path
from collections import defaultdict
import xml.etree.ElementTree as E
import pymupdf as pdf

base = Path(__file__).resolve().parents[1]/'docs/hardware/schematics'
sys.path.insert(0,str(base))
import legend, power
out = base/'atlas'
out.mkdir(exist_ok=True)
def read(name):
    with (base/(name+'.csv')).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
paths = [list(r.values()) for r in read('paths')]
ends = defaultdict(list)
for r in read('wire-ends'):
    ends[r['Path']].append(r)
ribbons = read('ribbons')
navy, teal, blue, rust = '#132F46','#00685E','#145991','#A13E11'
grey, pale, mint, white = '#425C70','#EAF0F3','#D4ECE4','#FFFFFF'
doc = pdf.open()
mx = E.Element('mxfile')
pages = []
s = 1190.55/1680
def rgb(c):
    return tuple(bytes.fromhex(c[1:])[i]/255 for i in range(3))
def clean(t):
    return ' '.join(str(t).replace('–','-').replace('—','-').replace('→',' to ').split())
def item(kind,x,y,w,h,fill,stroke='none',t='',size=16,b=False,dash=False):
    edge = kind=='line'
    text = kind=='text'
    style = dict(line='endArrow=none;',rect='rounded=0;',ellipse='ellipse;',text='text;align=left;verticalAlign=middle;spacing=0;')[kind]
    style += f'fillColor={fill if not text else "none"};strokeColor={stroke};strokeWidth=2;dashed={int(dash)};fontColor={fill};fontSize={size};fontStyle={int(b)};'
    cell=E.SubElement(root,'mxCell',id=str(len(root)),parent='1',value=t,style=style,**{'edge' if edge else 'vertex':'1'})
    attrs=f'fill="{fill}" stroke="{stroke}" stroke-width="2"'
    rect=pdf.Rect(x*s,y*s,(x+w)*s,(y+h)*s)
    if edge:
        g=E.SubElement(cell,'mxGeometry',relative='1',**{'as':'geometry'})
        for i,tag in enumerate(['sourcePoint','targetPoint']):
            E.SubElement(g,'mxPoint',x=str(x+i*w),y=str(y+i*h),**{'as':tag})
        svg=f'<path d="M{x} {y}l{w} {h}" {attrs} stroke-dasharray="{"8 4" if dash else "none"}"/>'
        pg.draw_line((x*s,y*s),((x+w)*s,(y+h)*s),color=rgb(stroke),width=2*s,dashes='[8 4] 0' if dash else None)
    else:
        E.SubElement(cell,'mxGeometry',x=str(x),y=str(y),width=str(w),height=str(h),**{'as':'geometry'})
        if text:
            baseline=y+h/2+size*.34
            svg=f'<text x="{x}" y="{baseline}" font-size="{size}" font-weight="{700 if b else 400}" fill="{fill}">{html.escape(t)}</text>'
            pg.insert_text((x*s,baseline*s),t,fontname='hebo' if b else 'helv',fontsize=size*s,color=rgb(fill))
        else:
            svg=(f'<rect x="{x}" y="{y}" width="{w}" height="{h}"' if kind=='rect' else f'<circle cx="{x+w/2}" cy="{y+h/2}" r="{w/2}"')+f' {attrs}/>'
            (pg.draw_rect if kind=='rect' else pg.draw_oval)(rect,fill=rgb(fill),color=None if stroke=='none' else rgb(stroke),width=s)
    art.append(svg)
def box(x,y,w,h,c=white,k='none'):
    item('rect',x,y,w,h,c,k)
def dot(x,y,r,c=white,k=grey):
    item('ellipse',x-r,y-r,r*2,r*2,c,k)
def line(x,y,u,v,c=blue,d=False):
    item('line',x,y,u-x,v-y,'none',c,dash=d)
def txt(x,y,t,w=350,z=17,c=navy,b=False):
    t=clean(t)
    z=min(z,int(w/max(.01,pdf.get_text_length(t,fontname='hebo' if b else 'helv',fontsize=1)*1.035)))
    item('text',x,y-16,w,32,c,t=t,size=z,b=b)
def screw(x,y,r=8):
    dot(x,y,r)
    line(x-r/2,y+r/2,x+r/2,y-r/2,grey)
def sheet(key,title,note):
    global root,pg,art
    art=[]
    pages.append((key,title,art))
    pg=doc.new_page(width=1190.55,height=841.89)
    model=E.SubElement(E.SubElement(mx,'diagram',id=key,name=key+' '+title),'mxGraphModel',pageWidth='1680',pageHeight='1188',page='1',grid='1')
    root=E.SubElement(model,'root')
    E.SubElement(root,'mxCell',id='0')
    E.SubElement(root,'mxCell',id='1',parent='0')
    box(0,0,1680,96,navy)
    box(0,0,12,96,'#34B8A0')
    txt(46,48,key,135,30,white,True)
    txt(190,48,title,1060,32,white,True)
    txt(1330,48,'3040   /   MILL      '+str(len(pages)).zfill(2),310,21,mint,True)
    txt(46,130,note,1590,19,grey)
    line(44,1115,1636,1115,grey)
    txt(46,1150,'DESIGN REVIEW ONLY    /    Verify physical terminals, protection and polarity before wiring.',940,17,rust,True)
    txt(1030,1150,'E07     /     Dashed = proposed     /     HOLD = unresolved, leave open',610,16,grey)
def group():
    art.append('<g>')
def end():
    art.append('</g>')
def module(x,y,w,h,name,ref):
    box(x,y,w,h,white,grey)
    box(x,y,w,37,teal)
    txt(x+12,y+19,name,w-22,19,white,True)
    txt(x+12,y+60,ref,w-22,16,grey)
def rail(x,y,w):
    box(x,y,w,47,pale,grey)
    for a in range(x+16,x+w-35,52):
        box(a,y+15,26,16,white)
def board(x,y,w,h):
    box(x,y,w,h,'#E1F1ED',teal)
    for a in [x+15,x+w-15]:
        for v in [y+15,y+h-15]:
            dot(a,v,8,white,teal)
def header(x,y,n,step=27):
    box(x-6,y-6,2*step+12,n//2*step+12,navy)
    for i in range(n):
        a=x+i%2*step
        v=y+i//2*step
        box(a,v,step-2,step-2,mint if i else '#FFD69D')
        txt(a+3,v+step/2,i+1,step-5,14,navy,True)

sheet('A00','Cabinet elevation   /   circuit index','Suggested front view with wiring ducts. Placement is approximate. Follow sheet IDs and path labels for actual endpoints.')
box(45,170,1100,910,'#F5F8FA',grey)
for y in (440,782):
    box(65,y,1060,39,grey)
    for x in range(74,1110,24):
        box(x,y+6,6,27,pale)
for y in [290,600,915]:
    rail(65,y,1060)
for i,(name,ref) in enumerate([('EMI1','Inlet filter'),('QF0-4','DIN / HOLD'),('XAC','Line + N'),('PS1','5 V logic'),('PS2','24 V field'),('PS3','Drive / TBD')]):
    x=80+i*175
    module(x,212,155,188,name,ref)
    if i==1:
        for j in range(5):
            box(x+8+j*28,300,24,61,pale,grey)
            box(x+10+j*28,312,20,18,navy)
    else:
        for j in range(5 if i==2 else 3):
            screw(x+20+j*27,372)
            screw(x+20+j*27,302)
board(80,506,510,245)
txt(105,552,'Mesa',115,23,teal,True)
txt(105,582,'7I95T',115,24,teal,True)
box(81,610,65,46,grey)
for i in range(6):
    box(239+i*56,525,35,206,teal)
    for j in range(24):
        dot(256+i*56,532+j*8,3,white,white)
for i,name in enumerate(['5 V    X5','24 V    X24A','24 V    X24B']):
    y=509+i*84
    box(620,y,475,71,mint,teal)
    txt(631,y+34,name,139,18,teal,True)
    for j in range([7,11,11][i]):
        for k in [18,51]:
            screw(784+j*29,y+k)
for i,name in enumerate(['XPE','XDRV','X drive','Y drive','Z drive','SPINX1A','VFD']):
    x=79+i*148
    module(x,855,133,177,name,['Bonding','Drive DC','D1','D2','D3','A2','MK100'][i])
    for j in range(4):
        screw(x+22+j*29,1006)
    box(x+15,937,102,42,pale)
txt(1183,203,'Locate a component',425,24,teal,True)
titles=['AC entry and branches','Earth and manual pumps','Logic and field power','Drive supply','Stop and status','Step and direction','Linear scales','Spindle demand','Spindle contacts','Travel switches','Buttons and probes','Smart Serial','Handwheels','Selectors','Overrides']
keys=sorted(set(p[0] for p in paths))
assert len(keys)==len(titles)
for i,(key,title) in enumerate(list(zip(['A01','A02','A03','A04','A05','C2','C3'],['Mesa 7I95T','Interface boards','Distribution','Panel and scales','Motion wiring','40-pin ribbon','34-pin ribbon']))+list(zip(keys,titles))):
    y=247+38*i
    txt(1184,y,key,90,17,blue,True)
    txt(1272,y,title,355,18)

refs=defaultdict(list)
held=set()
for sh,p,a,v,b,state in paths:
    if state=='HOLD':
        held.add(p)
    if p=='L07':
        continue
    for tag,strip,num,num2 in re.findall(r'(A[12])\s+(TB\d|P3)\.(\d+)(?:\(-\) / (\d+)\(\+\))?',a+' '+b):
        for n in [num,num2]:
            if n:
                refs[tag,strip,int(n)].append(p)
def ref(x,y,key,w):
    ids=refs[key]
    txt(x,y,'/'.join(ids) or '-',w,16,rust if set(ids)&held else blue,True)
def tb(i,n):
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
sheet('A01','Mesa 7I95T   /   component side','Mesa 7I95T manual p. 5   /   Pin 1 at bottom of each TB. Read across each strip for pin, hardware signal and path. Orange = HOLD.')
board(45,182,1590,840)
txt(82,239,'Mesa 7I95T',321,32,teal,True)
txt(82,276,'A1    /    Ethernet motion',320,19)
box(46,324,153,104,grey)
txt(60,375,'Ethernet',120,21,white,True)
txt(222,374,'To LinuxCNC PC',174,18)
txt(88,482,'P2   /   JTAG',212,18,teal,True)
for j in range(10):
    a=92+j//2*34
    y=521+j%2*31
    box(a,y-13,30,26,white,grey)
    txt(a+4,y,j+1,23,16)
header(316,541,26,31)
txt(306,514,'P1',87,19,teal,True)
txt(83,627,'P3   /   power',217,18,teal,True)
for i in range(2):
    y=677+46*i
    screw(90,y,13)
    txt(117,y,['1    +5 V','2    GND'][i],110,18)
    ref(227,y,('A1','P3',i+1),73)
txt(82,824,'TB4.9   /   S01 PWM',212,17,blue,True)
txt(82,865,'TB4.11   /   S02 DIR',213,17,blue,True)
txt(82,917,'P1 + P2 key on A02',221,16)
for i in range(1,7):
    x=412+(i-1)*201
    k='TB'+str(i)
    txt(x+5,222,k+'   /   '+['ENC 0-2','ENC 3-5','STEP 0-3','STEP / SS','FIELD I/O','INPUTS'][i-1],188,19,teal,True)
    for n in range(24):
        y=977-n*31
        box(x,y-15,195,30,white if n%2 else mint)
        screw(x+13,y,7)
        txt(x+26,y,n+1,24,15,navy,True)
        txt(x+54,y,tb(i,n),73,15)
        ref(x+129,y,('A1',k,n+1),64)
txt(48,1069,'TB1 scale signals use A and B only. Dashes in the path column mean no scheduled field connection. Confirm jumper settings and firmware separately.',1580,18)
sheet('A02','Mesa interfaces   /   connector orientation','Component side per Mesa 7I73 and SPINX1A manuals, p. 5. Header numbers identify contacts. Check key and board revision on the actual parts.')
board(48,186,557,858)
txt(178,242,'Mesa 7I73   /   A3',346,26,teal,True)
for i in range(8):
    box(187+i*36,287,21,45,navy)
    txt(184+i*36,354,'W'+str(i+1),30,13)
for i,n in enumerate([40,34]):
    x=[87,508][i]
    txt(x,313,'P'+str(i+1),66,21,teal,True)
    header(x,384,n)
    txt(185,418+i*57,['P1    C2    XT1    40 pins','P2    C3    XT2    34 pins'][i],302,21,blue,True)
txt(184,552,'J1   /   Smart Serial',296,21,teal,True)
for j,name in enumerate(['RX-','RX+','TX-','GND','GND','TX+','+5 V','+5 V']):
    txt(190,600+j*36,f'{j+1}      {name}',136,18)
    txt(335,600+j*36,'C1.'+str(j+1),126,18,rust if j>=6 else blue,True)
box(236,921,172,123,grey)
box(261,957,122,75,navy)
for j in range(8):
    box(274+j*13,971,6,29,'#F4C789')
board(656,186,558,559)
txt(692,229,'Mesa SPINX1A   /   A2',480,24,teal,True)
for i,labels in enumerate(['GND GND PWM ENABLE DIR +5V','SP- SPV SP+ NC ENA- ENA+ CW- CW+ CCW- CCW+']):
    k='TB'+str(i+1)
    x=686+i*267
    txt(x,279,k+['    Inputs','    VFD side'][i],227,19,teal,True)
    for j,t in enumerate(labels.split()):
        y=333+j*58 if not i else 696-j*40
        box(x,y-18,228,36,white)
        screw(x+17,y)
        txt(x+37,y,str(j+1)+'    '+t,118,17)
        ref(x+159,y,('A2',k,j+1),67)
txt(1260,224,'7I95T   /   P1 spare',357,22,teal,True)
for j in range(26):
    n=j+1
    val='IO'+str(41+j) if n<10 else ('IO'+str(50+(n-11)//2) if n%2 else 'GND' if n<18 else 'GND / 5V*')
    txt(1260+j%2*182,280+j//2*35,str(n)+'     '+val,174,17)
txt(1260,757,'* W18 dependent. Leave open.',370,17,rust)
txt(668,822,'7I95T   /   P2 service header   /   leave open',880,22,teal,True)
for j,val in enumerate('TMS TDI TDO GND TCK GND /RESET GND /SS +3.3V'.split()):
    txt(670+j%5*186,886+j//5*57,str(j+1)+'    '+val,176,18)
txt(668,1026,'J1 carries serial signals and power. Keep separate from the PC Ethernet link.',931,19,rust,True)
sheet('A03','Distribution   /   terminal faces','Representative front views. 00 = feed. P = positive, R = return. Read labels on the selected hardware before installation. Positions show path IDs.')
for i,(tag,rows) in enumerate(power.ALLOCATED.items()):
    x=48+i%2*805
    y=174+i//2*218
    module(x,y,775,204,tag+'    /    '+legend.NAMES[tag],'')
    rails,count=power.BUSES[tag]
    for j,row in enumerate(rows):
        for n in range(count+1):
            a=x+13+n*68
            v=y+52+j*74
            box(a,v,65,69,mint if n else '#C8DFE9')
            screw(a+32,v+32,8)
            txt(a+7,v+12,rails[j].strip()+str(n).zfill(2),54,14,teal,True)
            p=(row.split()+['free']*12)[n]
            txt(a+6,v+55,p,54,14,rust if p in held else grey if p=='free' else blue,True)
for i,(tag,pins) in enumerate(power.PSU.items()):
    x=48+536*i
    module(x,846,505,239,tag+'   /   '+['HDR-60-5','HDR-150-24','NDR-480-24'][i],legend.NAMES[tag]+'   /   candidate terminal schedule')
    for j,(pin,p) in enumerate(pins.items()):
        a=x+16+j%4*121
        y=947+j//4*69
        screw(a+10,y)
        txt(a+31,y,pin,86,16)
        txt(a+31,y+26,p or 'free',85,17,rust if p in held else blue,True)

sheet('A04','Operator station   /   field devices','Suggested operator view. Terminal keys below use connector numbers independently of viewing direction. Check mating faces and cable labels.')
import math
box(48,180,1584,444,pale,grey)
for i,t in enumerate(['X','Y','Z']):
    x=185+274*i
    dot(x,371,110,navy)
    dot(x,371,86,grey)
    for j in range(50):
        a=j*math.pi/25
        line(x+91*math.sin(a),371+91*math.cos(a),x+102*math.sin(a),371+102*math.cos(a),white)
    dot(x+40,411,25)
    txt(x-15,352,t,70,36,white,True)
    txt(x-95,527,'HW'+str(i+1)+'   /   Walfront',223,20,navy,True)
    txt(x-96,569,'A   B   0V   V+   ?   ?',208,18)
for i,t in enumerate(['Rapid','Jog','Feed','Spindle','Start','Pause']):
    x=990+i%3*233
    y=322+i//3*206
    dot(x,y,58,white)
    dot(x,y,48,[navy,navy,grey,grey,teal,rust][i])
    if i<4:
        line(x,y,x-20,y-39,white)
    txt(x-83,y-82,['SW1','SW2','RV1','RV2','SB1','SB2'][i]+'   /   '+t,187,19,navy,True)
    txt(x-85,y+75,('C   1   2   3   4   5   6' if i<2 else 'CCW   W   CW' if i<4 else 'C   NO   NC   +   -'),190,16)
txt(50,666,'Gebildet 19 mm    /    Green C, yellow NO, white NC, red LED+, black LED- per listing. Verify harness. Leave spare contacts and unassigned leads isolated.',1570,18)
for i,t in enumerate('XYZ'):
    x=48+i*534
    module(x,709,510,232,'TOAUTO   /   '+t+' scale   /   LS'+t,'5 micrometres   /   DE9 contact key   /   E04B')
    for n in range(9):
        a=x+54+n%5*96+(45 if n>=5 else 0)
        y=818 if n<5 else 895
        dot(a,y,16,mint)
        txt(a-6,y,n+1,20,16,navy,True)
        txt(a-21,y+33,(['+5 V','0 V','A','B']+['open']*5)[n],61,16)
txt(50,989,'Unresolved machine connections',650,23,rust,True)
txt(50,1030,'D1-D3 motor phases and VFD to GDZ-80-2.2B motor leads need verified terminal schedules. No motor lead assignment is inferred here.',1580,19)
txt(50,1072,'Handwheel extra terminals (?) are unverified. Both coolant pumps remain manual. See E03 for the separate hardware stop review.',1580,19)

sheet('A05','Motion wiring   /   scale to controller to drive','Terminal order follows the Mesa strips from top to bottom. Field contacts are unfolded by signal. E04 and E04B contain the individual wire records.')
board(608,182,468,882)
txt(682,221,'Mesa 7I95T    /    A1',360,26,teal,True)
txt(638,265,'TB1   /   feedback',196,18,teal,True)
txt(884,265,'TB3   /   command',188,18,teal,True)
for i in range(3):
    axis='XYZ'[2-i]
    y=302+i*251
    module(47,y,312,217,'TOAUTO   /   '+axis+' scale','')
    module(1320,y,312,217,axis+' stepper drive   /   D'+str(3-i),'')
    for side in [0,1]:
        strip=['TB1','TB3'][side]
        count=[8,6][side]
        for j in range(count):
            pin=(3-i)*count-j
            ids=refs['A1',strip,pin]
            if not ids:
                continue
            p,=ids
            group()
            t=y+65+(j-(2 if not side else 0))*26
            l,h=(1049,1334) if side else (345,635)
            color=[blue,teal,'#674A95','#805020'][j%4]
            line(l,t,h,t,color,True)
            screw(l,t)
            screw(h,t)
            txt(l+90,t-13,p,134,16,color,True)
            txt(866 if side else 663,t,str(pin)+'    '+tb(3 if side else 1,pin-1),167,18,navy,True)
            txt(1359 if side else 69,t,ends[p][1 if side else 0]['Review point'],257,18)
            end()
    txt(1355,y+193,'Power and enable  /  HOLD',268,16,rust,True)
txt(50,1084,'Line colors separate neighboring traces only. Use wire IDs for continuity checks. No physical conductor colors are assigned.',1575,18,grey)

for idx,cable in enumerate(['C2','C3']):
    rows=[r for r in ribbons if r['cable']==cable]
    n=len(rows)
    tag='XT'+str(idx+1)
    sheet(cable,['Jienk','Willwewon'][1-idx]+f'   /   {tag}   /   IDC{n} breakout','Expected one-to-one continuity only. Check pin 1 and every conductor before use. The field-side path continues on the sheet at right.')
    board(48,170,1584,178)
    for j in range(n):
        x=103+j//2*74
        y=305-j%2*51
        box(x-26,y-23,64,46,mint,teal)
        screw(x-9,y)
        txt(x+6,y,j+1,30,16,navy,True)
        box(x-9,202-j%2*17,17,14,navy)
    for x,t in [(53,'7I73 socket'),(235,'Signal'),(586,'Terminal'),(804,'Field side'),(1335,'Sheet   /   path')]:
        txt(x,383,t,220,17,teal,True)
    for j,r in enumerate(rows):
        group()
        y=414+j*685/n
        if j%2==0:
            box(46,y-8,1586,17,pale)
        txt(56,y,r['socket'],150,14,navy,True)
        txt(235,y,r['signal'],153,14)
        line(403,y,555,y,blue,True)
        for x in [403,555]:
            dot(x,y,4,white,blue)
        txt(586,y,r['expected_terminal'],174,14,blue,True)
        txt(804,y,r['field_use'],519,14)
        txt(1335,y,'   /   '.join([r['sheet'],r['path'],r['state']]),297,14,rust if r['state']=='HOLD' else grey)
        end()
def endpoint(x,y,t):
    tag=re.split(r'[ .]',t)[0]
    txt(x,y-12,legend.NAMES.get(tag,'Field point'),350,15,grey)
    txt(x,y+12,t,350,18,navy,True)
for sh,title in zip(keys,titles):
    rows=[r for r in paths if r[0]==sh]
    sheet(sh,title,{'E06C':'C1 is Smart Serial. TB4.13 and TB4.18 need a reviewed fan-out. L07 summarizes C1.7 and C1.8.','E04B':'Verify all three DE9 pinouts, signal levels, power budget and encoder direction before enabling feedback.','E01':'Supply arrangement under review. Confirm breaker selection and whether the spindle drive needs a separate supply.','E03':'Status contacts provide indication only. The independent hardware stop circuit awaits inspection.'}.get(sh,'Trace each path horizontally. Letters a and b identify separate wires at an inline device. XT terminals continue on C2 or C3.'))
    for x,t in [(60,'Path'),(166,'Endpoint A'),(680,'Function or inline device'),(1260,'Endpoint B')]:
        txt(x,184,t,415,18,teal,True)
    pitch=min(125,880/len(rows))
    for j,(_,p,a,v,b,state) in enumerate(rows):
        group()
        y=207+(j+.5)*pitch
        box(46,y-pitch/2+1,1588,pitch-2,pale if j%2==0 else '#F7F9FA')
        e=ends.get(p,[])
        assert (len(e) in (2,4) and state=='Proposed') or (not e and state=='HOLD'),p
        color=blue if e else rust
        txt(60,y,p,94,19,color,True)
        endpoint(166,y,e[0]['Review point'] if e else a)
        endpoint(1260,y,e[-1]['Review point'] if e else b)
        if not e:
            txt(650,y-12,v,488,16,rust)
            detail = {'I12':'XPR 1 red COM / 2 black signal to IF12',
                      'I13':'3 yellow / 4 green IF13. 5 red / 6 black park for overtravel',
                      'C13':'TB6.21 field return only. No sensor common.'}
            if p in detail:
                txt(650,y+13,'HOLD   /   '+detail[p],488,15,rust,True)
            else:
                txt(805,y+13,'HOLD   /   OPEN',200,16,rust,True)
        elif len(e)==4:
            box(727,y-23,326,46,mint,teal)
            txt(739,y,v,303,17,teal,True)
            for l,h,k in [(541,727,0),(1053,1232,2)]:
                line(l,y,h,y,blue,True)
                txt(l+52,y-16,e[k]['Drawing ID'],107,16,blue,True)
        else:
            line(541,y+5,1232,y+5,blue,True)
            txt(587,y-13,e[0]['Drawing ID'],92,16,blue,True)
            txt(682,y-13,v,539,16)
        for x in [541,1232]:
            dot(x,y+(5 if len(e)==2 else 0),9,white,color)
        end()
assert len(ends)==sum(p[-1]=='Proposed' for p in paths)
doc.set_toc([[1,k+'   '+t,i] for i,(k,t,_) in enumerate(pages,1)])
doc.save(out/'3040-Panel.pdf',deflate=True,garbage=4,no_new_id=True)
E.ElementTree(mx).write(out/'3040-Panel.drawio',encoding='utf-8')
with (out/'3040-Panel.html').open('w',encoding='utf8') as f:
    f.write("""<!doctype html><meta charset=utf-8><title>3040 | Panel atlas</title>
<style>body{margin:0;background:#dfe7ec;font-family:Arial,sans-serif}nav{position:sticky;top:0;background:#132f46;padding:12px;color:white}select,input,button{padding:8px;border:0;margin:3px;border-radius:4px}svg{background:white;display:block;width:100%;margin:12px auto}g:hover rect:first-child{fill:#ffe9be}.dim{opacity:.16}svg[hidden]{display:none}</style>
<nav><b>3040 &nbsp; PANEL</b> <select id="sel"><option value="">All sheets</option>""")
    for k,t,_ in pages:
        f.write(f'<option value="{k}">{k} / {t}</option>')
    f.write('</select> <input id="q" placeholder="Find pin, wire or device"> <button onclick="zoom(-25)">-</button><button onclick="zoom(25)">+</button> <span id="total"></span></nav><main>')
    for k,t,art in pages:
        f.write(f'<svg id="{k}" viewBox="0 0 1680 1188">' + ''.join(art)+'</svg>')
    f.write('<script type="application/json" id="routes">'+json.dumps(list(ends)+sorted(held))+'</script>')
    f.write("""</main><script>
const sel=document.getElementById('sel'),q=document.getElementById('q'),total=document.getElementById('total');
const ids=new Set(JSON.parse(document.getElementById('routes').textContent));
for(const t of document.querySelectorAll('svg text')){
 if(ids.has(t.textContent)){
 t.style.cursor='pointer';t.style.textDecoration='underline';
 t.onclick=()=>{sel.value='';q.value=q.value===t.textContent?'':t.textContent;show()}
 }
}
let scale=100;
function zoom(s){scale=Math.max(50,Math.min(400,scale+s));document.querySelector('main').style.width=scale+'%'}
function show(){
let n=0,v=q.value.trim().toLowerCase(),has=e=>Array.from(e.querySelectorAll('text')).some(t=>t.textContent.toLowerCase().includes(v));
for(const t of document.querySelectorAll('svg text')) t.style.fill=v&&t.textContent.toLowerCase().includes(v)?'#D33804':'';
for(let p of document.querySelectorAll('svg')){
let visible=(!sel.value||sel.value===p.id)&&has(p);
p.toggleAttribute('hidden',!visible);
if(visible){n++;for(let g of p.querySelectorAll('g'))g.classList.toggle('dim',!has(g))}
}
total.textContent=n+' sheets';window.scrollTo(0,0)
}
sel.onchange=show;q.oninput=show;sel.addEventListener('change',()=>{q.value='';show()});show()
</script>""")
print(len(pages),'sheets',len(paths),'paths',sum(map(len,ends.values()))//2,'wires')
