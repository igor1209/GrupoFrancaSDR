import {useEffect,useRef,useState} from 'react';
import {LiveVoiceSession} from './liveVoice';

export function LuizaLive({keyStatus,leads=[]}:{keyStatus:'configurada'|'ausente'|'verificando';leads?:{id:number;name:string;company:string}[]}) {
  const session=useRef<LiveVoiceSession|null>(null);
  const mounted=useRef(true);
  const [active,setActive]=useState(false),[status,setStatus]=useState('Pronta para conversar');
  const [leadId,setLeadId]=useState(''),[elapsed,setElapsed]=useState(0),[heard,setHeard]=useState(''),[latency,setLatency]=useState<number|null>(null);
  useEffect(()=>{
    mounted.current=true;
    return ()=>{mounted.current=false;void session.current?.stop();session.current=null;};
  },[]);
  function start(){
    if(session.current)return;
    setHeard('');setLatency(null);
    const current=new LiveVoiceSession(notice=>{
      if(!mounted.current)return;
      setStatus(notice.status);setElapsed(notice.elapsed);
      if(notice.heard)setHeard(notice.heard);
      if(notice.latencyMs!==undefined)setLatency(notice.latencyMs);
    },()=>{session.current=null;if(mounted.current)setActive(false);},leadId?Number(leadId):undefined);
    session.current=current;setActive(true);
    void current.start();
  }
  return <section className="card work-pad" aria-label="Conversa com a Luiza">
    <h2>Conversar com a Luiza</h2>
    <p>Converse pelo navegador com a Luiza, assistente virtual do Grupo França (GPT-Live, WebRTC). Consome créditos da
      OpenAI, sem telefonia, mensagens, agenda ou alteração de contatos. Use fones. Comece dizendo "alô";
      interrompa falando normalmente.</p>
    <p>Chave OpenAI no servidor: {keyStatus==='verificando'?'verificando…':keyStatus}.</p>
    {keyStatus==='ausente'&&<p>Configure a chave no processo do servidor e reinicie o serviço para habilitar a conversa.</p>}
    {leads.length>0&&<label>Contato para a Luiza qualificar (opcional)<select value={leadId} disabled={active} onChange={e=>setLeadId(e.target.value)}><option value="">Nenhum: só conversar</option>{leads.map(l=><option key={l.id} value={l.id}>{l.company||l.name}</option>)}</select></label>}
    <p role="status">{status} · {elapsed}s decorridos</p>
    {latency!==null&&<p aria-label="Latência aproximada">Última resposta: ≈ {latency} ms após sua fala (medida no navegador)</p>}
    {heard&&<p aria-label="Última fala reconhecida">Você disse: {heard}</p>}
    <div className="gf-actions">
      <button className="btn primary" disabled={active||keyStatus!=="configurada"} onClick={start}>Iniciar conversa com a Luiza</button>
      <button className="btn" disabled={!active} onClick={()=>void session.current?.stop()}>Encerrar conversa com a Luiza</button>
    </div>
  </section>;
}
