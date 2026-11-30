// Pagina delle impostazioni: nome, cervello, modelli locali, voce, moduli, aggiornamenti.
const J=(tag,at,...fig)=>{const e=document.createElement(tag);for(const k in at||{}){if(k==='onclick')e.onclick=at[k];else if(k==='value')e.value=at[k];else e.setAttribute(k,at[k])}e.append(...fig.filter(f=>f!=null));return e};
let impTab='generale',impDati=null,impTimer=null;
const TABS=[['generale','Generale'],['cervello','Cervello'],['modelli','Modelli locali'],['voce','Voce'],['moduli','Moduli'],['aggiorna','Aggiornamenti']];
function msg(t,err){const m=$('impMsg');m.textContent=t||'';m.style.color=err?'#ff9a9a':'#7cf5a0'}
async function apriImp(){$('imp').hidden=false;const d=await(await fetch('/api/impostazioni')).json();impDati=d;$('impVer').textContent='v'+d.versione;
  if(!d.modificabile)msg('Per cambiare le impostazioni apri Jarvis dal computer su cui gira.',true);else msg('');disegnaTab()}
function chiudiImp(){$('imp').hidden=true;clearInterval(impTimer)}
$('ingranaggio').onclick=apriImp;$('impX').onclick=chiudiImp;addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('imp').hidden)chiudiImp()});
function disegnaTab(){const n=$('impTab');n.replaceChildren(...TABS.map(([k,v])=>J('button',{type:'button',class:k===impTab?'sel':'',onclick:()=>{impTab=k;disegnaTab()}},v)));
  clearInterval(impTimer);const c=$('impCorpo');c.replaceChildren();({generale:tGen,cervello:tCerv,modelli:tMod,voce:tVoce,moduli:tModuli,aggiorna:tAgg})[impTab](c)}
function campo(c,chiave,etic,tipo,ph){const v=impDati.valori[chiave];const seg=v&&typeof v==='object';
  const i=J('input',{type:tipo||'text',placeholder:seg?(v.presente?'•••••• (già impostata: scrivi per cambiarla)':(ph||'')):(ph||''),value:seg?'':(v||''),'data-k':chiave,autocomplete:'off'});
  c.append(J('label',{},etic),i);return i}
async function salva(c){const valori={};c.querySelectorAll('[data-k]').forEach(i=>{const k=i.dataset.k,v=impDati.valori[k];
    if(v&&typeof v==='object'){if(i.value.trim())valori[k]=i.value.trim()}else if(i.value!==(v||''))valori[k]=i.value});
  if(!Object.keys(valori).length){msg('Nessuna modifica.');return}
  const r=await invia_('/api/impostazioni',{valori});if(r.ok){msg('Salvato.'+(r.riavvio?' Riavvia Jarvis per usare la nuova porta/rete.':''));const d=await(await fetch('/api/impostazioni')).json();impDati=d;disegnaTab();aggiornaServizi()}else msg(r.errore||'Non salvato.',true)}
const pulsSalva=c=>c.append(J('p',{}),J('button',{type:'button',class:'p',onclick:()=>salva(c)},'Salva'));
function sel(c,chiave,etic,opz,corr){const s=J('select',{'data-k':chiave},...opz.map(([v,t])=>{const o=J('option',{value:v},t);return o}));s.value=corr;c.append(J('label',{},etic),s)}
function tGen(c){campo(c,'NOME','COME TI CHIAMA','text','Andrea');campo(c,'TITOLO','TITOLO','text','signore');campo(c,'LAT','LATITUDINE (meteo)','text','45.46');campo(c,'LON','LONGITUDINE (meteo)','text','9.19');
  campo(c,'JARVIS_HOST','ACCESSO (127.0.0.1 = solo questo PC, 0.0.0.0 = anche telefono in casa)','text','127.0.0.1');campo(c,'JARVIS_PORTA','PORTA','text','8765');pulsSalva(c)}
function tCerv(c){c.append(J('p',{},'Jarvis sceglie da solo: di norma il cloud (leggero per il PC); se manca la rete o la chiave passa al locale. Posta e appunti vanno prima al locale.'));
  sel(c,'MOTORE','CERVELLO',[['auto','Automatico (consigliato)'],['cloud','Solo cloud'],['locale','Solo locale (Ollama)']],impDati.valori.MOTORE||'auto');
  sel(c,'PRESTAZIONI','PRESTAZIONI',[['auto','Automatico'],['leggera','Leggera (PC datati)'],['normale','Normale']],impDati.valori.PRESTAZIONI||'auto');
  campo(c,'GROQ_API_KEY','CHIAVE GROQ (gratis su console.groq.com)','password');campo(c,'GEMINI_API_KEY','CHIAVE GEMINI (gratis su aistudio.google.com)','password');
  campo(c,'TELEGRAM_BOT_TOKEN','TELEGRAM: TOKEN DEL BOT','password');campo(c,'TELEGRAM_CHAT_ID','TELEGRAM: ID CHAT');campo(c,'TAVILY_API_KEY','RICERCA WEB: CHIAVE TAVILY (facoltativa)','password');campo(c,'GMAIL_INDIRIZZO','POSTA: INDIRIZZO GMAIL');campo(c,'GMAIL_PASSWORD_APP','POSTA: PASSWORD PER LE APP DI GOOGLE','password');campo(c,'OLLAMA_URL','INDIRIZZO OLLAMA','text','http://127.0.0.1:11434');pulsSalva(c)}
async function tMod(c){const aggiorna=async()=>{const d=await(await fetch('/api/modelli')).json();c.replaceChildren();
    const hw=d.hardware,p=d.profilo;c.append(J('p',{},`Questo PC: ${hw.ram_gb} GB di RAM, ${hw.core} core. Profilo ${p.nome}.`));
    if(!d.ollama){c.append(J('p',{},"Ollama non è acceso o non è installato: scaricalo da ollama.com, poi torna qui per scegliere i modelli."))}
    c.append(J('label',{},'INSTALLATI'));
    if(!d.installati.length)c.append(J('p',{},'Nessun modello installato.'));
    for(const m of d.installati)c.append(J('div',{class:'r'},J('b',{},m.nome+(m.nome===d.attivo?'  ● in uso':'')),J('small',{},m.gb+' GB'),
      J('button',{type:'button',onclick:async()=>{await invia_('/api/modelli',{azione:'usa',nome:m.nome});aggiorna()}},'Usa'),
      J('button',{type:'button',class:'x',onclick:async()=>{if(confirm('Cancellare '+m.nome+'?')){await invia_('/api/modelli',{azione:'cancella',nome:m.nome});aggiorna()}}},'Cancella')));
    c.append(J('label',{},'DA SCARICARE'));
    for(const m of d.suggeriti){if(m.installato)continue;const s=d.scarichi[m.nome],inCorso=s&&!s.fatto;
      const troppo=p.leggera&&m.gb>4.6;
      c.append(J('div',{class:'r'},J('b',{},m.nome),J('small',{},m.gb+' GB · '+m.nota+(troppo?' · pesante per questo PC':'')),
        inCorso?J('div',{class:'bar'},J('i',{style:'width:'+s.pct+'%'})):null,
        inCorso?J('button',{type:'button',class:'x',onclick:async()=>{await invia_('/api/modelli',{azione:'annulla',nome:m.nome});aggiorna()}},'Annulla'):
        J('button',{type:'button',class:'p',onclick:async()=>{await invia_('/api/modelli',{azione:'scarica',nome:m.nome});aggiorna()}},s&&s.errore?'Riprova':'Scarica'),
        s&&s.errore&&s.fatto?J('small',{},s.errore):null))}
    const k=J('input',{placeholder:'altro modello (es. phi3:mini)'});c.append(J('div',{class:'r'},k,J('button',{type:'button',onclick:async()=>{if(k.value.trim()){await invia_('/api/modelli',{azione:'scarica',nome:k.value.trim()});aggiorna()}}},'Scarica')));
    if(d.installati.length===0||Object.values(d.scarichi).some(x=>!x.fatto)){impTimer=setTimeout(()=>{if(impTab==='modelli'&&!$('imp').hidden)aggiorna()},1500)}};
  aggiorna()}
function tVoce(c){c.append(J('p',{},'Voce locale (Kokoro): gratuita e senza rete. Se il modello non è scaricato usa la voce di Gemini.'));
  sel(c,'VOCE_LOCALE','VOCE',(impDati.voci||[]).map(v=>[v,v[0].toUpperCase()+v.slice(1)]),impDati.voce);pulsSalva(c);
  c.append(J('button',{type:'button',onclick:()=>parla('Buongiorno, sono Jarvis. Questa è la mia voce.')},'Prova la voce'))}
async function tModuli(c){const aggiorna=async()=>{const d=await(await fetch('/api/moduli')).json();c.replaceChildren();
    c.append(J('p',{},'I moduli insegnano cose nuove a Jarvis. Descrivi cosa deve saper fare: il codice viene scritto, controllato e provato; si attiva solo se lo confermi.'));
    const i=J('input',{placeholder:'es. un modulo che genera una password sicura'});
    c.append(J('div',{class:'r'},i,J('button',{type:'button',class:'p',onclick:async e=>{if(!i.value.trim())return;e.target.disabled=true;msg('Creo il modulo…');const r=await invia_('/api/moduli',{azione:'crea',descrizione:i.value});msg(r.ok?'Pronto: '+r.risposta:'Non riuscito: '+(r.errore||''),!r.ok);aggiorna()}},'Crea')));
    if(!d.moduli.length)c.append(J('p',{},'Nessun modulo.'));
    for(const m of d.moduli)c.append(J('div',{class:'r'},J('b',{},m.nome+(m.attivo?'':'  (in attesa)')),J('small',{},m.descrizione+' · "'+m.parole.join('", "')+'"'),
      m.attivo?null:J('button',{type:'button',class:'p',onclick:async()=>{await invia_('/api/moduli',{azione:'installa',nome:m.nome});aggiorna()}},'Installa'),
      J('button',{type:'button',class:'x',onclick:async()=>{await invia_('/api/moduli',{azione:'rimuovi',nome:m.nome,in_attesa:!m.attivo});aggiorna()}},'Rimuovi')))};
  aggiorna()}
async function tAgg(c){c.append(J('p',{},'Controllo…'));const d=await(await fetch('/api/aggiornamenti')).json();c.replaceChildren();
  c.append(J('p',{},'Versione installata: '+d.versione));
  if(d.errore){c.append(J('p',{},d.errore+'.'))}
  else if(d.nuova){c.append(J('p',{},'Disponibile la versione '+d.ultima+'.'),J('p',{},d.note||''),J('button',{type:'button',class:'p',onclick:async e=>{e.target.disabled=true;msg('Aggiorno…');const r=await invia_('/api/aggiornamenti',{azione:'installa'});msg(r.messaggio||r.errore||'',!r.ok)}},'Aggiorna ora'))}
  else c.append(J('p',{},'Sei all\'ultima versione.'));
  c.append(J('p',{},'Le tue impostazioni, chiavi, moduli e appunti non vengono mai toccati dall\'aggiornamento.'))}

