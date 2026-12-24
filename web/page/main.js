'use strict';
/* Запуск, слежение за общей базой, клавиши. */
function showPage(name){
  A.page=name; $('fasteners').hidden=name!=='fasteners'; $('materials').hidden=name!=='materials';
  $('sections').replaceChildren(button('Крепёж',()=>showPage('fasteners'),name==='fasteners'?'on':''),button('Материалы',()=>showPage('materials'),name==='materials'?'on':''));
  say('');
  if(name==='materials') openMaterials(); else if(!A.shown){ mode()==='pick'?refreshPick():showCard(); } else paintTree();
}
let watching=false, model={};
async function watch(){
  if(watching||!A.data) return; watching=true;
  const key=card?.model, r=await api('/watch',{model:key}); watching=false;
  if(r.error){ if(r.lost) say(r.text,true); return; }
  if(r.zoom!==A.zoom) applyZoom(r.zoom);
  if(r.sound!==Sound.stamp){ Sound.stamp=r.sound; Sound.load(); }
  if(r.undo!==(A.undo??'')){ A.undo=r.undo; drawTools(); }
  if(r.progress) say('Читаю: '+r.progress);
  for(const m of r.messages){ say(m.text,m.error); if(m.alert) inform('Настройки вставки',m.text); }
  if(r.version!==A.data.version&&!document.querySelector('dialog[open]')) await reload();
  /* Свою модель изменили в КОМПАСе: перерисовать виды. */
  if(key&&card?.model===key){ const stamp=String(r.model); if(model.key===key&&model.stamp!==stamp) card.refresh(); model={key,stamp}; }
}
const editing=node=>/^(INPUT|TEXTAREA)$/.test(node.tagName)&&!/radio|checkbox|color/.test(node.type);
addEventListener('keydown',e=>{
  if(e.defaultPrevented) return; const open=document.querySelector('dialog[open]');
  if(e.ctrlKey&&!e.altKey&&!e.shiftKey){
    const run={KeyF:()=>{ const x=open?open.querySelector('input[type=search]'):A.page==='materials'?matSearch:$('search'); x?.focus(); x?.select(); },KeyT:()=>!open&&A.page==='fasteners'&&newTab(),KeyW:()=>!open&&A.page==='fasteners'&&closeTab(A.active)}[e.code];
    if(run){ e.preventDefault(); return run(); }
    if(e.code==='KeyZ'&&!editing(e.target)&&!open){ e.preventDefault(); return undoChange(); }
    /* Масштаб задаётся в настройках, печать и сохранение страницы не нужны. */
    if(/^(Key[PSRGJ]|Equal|Minus|Digit0|Numpad(Add|Subtract|0))$/.test(e.code)) e.preventDefault();
    return;
  }
  if(/^F(3|5|7)$/.test(e.key)) e.preventDefault();
  if(e.key==='Enter'&&!open&&A.page==='fasteners'&&!busy&&!editing(e.target)&&!/^(BUTTON|SELECT)$/.test(e.target.tagName)&&card?.insert){ e.preventDefault(); card.insert(); }
});
addEventListener('contextmenu',e=>{ if(!e.defaultPrevented&&!(editing(e.target)||String(getSelection()))) e.preventDefault(); });
addEventListener('wheel',e=>{ if(e.ctrlKey) e.preventDefault(); },{passive:false});
/* Колесо листает выпадающий список под указателем. В окне с прокруткой — только выбранный щелчком, иначе он менялся бы на ходу. */
let turned=0, turnedList=null;
addEventListener('wheel',e=>{
  const list=e.target.closest?.('.field,select'), select=list?.matches('select')?list:list?.querySelector(':scope>select'); if(!select||select.disabled||e.ctrlKey||e.defaultPrevented) return;
  const page=select.closest('.body,main'); if(page&&page.scrollHeight>page.clientHeight+2&&document.activeElement!==select) return;
  e.preventDefault(); if(select!==turnedList){ turnedList=select; turned=0; }
  turned+=e.deltaMode?Math.sign(e.deltaY)*100:e.deltaY; if(Math.abs(turned)<90) return;
  const step=Math.sign(turned); turned=0; let i=select.selectedIndex+step; while(select.options[i]?.disabled) i+=step;
  if(!select.options[i]) return; select.selectedIndex=i; select.dispatchEvent(new Event('change',{bubbles:true}));
},{passive:false});
/* К окну вернулись: проверить выделение в КОМПАСе и общую базу. */
addEventListener('focus',()=>{ card?.hole?.read(); watch(); });
addEventListener('resize',later(300,()=>{ applyZoom(); fitBlocks(); if(A.data) api('/size',{width:outerWidth/zoom(),height:outerHeight/zoom()}); }));

/* Файл .m3d, брошенный в окно, открывает настройку модели. */
addEventListener('dragover',e=>e.preventDefault());
addEventListener('drop',async e=>{
  e.preventDefault(); if(A.page!=='fasteners'||document.querySelector('dialog[open]')) return;
  for(const file of [...e.dataTransfer.files].filter(x=>x.name.toLowerCase().endsWith('.m3d'))){
    say('Читаю файл…'); let r; try{ r=await (await fetch('/upload',{method:'POST',headers:{'X-Token':TOKEN,'X-Name':encodeURIComponent(file.name)},body:file})).json(); }catch{ r={error:true,text:'Не удалось прочитать файл.'}; }
    if(r.error) return say(r.text,true); await configureOwn({parent:A.data.defaultSection,source:r.path});
  }
});
function splitter(){
  const grip=$('splitter'); let on=false; const root=document.documentElement;
  root.style.setProperty('--side',A.start.treeWidth/10+'rem');
  grip.onpointerdown=e=>{ on=true; grip.setPointerCapture(e.pointerId); document.body.classList.add('dragcol'); };
  grip.onpointermove=e=>{ if(on) root.style.setProperty('--side',Math.max(22,(e.clientX-document.querySelector('#fasteners aside').getBoundingClientRect().left)/rem())+'rem'); };
  grip.onpointerup=()=>{ on=false; document.body.classList.remove('dragcol'); api('/size',{tree:document.querySelector('#fasteners aside').offsetWidth/zoom()}); };
}
(async()=>{
  A.start=await api('/start'); if(A.start.error) return say(A.start.text,true);
  applyTheme(A.start.theme); applyZoom(A.start.zoom); applyNoteSize(A.start.noteSize);
  await reload(); if(!A.data) return;
  tree=new Tree($('tree'),treeActions); splitter(); restoreTabs(); drawTools(); showPage('fasteners'); enterTab();
  Sound.load();
  $('search').oninput=applySearch; $('search').onkeydown=e=>{ if(e.key==='ArrowDown'){ e.preventDefault(); $('tree').focus(); } };
  $('excel').onclick=()=>command('/excel',{},'Читаю крепёж из сборки…');
  $('scan').onclick=async()=>{ await command('/scan',{},'Обновляю библиотеку…'); await reload(); };
  setInterval(()=>{ if(!document.hidden) watch(); },1200);
})();
