'use strict';
/* Окна поверх страницы. */
const decimal=text=>{ const v=parseFloat(String(text).trim().replace(',','.')); return Number.isFinite(v)?v:null; };

/* --- Выбор из списка ------------------------------------------------------- */
function listDialog(title,ok,filter,accept,extra){
  const input=el('input',{type:'search',placeholder:'Поиск','aria-label':'Поиск',spellcheck:false,autocomplete:'off'}), list=el('div',{class:'pick-list',role:'listbox',tabindex:0}), info=el('p',{class:'muted'});
  let found=[], at=0, turn=0;
  const paint=()=>{ [...list.children].forEach((x,i)=>{ x.className=i===at?'sel':''; x.setAttribute('aria-selected',i===at); }); list.children[at]?.scrollIntoView({block:'nearest'}); box.confirm.disabled=!found.length; };
  const fill=async()=>{ const mine=++turn, r=await filter(input.value); if(mine!==turn) return; found=r.rows; at=0; info.textContent=r.text; list.replaceChildren(...found.map((x,i)=>el('div',{role:'option',onclick:()=>{ at=i; paint(); },ondblclick:()=>box.run()},x.text))); paint(); };
  const box=dialog(title,[input,list,extra?.(fill),info],{ok,width:'64rem',accept:()=>found[at]?accept(found[at].value):false});
  input.oninput=later(80,fill);
  box.addEventListener('keydown',e=>{ const step={ArrowDown:1,ArrowUp:-1,PageDown:8,PageUp:-8}[e.key]; if(!step) return; e.preventDefault(); at=clamp(at+step,0,Math.max(0,found.length-1)); paint(); });
  input.focus(); fill(); return box;
}
function sharedDialog(choose){
  const only=el('input',{type:'checkbox'});
  return listDialog('Материалы общей базы','Выбрать',async query=>{ const r=await api('/materials/choices',{query,only:only.checked}); if(r.error) return {rows:[],text:r.text};
    return {rows:r.names.map(x=>({text:x,value:x})),text:`Найдено ${r.total}`+(r.total>r.names.length?'. Уточните поиск, если нужного материала нет в списке.':'')}; },choose,
    fill=>{ only.onchange=fill; return el('label',{class:'check'},only,'Только избранное'); });
}

/* --- Подписи --------------------------------------------------------------- */
async function captionDialog(id){
  const r=await api('/caption/open',{item:id}); if(r.error) return say(r.text,true);
  const input=el('input',{value:r.value}), box=dialog('Описание стандарта',[field(label(id),input),el('p',{class:'muted'},'Для всех размеров и пользователей общей базы')],
    {width:'48rem',left:button('По умолчанию',()=>{ input.value=r.default; input.focus(); }),async accept(){ const x=await api('/caption/save',{item:id,value:input.value,default:r.default,expected:r.expected}); if(x.error) return x; await reload(); }});
  input.select(); return box;
}
async function nameDialog(target){
  const r=await api('/name/open',target); if(r.error) return say(r.text,true);
  const input=el('input',{value:r.value,spellcheck:false}), box=dialog('Название в КОМПАСе',[input,el('p',{class:'muted'},'Подставляются {диаметр}, {длина}, {материал}. Название действует для всех размеров стандарта.')],
    {width:'56rem',left:button('Исходное',()=>{ input.value=r.default; input.focus(); }),async accept(){ const x=await api('/name/save',{...target,value:input.value}); if(x.error) return x; await reload(); }});
  input.focus(); return box;
}
function descriptionDialog(key,text){
  const area=el('textarea',{rows:8,value:text??''});
  const box=dialog('Описание модели',area,{width:'56rem',async accept(){ const r=await api('/own/describe',{key,text:area.value}); if(r.error) return r; await reload(); }});
  box.addEventListener('keydown',e=>{ if(e.key==='Enter'&&e.ctrlKey) box.run(); }); area.focus();
}
function colorDialog(title,value,accept){
  const chip=el('input',{type:'color',value}), code=el('input',{value,spellcheck:false});
  chip.oninput=()=>{ code.value=chip.value; }; code.oninput=()=>{ if(/^#[0-9a-f]{6}$/i.test(code.value)) chip.value=code.value; };
  dialog(title,el('div',{class:'swatches'},chip,code),{ok:'Выбрать',width:'34rem',accept(){ const c=code.value.trim(); if(!/^#[0-9a-f]{6}$/i.test(c)) return {error:true,text:'Введите код в формате #RRGGBB.'}; accept(c.toLowerCase()); }});
  code.select();
}

/* --- Редактировать компонент ------------------------------------------------ */
async function componentsDialog(key){
  if(!key) return;
  const r=await api('/components',{key}); if(r.error) return say(r.text,true);
  let current=null, shown=[], changed=false;
  const chosen=r.rows.find(x=>x.group===r.chosen), search=el('input',{type:'search',placeholder:'Поиск','aria-label':'Поиск'}), only=el('input',{type:'checkbox',checked:!!chosen}), body=el('tbody'), title=el('p',{style:'font-weight:650'}), area=el('textarea',{rows:3,'aria-label':'Текст под рисунком'});
  const table=el('div',{class:'table',tabindex:0,style:'height:32rem;flex:none'},el('table',{},el('thead',{},el('tr',{},['Название в КОМПАСе','Диаметр','Текст под рисунком'].map(x=>el('th',{style:'padding:.7rem 1.2rem'},x)))),body));
  const named=x=>x.size==='—'?x.name:x.name.replaceAll('{диаметр}',x.size.slice(1).replace('.',','));
  const dirty=()=>current&&area.value.trim()!==current.text;
  async function save(){
    if(!dirty()) return true;
    const x=await api('/components/save',{keys:current.keys,text:area.value,version:r.version}); if(x.error){ box.wrong.textContent=x.text; return false; }
    r.version=x.version; current.text=area.value.trim(); changed=true; title.textContent=`${x.text} · ${current.size}`; const row=[...body.children].find(tr=>tr.of===current); if(row) row.lastChild.textContent=current.text; return true;
  }
  const leave=async()=>!dirty()||(await ask('Подсказки','Сохранить изменённый текст?','Сохранить','Не сохранять')?save():true);
  async function choose(x){
    if(x===current) return; if(!await leave()) return; box.wrong.textContent='';
    current=x; for(const tr of body.children) tr.className=tr.of===x?'sel':''; area.disabled=!x; area.value=x?.text??''; title.textContent=x?`${named(x)} · ${x.size}`:'Нет совпадений';
  }
  function rename(x){
    const same=r.rows.filter(y=>y.series===x.series), all=el('input',{type:'checkbox',checked:same.length>1}), input=el('input',{value:x.name,spellcheck:false});
    dialog('Название в КОМПАСе',[input,same.length>1&&el('label',{class:'check'},all,'Для всех диаметров стандарта'),el('p',{class:'muted'},`Сохраните ${x.size} или используйте {диаметр}, {длина}, {размер}, {материал}. Пустое поле возвращает исходное название.`)],{width:'60rem',async accept(){
      const groups=all.checked&&same.length>1?same:[x], y=await api('/components/rename',{groups:groups.map(g=>g.group),value:input.value,size:x.size}); if(y.error) return y;
      changed=true; for(const g of r.rows) g.name=y.names[g.group]??g.default; fill(); title.textContent=y.text; }});
    input.select();
  }
  function fill(){
    const word=norm(search.value); shown=r.rows.filter(x=>(!only.checked||x.series===chosen?.series)&&norm([named(x),x.size,x.text].join(' ')).includes(word));
    body.replaceChildren(...shown.map(x=>{ const tr=el('tr',{class:x===current?'sel':'',onclick:()=>choose(x)},el('td',{ondblclick:()=>rename(x)},named(x)),el('td',{},x.size),el('td',{},x.text)); tr.of=x; return tr; }));
    const next=shown.includes(current)?current:shown.includes(chosen)?chosen:shown[0]??null; choose(next); [...body.children].find(tr=>tr.of===next)?.scrollIntoView({block:'nearest'});
  }
  const box=dialog('Редактировать компонент',[el('div',{class:'fields',style:'align-items:center'},search,chosen&&el('label',{class:'check'},only,'Только выбранный стандарт')),table,title,area,el('p',{class:'muted'},'Двойной щелчок по названию — изменить название. Ctrl+S — сохранить текст.')],
    {cancel:'Закрыть',width:'92rem',enter:false,closing:leave,async accept(){ await save(); return false; }});
  box.closed=()=>{ if(changed) reload(); };
  box.addEventListener('keydown',e=>{ if(e.ctrlKey&&e.code==='KeyS'){ e.preventDefault(); save(); } });
  search.oninput=fill; only.onchange=fill; fill(); area.focus();
}

/* --- Настройки вставки из папки ----------------------------------------------- */
async function placementDialog(id){
  const r=await api('/placement',{item:id}); if(r.error) return say(r.text,true);
  const inherit='Из родительской папки', keep='Оставить как в КОМПАСе', inputs={}, list='l'+(++radioGroup);
  const make=(key,caption,values,free)=>{
    const now=key in r.current?r.current[key]??keep:inherit, all=[inherit,keep,...values]; let control;
    if(free){ control=el('input',{value:now,list:list+key}); control.setAttribute('list',list+key); control.onfocus=()=>control.select(); }
    else control=options(el('select'),[...new Set([...all,now])],now);
    inputs[key]=control;
    return el('div',{},field(caption,control),free&&el('datalist',{id:list+key},all.map(v=>el('option',{value:v}))),r.parents[key]&&el('p',{class:'muted'},'У родительской папки — '+r.parents[key]));
  };
  dialog('Настройки вставки из папки',[el('p',{style:'font-weight:650'},label(id)),make('section','Раздел спецификации',r.sections,true),make('layer','Слой 3D',r.layers,true),make('color_mode','Цвет · способ задания',[r.byLayer]),
    el('p',{class:'muted'},'Новый слой можно ввести по имени. КОМПАС создаст его при вставке.')],{width:'50rem',async accept(){
    const settings={}; for(const [key,x] of Object.entries(inputs)){ const v=x.value.trim(); if(v&&v!==inherit) settings[key]=v===keep?null:v; }
    const x=await api('/placement/save',{item:id,settings,expected:r.current}); if(x.error) return x; say(x.text);
  }});
}

/* --- Свои модели ---------------------------------------------------------------- */
async function configureOwn({key,parent,source,refresh,execution}){
  if(!source&&!(key&&A.data.own[key]?.linked)){ source=(await api('/own/pick')).path; if(!source) return; }
  const r=await command('/own/inspect',{key,parent,source,refresh,execution},'КОМПАС читает переменные модели…');
  if(r.error||!r.mode) return;
  say('');
  if(r.mode==='executions') return executionsDialog(r);
  ownForm(r);
}
async function savedOwn(r,answer,execution){
  const key=ownKey(answer.item); if(answer.parameterized) A.executions[key]={index:execution??0,parameterized:true};
  await reload(answer.item); say(answer.text);
}
async function executionsDialog(r){
  if(r.changed&&!await ask('Изменились исполнения','Список изменился. Сбросить привязки переменных для этой модели?','Сбросить','Отмена')) return;
  const input=el('input',{value:r.name});
  dialog('Исполнения КОМПАСа',field(`Найдено исполнений: ${r.count}. Название в каталоге`,input),{width:'46rem',async accept(){
    const x=await api('/own/save',{token:r.token,key:r.key,parent:r.parent,source:r.source,name:input.value}); if(x.error) return x; await savedOwn(r,x); }});
  input.select();
}
function ownForm(r){
  const NONE='—', c=r.config, names=Object.keys(r.variables).sort((a,b)=>byName(a.toLowerCase(),b.toLowerCase())), titles={L:'Длина, мм',D:'Диаметр, мм',d:'Резьба, мм'};
  let fields=c?.fields??[], sizes=c?.sizes??[]; const saved={};
  const column=i=>[...new Set(sizes.map(row=>row[i]))].sort((a,b)=>a-b);
  fields.forEach((f,i)=>{ saved[f.variable]=[f.label,column(i).map(formatted).join(' ')]; });
  if(c?.base&&!fields.length){ fields=[['h','Толщина, мм'],['d','Внутр. Ø, мм'],['D','Наруж. Ø, мм']].filter(([n])=>n in r.variables).map(([variable,label])=>({variable,label})); sizes=[fields.map(f=>r.variables[f.variable])]; }
  const start=v=>v===NONE?['','']:saved[v]??[titles[v]??v,v in r.variables?formatted(r.variables[v]):''];
  /* Строк столько, сколько нужно, но не больше MOST: на карточке каждая переменная — свой барабан. */
  const MOST=8, grid=el('div',{class:'vars'},['Переменная','Подпись в клиенте','Допустимые значения'].map(x=>el('span',{},x))), lines=[];
  function addLine(guess=''){
    const i=lines.length, variable=fields[i]?.variable??(!c&&guess in r.variables?guess:NONE); let [text,list]=start(variable); if(fields[i]&&!(variable in saved)) text=fields[i].label;
    const select=options(el('select',{'aria-label':'Переменная'}),[NONE,...names],variable), title=el('input',{value:text,'aria-label':'Подпись'}), values=el('input',{value:list,'aria-label':'Допустимые значения'}); let old=variable;
    select.onchange=()=>{ if(paired.checked) backups[key()]=area.value; if(old!==NONE) saved[old]=[title.value,values.value]; old=select.value; [title.value,values.value]=start(old); const back=backups[key()]; paired.checked=back!==undefined; area.value=back??''; update(); };
    values.oninput=()=>update(); lines.push({select,title,values}); grid.append(select,title,values); return select;
  }
  ['d','L','',...fields.slice(3)].forEach((guess,i)=>addLine(i<3?guess:''));
  const more=button('Добавить переменную',()=>{ const select=addLine(); update(); select.focus(); },'quiet','plus');
  const used=()=>lines.filter(x=>x.select.value!==NONE), key=()=>lines.map(x=>x.select.value).filter(x=>x!==NONE).join('|'), backups={};
  const list=text=>text.replaceAll(';',' ').split(/\s+/).filter(Boolean).map(decimal);
  /* Сочетания: «3: 10 12 16» — первое значение и допустимые вторые. */
  const pairsText=rows=>{ const m=new Map(); for(const [a,b] of rows) m.set(a,[...(m.get(a)??[]),formatted(b)]); return [...m].map(([a,b])=>`${formatted(a)}: ${b.join(' ')}`).join('\n'); };
  const pairsOf=text=>{ const rows=[]; for(const line of text.split('\n')){ const [a,b]=line.split(':'); if(!line.trim()) continue; if(b===undefined) return null; for(const x of list(b)) rows.push([decimal(a),x]); } return rows.length&&rows.every(x=>x.every(y=>y!=null))?rows:null; };
  const complete=fields.length===2&&sizes.length!==column(0).length*column(1).length;
  const paired=el('input',{type:'checkbox',checked:complete}), area=el('textarea',{rows:4,value:complete?pairsText(sizes):'','aria-label':'Сочетания размеров'}), hint=el('p',{class:'muted'});
  const spread=()=>{ const rows=pairsOf(area.value); if(rows) used().forEach((x,i)=>{ x.values.value=[...new Set(rows.map(row=>row[i]))].sort((a,b)=>a-b).map(formatted).join(' '); }); };
  area.oninput=spread;
  paired.onchange=()=>{ const u=used();
    if(paired.checked&&!area.value.trim()){ const [a,b]=u.map(x=>[...new Set(list(x.values.value))].sort((p,q)=>p-q)); if(a.length&&b.length&&![...a,...b].includes(null)) area.value=pairsText(a.flatMap(x=>b.map(y=>[x,y]))); }
    else if(!paired.checked){ spread(); area.value=''; } update(); };
  function update(){
    more.hidden=lines.length>=Math.min(MOST,names.length);
    const u=used(), two=u.length===2; paired.disabled=!two; const strict=two&&paired.checked; area.hidden=!strict;
    for(const x of lines){ const on=x.select.value!==NONE; x.title.disabled=!on; x.values.disabled=!on; x.values.readOnly=strict; }
    if(strict) hint.textContent=`Слева ${u[0].select.value}, справа значения ${u[1].select.value}. Снимите галочку для независимых списков.`;
    else if(!u.length) hint.textContent='Модель будет доступна в исходном размере.';
    else{ const counts=u.map(x=>list(x.values.value)), good=counts.every(x=>x.length&&!x.includes(null)); hint.textContent='Числа через пробел, например 11,5 15 20 25 30.'+(good?` Исполнений: ${counts.reduce((n,x)=>n*new Set(x).size,1)}`:''); }
  }
  const name=el('input',{value:c?.name??r.name}), material=options(el('select'),r.materials,c?.material??r.materials[0]), assembly=el('input',{value:c?.assemblyName??''});
  dialog(r.title,[field('Название в каталоге',name),grid,el('div',{},more),
    el('label',{class:'check'},paired,'Только заданные сочетания'),area,hint,el('div',{class:'fields'},field('Материал и класс',material),field('Название в КОМПАСе',assembly)),
    el('p',{class:'muted'},'Если название пустое, берётся название в каталоге. Можно добавить {размер}.')],{width:'72rem',enter:false,
    left:button('Как подготовить модель',async()=>{ if(c?.base) return inform('Параметризация','Выберите до восьми независимых числовых переменных выбранного исполнения. Введите значения через пробел. Для возврата к готовому исполнению снимите галочку на карточке.'); const x=await api('/own/help'); if(x.alert) inform('Как подготовить модель',x.alert); }),
    async accept(){ const x=await api('/own/save',{token:r.token,key:r.key,parent:r.parent,source:r.source,name:name.value,assemblyName:assembly.value,material:material.value,paired:paired.checked,pairs:area.value,
      fields:used().map(u=>({variable:u.select.value,label:u.title.value,values:u.values.value}))}); if(x.error) return x; await savedOwn(r,x,r.execution); }});
  update();
}
