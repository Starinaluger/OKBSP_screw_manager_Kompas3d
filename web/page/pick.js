'use strict';
/* Подбор по параметрам. Фильтры хранятся теми же словами, что у прежнего окна. */
const DRIVES=['Любой','HEX','TORX','Под ключ','Прямой','Крест'], HEADS=['Любая','Цилиндр','Полукруглая','Низкая','Потайная','Без головки','Шестигранная'];
const KINDS={screw:['Винт','Подбор винта',['bolt'],['A4','A2']],nut:['Гайка','Подбор гайки',['nut','locknut'],['A4']],washer:['Шайба','Подбор шайбы',['washer','spring'],['12Х18Н10Т','30Х13']]};
const EMPTY=['Любой','Любая','Любой','Любой','Любая','Любой','Любой'];
const [DRIVE,HEAD,DIAM,PITCH,LENGTH,MATERIAL,GRADE]=[0,1,2,3,4,5,6];
const filters=()=>{ const s=state(); if(s.filters?.length!==7) s.filters=[...EMPTY]; s.kind??='screw'; return s.filters; };
const thread=d=>'М'+num(d);
function pitchFits(d,pitch,wanted){ return wanted==='Любой'||(wanted==='Стандартный'?A.data.reference[d]!=null&&pitch===A.data.reference[d]:num(pitch)===wanted); }
const pairs=(fam,f=filters())=>fam.options.filter(([m,g])=>(f[MATERIAL]==='Любой'||m===f[MATERIAL])&&(f[GRADE]==='Любой'||g===f[GRADE]));
function sizesOf(fam,f=filters()){
  if(!pairs(fam,f).length||f[DRIVE]!=='Любой'&&f[DRIVE]!==fam.drive||f[HEAD]!=='Любая'&&f[HEAD]!==fam.shape) return [];
  return fam.rows.filter(r=>(f[DIAM]==='Любой'||f[DIAM]===thread(r.d))&&pitchFits(r.d,r.pitch,f[PITCH])).flatMap(r=>r.lengths.filter(l=>f[LENGTH]==='Любая'||f[LENGTH]===String(l)).map(l=>[r.d,l]));
}
function pickMatches(){
  const D=A.data, f=filters(), kind=state().kind, families={}, hardware={};
  if(kind==='screw') for(const [key,fam] of Object.entries(D.families)){ const found=sizesOf(fam,f); if(found.length) families[key]=found; }
  for(const [folder,rows] of Object.entries(D.groups)){
    const found=rows.filter(({hardware:h,d,length})=>h&&KINDS[kind][2].includes(h.kind)&&(f[DIAM]==='Любой'||f[DIAM]===thread(d))&&(f[MATERIAL]==='Любой'||f[MATERIAL]===h.material.replace(/^Сталь /,''))
      &&(kind==='washer'||pitchFits(d,h.pitch,f[PITCH])&&(f[GRADE]==='Любой'||f[GRADE]===(kind==='screw'?'70':D.noClass)))
      &&(kind!=='screw'||['Любой','Под ключ'].includes(f[DRIVE])&&['Любая','Шестигранная'].includes(f[HEAD])&&(f[LENGTH]==='Любая'||f[LENGTH]===String(length))));
    if(found.length) hardware[folder]=found;
  }
  return {families,hardware,all:{...families,...hardware}};
}
const diameters=kind=>[...new Set([...A.data.hardwareD[kind],...(kind==='screw'?Object.keys(A.data.reference).map(Number):[])])].sort((a,b)=>a-b);
const pitches=()=>[...new Set(Object.values(A.data.families).flatMap(f=>f.rows.map(r=>r.pitch)))].sort((a,b)=>a-b).map(num);
function gradesFor(kind,material){ const G=A.data.grades; return ['Любой',A.data.noClass,...(kind==='screw'?[...(G[material]??G.A4).slice(1),...(['Любой','A2'].includes(material)?['12H']:[])]:[])]; }

/* Значки головок: вид сбоку. */
const HEAD_ART={'Любая':'M20 9H44M20 15H44M20 21H44','Цилиндр':'M18 5H28V25H18ZM28 10H50V20H28Z','Полукруглая':'M28 5Q18 6 18 15Q18 24 28 25ZM28 10H50V20H28Z','Низкая':'M22 5H28V25H22ZM28 10H50V20H28Z',
  'Потайная':'M20 4L28 10H50V20H28L20 26Z','Без головки':'M14 11L16 9H48L50 11V19L48 21H16L14 19Z','Шестигранная':'M20 5L18 7V23L20 25H28V5ZM18 10.500H28M18 19.500H28M28 10H50V20H28Z'};
const headIcon=name=>{ const s=document.createElementNS('http://www.w3.org/2000/svg','svg'); s.setAttribute('viewBox','8 0 48 30'); s.innerHTML=`<path class="edge" fill="${name==='Любая'?'none':'var(--head)'}" d="${HEAD_ART[name]}"/>`; return s; };

let pickView=null;
function showPick(){
  const s=state(), f=filters(), kind=s.kind; card=null;
  const change=(i,value)=>{ if(f[i]===value) return; f[i]=value; if(i===MATERIAL&&!gradesFor(s.kind,value).includes(f[GRADE])) f[GRADE]='Любой'; pickChanged(); };
  const setKind=k=>{ if(k===s.kind) return; s.kind=k; s.filters=[...EMPTY]; refreshTree(); showPick(); };
  const title=el('div',{class:'title'},el('h1',{},KINDS[kind][1]),el('div',{class:'segments'},Object.entries(KINDS).map(([k,[text]])=>button(text,()=>setKind(k),k===kind?'on':'quiet'))));
  const choices=(i,values)=>e=>menu(e.clientX,e.clientY,values.map(v=>({text:v,mark:v===f[i],run:()=>change(i,v)})));
  const drawing=new Drawing({drag:()=>card?.item&&{kind:'item',exact:true,caption:pickView.name.span.textContent,item:card.item()},
    pick:kind==='screw'?{pick_drive:choices(DRIVE,DRIVES),pick_head:choices(HEAD,HEADS),pick_diameter:choices(DIAM,['Любой',...diameters(kind).map(thread)])}:{}});
  const strips=[], strip=(i,text,values)=>{ const x=new Reel(text,v=>v==='Стандартный'?'Станд.':v,v=>change(i,v)); strips.push([x,i,values]); return x.node; };
  const heads=el('fieldset',{},el('legend',{},'Головка'),el('div',{class:'heads'},HEADS.map(h=>{ const input=el('input',{type:'radio',name:'heads',checked:h===f[HEAD],onchange:()=>change(HEAD,h)}); input.of=h; return el('label',{},input,headIcon(h),el('span',{},h.replace('кругл','\u00adкругл').replace('Шести','Шести\u00ad'))); })));
  let turn=0;
  heads.addEventListener('wheel',e=>{ if(e.ctrlKey) return; e.preventDefault(); turn+=e.deltaMode?Math.sign(e.deltaY)*100:e.deltaY; if(Math.abs(turn)<90) return; const i=clamp(HEADS.indexOf(f[HEAD])+Math.sign(turn),0,HEADS.length-1); turn=0; change(HEAD,HEADS[i]); },{passive:false});
  const name=new Name(()=>card?.name?.()), note=new Note(), insert=button('Вставить в сборку',()=>card?.insert?.(),'primary','box'), screw=kind==='screw', washer=kind==='washer';
  const dials=el('div',{class:'dials many'},screw&&strip(DRIVE,'Шлиц',DRIVES),strip(DIAM,washer?'Под резьбу':'Диаметр',['Любой',...diameters(kind).map(thread)]),
    !washer&&strip(PITCH,'Шаг, мм',['Любой','Стандартный',...pitches()]),screw&&strip(LENGTH,'Длина, мм',['Любая',...A.data.lengths.map(String)]),
    strip(MATERIAL,'Материал',['Любой',...KINDS[kind][3]]),!washer&&strip(GRADE,'Класс',()=>gradesFor(kind,f[MATERIAL])));
  const parts=[title,drawing.node,name.node,note.node,screw&&heads,el('div',{class:'console'},dials),
    el('div',{class:'actions'},button('Сброс',()=>{ s.filters=[...EMPTY]; refreshTree(); showPick(); },'','undo'),insert)];
  pickView={drawing,name,note,insert,sync(){
    for(const [x,i,values] of strips) x.show(typeof values==='function'?values():values,f[i]);
    for(const input of heads.querySelectorAll('input')) input.checked=input.of===f[HEAD];
  }};
  place(...parts); pickView.sync(); refreshPick();
}
function pickChanged(){ pickView.sync(); refreshTree(); refreshPick(); keepTabs(); }

let pickCount=0;
async function refreshPick(){
  const v=pickView, count=++pickCount, s=state(), f=filters(), {families,hardware}=pickMatches(), D=A.data, node=s.node;
  if(!v) return; A.shown=node+mode(); card=null;
  const candidates=Object.keys({...families,...hardware}).filter(k=>nodes.has(k));
  const key=candidates.includes(node)?node:candidates.length===1?candidates[0]:null;
  const last=A.tabs.find(t=>t.key===A.active).states.catalog?.size??[3,10];
  if(!key){
    const folder=Object.keys(hardware)[0], byHead=s.kind==='screw'&&f[HEAD]!=='Любая'&&Object.keys(families).length>0;
    if(folder&&(s.kind!=='screw'||!Object.keys(families).length)) v.drawing.show({row:hardware[folder][0].key});
    else if(s.kind==='screw') v.drawing.show({d:f[DIAM]==='Любой'?3:parse(f[DIAM].slice(1)),l:f[LENGTH]==='Любая'?10:+f[LENGTH],drive:f[DRIVE]==='Любой'?'TORX':f[DRIVE],shape:f[HEAD]==='Любая'?'Цилиндр':f[HEAD]});
    else v.drawing.message('');
    const hint=byHead?'Выберите стандарт в дереве или нажмите «Вставить в сборку».':candidates.length?'Выберите стандарт в дереве.':'Нет моделей с выбранными параметрами.';
    v.name.show('',hint); v.note.show({}); v.insert.disabled=busy||!byHead;
    if(byHead) card={insert:()=>insertByHead(Object.keys(families))};
    return say(s.kind==='screw'?'Выберите головку, выделите в КОМПАСе плоскость и отверстие — программа предложит размер':'');
  }
  v.insert.disabled=busy;
  if(key in hardware){
    const was=s.hardware?.[key]??last, row=[...hardware[key]].sort((a,b)=>Math.abs(a.d-was[0])-Math.abs(b.d-was[0])||Math.abs((a.length||0)-(was[1]||0))-Math.abs((b.length||0)-(was[1]||0)))[0];
    const item=()=>({kind:'row',folder:key,row:row.key});
    v.drawing.show({row:row.key});
    card={item,insert:()=>command('/insert',{item:item()}),name:()=>({row:row.key}),picked:{node:key,row},redraw:()=>v.drawing.load(),refresh:refreshPick};
  }else{
    const fam=D.families[key], [d,l]=[...families[key]].sort((a,b)=>(a[0]!==last[0])-(b[0]!==last[0])||Math.abs(a[0]-last[0])-Math.abs(b[0]-last[0])||Math.abs(a[1]-last[1])-Math.abs(b[1]-last[1])||a[1]-b[1])[0];
    const [material,grade]=pairFor(fam), item=()=>({kind:'family',folder:key,d,l,material,grade});
    v.drawing.show({folder:key,d,l});
    card={item,insert:()=>insertPicked(key,item(),true),name:()=>({folder:key,d}),picked:{node:key,size:[d,l],material,grade},redraw:()=>v.drawing.load(),refresh:refreshPick};
  }
  const r=await api('/card',card.item()); if(count!==pickCount||r.error) return;
  v.note.show(r); v.name.show(r.title);
}
function pairFor(fam){ const list=pairs(fam), c=tab().states.catalog??{}; return list.find(p=>p[0]===c.material&&p[1]===c.grade)??list.find(p=>p[0]==='A4'&&p[1]===A.data.noClass)??list[0]; }
/* Размеры, прошедшие фильтры: только из них КОМПАС предложит размер по отверстию. */
function insertPicked(folder,item,chosen){
  const fam=A.data.families[folder], found=sizesOf(fam), sizes={};
  for(const [d,l] of found) (sizes[d]??=[]).push(l);
  if(!item){ const [material,grade]=pairFor(fam); item={kind:'family',folder,material,grade}; }
  return command('/picked',{item,sizes,chosen:!!chosen,exact:!!chosen&&found.length===1},'Подбираю размер…');
}
function insertByHead(list){
  if(list.length===1) return insertPicked(list[0]);
  menuAt(pickView.insert,list.map(k=>({text:A.data.families[k].name,run:()=>insertPicked(k)})));
}
/* Двойной щелчок по стандарту: та же позиция открывается карточкой в каталоге. */
function openPicked(id){
  const p=card?.picked; if(!p||p.node!==id) return;
  leaveTab(); const t=tab(), c=t.states.catalog??={}; t.mode='catalog'; c.search=''; c.node=id;
  if(p.size) Object.assign(c,{size:p.size,material:p.material,grade:p.grade}); else (c.hardware??={})[id]=[p.row.d,p.row.length];
  enterTab(id);
}
