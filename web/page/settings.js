'use strict';
/* Тема, масштаб, лампочки и окно настроек. */
const COLOR_NAMES={window:'Фон окна',surface:'Фон панелей',header:'Шапка',line:'Границы',text:'Основной текст',muted:'Второстепенный текст',subtle:'Кнопки и поля',hover:'Наведение',accent:'Основная кнопка',accent_hover:'Наведение на основную кнопку',
  on_accent:'Текст основной кнопки',selected:'Фон выделения',selected_text:'Текст выделения',note:'Фон подсказок',focus:'Рамка активного элемента',error:'Текст ошибки',disabled:'Недоступный элемент',scroll:'Полоса прокрутки',drawing:'Фон предпросмотра',
  edge:'Контур детали',dim:'Размеры',axis:'Оси',rim:'Кромка головки',face:'Торец',head:'Головка',shaft:'Стержень',socket:'Шлиц'};
function applyTheme(t){
  A.theme=t; const root=document.documentElement;
  for(const [k,v] of Object.entries(t.colors)) root.style.setProperty('--'+k,v);
  for(const [role,p] of Object.entries(t.fonts)){
    root.style.setProperty('--font-'+role,`"${p.family}"`); root.style.setProperty('--size-'+role,p.size/10);
    root.style.setProperty('--weight-'+role,p.bold?700:400); root.style.setProperty('--style-'+role,p.italic?'italic':'normal');
  }
  root.classList.toggle('dark',t.dark); root.style.colorScheme=t.dark?'dark':'light';
  document.querySelector('meta[name=theme-color]').content=t.colors.header;
  if(A.data){ drawTools(); drawTabs(); paintTree(); if(M.ready&&materialTree) paintMaterials(); }
  if(t.saved===false) say('Тема изменена для этого сеанса',true);
}
/* Буквы подсказки: 0 — по высоте окна, иначе размер, который выбрал человек. */
function applyNoteSize(size){
  const style=document.documentElement.style; A.start.noteSize=size;
  if(size){ style.setProperty('--note-size',size/10+'rem'); style.setProperty('--note-scale',1); } else for(const k of ['--note-size','--note-scale']) style.removeProperty(k);
  fitBlocks();
}
const chooseTheme=async choice=>{ const t=await api('/theme',{choice}); t.error?say(t.text,true):applyTheme(t); };
function themeMenu(node){
  const all=A.start.themes, row=t=>({text:t.name,swatch:`linear-gradient(135deg,${t.surface} 50%,${t.accent} 50%)`,mark:t.id===A.theme.id,run:()=>chooseTheme(t.id)});
  menuAt(node,[...all.filter(t=>t.main&&!t.dark).map(row),null,...all.filter(t=>t.main&&t.dark).map(row),null,{text:'Как в Windows',mark:A.theme.choice==='system',run:()=>chooseTheme('system')},{text:'Прежние темы',items:all.filter(t=>!t.main).map(row)}]);
}
/* Масштаб монитора: 100 % = 96 точек на дюйм. 0 — как в Windows. */
function applyZoom(percent=A.zoom??0){
  A.zoom=percent; const wanted=percent?percent/100/devicePixelRatio:1, room=Math.min(innerWidth/700,innerHeight/560);
  const k=String(Math.max(.6,Math.min(wanted,Math.max(room,Math.min(1,wanted)))));
  if(document.documentElement.style.getPropertyValue('--k')===k) return;
  document.documentElement.style.setProperty('--k',k);
  if(A.data){ paintTree(); if(M.ready&&materialTree) paintMaterials(); card?.redraw?.(); }
}

/* --- Кнопки в шапке ------------------------------------------------------- */
function drawTools(){
  const lamp=(symbol,kind,tip,extra)=>{ const b=iconButton(symbol,tip,()=>say(tip.replace('\n','. ')),'lamp '+extra); draggable(b,()=>({kind,caption:kind==='lamp'?`Прозрачность ${A.start.lamp}%`:'Прозрачность материала'})); return b; };
  const empty=lamp('lamp','lamp',`Сделать деталь прозрачной на ${A.start.lamp}%\nПеретащите лампочку на деталь в КОМПАСе\nПравая кнопка — выбрать процент`,'');
  empty.oncontextmenu=e=>{ e.preventDefault(); const steps=[20,30,40,50,60,70,80,90], now=A.start.lamp;
    menuAt(empty,[...steps.map(v=>({text:v+'%',mark:v===now,run:()=>setLamp(v)})),null,{text:steps.includes(now)?'Другое…':`Другое… ${now}%`,mark:!steps.includes(now),run:()=>prompt('Прозрачность','Прозрачность детали, % (1–99)',now,v=>setLamp(decimal(v)))}]); };
  const undo=iconButton('undo',A.undo?'Отменить: '+A.undo+'\nCtrl+Z':'Отмена материала и прозрачности\nПока отменять нечего',undoChange); undo.disabled=!A.undo;
  const pin=iconButton('pin',A.pinned?'Поверх других окон: включено':'Держать поверх других окон',async()=>{ A.pinned=(await api('/pin',{value:!A.pinned})).pinned; drawTools(); },A.pinned?'on':''); pin.setAttribute('aria-pressed',!!A.pinned);
  const theme=iconButton(dark()?'sun':'moon','Светлая или тёмная тема\nПравая кнопка — все темы',()=>chooseTheme()); theme.oncontextmenu=e=>{ e.preventDefault(); themeMenu(theme); };
  hideTip(); $('tools').replaceChildren(undo,empty,lamp('lamp','solid','Вернуть прозрачность материала\nПеретащите лампочку на деталь в КОМПАСе','solid'),pin,theme,iconButton('settings','Настройки',settingsDialog));
}
async function setLamp(value){ const r=await api('/lamp/percent',{value:value??0}); if(r.error) return r; A.start.lamp=r.lamp; drawTools(); say(`Прозрачность ${r.lamp}%: перетащите лампочку на деталь`); }
const undoChange=()=>A.undo&&command('/undo',{});

/* --- Настройки -------------------------------------------------------------- */
async function settingsDialog(){
  const [s,e,p]=await Promise.all([api('/settings'),api('/theme/editor'),api('/swatches')]); for(const r of [s,e,p]) if(r.error) return say(r.text,true);
  const set=(name,value)=>api('/settings/set',{name,value}).then(r=>{ if(r.error) box.note(r.text,true); });
  const body=el('div',{style:'min-height:44rem;display:grid;gap:1.2rem;align-content:start'}), pages=el('div',{class:'pages'});
  const page={
    'Библиотека'(){
      const path=el('input',{value:s.library,spellcheck:false}), copy=el('input',{type:'checkbox',checked:s.copy,onchange:()=>{ s.copy=copy.checked; set('copyToProject',copy.checked); }});
      return [field('Папка базы',el('div',{class:'swatches'},path,button('Обзор…',async()=>{ const r=await api('/settings/browse'); if(r.path) path.value=r.path; }))),
        el('p',{class:'muted'},'Общая база или её копия на этом компьютере. Подойдёт папка всей базы ОКБСП или папка «Модели» внутри неё.'),
        s.recent.length&&el('div',{class:'recent'},el('span',{class:'muted'},'Подключали раньше'),...s.recent.map(x=>button(x,()=>{ path.value=x; }))),
        el('div',{},button('Подключить и перезапустить',async()=>{ const r=await api('/settings/library',{path:path.value}); box.note(r.text,r.error); })),
        el('label',{class:'check'},copy,'Копировать крепёж в папку проекта при вставке'),el('p',{class:'muted'},`Копии хранятся в папке «${s.folder}» рядом со сборкой. Если выключить, сборка будет ссылаться на файлы общей библиотеки.`)];
    },
    'Тема и шрифт':()=>[chips('Размер шрифта подсказки',s.noteSizes,s.noteSize,v=>+v?String(v):'Авто',v=>{ s.noteSize=+v; applyNoteSize(+v); set('noteSize',+v); }),el('p',{class:'muted'},'Меняется сразу. «Авто» — по высоте окна.'),...themeEditor(e,(text,bad)=>box.note(text,bad))],
    'Окна'(){
      return [chips('Открывать окно',['pointer','center'],s.position,v=>v==='pointer'?'Под указателем':'По центру экрана',v=>{ s.position=v; set('windowPosition',v); }),
        el('p',{class:'muted'},'Действует при следующем запуске.')];
    },
    'Звук':()=>soundPage(set,(text,bad)=>box.note(text,bad)),
    'Масштаб'(){
      return [el('p',{class:'muted'},'Масштаб хранится на этом ПК для каждого монитора отдельно и применяется сразу.'),...s.monitors.map((m,i)=>{
        const select=options(el('select'),s.zooms.map(String),String(m.zoom),v=>+v?v+' %':'Авто'); select.onchange=async()=>{ m.zoom=+select.value; const r=await api('/settings/zoom',{values:{[m.device]:m.zoom}}); if(!r.error) applyZoom(r.zoom); box.note(r.text,r.error); };
        return field(`Монитор ${i+1} · ${m.width} × ${m.height}`+(m.current?' · текущий':''),select); })];
    },
    'Цвета папок'(){
      const rows=p.swatches.map(c=>{ const chip=el('input',{type:'color',value:c}), code=el('input',{value:c,spellcheck:false}); chip.oninput=()=>{ code.value=chip.value; }; code.oninput=()=>{ if(/^#[0-9a-f]{6}$/i.test(code.value)) chip.value=code.value; }; return {chip,code}; });
      const inherit=el('input',{type:'checkbox',checked:A.data.inherit,onchange:()=>{ A.data.inherit=inherit.checked; set('inheritTreeColors',inherit.checked); paintTree(); }});
      return [el('div',{class:'palette'},rows.map(x=>el('label',{},x.chip,x.code))),el('div',{class:'swatches'},button('По умолчанию',()=>rows.forEach((x,i)=>{ x.code.value=x.chip.value=p.default[i]; })),
        button('Сохранить палитру',async()=>{ const r=await api('/swatches/save',{codes:rows.map(x=>x.code.value)}); if(!r.error) A.data.swatches=p.swatches=r.swatches; box.note(r.text,r.error); },'primary')),el('label',{class:'check'},inherit,'Распространять цвет папки на вложенные позиции')];
    }};
  const note=el('p',{class:'muted',role:'status',style:'margin-right:auto'});
  const show=name=>{ pages.replaceChildren(...Object.keys(page).map(x=>button(x,()=>show(x),x===name?'on':''))); note.textContent=''; body.replaceChildren(...page[name]().filter(Boolean)); };
  const box=dialog('Настройки',body,{ok:'',cancel:'Закрыть',width:'78rem',left:note}); box.note=(text,bad)=>{ note.textContent=text??''; note.className=bad?'wrong':'muted'; };
  box.querySelector('h2').after(pages); show('Библиотека');
}
function themeEditor(e,tell){
  const draft=e.draft??={theme:e.current.id,palettes:{},fonts:{ui:{...e.base},...structuredClone(e.own)},role:'ui',older:false}, colors=()=>draft.palettes[draft.theme]??=({...e.palettes[draft.theme]});
  const theme=el('select'), older=el('input',{type:'checkbox',checked:draft.older}), table=el('div',{class:'palette'}), sample=el('p',{style:'padding:1rem;text-align:center;border-radius:.7rem;border:1px solid var(--line)'},'ОКБСП · Винт М4×12 · Ø8,5');
  const role=options(el('select'),Object.keys(e.roles),draft.role,k=>e.roles[k]), family=el('select'), size=el('select'), bold=el('input',{type:'checkbox'}), italic=el('input',{type:'checkbox'}), same=button('Как общий шрифт',()=>{ delete draft.fonts[draft.role]; font(); },'quiet');
  const themes=()=>options(theme,Object.keys(e.names).filter(k=>draft.older||e.main.includes(k)||k===draft.theme),draft.theme,k=>e.names[k]);
  const preview=()=>{ const f=draft.fonts[draft.role]??draft.fonts.ui, c=colors(); Object.assign(sample.style,{background:c.surface,color:c.text,fontFamily:`"${f.family}"`,fontSize:f.size*.13+'rem',fontWeight:f.bold?700:400,fontStyle:f.italic?'italic':'normal'}); };
  const palette=()=>{ table.replaceChildren(...Object.entries(COLOR_NAMES).map(([k,name])=>{ const chip=el('input',{type:'color',value:colors()[k]}), code=el('input',{value:colors()[k],spellcheck:false});
    chip.oninput=()=>{ colors()[k]=code.value=chip.value; preview(); }; code.oninput=()=>{ const v='#'+code.value.trim().replace(/^#/,'').toLowerCase(); if(/^#[0-9a-f]{6}$/.test(v)){ colors()[k]=chip.value=v; preview(); } }; return el('label',{},el('span',{},name),chip,code); })); preview(); };
  const font=()=>{ const f=draft.fonts[draft.role]??draft.fonts.ui; options(family,e.fonts.includes(f.family)?e.fonts:[f.family,...e.fonts],f.family); options(size,e.sizes.map(String),String(f.size)); bold.checked=f.bold; italic.checked=f.italic; same.disabled=draft.role==='ui'||!(draft.role in draft.fonts); preview(); };
  const changed=()=>{ draft.fonts[draft.role]={family:family.value,size:+size.value,bold:bold.checked,italic:italic.checked}; font(); };
  for(const x of [family,size,bold,italic]) x.onchange=changed; role.onchange=()=>{ draft.role=role.value; font(); }; theme.onchange=()=>{ draft.theme=theme.value; palette(); }; older.onchange=()=>{ draft.older=older.checked; themes(); };
  themes(); font(); palette();
  return [el('div',{class:'fields'},field('Основа темы',theme),field('Группа текста',role),field('Шрифт',family),field('Размер, пт',size)),
    el('div',{class:'swatches',style:'gap:1.6rem;flex-wrap:wrap'},el('label',{class:'check'},older,'Прежние темы'),el('label',{class:'check'},bold,'Жирный'),el('label',{class:'check'},italic,'Курсив'),same),table,sample,
    el('div',{class:'swatches'},button('Сбросить цвета',()=>{ draft.palettes[draft.theme]={...e.standard[draft.theme]}; palette(); }),button('Применить тему',async()=>{ const r=await api('/theme/save',{theme:draft.theme,palettes:draft.palettes,fonts:draft.fonts}); if(r.error) return tell(r.text,true); applyTheme(r); const s=await api('/start'); A.start.themes=s.themes; tell('Тема применена.'); },'primary'))];
}
