'use strict';
/* Базы крепежа нет: окно всё равно открыто, объясняет причину и даёт выбрать папку. */
(async()=>{
  const s=await api('/start'); if(s.error) return say(s.text,true);
  const root=document.documentElement; for(const [k,v] of Object.entries(s.theme.colors)) root.style.setProperty('--'+k,v);
  root.classList.toggle('dark',s.theme.dark); root.style.colorScheme=s.theme.dark?'dark':'light'; document.querySelector('meta[name=theme-color]').content=s.theme.colors.header;
  if(s.zoom) root.style.setProperty('--k',s.zoom/100/devicePixelRatio);
  const why=el('p',{role:'status'},s.problem); let busy=false;
  const wait=()=>{ busy=true; why.textContent='База подключена, открываю программу…'; why.className=''; };
  const bad=text=>{ why.textContent=text; why.className='wrong'; };
  const open=async path=>{ const r=await api('/settings/library',{path}); r.error?bad(r.text):wait(); };
  const retry=async quiet=>{ if(busy) return; const r=await api('/retry'); if(r.opened) wait(); else if(!quiet) bad(r.error?r.text:r.problem+' Проверьте Яндекс Диск или сеть.'); };
  $('offline').replaceChildren(el('h1',{},'Не могу подключиться к базе'),why,...(s.library?[el('p',{class:'path'},s.library)]:[]),
    el('div',{class:'swatches'},button('Выбрать папку базы…',async()=>{ const r=await api('/settings/browse'); if(r.error) bad(r.text); else if(r.path) open(r.path); },'primary'),button('Повторить',()=>retry())),
    ...(s.recent.length?[el('div',{class:'recent'},el('span',{class:'muted'},'Подключали раньше'),...s.recent.map(x=>button(x,()=>open(x))))]:[]),
    el('p',{class:'muted'},'Можно выбрать копию базы на этом компьютере. Когда прежняя папка снова станет доступна, программа откроется сама.'));
  if(s.library) setInterval(()=>retry(true),3000);
})();
