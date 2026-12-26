'use strict';
/* Карточки каталога. Карточка строится один раз, при смене размера меняются только нужные части. */
let card=null;   /* {item(), exact, insert(), enter, resize(), theme} — то, что вставит Enter. */
const SEAT=point=>`Выделите в КОМПАСе ${point?'упор и отверстие':'плоскость и отверстие'} — винт сядет сам. Без выделения место укажете щелчком`;

/* Барабан: выбранное значение всегда в окошке посередине, высота не зависит от числа значений.
   Крутится колесом, перетаскиванием и стрелками; с клавиатуры можно набрать число. */
class Reel{
  constructor(caption,format,choose){
    this.format=format; this.choose=choose; this.values=[]; this.index=0; this.turn=0; this.typed='';
    this.track=el('div',{class:'track'}); this.view=el('div',{class:'reel',tabindex:0,role:'spinbutton','aria-label':caption,'data-tip':'Колесо мыши — листать\nЩелчок по окошку — весь список'},this.track);
    this.up=el('button',{type:'button',class:'turn',tabIndex:-1,'aria-label':'Предыдущее',onclick:()=>this.move(-1)}); this.down=el('button',{type:'button',class:'turn down',tabIndex:-1,'aria-label':'Следующее',onclick:()=>this.move(1)});
    this.legend=el('span',{class:'legend'},caption); this.node=el('div',{class:'dial'},this.legend,this.up,this.view,this.down);
    const v=this.view;
    this.node.addEventListener('wheel',e=>{
      if(e.ctrlKey) return; e.preventDefault(); hideTip();
      this.turn+=e.deltaMode?Math.sign(e.deltaY)*100:e.deltaY; const steps=Math.trunc(this.turn/90); if(steps){ this.turn=0; this.move(clamp(steps,-3,3)); }
    },{passive:false});
    v.addEventListener('pointerdown',e=>{ if(!e.button) this.grab={y:e.clientY,index:this.index,moved:false}; });
    v.addEventListener('pointermove',e=>{
      const g=this.grab; if(!g||!(e.buttons&1)) return; const dy=e.clientY-g.y;
      if(!g.moved){ if(Math.abs(dy)<5) return; g.moved=true; v.setPointerCapture(e.pointerId); }
      this.move(clamp(g.index-Math.round(dy/this.row()),0,this.values.length-1)-this.index);
    });
    v.addEventListener('pointerup',e=>{
      const g=this.grab; this.grab=null; if(!g||g.moved||e.button) return;
      const r=v.getBoundingClientRect(), step=Math.round((e.clientY-r.top-r.height/2)/this.row()); step?this.move(step,true):this.list(e);
    });
    v.addEventListener('pointercancel',()=>{ this.grab=null; });
    this.node.addEventListener('contextmenu',e=>{ e.preventDefault(); this.list(e); });
    v.addEventListener('keydown',e=>{
      const go={ArrowUp:-1,ArrowLeft:-1,ArrowDown:1,ArrowRight:1,PageUp:-4,PageDown:4,Home:-1e4,End:1e4}[e.key];
      /* С клавиатуры — сразу, без поворота. */
      if(go){ this.track.classList.add('still'); this.move(go); this.track.offsetHeight; this.track.classList.remove('still'); } else if(e.key===' '){ const r=v.getBoundingClientRect(); this.list({clientX:r.left,clientY:r.bottom}); }
      else if(/^[\d.,]$/.test(e.key)&&!e.ctrlKey) this.type(e.key); else return;
      e.preventDefault();
    });
  }
  row(){ return this.track.firstChild?.offsetHeight||32; }
  move(step,strict){ const i=strict&&!(this.index+step in this.values)?this.index:clamp(this.index+step,0,this.values.length-1); if(i!==this.index){ Sound.play(); this.choose(this.values[i]); } }
  type(key){
    clearTimeout(this.typing); this.typed+=key; this.typing=setTimeout(()=>{ this.typed=''; },900);
    const text=this.typed.replace('.',','), names=this.values.map(v=>String(this.format(v)).replace(/^\D+/,'')); let i=names.indexOf(text); if(i<0) i=names.findIndex(x=>x.startsWith(text)); if(i>=0) this.move(i-this.index);
  }
  list(e){ menu(e.clientX,e.clientY,this.values.map((v,i)=>({text:String(this.format(v)),mark:i===this.index,run:()=>{ this.choose(v); this.view.focus(); }}))); }
  show(values,current){
    const key=values.join('|'), fresh=key!==this.key, i=Math.max(0,values.indexOf(current));
    if(!fresh&&i===this.index&&this.ready) return;
    this.index=i; this.ready=true;
    if(fresh){ this.key=key; this.values=[...values]; this.track.replaceChildren(...values.map(v=>el('div',{},el('span',{},String(this.format(v)))))); this.track.classList.add('still'); }
    /* Дальние значения не видны: достаточно повернуть ближайшие. */
    [...this.track.children].forEach((x,n)=>{ const o=clamp(n-i,-3,3); x.className=o?Math.abs(o)===1?'near':'far':'now'; x.style.setProperty('--o',o); });
    this.track.style.setProperty('--i',i); this.up.disabled=!i; this.down.disabled=i>=values.length-1;
    this.view.setAttribute('aria-valuetext',values.length?String(this.format(values[i])):''); this.view.setAttribute('aria-valuenow',i); this.view.setAttribute('aria-valuemax',values.length-1); this.view.setAttribute('aria-valuemin',0);
    if(fresh){ this.track.offsetHeight; this.track.classList.remove('still'); }
  }
}
const times=()=>el('i',{class:'times','aria-hidden':'true'},'×');
/* Рисунок: приходит из Python, при быстрой смене размера показывается только последний. */
class Drawing{
  constructor({drag,pick,still}={}){
    this.node=el('div',{class:'drawing'+(drag?'':' still')+(pick?' pickable':''),role:'img','aria-label':'Чертёж'}); this.count=0;
    if(drag) draggable(this.node,drag);
    if(pick) this.node.addEventListener('click',e=>{ for(const [tag,run] of Object.entries(pick)) if(e.target.closest('.'+tag)) return run(e); });
    this.watch=new ResizeObserver(later(60,()=>{ if(this.node.isConnected&&this.request) this.load(); }));
    this.watch.observe(this.node);
  }
  size(){ return {width:this.node.clientWidth,height:this.node.clientHeight,zoom:zoom()}; }
  show(data,path='/drawing'){ this.request=data; this.path=path; return this.load(); }
  async load(){
    const count=++this.count; if(!this.request||!this.node.clientWidth) return;
    const r=await api(this.path,{...this.request,...this.size()});
    if(count!==this.count) return;
    if(r.error) this.message(r.text); else if(r.svg!=null) this.node.innerHTML=r.svg;
    return r;
  }
  message(text){ this.request=null; this.node.replaceChildren(el('p',{},text)); }
}
/* «Сверло Ø2,5 мм» → подпись и значение. Свободный текст остаётся текстом. */
function facts(note){
  const parts=note.split(/\s+[·•]\s+|\n/).map(x=>x.trim()).filter(Boolean), found=parts.map(x=>/^(\D.*?)\s+([≤≥≈]?\s*[Ø⌀∅MМTТRS]?\s*\d.*)$/.exec(x));
  return parts.length>1&&found.every(Boolean)?found.map(x=>[x[1],x[2]]):null;
}
class Note{
  constructor(edit='Редактировать компонент',run){
    this.box=el('div',{class:'facts',ondblclick:()=>this.open()}); this.open=()=>run?run():this.key&&componentsDialog(this.key);
    this.edit=iconButton('pencil',edit,()=>this.open(),'quiet'); this.node=el('div',{class:'note'},this.box,this.edit); this.free=!!run;
    new ResizeObserver(()=>this.lay()).observe(this.box);
  }
  /* Ровные столбцы: в один ряд, а если тесно — в два, и буквы чуть меньше; три ряда — крайний случай. Момент шире, последняя ячейка занимает остаток ряда. */
  lay(){
    const cells=[...this.box.children], wide=this.box.querySelector('.torque'); if(this.box.classList.contains('plain')||!cells.length||!this.box.clientWidth) return;
    this.box.style.removeProperty('--fit');
    const units=cells.length+(wide?1:0), least=6.6*parseFloat(getComputedStyle(cells[0].lastChild).fontSize); let rows=1;
    const fit=()=>Math.min(1,this.box.clientWidth/Math.ceil(units/rows)/least);
    while(rows<units&&fit()<(rows>1?.66:1)) rows++;
    this.box.style.setProperty('--fit',fit());
    const columns=Math.ceil(units/rows); let at=0;
    cells.forEach((cell,i)=>{ let span=cell===wide?Math.min(2,columns):1; if(at+span>columns) at=0; if(i===cells.length-1) span=columns-at; cell.style.gridColumn='span '+span; at=(at+span)%columns; });
    this.box.style.setProperty('--columns',columns);
  }
  show({note,mass,key,moment,labels=[],known:spare={}}){
    this.key=key; const own=note&&facts(note), known=own&&new Map(own), list=own&&[...labels.map(x=>[x,known.get(x)??(spare[x]||'—')]),...own.filter(x=>!labels.includes(x[0]))], fact=(name,value,kind='')=>el('div',{class:kind},el('span',{},name),el('b',{},value));
    const weight=mass&&fact('Масса',mass.replace(/^Масса\s*/,''),'mass'), torque=moment&&fact(moment.label,moment.value,'torque'); if(torque) torque.dataset.tip=moment.tip;
    this.box.className='facts'+(list?'':' plain');
    this.box.replaceChildren(...(list?list.map(x=>fact(...x)):!note&&torque?[]:[el('p',{class:note?'':'muted'},note||(key||this.free?this.free?'Добавьте описание модели':'Добавьте подсказку к этому исполнению':''))]),...[torque,weight].filter(Boolean));
    this.edit.disabled=!key&&!this.free; this.lay();
    /* Место только прибавляется, пока открыта карточка: при листании размеров ничего не прыгает. */
    if(this.node.classList.contains('sized')){ this.width=null; return; }
    if(this.width!==this.node.clientWidth||this.high!==innerHeight){ this.width=this.node.clientWidth; this.high=innerHeight; this.need=0; this.node.style.removeProperty('--need'); }
    this.need=Math.max(this.need,this.node.offsetHeight); this.node.style.setProperty('--need',this.need+'px');
  }
}
class Name{
  constructor(target){
    this.span=el('span',{}); this.copy=iconButton('copy','Скопировать название',()=>copyText(this.span.textContent),'quiet');
    this.node=el('div',{class:'assembly'},this.span,this.copy,target&&iconButton('pencil','Настроить наименование',()=>{ const t=target(); if(t) nameDialog(t); },'quiet'));
  }
  show(text,hint){ this.span.textContent=text||hint||''; this.span.dataset.tip=text??''; this.node.classList.toggle('hint',!text); }
}
const heading=(text,note,edit)=>el('div',{class:'title'},el('h1',{tip:'Двойной щелчок — скопировать',ondblclick:()=>copyText(text)},text),
  el('span',{class:'caption',ondblclick:edit,tip:edit?'Двойной щелчок — изменить описание':null},note));
function place(...nodes){ $('card').replaceChildren(...nodes.filter(Boolean)); grips(); layBlocks(); }

/* --- Высота блоков: за промежуток между ними можно потянуть ---------------------- */
/* Чертёж занимает остаток, поэтому хранятся высоты подсказки и барабанов и место под ними:
   нижняя линия двигает блоки целиком, не меняя их высоты. */
const blocksOf=()=>{ const own=q=>$('card').querySelector(':scope>'+q); return {free:own('.drawing')??own('.table'),note:own('.note'),dials:own('.console')}; };
const lowest={note:node=>node.querySelector('.plain')?Math.min(5.6*rem(),usual(node)):usual(node),dials:node=>Math.max(13*rem(),(node.querySelector('.stuff')?.offsetHeight??0)+1.4*rem()),free:node=>parseFloat(getComputedStyle(node).minHeight)||0};
/* Высота подсказки по тексту, без растягивания. */
function usual(note){ const sized=note.classList.contains('sized'); note.classList.remove('sized'); const height=note.offsetHeight; note.classList.toggle('sized',sized); return height; }
function setBlock(node,height){ node.classList.toggle('sized',!!height); height?node.style.setProperty('--tall',height+'px'):node.style.removeProperty('--tall'); }
const under=()=>$('card').querySelector(':scope>.grip.under');
const roomUnder=()=>parseFloat(under()?.style.getPropertyValue('--under'))||0;
const setUnder=room=>under()?.style.setProperty('--under',room+'px');
function layBlocks(){
  const {free,note,dials}=blocksOf(), saved=A.start.blocks, card=$('card'); if(!free||!note) return;
  card.classList.toggle('sized',!!(saved.note||saved.dials||saved.under)); setUnder((saved.under||0)*zoom());
  const parts=[['note',note],['dials',dials]].filter(([kind,node])=>node&&saved[kind]);
  for(const [kind,node] of parts) setBlock(node,Math.max(lowest[kind](node),saved[kind]*zoom()));
  /* Окно стало меньше: временно ужать, сохранённые высоты не трогать. */
  const extra=card.scrollHeight-card.clientHeight; if(extra>0) setUnder(Math.max(0,roomUnder()-extra));
  for(const [kind,node] of parts){ const over=card.scrollHeight-card.clientHeight; if(over>0) setBlock(node,Math.max(lowest[kind](node),node.offsetHeight-over)); }
}
function pullBlock(kind,e){
  const grip=e.currentTarget, {free,note,dials}=blocksOf(), y=e.clientY; if(e.button) return;
  e.preventDefault(); hideTip(); $('card').classList.add('sized');
  const at={note:note.offsetHeight,dials:dials?.offsetHeight}, low={note:kind==='note'?lowest.note(note):Math.min(note.offsetHeight,usual(note)),dials:dials&&lowest.dials(dials)}, spare=Math.max(0,free.offsetHeight-lowest.free(free)), room=roomUnder(); let moved=false;
  grip.setPointerCapture(e.pointerId); grip.classList.add('on'); document.body.classList.add('dragrow');
  grip.onpointermove=m=>{
    const up=y-m.clientY; if(!moved&&Math.abs(up)<3) return; moved=true;
    if(kind==='under') return setUnder(clamp(room+up,0,room+spare));
    if(kind==='note') return setBlock(note,clamp(at.note+up,low.note,at.note+spare));
    const tall=clamp(at.dials+up,low.dials,at.dials+spare+Math.max(0,at.note-low.note)), more=tall-at.dials;
    setBlock(dials,tall); if(note.classList.contains('sized')) setBlock(note,Math.max(low.note,Math.min(at.note,at.note-more)));
  };
  grip.onpointerup=grip.onpointercancel=()=>{
    grip.onpointermove=grip.onpointerup=grip.onpointercancel=null; grip.classList.remove('on'); document.body.classList.remove('dragrow');
    if(moved) keepBlocks({under:roomUnder()/zoom(),...(note.classList.contains('sized')&&{note:note.offsetHeight/zoom()}),...(dials?.classList.contains('sized')&&{dials:dials.offsetHeight/zoom()})}); else layBlocks();
  };
}
function keepBlocks(sizes){ Object.assign(A.start.blocks,sizes); api('/size',{blocks:A.start.blocks}); layBlocks(); }
function resetBlocks(){ const {note,dials}=blocksOf(); for(const node of [note,dials]) if(node) setBlock(node,0); keepBlocks({note:0,dials:0,under:0}); card?.refresh?.(); }
function grips(){
  const {free,note,dials}=blocksOf(); if(!free||!note) return;
  const all=[...$('card').children], last=all.indexOf(dials??note);
  for(let i=all.indexOf(free)+1;i<=last+1;i++){
    const kind=i<=all.indexOf(note)?'note':i<=last?'dials':'under';
    all[i-1].after(el('div',{class:kind==='under'?'grip under':'grip',role:'separator','aria-orientation':'horizontal','aria-label':'Высота блоков',onpointerdown:e=>pullBlock(kind,e),ondblclick:resetBlocks}));
  }
}
/* Размер окна сменился: высота подсказки, набранная в прежнем окне, больше не нужна. */
function fitBlocks(){ if(!A.start) return; blocksOf().note?.style.removeProperty('--need'); layBlocks(); }
new ResizeObserver(fitBlocks).observe($('card'));
function insertButton(text='Вставить в сборку'){ return button(text,()=>card.insert(),'primary','box'); }
const openButton=(run,text='Открыть')=>button(text,run,'','open');
document.addEventListener('busy',()=>document.querySelectorAll('#card .actions button,#materials .actions button').forEach(b=>{ if(busy){ b.dataset.was=b.disabled?'1':''; b.disabled=true; }else if('was' in b.dataset){ b.disabled=b.dataset.was==='1'; delete b.dataset.was; } }));

function showCard(){
  const id=state().node; card=null; A.shown=id+mode(); $('card').scrollTop=0;
  if(!id) return emptyCard(MODES[mode()],state().search?.trim()?'По этому запросу ничего не найдено.':mode()==='favorites'?'Отметьте нужные позиции звёздочкой в каталоге.':'Выберите позицию в дереве.');
  const D=A.data, folder=plain(id), rows=D.groups[folder]??[], special=id.startsWith(SPECIAL);
  if(isFamily(id)) return familyCard(id);
  if(isOwn(id)) return ownCard(id);
  if(!special&&rows.some(r=>r.hardware)) return hardwareCard(id,rows.filter(r=>r.hardware));
  if(rows.length) return tableCard(id,special?rows.filter(r=>!r.hardware):rows);
  if(nodes.get(id)?.children.length&&folderRows(id).length) return galleryCard(id);
  if(id in D.planned) return emptyCard(label(id),D.planned[id]+'\n\nМодель не создана');
  if(id===D.defaultSection||id in D.sections) return emptyCard(label(id),'Нажмите правой кнопкой и выберите «Добавить модель».',button('Добавить модель…',()=>configureOwn({parent:id})));
  emptyCard(label(id),nodes.get(id)?.children.length?'Выберите вложенную папку слева':'Добавьте модели и актуализируйте библиотеку');
}
const emptyCard=(title,text,...more)=>{ say(''); place(el('div',{class:'empty'},el('h1',{},title),el('p',{class:'muted'},text),...more)); };

/* --- Винт ------------------------------------------------------------------ */
const allMaterials=()=>new Set(Object.values(A.data.families).flatMap(f=>f.options.map(o=>o[0])));
function materialFields(fam,s,changed){
  const material=el('select'), grade=el('select');
  const show=()=>{
    const shared=s.material&&!allMaterials().has(s.material);
    const names=[...new Set(fam.options.map(o=>o[0]).concat(shared?[s.material]:[]))];
    if(!names.includes(s.material)) s.material=names[0];
    options(material,names,s.material);
    const grades=shared?[A.data.noClass]:fam.options.filter(o=>o[0]===s.material).map(o=>o[1]);
    if(!grades.includes(s.grade)) s.grade=grades[0];
    options(grade,grades,s.grade);
  };
  material.onchange=()=>{ s.material=material.value; show(); changed(); };
  grade.onchange=()=>{ s.grade=grade.value; changed(); };
  const other=button('Материал из общей базы…',()=>sharedDialog(name=>{ s.material=name; show(); changed(); }));
  show();
  return {node:el('div',{class:'stuff'},field('Материал',material),field('Класс прочности / твёрдости',grade),other),show};
}
function familyCard(id){
  const fam=A.data.families[id], s=state(); s.size??=[3,10];
  const byD=d=>fam.rows.find(r=>r.d===d);
  const item=()=>({kind:'family',folder:id,d:s.size[0],l:s.size[1],material:s.material,grade:s.grade});
  const drawing=new Drawing({drag:()=>({kind:'item',exact:true,caption:`${fam.name} М${num(s.size[0])}×${num(s.size[1])}`,item:item()})});
  const note=new Note(), name=new Name(()=>({folder:id,d:s.size[0]})), hole=new HoleBar(id,()=>s.size,(d,l)=>choose(d,wish=l));
  const fields=materialFields(fam,s,()=>update());
  /* Желаемая длина помнится: прокрутка диаметров туда и обратно её не сбивает. */
  let count=0, wish=s.size[1];
  const threads=new Reel('Резьба',v=>'М'+num(v),v=>choose(v,wish)), lengths=new Reel('Длина, мм',num,v=>choose(s.size[0],wish=v));
  async function update(){
    const mine=++count, r=await api('/card',item()); if(mine!==count) return;
    if(r.error) return say(r.text,true);
    if(r.pair&&r.pair[0]!==s.material){ [s.material,s.grade]=r.pair; fields.show(); }
    note.show(r); name.show(r.title); keepTabs();
  }
  function choose(d,l){
    const row=byD(d)??fam.rows.reduce((a,b)=>b.d<a.d?b:a);
    s.size=[row.d,row.lengths.includes(l)?l:near(row.lengths,x=>x,l)];
    threads.show(fam.rows.map(r=>r.d).sort((a,b)=>a-b),s.size[0]); lengths.show(row.lengths,s.size[1]);
    drawing.show({folder:id,d:s.size[0],l:s.size[1]}); hole.paint(); update();
  }
  place(heading(label(id),caption(id),()=>captionDialog(id)),drawing.node,name.node,note.node,el('div',{class:'console'},el('div',{class:'dials'},threads.node,times(),lengths.node),fields.node),hole.node,
    el('div',{class:'actions'},openButton(()=>command('/open',{item:item()})),insertButton()));
  card={item,insert:()=>command('/insert',{item:item()}),redraw:()=>drawing.load(),refresh:update,hole};
  choose(...s.size); hole.read(); say('');
}
/* Та же строка у остальных карточек: место под чертежом одинаковое везде. */
const where=text=>el('div',{class:'hole'},icon('hole'),el('p',{},text));
/* Подсказка размера по выделенному отверстию. КОМПАС спрашиваем, когда к окну вернулись. */
class HoleBar{
  constructor(folder,size,apply){ this.folder=folder; this.size=size; this.apply=apply; this.node=el('div',{class:'hole'}); }
  async read(){
    if(this.reading||busy) return; this.reading=true;
    const r=await api('/hole',{folder:this.folder}); this.reading=false;
    this.found=r.d?r:null; this.paint();
  }
  paint(){
    const r=this.found; this.node.classList.toggle('found',!!r); if(!r) return this.node.replaceChildren(icon('hole'),el('p',{},SEAT(A.data.families[this.folder].point)));
    const same=this.size()[0]===r.d&&this.size()[1]===r.l;
    this.node.replaceChildren(icon('hole'),el('p',{},r.note+(r.seats>1?` · Отверстий: ${r.seats}`:''),r.warning&&el('b',{},r.warning)),
      same?el('span',{class:'fit'},'Размер подходит'):button(`Взять М${num(r.d)}×${num(r.l)}`,()=>this.apply(r.d,r.l),'on'));
  }
}

/* --- Гайки, шайбы, болты, штифты -------------------------------------------- */
function hardwareCard(id,rows){
  const s=state(), last=s.hardware??={}, spec=rows[0].hardware, pin=spec.kind==='pin', table=new Map();
  for(const r of rows){ if(!table.has(r.d)) table.set(r.d,new Map()); table.get(r.d).set(r.length,r); }
  let row; A.material||=A.data.fromModel;
  const item=()=>({kind:'row',folder:id,row:row.key,material:A.material});
  const drawing=new Drawing({drag:()=>({kind:'item',exact:true,caption:row.title,item:item()})}), note=new Note(), name=new Name(()=>({row:row.key}));
  let wish=null; const sizes=new Reel(['nut','locknut','bolt'].includes(spec.kind)?'Резьба':pin?'Диаметр':'Под резьбу',v=>(pin?'Ø':'М')+num(v),v=>choose(v,wish??row.length));
  const lengths=new Reel('Длина, мм',num,v=>choose(row.d,wish=v)), x=times(), material=el('select');
  const materials=()=>options(material,[...new Set([A.data.fromModel,A.material])],A.material);
  material.onchange=()=>{ A.material=material.value; };
  async function update(){ const mine=row, r=await api('/card',{row:row.key}); if(mine!==row||r.error) return; note.show(r); name.show(r.title); keepTabs(); }
  function choose(d,l){
    const available=table.get(d)??table.get(Math.min(...table.keys())), all=[...available.keys()].filter(x=>x!=null).sort((a,b)=>a-b);
    row=available.get(l)??available.get(all.length?l==null?all[0]:near(all,x=>x,l):null)??[...available.values()][0];
    last[id]=[row.d,row.length]; sizes.show([...table.keys()].sort((a,b)=>a-b),row.d);
    lengths.node.hidden=x.hidden=!all.length; if(all.length) lengths.show(all,row.length);
    drawing.show({row:row.key}); update();
  }
  materials();
  place(heading(label(id),[caption(id),spec.material+(spec.kind==='bolt'?' · 70':'')].filter(Boolean).join(' · '),()=>captionDialog(id)),drawing.node,name.node,note.node,
    el('div',{class:'console'},el('div',{class:'dials'},sizes.node,x,lengths.node),el('div',{class:'stuff'},field('Материал',material),button('Материал из общей базы…',()=>sharedDialog(name=>{ A.material=name; materials(); })))),where('Место вставки укажете щелчком в КОМПАСе'),
    el('div',{class:'actions'},openButton(()=>command('/open',{item:item()})),insertButton()));
  card={item,insert:()=>command('/insert',{item:item()}),redraw:()=>drawing.load(),refresh:update};
  choose(...(last[id]??[])); say('Выберите номинал. Размеры на рисунке — в миллиметрах.');
}

/* --- Таблица обычных моделей -------------------------------------------------- */
function tableCard(id,rows){
  const s=state(); s.sort??=['d',false]; s.query??='';
  let shown=[], row=null;
  const body=el('tbody'), head=el('tr'), box=el('div',{class:'table',tabindex:0}), note=new Note(), details=el('p',{class:'muted text',style:'white-space:pre-line'});
  box.append(el('table',{},el('thead',{},head),body));
  const search=el('input',{type:'search',value:s.query,placeholder:'Поиск по размеру, исполнению и файлу','aria-label':'Поиск в таблице',oninput(){ s.query=search.value; fill(); }});
  const item=()=>({kind:'row',folder:id,row:row.key});
  const open=()=>row&&command('/open',{item:item()});
  async function choose(next,see){
    row=next; for(const tr of body.children) tr.className=tr.of===row?'sel':'';
    if(see) [...body.children].find(tr=>tr.of===row)?.scrollIntoView({block:'nearest'});
    card.item=row&&item; details.textContent=row?`${row.file}\n${row.title}`:'Совпадений нет';
    if(!row) return note.show({}); const r=await api('/card',{row:row.key}); if(row===next&&!r.error) note.show(r);
  }
  function fill(){
    const [key,down]=s.sort, word=norm(s.query), keys={d:r=>[r.d||0,r.length||0,r.name.toLowerCase()],length:r=>[r.length||0,r.d||0,r.name.toLowerCase()],name:r=>[r.name.toLowerCase(),r.d||0,r.length||0]}[key]??(r=>[r.d||0]);
    head.replaceChildren(...Object.entries({d:'Диаметр',length:'Длина',name:'Исполнение'}).map(([k,text])=>el('th',{'aria-sort':k===key?(down?'descending':'ascending'):null},
      button(text+(k===key?(down?' ▼':' ▲'):''),()=>{ s.sort=[k,k===key&&!down]; fill(); }))));
    shown=rows.filter(r=>norm([r.nominal,r.name,r.file].join(' ')).includes(word)).sort((a,b)=>{ const x=keys(a),y=keys(b); for(let i=0;i<x.length;i++) if(x[i]!==y[i]) return (x[i]<y[i]?-1:1)*(down?-1:1); return 0; });
    body.replaceChildren(...shown.map(r=>{ const tr=el('tr',{onclick:()=>choose(r),ondblclick:open},el('td',{},r.nominal.split('×')[0]),el('td',{},num(r.length)),el('td',{},r.name)); tr.of=r; return tr; }));
    choose(shown.includes(row)?row:shown[0]??null,true); say(`Показано ${shown.length} из ${rows.length} · Выберите исполнение в таблице`); keepTabs();
  }
  box.onkeydown=e=>{ const step={ArrowDown:1,ArrowUp:-1}[e.key]; if(!step||!shown.length) return; e.preventDefault(); choose(shown[clamp(shown.indexOf(row)+step,0,shown.length-1)],true); };
  place(heading(label(id),''),el('div',{class:'search'},icon('search'),search),box,details,note.node,el('div',{class:'actions'},openButton(open),insertButton()));
  card={insert:()=>row&&command('/insert',{item:item()}),refresh:()=>choose(row)};
  fill();
}

/* --- Своя модель --------------------------------------------------------------- */
const formatted=v=>String(v).replace(/\.0$/,'').replace('.',',');
const parse=v=>typeof v==='number'?v:parseFloat(String(v).replace(',','.'));
A.executions={};
function ownViews(key){ const saved=A.start.views[key], all=[...A.start.viewNames,...A.start.sectionNames]; return saved?.length===2&&saved.every(v=>all.includes(v))?[...saved]:[...A.start.viewDefault]; }
/* Рисунок своей модели: сначала готовый, и только если его нет — КОМПАС строит виды. */
class OwnDrawing extends Drawing{
  async load(){
    const count=++this.count; if(!this.request||!this.node.clientWidth) return;
    let r=await api('/own/previews',{...this.request,...this.size()}); if(count!==this.count) return;
    if(r.error||r.svg==null){
      if(!this.node.querySelector('svg')) this.node.replaceChildren(el('p',{},'КОМПАС строит виды…'));
      await new Promise(done=>setTimeout(done,this.pause??0)); if(count!==this.count||!this.node.isConnected) return;
      r=await api(this.request.row?'/row/preview':'/own/preview',{...this.request,...this.size()}); if(count!==this.count) return;
    }
    if(r.error||r.svg==null){ this.node.replaceChildren(el('p',{},this.failed??`Предпросмотр недоступен. ${r.text??''}`)); this.on?.('Масса —'); return; }
    this.node.innerHTML=r.svg; this.on?.(r.mass);
  }
}
function ownCard(id){
  const key=ownKey(id), config=A.data.own[key], s=state(), saved=A.executions[key]??{};
  const note=new Note('Редактировать описание',()=>descriptionDialog(key,config.description)); note.show({note:config.description});
  const gear=iconButton('settings',config.linked?'Настроить переменные':'Привязать модель',()=>configureOwn({key,parent:config.parent,execution:index}),'quiet');
  const top=el('div',{class:'title'},el('h1',{ondblclick:()=>copyText(label(id)),tip:'Двойной щелчок — скопировать'},label(id)),el('span',{class:'caption',ondblclick:()=>captionDialog(id),tip:'Двойной щелчок — изменить описание'},caption(id)),gear);
  let index=saved.index??Math.max(0,config.executions.indexOf(s.execution)), parameterized=saved.parameterized??!!s.parameterized;
  if(!config.linked){ say(''); return place(top,note.node,el('p',{class:'muted'},'Файл модели не привязан. Нажмите правой кнопкой на модель и выберите «Привязать модель».'),el('div',{},button('Привязать модель…',()=>configureOwn({key,parent:config.parent}),'primary'))); }
  if(index>=config.executions.length) index=0;
  const sets=()=>config.parameterSets?.[index]??null;
  if(!sets()?.fields?.length) parameterized=false;
  const active=()=>config.executions.length&&!parameterized?{fields:[],sizes:[]}:config.executions.length?{assemblyName:config.assemblyName,...sets()}:config;
  let values=s.ownNode===id&&Array.isArray(s.own)?s.own.map(parse):[];
  const drawing=new OwnDrawing({drag:()=>({kind:'item',exact:true,caption:label(id),item:item()})}), name=new Name(), strips=el('div',{class:'dials'});
  drawing.on=text=>note.show({note:config.description,mass:text});
  drawing.node.addEventListener('contextmenu',e=>{
    e.preventDefault(); const r=drawing.node.getBoundingClientRect(), side=+(e.clientX>=r.left+r.width/2), names=ownViews(key);
    const items=list=>list.map(v=>({text:v,mark:v===names[side],run(){ names[side]=v; A.start.views[key]=names; api('/own/views',{key,views:names}); show(); }}));
    menu(e.clientX,e.clientY,[...items(A.start.viewNames),null,...items(A.start.sectionNames)]);
  });
  drawing.node.dataset.tip='Правая кнопка — выбрать ракурс или сечение';
  const item=()=>({kind:'own',key,execution:index,parameterized,values:active().fields.map((_,i)=>values[i])});
  const parts=(active().fields??[]).map((_,i)=>new Reel('',formatted,v=>{ values[i]=v; show(); }));
  const execution=el('select'), check=el('input',{type:'checkbox',checked:parameterized});
  options(execution,config.executions,config.executions[index]);
  const keep=()=>{ A.executions[key]={index,parameterized}; ownCard(id); };
  execution.onchange=()=>{ index=execution.selectedIndex; if(!sets()?.fields?.length) parameterized=false; keep(); };
  check.onchange=()=>{ if(check.checked&&!sets()?.fields?.length){ check.checked=false; return configureOwn({key,parent:config.parent,execution:index}); } parameterized=check.checked; keep(); };
  function show(){
    const c=active();
    parts.forEach((part,i)=>{
      const list=[...new Set(c.sizes.filter(row=>row.slice(0,i).every((v,j)=>v===values[j])).map(row=>row[i]))].sort((a,b)=>a-b);
      if(!list.includes(values[i])) values[i]=list[0];
      part.legend.textContent=part.legend.dataset.tip=c.fields[i].label; part.view.setAttribute('aria-label',c.fields[i].label); part.show(list,values[i]);
    });
    values.length=c.fields.length;
    const suffix=values.map(formatted).join(' × ');
    name.show(config.executions.length&&!parameterized?config.executions[index]:(c.assemblyName||config.name+' {размер}').replaceAll('{размер}',suffix).trim());
    Object.assign(s,{own:values.map(formatted),ownNode:id,execution:config.executions[index]??'',parameterized}); keepTabs();
    drawing.on('Масса …'); drawing.pause=250; drawing.show({item:item(),views:ownViews(key)});
  }
  strips.classList.toggle('many',parts.length>3); strips.append(...parts.map(p=>p.node));
  if(!active().fields.length) strips.append(el('p',{class:'muted'},config.executions.length?'Готовое исполнение. Включите «Параметризацию», чтобы менять размеры.':'Модель вставляется в исходном размере.'));
  place(top,drawing.node,name.node,note.node,el('div',{class:'console'},strips,config.executions.length?el('div',{class:'stuff'},field('Исполнение',execution),el('label',{class:'check'},check,'Параметризация')):null),where('Место вставки укажете щелчком в КОМПАСе'),
    el('div',{class:'actions'},openButton(()=>command('/open',{item:item()}),'Открыть оригинал'),insertButton()));
  card={item,insert:()=>command('/insert',{item:item()}),redraw:()=>drawing.load(),refresh:show,model:key};
  show(); say('');
}

/* --- Папка: карточки с рисунками -------------------------------------------------- */
function folderRows(id){ const D=A.data; return ranked(id,nodes.get(id).children).flatMap(k=>[...(isFamily(k)||isOwn(k)||D.groups[plain(k)]?.length&&!k.startsWith(SPECIAL)||planned(k)?[k]:[]),...folderRows(k)]); }
const near=(list,value,goal)=>list.reduce((a,b)=>Math.abs(value(b)-goal)<Math.abs(value(a)-goal)?b:a);
function galleryCard(id){
  const D=A.data, drawings=[];
  /* Рисунок появляется, когда карточка попала на экран: большие папки открываются сразу. */
  const seen=new IntersectionObserver(list=>{ for(const x of list) if(x.isIntersecting){ seen.unobserve(x.target); x.target.start(); } },{root:$('card'),rootMargin:'200px'});
  const tiles=folderRows(id).map(k=>{
    let picture, request; const rows=D.groups[plain(k)]??[], hardware=rows.filter(r=>r.hardware);
    if(isFamily(k)){ const row=near(D.families[k].rows,r=>r.d,5); picture=new Drawing(); request={folder:k,d:row.d,l:near(row.lengths,x=>x,12),mini:true}; }
    else if(hardware.length){ picture=new Drawing(); request={row:near(hardware,r=>Math.abs(r.d-5)*1e4+Math.abs((r.length||12)-12),0).key,mini:true}; }
    else{
      picture=new OwnDrawing(); picture.failed='Открыть модель · предпросмотр недоступен'; const model=rows.find(r=>r.file.toLowerCase().endsWith('.m3d'));
      if(isOwn(k)&&D.own[ownKey(k)].linked){ const c=D.own[ownKey(k)]; request={item:{kind:'own',key:ownKey(k),execution:0,values:c.executions.length?[]:c.sizes[0]??[]},views:ownViews(ownKey(k)),mini:true}; }
      else if(model) request={row:model.key,mini:true};
    }
    picture.node.className='picture'; drawings.push(picture);
    const tile=el('button',{type:'button',class:'tile',onclick:()=>{ state().node=k; reveal(k); paintTree(); tree.see(k); drawTabs(); showCard(); tree.box.focus(); }},picture.node,
      el('span',{class:'caption'},el('span',{},label(k)),el('span',{},caption(k))));
    tile.oncontextmenu=e=>{ e.preventDefault(); treeMenu(k,e.clientX,e.clientY); };
    draggable(tile,()=>dragItem(k));
    tile.start=()=>request?picture.show(request):picture.message(k in D.planned?'Модель не создана':isOwn(k)?'Модель не привязана':'Открыть список моделей');
    return tile;
  });
  place(heading(label(id),''),el('div',{class:'gallery'},tiles)); tiles.forEach(t=>seen.observe(t)); say('');
  card={redraw:()=>drawings.forEach(p=>p.load())};
}
