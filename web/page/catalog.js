'use strict';
/* Каталог: вкладки, дерево, поиск, порядок и цвета. Состояние вкладок хранится в прежнем виде. */
const SPECIAL=':additional', OWN='user:standard:', MODES={catalog:'Каталог',pick:'Подбор',favorites:'Избранное'}, MAX_TABS=5;
const A={data:null,start:null,tabs:[],active:0,next:1,material:'',page:'fasteners',hole:null};
let tree, searching=null;
const tab=()=>A.tabs.find(x=>x.key===A.active), mode=()=>tab().mode, state=(t=tab())=>t.states[t.mode]??=({});
const isFamily=id=>id in A.data.families, isOwn=id=>!!id&&id.startsWith(OWN), ownKey=id=>id.slice(OWN.length);
const plain=id=>id.startsWith(SPECIAL)?id.slice(SPECIAL.length):id;
const norm=text=>text.toLowerCase().replace(/[мх×,]/g,c=>({'м':'m','х':'x','×':'x',',':'.'}[c])).replace(/\s+/g,'');
const byName=(a,b)=>a<b?-1:a>b?1:0;

/* --- Полное дерево ------------------------------------------------------ */
let nodes=new Map(), full=new Map();
function build(only){
  /* only — подходящие под фильтры подбора {folder:…}; без него весь каталог. */
  const D=A.data, result=new Map([['',{id:'',children:[]}]]);
  const add=(id,parent,label)=>{ if(result.has(id)||!result.has(parent)) return; result.set(id,{id,parent,label,children:[]}); result.get(parent).children.push(id); };
  const families=Object.keys(D.families).filter(k=>!only||k in only);
  const paths=new Set([...families.map(k=>D.families[k].folder),...(only?Object.keys(only):[...Object.keys(D.groups),...Object.keys(D.planned),'Винты','Гайки','Шайбы','Штифты'])]);
  for(const path of [...paths]) for(let p=path;p.includes('/');){ p=p.slice(0,p.lastIndexOf('/')); paths.add(p); }
  paths.delete('');
  const depth=p=>p.split('/').length;
  for(const path of [...paths].sort((a,b)=>depth(a)-depth(b)||byName(a.toLowerCase(),b.toLowerCase()))){
    if(isFamily(path)) continue;
    const cut=path.lastIndexOf('/');
    add(path,cut<0?'':path.slice(0,cut),path==='.'?'Без папки':path.slice(cut+1));
  }
  for(const key of families){
    add(key,D.families[key].folder,D.families[key].name);
    if(!only&&!D.families[key].copy&&D.groups[key]?.length) add(SPECIAL+key,key,'Другие модели');
  }
  if(!only){
    for(const [key,rows] of Object.entries(D.groups))
      if(!isFamily(key)&&rows.some(r=>r.hardware)&&rows.some(r=>!r.hardware)) add(SPECIAL+key,key,'Другие модели');
    add(D.defaultSection,'','Свои модели');
    const waiting=new Map(Object.entries(D.sections).filter(([,row])=>!row.archived));
    for(let moved=true;moved&&waiting.size;){
      moved=false;
      for(const [key,row] of [...waiting]) if(!row.parent||result.has(row.parent)){ add(key,row.parent||'',row.name); waiting.delete(key); moved=true; }
    }
    for(const [key,config] of Object.entries(D.own)) add(OWN+key,config.parent,config.name);
  }
  const drop=id=>{ const n=result.get(id); if(!n) return; [...n.children].forEach(drop); const up=result.get(n.parent); up.children.splice(up.children.indexOf(id),1); result.delete(id); };
  Object.keys(D.hidden).forEach(drop);
  return result;
}
const ranked=(parent,list)=>{ const order=A.data.tree.orders[parent]??[], rank=new Map(order.map((k,i)=>[k,i])); return [...list].sort((a,b)=>(rank.get(a)??1e6)-(rank.get(b)??1e6)); };
const label=id=>A.data.tree.labels[id]||nodes.get(id)?.label||full.get(id)?.label||plain(id).split('/').pop();
const planned=id=>id in A.data.planned&&!isFamily(id)&&!A.data.groups[id]?.length;
const caption=id=>A.data.captions[id]??'';
function trail(id,map=full){ const names=[]; for(let n=map.get(id);n&&n.id;n=map.get(n.parent)) names.unshift(label(n.id)); return names; }
function prune(map,keep){
  const visit=id=>{ const n=map.get(id); if(id&&keep(n)) return true; n.children=n.children.filter(visit); if(!n.children.length&&id){ map.delete(id); return false; } return true; };
  visit('');
}
function searchFilter(map,words){
  prune(map,n=>{
    const own=isOwn(n.id)?norm(A.data.own[ownKey(n.id)]?.description??''):'';
    const text=norm([label(n.id)+(planned(n.id)?' · в плане':''),n.id,A.data.original[n.id]??'',caption(n.id)].join(' '));
    return words.every(w=>text.includes(w))||[...(A.data.search[n.id]??[]),own].some(r=>words.every(w=>r.includes(w)||text.includes(w)));
  });
}

/* --- Цвета --------------------------------------------------------------- */
const dark=()=>document.documentElement.classList.contains('dark');
const shade=color=>A.data.presets[color]?.[dark()?1:0]??color;
function ink(color){
  const [r,g,b]=[1,3,5].map(i=>parseInt(color.slice(i,i+2),16)/255).map(n=>n<=.04045?n/12.92:((n+.055)/1.055)**2.4);
  return .2126*r+.7152*g+.0722*b>.179?'#000':'#fff';
}
function rowColor(id){
  for(let n=nodes.get(id);n&&n.id;n=nodes.get(n.parent)){ const c=A.data.tree.colors[n.id]; if(c) return shade(c); if(!A.data.inherit) return null; }
  return null;
}

/* --- Показ дерева -------------------------------------------------------- */
const leafPage=id=>isFamily(id)||isOwn(id)||A.data.groups[id]?.length;
function openNode(id){ return searching?searching[id]??true:state().branches?.[id]??true; }
function refreshTree(preferred,{see=false}={}){
  const s=state(), words=tokens(s.search??'',norm), old=s.node;
  full=build();
  nodes=mode()==='pick'?build(pickMatches().all):build();
  if(mode()==='favorites') prune(nodes,n=>A.data.tree.favorites.includes(n.id));
  if(words.length){ searchFilter(nodes,words); searching??={}; } else searching=null;
  let fallback=null;
  if(mode()==='favorites') fallback=[...A.data.tree.favorites].sort().find(id=>nodes.has(id));
  else if(mode()==='catalog') fallback=Object.keys(A.data.families)[0];
  const first=(id='')=>{ for(const child of ranked(id,nodes.get(id).children)){ if(leafPage(child)) return child; const found=first(child); if(found) return found; } return null; };
  let chosen=[preferred,old,fallback].find(id=>id&&nodes.has(id))??null;
  if(!chosen&&(words.length||mode()==='catalog')) chosen=first();
  s.node=chosen;
  if(preferred&&chosen===preferred) reveal(chosen);
  paintTree();
  if(see&&chosen) tree.see(chosen);
  drawTabs();
}
function reveal(id){ for(let p=nodes.get(id)?.parent;p;p=nodes.get(p).parent) (searching??(state().branches??={}))[p]=true; }
function paintTree(){
  const rows=[];
  const visit=(id,depth,path)=>{ const list=ranked(id,nodes.get(id).children); for(const child of list){
    const line=depth?[...path,child!==list[list.length-1]]:[], n=nodes.get(child), folder=n.children.length>0, color=rowColor(child), open=folder&&openNode(child);
    rows.push({id:child,parent:id,depth,path:line,folder,open,label:label(child),note:planned(child)?'в плане':'',star:A.data.tree.favorites.includes(child),color,ink:color&&ink(color)});
    if(open) visit(child,depth+1,line);
  } };
  visit('',0,[]);
  tree.show(rows,state().node,{empty:state().search?'По этому запросу ничего не найдено.':mode()==='favorites'?'Отметьте нужные позиции звёздочкой в каталоге.':'Нет подходящих моделей.'});
}
const saveTree=later(200,async()=>{ const r=await api('/tree/save',A.data.tree); if(r.error) say('Изменения дерева сохранены только в этом сеансе',true); });
function changeTree(){ saveTree(); paintTree(); drawTabs(); if(document.querySelector('.gallery')) showCard(); }

const treeActions={
  select(id){ if(state().node===id&&A.shown===id+mode()) return; state().node=id; drawTabs(); mode()==='pick'?refreshPick():showCard(); keepTabs(); },
  toggle(id,open){ if(searching) searching[id]=open; else (state().branches??={})[id]=open; paintTree(); keepTabs(); },
  star(id){ const f=A.data.tree.favorites, i=f.indexOf(id); i<0?f.push(id):f.splice(i,1); saveTree(); if(mode()==='favorites'){ refreshTree(); showCard(); } else paintTree(); },
  double(row){ if(mode()==='pick'&&!row.folder) openPicked(row.id); else if(row.folder&&mode()!=='pick') treeActions.toggle(row.id,!row.open); },
  menu:treeMenu,
  out:row=>dragItem(row.id),
  place:(a,b,y)=>a.parent===b.parent?(y<.5?'above':'below'):null,
  move(source,target,side){
    const parent=nodes.get(source).parent, visible=ranked(parent,nodes.get(parent).children), moved=visible.filter(x=>x!==source);
    moved.splice(moved.indexOf(target)+(side==='below'),0,source);
    if(moved.join('\n')===visible.join('\n')) return;
    const all=ranked(parent,[...new Set([...(full.get(parent)?.children??[]),...visible])]), shown=new Set(visible), next=moved.values();
    A.data.tree.orders[parent]=all.map(x=>shown.has(x)?next.next().value:x);
    changeTree();
  },
};
/* Что тянут из дерева: та же позиция, что вставит карточка. */
function dragItem(id){
  const D=A.data, name=isFamily(id)?D.families[id].name:label(id), shown=mode()!=='pick'&&state().node===id;
  if(isFamily(id)) return {kind:'item',caption:name,item:{kind:'family',folder:id,...(shown?{material:state().material,grade:state().grade}:{})}};
  if(isOwn(id)) return D.own[ownKey(id)]?.linked?{kind:'item',caption:name,item:{kind:'own',key:ownKey(id)}}:null;
  const folder=plain(id), rows=D.groups[folder]??[], hardware=!id.startsWith(SPECIAL)&&rows.some(r=>r.hardware);
  if(!rows.some(r=>!!r.hardware===hardware)) return null;
  return {kind:'item',caption:name,item:{kind:'rows',folder,hardware,material:hardware&&shown?A.material:null}};
}

/* --- Меню позиции -------------------------------------------------------- */
function treeMenu(id,x,y){
  const D=A.data, T=D.tree, items=[];
  if(id&&D.describable.includes(id)) items.push({text:'Изменить описание стандарта…',run:()=>captionDialog(id)});
  if(mode()!=='pick'){
    if(isOwn(id)){
      const key=ownKey(id), config=D.own[key];
      items.push({text:config.linked?'Настроить переменные…':'Привязать модель…',run:()=>configureOwn({key,parent:config.parent})});
      if(config.executions.length) items.push({text:'Обновить исполнения…',run:()=>configureOwn({key,parent:config.parent,refresh:true})});
      items.push({text:'Удалить модель…',run:()=>removeOwn(id)});
    }else{
      const special=id.startsWith(SPECIAL);
      if(id&&!special) items.push({text:'Настройки вставки…',run:()=>placementDialog(id)});
      if(!id||(!isFamily(id)&&!(id in D.planned)&&!special)) items.push(
        {text:'Добавить модель…',run:()=>configureOwn({parent:id||D.defaultSection})},
        {text:'Добавить папку…',run:()=>prompt('Новая папка','Название','',async name=>{ const r=await api('/own/section',{name,parent:id}); if(r.error) return r; await reload(r.item); })});
      if(id&&!special) items.push({text:'Удалить папку из списка…',run:()=>hideFolder(id)});
    }
    const hidden=Object.entries(D.hidden).sort((a,b)=>byName(a[1].toLowerCase(),b[1].toLowerCase()));
    if(hidden.length) items.push({text:'Вернуть в список',items:[...hidden.map(([key,text])=>({text,run:()=>showFolder(key)})),
      ...(hidden.length>1?[null,{text:'Вернуть все папки',run:()=>{ D.hidden={}; hiddenChanged(); }}]:[])]});
  }
  if(id){
    const paint=color=>{ color?T.colors[id]=color:delete T.colors[id]; changeTree(); }, now=T.colors[id];
    items.push(null,
      {text:'Переименовать…',run:()=>prompt('Переименовать','Подпись позиции в каталоге',label(id),value=>{ value=value.split(/\s+/).filter(Boolean).join(' '); value&&value!==nodes.get(id).label?T.labels[id]=value:delete T.labels[id]; changeTree(); renamed(id); })},
      T.labels[id]?{text:'Вернуть исходное название',run:()=>{ delete T.labels[id]; changeTree(); renamed(id); }}:null,
      {text:'Цвет',items:[{text:'Без цвета',mark:!now,run:()=>paint()},...Object.keys(D.presets).map(c=>({text:c,swatch:shade(c),mark:c===now,run:()=>paint(c)})),
        {text:'Палитра',items:D.swatches.map(c=>({text:c,swatch:c,mark:c===now,run:()=>paint(c)}))},null,
        {text:'Другой цвет…',run:()=>colorDialog('Цвет позиции',now?shade(now):'#326561',paint)}]});
  }
  menu(x,y,items.filter((item,i)=>item||items[i-1]&&items[i+1]));
}
const renamed=id=>{ if(state().node===id&&mode()!=='pick') showCard(); };
async function hiddenChanged(prefer){ const r=await api('/hidden/save',{hidden:A.data.hidden}); if(r.error) say(r.text,true); refreshTree(prefer); mode()==='pick'?refreshPick():showCard(); }
async function hideFolder(id){
  if(!await ask('Удалить из списка',`Убрать «${label(id)}» и всё содержимое из списка на этом ПК?\n\nФайлы останутся на диске. Вернуть папку можно через меню «Вернуть в список».`,'Убрать','Отмена')) return;
  const parent=nodes.get(id)?.parent; A.data.hidden[id]=trail(id).join(' / '); hiddenChanged(parent);
}
function showFolder(id){ delete A.data.hidden[id]; hiddenChanged(id); }
async function removeOwn(id){
  if(!await ask('Удалить модель',`Убрать «${label(id)}» из общей библиотеки для всех пользователей? Файлы останутся на диске.`,'Убрать','Отмена')) return;
  const parent=nodes.get(id)?.parent, r=await api('/own/remove',{key:ownKey(id)}); if(r.error) return say(r.text,true);
  await reload(parent);
}

/* --- Данные --------------------------------------------------------------- */
async function reload(preferred){
  const data=await api('/catalog');
  if(data.error){ say(data.text,true); return; }
  const old=A.data;
  A.data=data;
  const T=data.tree; T.labels??={}; T.colors??={}; T.orders??={}; T.favorites??=[];
  if(old) for(const key of ['tree','hidden']) data[key]=old[key];
  $('base').classList.toggle('lost',data.lost); $('base').textContent=(data.lost?'Нет связи с базой':data.shared?'Общая база':'Локальная база')+'  ·  '+A.start.version;
  if(data.warning) say(data.warning,true);
  if(!old) return;
  if(preferred&&isOwn(preferred)&&data.defaultSection in data.hidden&&data.own[ownKey(preferred)]?.parent===data.defaultSection) delete data.hidden[data.defaultSection];
  if(preferred&&mode()==='pick') tab().mode='catalog';
  refreshTree(preferred,{see:!!preferred}); mode()==='pick'?refreshPick():showCard();
}

/* --- Вкладки -------------------------------------------------------------- */
const keepTabs=later(500,()=>{
  if(!A.tabs.some(t=>t.locked)&&!A.saved) return;
  A.saved=A.tabs.some(t=>t.locked);
  api('/tabs/save',{tabs:A.tabs.filter(t=>t.locked).map(t=>({mode:t.mode,color:t.color??null,locked:true,state:t.states[t.mode]??{},
    other:Object.fromEntries(Object.entries(t.states).filter(([m])=>m!==t.mode))}))});
});
function restoreTabs(){
  const saved=Array.isArray(A.data.tabs)?A.data.tabs:[];
  for(const x of saved.slice(0,MAX_TABS)) if(x&&x.mode in MODES&&x.state&&typeof x.state==='object')
    A.tabs.push({key:A.next++,mode:x.mode,locked:x.locked??true,color:/^#[0-9a-f]{6}$/i.test(x.color??'')?x.color:null,states:{...(x.other??{}),[x.mode]:x.state}});
  A.saved=A.tabs.length>0;
  if(!A.tabs.length) A.tabs.push({key:A.next++,mode:'catalog',states:{}});
  A.active=A.tabs[0].key;
}
function leaveTab(){ const s=state(); s.scroll=tree.rows.length?tree.box.scrollTop/Math.max(1,tree.rows.length*tree.height):0; }
function enterTab(preferred){
  searching=null; A.shown=null;
  const s=state(); $('search').value=s.search??'';
  drawModes(); refreshTree(preferred);
  if(preferred) tree.see(preferred); else tree.box.scrollTop=(s.scroll??0)*tree.rows.length*tree.height;
  mode()==='pick'?showPick():showCard(); keepTabs();
}
function switchTab(key){ if(key===A.active) return; leaveTab(); A.active=key; enterTab(); }
function switchMode(name){ if(name===mode()) name=name==='favorites'?'catalog':name; if(name===mode()) return; leaveTab(); tab().mode=name; enterTab(); }
function newTab(){ if(A.tabs.length>=MAX_TABS) return; leaveTab(); A.tabs.push({key:A.next++,mode:'catalog',states:{}}); A.active=A.next-1; enterTab(); $('search').focus(); }
function closeTab(key){
  const i=A.tabs.findIndex(t=>t.key===key); if(i<0||A.tabs[i].locked||A.tabs.length<2) return;
  if(key===A.active){ const next=(A.tabs[i-1]??A.tabs[1]).key; A.tabs.splice(i,1); A.active=next; enterTab(); } else { A.tabs.splice(i,1); drawTabs(); }
}
function tabMenu(t,x,y){
  const paint=color=>{ t.color=color??null; drawTabs(); keepTabs(); };
  menu(x,y,[{text:t.locked?'Открепить вкладку':'Закрепить вкладку',run(){ t.locked=!t.locked; A.tabs.sort((a,b)=>!!b.locked-!!a.locked); drawTabs(); A.saved=true; keepTabs(); }},
    {text:'Цвет вкладки',items:[{text:'Без цвета',mark:!t.color,run:()=>paint()},...A.data.swatches.map(c=>({text:c,swatch:c,mark:c===t.color,run:()=>paint(c)})),null,
      {text:'Другой цвет…',run:()=>colorDialog('Цвет вкладки',t.color??'#326561',paint)}]}]);
}
function drawTabs(){
  $('tabs').replaceChildren(...A.tabs.map(t=>{
    const node=t.states[t.mode]?.node, text=node?label(node):MODES[t.mode];
    const box=el('div',{class:'tab'+(t.key===A.active?' on':''),oncontextmenu:e=>{ e.preventDefault(); tabMenu(t,e.clientX,e.clientY); }},
      el('button',{type:'button',onclick:()=>switchTab(t.key),onauxclick:e=>{ if(e.button===1) closeTab(t.key); },title:text},icon(t.mode==='pick'?'sliders':t.mode==='favorites'?'star':'tree'),el('span',{},text)));
    const close=el('button',{type:'button','aria-label':t.locked?'Вкладка закреплена':'Закрыть вкладку',disabled:!t.locked&&A.tabs.length<2,
      onclick:e=>t.locked?tabMenu(t,e.clientX,e.clientY):closeTab(t.key)});
    close.append(icon(t.locked?'pin':'close')); box.append(close);
    if(t.color){ box.style.background=t.color; box.style.color=ink(t.color); }
    return box;
  }),iconButton('plus','Новая вкладка\nCtrl+T',newTab,'quiet'));
  $('tabs').lastChild.disabled=A.tabs.length>=MAX_TABS;
}
function drawModes(){
  $('modes').replaceChildren(...['catalog','pick'].map(m=>button(MODES[m],()=>switchMode(m),mode()===m?'on':'quiet',m==='pick'?'sliders':'tree')),
    iconButton('star','Избранное',()=>switchMode('favorites'),mode()==='favorites'?'on':'quiet'));
}
const applySearch=later(60,()=>{
  const s=state(), text=$('search').value, before=s.node; if((s.search??'')===text) return;
  s.search=text; if(searching) searching={};
  refreshTree(text.trim()?undefined:s.node,{see:!!text.trim()});
  if(mode()==='pick') refreshPick(); else if(s.node!==before) showCard(); else if(!s.node) showCard();
  keepTabs();
});
