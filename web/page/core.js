'use strict';
/* Общее: запросы к Python, сообщения, меню, подсказки, окна. */
const $=id=>document.getElementById(id), TOKEN=location.search.slice(1);
const num=v=>v==null?'—':String(+(+v).toPrecision(6)).replace('.',',');
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const rem=()=>parseFloat(getComputedStyle(document.documentElement).fontSize);
const zoom=()=>rem()/10;

async function api(path,data={}){
  try{
    const reply=await fetch(path,{method:'POST',headers:{'X-Token':TOKEN},body:JSON.stringify(data)});
    return await reply.json();
  }catch{ return {error:true,lost:true,text:'Программа закрыта. Запустите её заново.'}; }
}
function el(tag,props={},...children){
  const node=document.createElement(tag);
  for(const [key,value] of Object.entries(props)){
    if(value==null||value===false) continue;
    if(key==='class') node.className=value;
    else if(key==='data') Object.assign(node.dataset,value);
    else if(key==='tip') node.dataset.tip=value;
    else if(key in node&&key!=='list'&&key!=='form') node[key]=value;
    else node.setAttribute(key,value===true?'':value);
  }
  node.append(...children.flat().filter(x=>x!=null&&x!==false));
  return node;
}
const icon=name=>{ const s=document.createElementNS('http://www.w3.org/2000/svg','svg'); s.setAttribute('aria-hidden','true'); s.innerHTML=`<use href="#i-${name}"/>`; return s; };
const button=(text,click,kind='',symbol)=>el('button',{type:'button',class:kind,onclick:click},symbol&&icon(symbol),text);
const iconButton=(symbol,tip,click,kind='')=>{ const b=el('button',{type:'button',class:'icon '+kind,tip,'aria-label':tip.split('\n')[0],onclick:click}); b.append(icon(symbol)); return b; };
function options(select,values,current,caption=x=>x){
  select.replaceChildren(...values.map(v=>el('option',{value:v,selected:v===current},caption(v))));
  select.disabled=values.length<2; return select;
}
const field=(caption,control)=>el('label',{class:'field'},el('span',{},caption),control);
let radioGroup=0;
function chips(caption,values,current,format,choose){
  const name='r'+(++radioGroup);
  return el('fieldset',{},caption&&el('legend',{},caption),el('div',{class:'chips'},values.map(v=>
    el('label',{},el('input',{type:'radio',name,checked:v===current,onchange:()=>choose(v)}),format(v)))));
}

function say(text,bad=false){ $('status').textContent=text??''; $('status').className=bad?'bad':''; }

/* Меню: {text,run,items,swatch,mark,off} или null — разделитель. */
let menus=[];
function closeMenus(from=0){ menus.splice(from).forEach(m=>m.remove()); }
function menu(x,y,items,level=0,back){
  closeMenus(level);
  const box=el('div',{class:'menu',role:'menu',popover:'manual'});
  for(const item of items){
    if(!item){ if(box.lastChild&&box.lastChild.tagName!=='HR') box.append(el('hr')); continue; }
    const row=el('button',{type:'button',role:'menuitem',class:item.items?'sub':'',disabled:item.off});
    if(item.mark!==undefined) row.append(el('span',{class:'mark'},item.mark?'✓':''));
    if(item.swatch){ const i=el('i'); i.style.background=item.swatch; row.append(i); }
    row.append(item.text);
    const open=focus=>{ const r=row.getBoundingClientRect(); menu(r.right-4,r.top-6,item.items,level+1,r); if(focus) menus[level+1].querySelector('button')?.focus(); };
    row.onmouseenter=()=>item.items?open():closeMenus(level+1);
    row.onclick=()=>{ if(item.items) return open(true); closeMenus(); item.run?.(); };
    row.onkeydown=e=>{ if(e.key==='ArrowRight'&&item.items){ open(true); e.stopPropagation(); } };
    box.append(row);
  }
  if(box.lastChild?.tagName==='HR') box.lastChild.remove();
  if(!box.children.length) return;
  /* Поверх открытого окна меню должно лежать внутри него. */
  ([...document.querySelectorAll('dialog[open]')].pop()??document.body).append(box);
  box.showPopover();
  const r=box.getBoundingClientRect();
  if(x+r.width>innerWidth-6) x=back?back.left-r.width+4:innerWidth-r.width-6;
  box.style.left=Math.max(6,x)+'px'; box.style.top=Math.max(6,Math.min(y,innerHeight-r.height-6))+'px';
  menus[level]=box;
  if(!level) box.querySelector('button')?.focus();
}
const menuAt=(node,items)=>{ const r=node.getBoundingClientRect(); menu(r.left,r.bottom+4,items); };
addEventListener('pointerdown',e=>{ if(menus.length&&!e.target.closest('.menu')) closeMenus(); },true);
addEventListener('blur',()=>closeMenus());
addEventListener('keydown',e=>{
  if(!menus.length) return;
  const box=menus[menus.length-1], rows=[...box.querySelectorAll('button:not(:disabled)')], at=rows.indexOf(document.activeElement);
  if(e.key==='ArrowDown'||e.key==='ArrowUp'){ rows[(at+(e.key==='ArrowDown'?1:-1)+rows.length)%rows.length]?.focus(); }
  else if(e.key==='Escape'||(e.key==='ArrowLeft'&&menus.length>1)) closeMenus(e.key==='Escape'?0:menus.length-1);
  else if(e.key==='Tab') closeMenus(); else return;
  e.preventDefault(); e.stopPropagation();
},true);

/* Подсказки: первая с задержкой, соседние сразу. */
let tipBox,tipTimer,tipSeen=0;
function hideTip(){ clearTimeout(tipTimer); if(tipBox){ tipBox.remove(); tipBox=null; tipSeen=Date.now(); } }
document.addEventListener('pointerover',e=>{
  const node=e.target.closest?.('[data-tip]'); hideTip(); if(!node||e.buttons) return;
  tipTimer=setTimeout(()=>{
    if(!node.isConnected) return;
    tipBox=el('div',{class:'tip',popover:'manual'},node.dataset.tip);
    ([...document.querySelectorAll('dialog[open]')].pop()??document.body).append(tipBox); tipBox.showPopover();
    const r=node.getBoundingClientRect(), t=tipBox.getBoundingClientRect();
    tipBox.style.left=clamp(r.left+r.width/2-t.width/2,6,innerWidth-t.width-6)+'px';
    tipBox.style.top=(r.bottom+6+t.height>innerHeight?r.top-t.height-6:r.bottom+6)+'px';
  },Date.now()-tipSeen<400?0:450);
});
document.addEventListener('pointerdown',hideTip,true);

/* Окно двигается за заголовок и не уходит за край. */
function movable(box,head){
  let from=null, at=[0,0];
  head.addEventListener('pointerdown',e=>{ if(e.button) return; const r=box.getBoundingClientRect(); from=[e.clientX,e.clientY,...at,r]; head.setPointerCapture(e.pointerId); });
  head.addEventListener('pointermove',e=>{
    if(!from) return; const [x,y,left,top,r]=from;
    at=[left+clamp(e.clientX-x,Math.min(0,60-r.right),Math.max(0,innerWidth-60-r.left)),top+clamp(e.clientY-y,-r.top,Math.max(0,innerHeight-50-r.top))];
    box.style.translate=at.map(v=>v+'px').join(' ');
  });
  for(const name of ['pointerup','pointercancel']) head.addEventListener(name,()=>{ from=null; });
}
/* Окно с кнопками. accept возвращает false, чтобы окно осталось открытым. */
function dialog(title,body,{ok='Сохранить',cancel='Отмена',accept,left,width,enter=true,closing}={}){
  const wrong=el('p',{class:'wrong',role:'alert'}), box=el('dialog',{class:'box'});
  const confirm=ok&&button(ok,()=>run(),'primary');
  let working=false;
  async function run(){
    if(working) return; working=true; confirm.disabled=true; wrong.textContent='';
    let result; try{ result=await accept?.(); }catch(error){ result={error:true,text:error.message}; }
    working=false; confirm.disabled=false;
    if(result?.error) wrong.textContent=result.text; else if(result!==false) box.close();
  }
  const head=el('h2',{},title); movable(box,head);
  box.append(head,el('div',{class:'body'},body,ok?wrong:null),
    el('div',{class:'buttons'},left&&el('div',{class:'left'},left),cancel&&button(cancel,()=>leave()),confirm));
  const leave=async()=>{ if(!closing||await closing()) box.close(); };
  box.oncancel=e=>{ e.preventDefault(); leave(); };
  if(width) box.style.width=width;
  if(ok&&enter) box.addEventListener('keydown',e=>{ if(e.key==='Enter'&&!e.defaultPrevented&&!/TEXTAREA|BUTTON/.test(e.target.tagName)){ e.preventDefault(); run(); } });
  box.onclose=()=>{ box.remove(); box.closed?.(); };
  document.body.append(box); box.showModal();
  box.run=run; box.wrong=wrong; box.confirm=confirm;
  return box;
}
const ask=(title,text,yes='Да',no='Нет')=>new Promise(done=>{
  let answer=false;
  const box=dialog(title,el('p',{class:'text',style:'white-space:pre-line;max-width:48rem'},text),{ok:yes,cancel:no,accept(){ answer=true; }});
  box.closed=()=>done(answer);
});
const inform=(title,text)=>new Promise(done=>{ dialog(title,el('p',{class:'text',style:'white-space:pre-line;max-width:52rem'},text),{ok:'Понятно',cancel:''}).closed=done; });
function prompt(title,caption,value,accept,ok='Сохранить'){
  const input=el('input',{value:value??'',spellcheck:false});
  const box=dialog(title,field(caption,input),{ok,width:'46rem',accept:()=>accept(input.value)});
  input.select(); return box;
}

/* Команда КОМПАСу. Ответ может быть вопросом, окном размера или текстом. */
let busy=false;
async function command(path,data,waiting='КОМПАС-3D выполняет команду…'){
  if(busy) return {}; busy=true; document.dispatchEvent(new Event('busy')); say(waiting);
  const result=await api(path,data);
  busy=false; document.dispatchEvent(new Event('busy'));
  if($('status').textContent===waiting) say('');
  return handle(result);
}
async function handle(result){
  if(result.ask){
    say('');
    if(await ask(result.title,result.ask)) return command(result.path,result.answer);
    if(result.decline) return command(result.path,result.decline);
    say(result.no??''); return result;
  }
  if(result.text) say(result.text,result.error);
  if(result.alert) inform(result.error?'Не всё получилось':'База крепежа',result.alert);
  if(result.report) inform(result.warning?'Библиотека обновлена, есть замечания':'Библиотека обновлена',result.report);
  watch(); return result;
}

/* Перетаскивание из окна: за мышью следит Python, он же проверяет, где отпустили кнопку. */
function draggable(node,start){
  let from=null;
  node.addEventListener('pointerdown',e=>{ if(!e.button) from=[e.clientX,e.clientY,e]; });
  node.addEventListener('pointermove',async e=>{
    if(!from||!(e.buttons&1)||Math.hypot(e.clientX-from[0],e.clientY-from[1])<5) return;
    const payload=start(from[2]); from=null;
    if(!payload) return;
    try{ node.setPointerCapture(e.pointerId); }catch{}
    dragOut(payload);
  });
  for(const name of ['pointerup','pointercancel']) node.addEventListener(name,()=>{ from=null; });
}
async function dragOut(payload){
  hideTip(); document.body.classList.add('drag');
  const result=await api('/drag',payload);
  document.body.classList.remove('drag');
  if(!result.inside) return handle(result);
}
const later=(wait,action)=>{ let timer; return (...args)=>{ clearTimeout(timer); timer=setTimeout(()=>action(...args),wait); }; };
async function copyText(text){ try{ await navigator.clipboard.writeText(text); say('Скопировано: '+text); }catch{ say('Не удалось скопировать',true); } }
