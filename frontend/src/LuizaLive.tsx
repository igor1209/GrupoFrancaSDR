import {useEffect,useRef,useState} from 'react';
import {LiveVoiceSession} from './liveVoice';

export function LuizaLive({keyStatus}:{keyStatus:'configurada'|'ausente'}) {
  const session=useRef<LiveVoiceSession|null>(null);
  const mounted=useRef(true);
  const [active,setActive]=useState(false),[status,setStatus]=useState('Pronta para conversar');
  const [elapsed,setElapsed]=useState(0),[heard,setHeard]=useState(''),[latency,setLatency]=useState<number|null>(null);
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
    },()=>{session.current=null;if(mounted.current)setActive(false);});
    session.current=current;setActive(true);
    void current.start();
  }
  return <section className="card work-pad" aria-label="Conversa com a Luiza">
    <h2>Conversar com a Luiza</h2>
    <p>Converse pelo navegador com a Luiza, assistente virtual do Grupo França (GPT-Live, WebRTC). Consome créditos da
      OpenAI, sem telefonia, mensagens, agenda ou alteração de contatos. Use fones. Comece dizendo "alô";
      interrompa falando normalmente.</p>
    <p>Chave OpenAI no servidor: {keyStatus}.</p>
    {keyStatus==='ausente'&&<p>Configure a chave no processo do servidor e reinicie o serviço para habilitar a conversa.</p>}
    <p role="status">{status} · {elapsed}s decorridos</p>
    {latency!==null&&<p aria-label="Latência aproximada">Última resposta: ≈ {latency} ms após sua fala (medida no navegador)</p>}
    {heard&&<p aria-label="Última fala reconhecida">Você disse: {heard}</p>}
    <div className="gf-actions">
      <button className="btn" disabled={active||keyStatus==="ausente"} onClick={start}>Iniciar conversa com a Luiza</button>
      <button className="btn" disabled={!active} onClick={()=>void session.current?.stop()}>Encerrar conversa com a Luiza</button>
    </div>
  </section>;
}
