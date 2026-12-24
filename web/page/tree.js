'use strict';
/* Дерево рисует только видимые строки: 20 тысяч материалов листаются так же, как 40 папок.
   Строка: {id,label,depth,parent,folder,open,star,color,ink,dot,note}. */
class Tree{
  constructor(box,actions){
    this.box=box; this.on=actions; this.rows=[]; this.selected=null; this.drag=null;
    this.area=el('div',{class:'rows'}); box.append(this.area);
    box.addEventListener('scroll',()=>this.paint());
    new ResizeObserver(()=>this.paint()).observe(box);
    box.addEventListener('click',e=>{
      const row=this.at(e); if(!row||this.moved) return;
      if(e.target.closest('.star')) return this.on.star(row.id);
      if(e.target.closest('.twist')&&row.folder) return this.on.toggle(row.id,!row.open);
      this.select(row.id);
    });
    box.addEventListener('dblclick',e=>{ const row=this.at(e); if(row&&!e.target.closest('.star,.twist')) this.on.double?.(row); });
    box.addEventListener('contextmenu',e=>{
      e.preventDefault();
      const key=!e.clientX&&!e.clientY||e.button!==2, row=key?this.row(this.selected):this.at(e);
      const r=key&&this.area.querySelector('.sel')?.getBoundingClientRect();
      this.on.menu(row?.id??'',r?r.left+20:e.clientX,r?r.bottom:e.clientY);
    });
    box.addEventListener('keydown',e=>this.key(e));
    box.addEventListener('pointerdown',e=>{
      this.moved=false; const row=this.at(e);
      if(!e.button&&row&&!e.target.closest('.star,.twist')) this.drag={row,x:e.clientX,y:e.clientY,on:false};
    });
    box.addEventListener('pointermove',e=>this.pull(e));
    box.addEventListener('pointerup',e=>this.drop(e));
    box.addEventListener('pointercancel',()=>this.stop());
    addEventListener('keydown',e=>{ if(e.key==='Escape'&&this.drag?.on) this.stop(); });
  }
  get height(){ return 3.2*rem(); }
  row(id){ return this.rows.find(x=>x.id===id); }
  at(e){ const node=e.target.closest?.('.row'); return node&&this.rows[+node.dataset.i]; }
  show(rows,selected,{keep=true,empty=''}={}){
    /* Выбранная строка остаётся на том же месте экрана, когда список вокруг неё меняется. */
    const h=this.height, old=this.rows.findIndex(x=>x.id===selected), offset=old*h-this.box.scrollTop;
    const seen=old>=0&&offset>=0&&offset<this.box.clientHeight;
    this.rows=rows; this.selected=selected; this.empty=empty;
    this.area.style.height=rows.length*h+'px';
    this.area.style.minWidth=this.width(rows)+'px';
    if(keep&&seen&&selected!=null){ const now=rows.findIndex(x=>x.id===selected); if(now>=0) this.box.scrollTop=now*h-offset; }
    this.paint();
  }
  paint(){
    const h=this.height, first=Math.max(0,Math.floor(this.box.scrollTop/h)-4), last=Math.min(this.rows.length,first+Math.ceil(this.box.clientHeight/h)+9);
    const nodes=[];
    for(let i=first;i<last;i++){
      const x=this.rows[i], node=el('div',{class:'row'+(x.id===this.selected?' sel':''),role:'treeitem',data:{i},'aria-level':x.depth+1,
        'aria-selected':String(x.id===this.selected),'aria-expanded':x.folder?String(!!x.open):null});
      node.style.top=i*h+'px'; if(!x.path) node.style.paddingLeft=x.depth*1.4+'rem';
      if(x.color){ node.classList.add('tinted'); node.style.background=x.color; node.style.color=x.ink; }
      if(x.path) node.append(...x.path.map((more,n)=>el('i',{class:'branch'+(more?' on':'')+(n===x.path.length-1?' tip-end':'')})));
      node.append(el('span',{class:'twist'+(x.open?' open':'')+(x.folder?'':' leaf')}));
      if(x.path) node.append(icon(x.folder?'tree':'box'));
      if(x.dot){ const dot=el('i',{class:'dot'}); dot.style.background=x.dot; node.append(dot); }
      node.append(el('span',{class:'name'},el(x.folder?'b':'span',{},x.label),x.note&&el('small',{},x.note)));
      const star=el('span',{class:'star'+(x.star?' set':'')}); star.append(icon('star')); node.append(star);
      if(this.mark?.id===x.id) node.classList.add(this.mark.side);
      nodes.push(node);
    }
    if(!this.rows.length&&this.empty) nodes.push(el('p',{class:'none'},this.empty));
    this.area.replaceChildren(...nodes);
  }
  /* Ширина самой длинной строки: рисуются не все, поэтому подписи измеряются отдельно. */
  width(rows){
    const css=getComputedStyle(this.box), font=`${css.fontSize} ${css.fontFamily}`, r=rem(); let most=0;
    if(font!==this.font){ this.font=font; this.widths=new Map(); this.pen??=document.createElement('canvas').getContext('2d'); }
    for(const x of rows){
      const key=(x.folder?'b':'')+x.label+(x.note??''); let w=this.widths.get(key);
      if(w===undefined){ this.pen.font=(x.folder?'650 ':'')+font; w=this.pen.measureText(x.label+(x.note?'  '+x.note:'')).width; this.widths.set(key,w); }
      most=Math.max(most,w+(x.depth*1.4+(x.path?x.depth&&!x.folder?6:7.4:x.dot?7.4:5.6))*r);
    }
    return Math.ceil(most);
  }
  see(id){
    const i=this.rows.findIndex(x=>x.id===id), h=this.height; if(i<0) return;
    if(i*h<this.box.scrollTop) this.box.scrollTop=i*h;
    else if((i+1)*h>this.box.scrollTop+this.box.clientHeight) this.box.scrollTop=(i+1)*h-this.box.clientHeight;
  }
  select(id){ this.selected=id; this.see(id); this.paint(); this.on.select(id); }
  key(e){
    const i=this.rows.findIndex(x=>x.id===this.selected), row=this.rows[i], page=Math.floor(this.box.clientHeight/this.height)-1;
    const go={ArrowDown:i+1,ArrowUp:i-1,Home:0,End:this.rows.length-1,PageDown:i+page,PageUp:i-page}[e.key];
    if(go!==undefined){ const x=this.rows[clamp(go,0,this.rows.length-1)]; if(x) this.select(x.id); }
    else if(e.key==='ArrowRight'&&row?.folder&&!row.open) this.on.toggle(row.id,true);
    else if(e.key==='ArrowLeft'&&row){ if(row.folder&&row.open) this.on.toggle(row.id,false); else if(this.row(row.parent)) this.select(row.parent); }
    else if(e.key===' '&&row) this.on.star(row.id);
    else return;
    e.preventDefault();
  }
  pull(e){
    const d=this.drag; if(!d||!(e.buttons&1)) return;
    if(!d.on){
      if(Math.hypot(e.clientX-d.x,e.clientY-d.y)<5) return;
      d.on=this.moved=true; try{ this.box.setPointerCapture(e.pointerId); }catch{}
      const out=this.on.out?.(d.row); if(out) dragOut(out); else document.body.classList.add('drag');
    }
    const r=this.box.getBoundingClientRect(), inside=e.clientX>=r.left&&e.clientX<r.right&&e.clientY>=r.top&&e.clientY<r.bottom;
    const y=(e.clientY-r.top+this.box.scrollTop)/this.height, target=inside?this.rows[Math.floor(y)]:null;
    const side=target&&target.id!==d.row.id?this.on.place?.(d.row,target,y%1):null;
    const mark=side?{id:target.id,side}:null;
    if(mark?.id!==this.mark?.id||mark?.side!==this.mark?.side){ this.mark=mark; this.paint(); }
  }
  drop(){
    const {drag,mark}=this; this.stop();
    if(drag?.on&&mark) this.on.move(drag.row.id,mark.id,mark.side);
  }
  stop(){ this.drag=null; document.body.classList.remove('drag'); if(this.mark){ this.mark=null; this.paint(); } }
}
const tokens=(text,norm)=>text.split(/\s+/).filter(Boolean).map(norm);
