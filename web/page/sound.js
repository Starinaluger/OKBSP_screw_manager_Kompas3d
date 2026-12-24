'use strict';
/* Щелчок барабанов. Файл кладёт человек, папка открывается из настроек. */
const Sound={
  on:true, volume:50, stamp:null, name:'', error:'', buffer:null, skip:0, last:0, voice:null,
  async load(){
    const r=await api('/sound'); if(r.error){ this.error=r.text; return; }
    this.on=r.on; this.volume=r.volume; this.stamp=r.stamp; this.name=r.name; this.error=r.problem; this.buffer=null;
    if(!r.data) return;
    try{
      this.audio??=new AudioContext({latencyHint:'interactive'});
      this.buffer=await this.audio.decodeAudioData(Uint8Array.from(atob(r.data),c=>c.charCodeAt(0)).buffer);
      /* Тишина в начале файла запаздывала бы за колесом. */
      const wave=this.buffer.getChannelData(0); let peak=0; for(const v of wave) peak=Math.max(peak,Math.abs(v));
      const first=wave.findIndex(v=>Math.abs(v)>peak*.03); this.skip=Math.max(0,first/this.buffer.sampleRate-.002);
      if(!peak) this.error='В файле тишина.';
    }catch{ this.buffer=null; this.error='Файл не читается. Подойдут WAV, MP3 и OGG.'; }
  },
  /* Быстрое вращение: новый щелчок гасит прежний, чтобы длинный звук не сливался в гул. */
  play(always){
    if(!this.buffer||!(this.on||always)) return; const a=this.audio, now=performance.now(); if(now-this.last<22) return; this.last=now;
    if(a.state!=='running') a.resume();
    const t=a.currentTime; if(this.voice){ this.voice.level.gain.setTargetAtTime(0,t,.005); this.voice.source.stop(t+.04); }
    const source=new AudioBufferSourceNode(a,{buffer:this.buffer}), level=new GainNode(a,{gain:(this.volume/100)**2}); source.connect(level).connect(a.destination); source.start(t,this.skip); this.voice={source,level};
  }
};
/* Страница «Звук» в настройках. */
function soundPage(set,tell){
  const status=el('p',{class:'muted'}), on=el('input',{type:'checkbox',checked:Sound.on,onchange:()=>{ Sound.on=on.checked; set('sound',on.checked); if(on.checked) Sound.play(); }});
  const level=el('input',{type:'range',min:5,max:100,step:5,value:Sound.volume}), shown=el('span',{class:'muted'},Sound.volume+' %');
  level.oninput=()=>{ Sound.volume=+level.value; shown.textContent=level.value+' %'; }; level.onchange=()=>{ set('soundVolume',+level.value); Sound.play(true); };
  const say=()=>{ status.textContent=Sound.name?`Ваш файл: ${Sound.name}. ${Sound.error}`:Sound.error||'Сейчас звучит встроенный щелчок.'; status.className=Sound.error?'wrong':'muted'; }; say();
  return [el('label',{class:'check'},on,'Щелчок при прокрутке барабанов'),field('Громкость',el('div',{class:'swatches'},level,shown)),status,
    el('div',{class:'swatches'},button('Открыть папку звука',async()=>{ const r=await api('/sound/folder'); if(r.error) tell(r.text,true); }),button('Проверить звук',async()=>{ await Sound.load(); say(); Sound.play(true); })),
    el('p',{class:'muted'},'Чтобы поставить свой звук, положите в папку файл «Щелчок.wav». Можно и «Щелчок.mp3» или «Щелчок.ogg». Лучше всего короткий звук, до 0,1 секунды.')];
}