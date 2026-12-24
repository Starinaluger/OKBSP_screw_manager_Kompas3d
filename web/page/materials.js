'use strict';
/* База материалов: 20 тысяч записей. Страница держит только названия, подробности спрашивает. */
const M={rows:new Map(),children:new Map(),favorites:new Set(),open:new Set(),only:false,found:null,selected:null,draft:null,ready:false};
let materialTree, matSearch, matMain, matForm=null;
const isFolder=id=>M.rows.get(id)?.color==null;
function setMaterials(r){
  M.rows=new Map(r.rows.map(([id,name,parent,color],i)=>[id,{id,name,parent,color,i}])); M.children=new Map([['',[]]]);
  for(const x of M.rows.values()){ if(!M.children.has(x.parent)) M.children.set(x.parent,[]); M.children.get(x.parent).push(x.id); }
  M.favorites=new Set(r.favorites); M.colors=r.colors; M.optics=r.optics; M.ready=true;
  /* Материалы, выбранные в карточках крепежа, следуют за новым названием. */
  for(const [old,now] of Object.entries(r.renamed??{})){
    for(const t of A.tabs) for(const s of Object.values(t.states)) if(s.material===old) s.material=now??'A4';
    if(A.material===old) A.material=now??A.data.fromModel; A.shown=null;
  }
}
const usedMaterials=()=>{ const known=allMaterials(); return [...new Set([A.material,...A.tabs.flatMap(t=>Object.values(t.states).map(s=>s.material))])].filter(x=>x&&x!==A.data.fromModel&&!known.has(x)); };
async function openMaterials(){
  const page=$('materials');
  if(!page.firstChild) buildMaterials(page);
  if(!M.ready){ matMain.replaceChildren(el('div',{class:'empty'},el('p',{class:'muted'},'Читаю базу материалов…'))); }
  await loadMaterials();
}
async function loadMaterials(force){
  if(dirtyMaterial()&&!force) return;
  const r=await api('/materials',{force:!!force}); if(r.error) return say(r.text,true);
  setMaterials(r); if(!M.rows.has(M.selected)) M.selected=null;
  await searchMaterials(); showMaterial(M.selected);
}
function buildMaterials(page){
  const box=el('div',{class:'tree',tabindex:0,role:'tree','aria-label':'Материалы'}); matSearch=el('input',{type:'search',placeholder:'Поиск материала','aria-label':'Поиск материала',spellcheck:false,oninput:later(120,()=>{ M.closed=new Set(); searchMaterials(true); })}); matMain=el('main');
  const modes=el('div',{class:'segments'}), drawModes=()=>modes.replaceChildren(...['Каталог','Избранное'].map((x,i)=>button(x,()=>{ M.only=!!i; M.closed=new Set(); drawModes(); searchMaterials(true); },M.only===!!i?'on':'quiet')));
  M.drawModes=drawModes; drawModes();
  page.append(el('div',{class:'split'},el('aside',{},el('div',{class:'search'},icon('search'),matSearch),modes,box,
    el('div',{class:'new'},button('Папка',()=>newMaterial(true),'','plus'),button('Материал',()=>newMaterial(false),'','plus'),button('Обновить список',()=>loadMaterials(true),'quiet'))),matMain));
  materialTree=new Tree(box,{
    select:id=>showMaterial(id),
    toggle(id,open){ if(M.found){ open?M.closed.delete(id):M.closed.add(id); }else open?M.open.add(id):M.open.delete(id); paintMaterials(); },
    async star(id){ const r=await api('/materials/toggle',{id}); if(r.error) return say(r.text,true); M.favorites=new Set(r.favorites); M.only?searchMaterials():paintMaterials(); },
    double:row=>row.folder&&materialTree.on.toggle(row.id,!row.open),
    menu:materialMenu,
    out:row=>isFolder(row.id)?null:{kind:'material',id:row.id,caption:row.label},
    place(a,b,y){
      if(M.found) return null; const inside=isFolder(b.id)&&y>.25&&y<.75; for(let p=inside?b.id:b.parent;p;p=M.rows.get(p).parent) if(p===a.id) return null;
      return inside?'into':y<.5?'above':'below';
    },
    move(id,target,side){
      const parent=side==='into'?target:M.rows.get(target).parent, list=M.children.get(parent)??[], before=side==='above'?target:side==='below'?list[list.indexOf(target)+1]??null:null;
      if(before!==id) changeMaterials('/materials/move',{id,parent,before});
    },
  });
}
async function searchMaterials(jump){
  const query=matSearch.value.trim();
  if(query||M.only){
    const r=await api('/materials/search',{query,only:M.only}); if(r.error||matSearch.value.trim()!==query) return;
    M.found=new Set(); M.hits=new Set(r.found); M.closed??=new Set();
    for(let id of r.found) while(id&&!M.found.has(id)){ M.found.add(id); id=M.rows.get(id)?.parent; }
  }else{ if(M.found&&M.selected) openTo(M.selected); M.found=null; }
  paintMaterials();
  if(jump&&M.found&&!M.found.has(M.selected)){ const first=materialTree.rows.find(x=>M.hits.has(x.id)); if(first) materialTree.select(first.id); else showMaterial(null); }
}
function openTo(id){ for(let p=M.rows.get(id)?.parent;p;p=M.rows.get(p).parent) M.open.add(p); }
function paintMaterials(){
  const rows=[], gold=dark()?'#efbe57':'#905900';
  const visit=(parent,depth)=>{ for(const id of M.children.get(parent)??[]){
    if(M.found&&!M.found.has(id)) continue; const x=M.rows.get(id), folder=isFolder(id), open=folder&&(M.found?!M.closed.has(id):M.open.has(id));
    rows.push({id,parent,depth,folder,open,label:x.name,star:M.favorites.has(id),dot:x.color}); if(open) visit(id,depth+1);
  } };
  visit('',0); materialTree.show(rows,M.selected,{empty:M.only?'Избранное пусто. Нажмите звёздочку у материала в каталоге.':'Ничего не найдено. Измените запрос.'});
}

/* --- Карточка --------------------------------------------------------------- */
const dirtyMaterial=()=>!!matForm&&matForm.changed();
async function showMaterial(id){
  if(id!==M.selected||matForm?.draft) if(dirtyMaterial()&&M.rows.has(matForm.id??'')||matForm?.draft&&dirtyMaterial()){
    if(!await ask('Материалы','Изменения не сохранены. Отказаться от них?','Отказаться','Вернуться')){ materialTree.selected=matForm.id??null; materialTree.paint(); return; }
  }
  M.selected=id; materialTree.selected=id; materialTree.paint();
  if(!id){ matForm=null; return matMain.replaceChildren(el('div',{class:'empty'},el('h1',{},M.only?'Избранное':'Материалы'),el('p',{class:'muted'},'Выберите материал или создайте новый.'))); }
  const r=await api('/materials/details',{id}); if(r.error||M.selected!==id) return r.error&&say(r.text,true);
  drawMaterial({id,folder:isFolder(id),parent:M.rows.get(id).parent,details:r});
}
async function newMaterial(folder,parent){
  if(parent===undefined){ parent=M.selected&&M.rows.has(M.selected)?M.selected:''; if(parent&&!isFolder(parent)) parent=M.rows.get(parent).parent; }
  if(dirtyMaterial()&&!await ask('Материалы','Изменения не сохранены. Отказаться от них?','Отказаться','Вернуться')) return;
  const r=await api('/materials/details',{}); M.selected=null; materialTree.selected=null; materialTree.paint();
  drawMaterial({id:null,folder,parent,details:r}); matForm.name.focus();
}
function drawMaterial({id,folder,parent,details:r}){
  const inputs={}, text=(key,value,props={})=>inputs[key]=el('input',{value:value??'',spellcheck:false,...props});
  const name=text('name',r.name), message=el('p',{class:'muted',style:'white-space:pre-line'});
  const path=parent?materialPath(parent):'Корень библиотеки', body=[el('h1',{},r.name||(folder?'Новая папка':'Новый материал')),el('p',{class:'muted'},path+(folder&&id?` · в папке: ${r.children}`:'')),field('Название',name)];
  let comment, chip;
  if(!folder){
    chip=el('input',{type:'color',value:r.color,'aria-label':'Цвет модели'}); const color=text('color',r.color); comment=el('textarea',{rows:3,value:r.comment});
    const set=c=>{ color.value=c.toUpperCase(); chip.value=c; }; chip.oninput=()=>{ color.value=chip.value.toUpperCase(); }; color.oninput=()=>{ if(/^#[0-9a-f]{6}$/i.test(color.value)) chip.value=color.value; };
    body.push(el('div',{class:'fields'},field('Марка',text('grade',r.grade)),field('Стандарт',text('standard',r.standard)),field('Плотность, г/см³',text('density',r.density,{inputmode:'decimal'}))),
      el('div',{class:'fields'},field('Цвет модели',el('div',{class:'swatches'},chip,color)),el('div',{class:'swatches'},M.colors.map(c=>{ const b=button('',()=>set(c),'swatch'); b.style.background=c; b.setAttribute('aria-label','Цвет '+c); return b; }))),
      el('fieldset',{},el('legend',{},'Оптические свойства КОМПАСа, 0–1'),el('div',{class:'fields optics'},M.optics.map(([key,caption])=>field(caption,text('o_'+key,r.optics[key],{inputmode:'decimal'}))))),field('Комментарий',comment));
  }
  const values=()=>({id,folder,parent,name:name.value,...(folder?{}:{grade:inputs.grade.value,standard:inputs.standard.value,density:inputs.density.value,color:inputs.color.value,comment:comment.value,optics:Object.fromEntries(M.optics.map(([k])=>[k,inputs['o_'+k].value]))})});
  const original=JSON.stringify(values()), save=button('Сохранить',()=>saveMaterial(),id&&!folder?'':'primary'), apply=!folder&&id&&button('Применить к детали',()=>command('/material/apply',{id,fields:values()}),'primary');
  if(apply&&!r.density){ apply.disabled=true; message.textContent='Заполните плотность и сохраните материал'; }
  body.push(message,el('div',{class:'actions'},save,apply));
  const form=el('form',{onsubmit:e=>{ e.preventDefault(); saveMaterial(); }},body); form.append(el('button',{hidden:true}));
  matMain.replaceChildren(form); matForm={id,name,draft:!id,values,message,changed:()=>JSON.stringify(values())!==original};
}
async function saveMaterial(){ const data=matForm.values(); matForm.message.textContent=''; const r=await changeMaterials('/materials/save',data); if(!r.error) say('Материал сохранён.'); }
/* Любая правка базы: новый список, выбор и раскрытые папки. */
async function changeMaterials(path,data){
  const r=await api(path,{...data,used:usedMaterials()}); if(r.error){ say(r.text,true); if(matForm&&path==='/materials/save') matForm.message.textContent=r.text; return r; }
  matForm=null; setMaterials(r); if(r.selected&&(M.found&&!M.found.has(r.selected))){ matSearch.value=''; M.only=false; M.found=null; M.drawModes(); }
  if(r.selected) openTo(r.selected); M.selected=r.selected??null; await searchMaterials(); await showMaterial(M.selected); if(r.selected) materialTree.see(r.selected); return r;
}
const materialPath=id=>{ const names=[]; for(let x=M.rows.get(id);x;x=M.rows.get(x.parent)) names.unshift(x.name); return names.join(' / '); };
function materialMenu(id,x,y){
  const row=id&&M.rows.get(id), parent=row?(isFolder(id)?id:row.parent):'';
  menu(x,y,[row&&{text:M.favorites.has(id)?'Убрать из избранного':'В избранное',run:()=>materialTree.on.star(id)},{text:'Добавить папку',run:()=>newMaterial(true,parent)},{text:'Добавить материал',run:()=>newMaterial(false,parent)},{text:'Папка в корне',run:()=>newMaterial(true,'')},
    ...(row?[null,{text:'Переименовать',async run(){ await showMaterial(id); matForm.name.focus(); matForm.name.select(); }},!isFolder(id)&&{text:'Копировать материал',async run(){ const r=await changeMaterials('/materials/duplicate',{id}); if(!r.error){ matForm.name.focus(); matForm.name.select(); } }},
      {text:'Переместить в папку…',run:()=>moveMaterial(id)},{text:'Выше',run:()=>changeMaterials('/materials/shift',{id,direction:-1})},{text:'Ниже',run:()=>changeMaterials('/materials/shift',{id,direction:1})},null,{text:'Удалить…',run:()=>removeMaterial(id)}]:[])].filter(i=>i!==false&&i!==undefined&&i!==''));
}
function moveMaterial(id){
  const inside=x=>{ for(let p=x;p;p=M.rows.get(p).parent) if(p===id) return true; return false; };
  const all=[{text:'Корень библиотеки',value:''},...[...M.rows.keys()].filter(x=>isFolder(x)&&!inside(x)).map(x=>({text:materialPath(x),value:x})).sort((a,b)=>byName(a.text.toLowerCase(),b.text.toLowerCase()))].map(x=>({...x,key:x.text.toLowerCase()}));
  listDialog(`Переместить «${M.rows.get(id).name}»`,'Переместить',text=>{ const words=text.toLowerCase().split(/\s+/).filter(Boolean), rows=all.filter(x=>words.every(w=>x.key.includes(w))); return {rows:rows.slice(0,300),text:`Папок: ${rows.length}`}; },
    async parent=>{ if(parent===M.rows.get(id).parent) return; const r=await changeMaterials('/materials/move',{id,parent}); if(r.error) return r; });
}
async function removeMaterial(id){
  const r=await api('/materials/doomed',{id}); if(r.error) return say(r.text,true);
  dialog('Удалить из библиотеки',[el('p',{},`Из общей базы будут удалены позиции: ${r.lines.length}. Вернуть их нельзя.`),el('div',{class:'pick-list',style:'height:auto;max-height:34rem;white-space:pre'},r.lines.slice(0,500).map(([depth,material,name])=>el('p',{},'    '.repeat(depth)+(material?'Материал':'Папка')+' — '+name)),r.lines.length>500&&el('p',{},`… и ещё ${r.lines.length-500}`))],
    {ok:'Удалить',width:'64rem',enter:false,async accept(){ const x=await changeMaterials('/materials/remove',{id}); if(x.error) return x; }}).querySelector('.buttons button').focus();
}
