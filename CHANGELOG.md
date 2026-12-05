## Fase 1B — agentes com propostas pendentes (branch feat/agentes-fase1, não publicado)
- Regra única de temperatura em `backend/temperature.py`: frio até 2 fatos, morno de 3 a 5, quente a partir de 6. `next_action` não conta (é ação futura).
- Temperatura oficial (`gf_lead_temperature`) só muda por aprovação do gerente; sem ela, vale a base calculada na leitura.
- API de agentes `/api/agent/v1` (`backend/agent_api.py`): autenticação só por Bearer token, escopos `leads:read`, `facts:read`, `proposals:create:temperatura`. Não dá acesso a `/api/action` nem às rotas de sessão.
- Propostas pendentes (`gf_proposals`) com validação de evidência (o trecho precisa existir no fato), limite de um nível, bloqueio para contato bloqueado e uma proposta pendente por contato e tipo.
- Aprovação/rejeição só por `/api/action` (gerente, com sessão e MFA). Aprovação revalida a base; se os fatos mudaram, a proposta vira `obsoleta`.
- Auditoria: decisões humanas em `team_audit`; ações dos agentes em `gf_agent_audit` (inclusive tentativas negadas).
- Comando `python ferramentas.py agente-token <nome> [--escopos ...] [--revogar]`.
- Pendente (Fase 1C): tela de Aprovações no frontend. Pendente (1D): servidor MCP e ligação do Classificador.

# CHANGELOG

## 2026-11-25 (16ª etapa) — Painel completo da Luiza, latência e WhatsApp sugerido
- **Sessão real validada:** duas ferramentas paralelas (`record_info`) rodaram, `response.completed` chegou, a conversa seguiu 90 s sem erro; o contato ficou "morno" (3 de 8) com uma nota.
- Ligações individuais: lista "Conversas recentes da Luiza" (data, contato, duração, temperatura) para o gerente (`luiza_recent`).
- Selo de temperatura (Frio/Morno/Quente) ao lado da etapa do contato, em todas as telas que usam `Phase` (`lead_temperature` no estado, calculado pelo servidor, respeitando a carteira de cada usuário).
- Latência: o texto da resposta chegava antes do áudio e apagava o instante da fala; agora todo turno é medido (teste com relógio falso).
- 2b: ferramenta `suggest_whatsapp(category, consent)`: só com autorização do contato e contato não bloqueado, grava uma nota "Luiza · sugestão de WhatsApp"; **nunca envia** (o vendedor confirma na página WhatsApp, com prévia e trava de 10 s). Envio automático pela Luiza NÃO foi feito (decisão de Igor pendente). Agenda (2c) continua BLOQUEADA.
- Testes: backend 263 OK, frontend 59 OK, tsc e build OK. Falta validar com conversa real: sugestão de WhatsApp, lista e selo na tela.

## 2026-11-25 (15ª etapa) — Ferramentas rodaram; conversa caía por erro após a 2ª chamada paralela
- Log real: `record_info` (company, interest) executou no servidor, e 200 ms depois a OpenAI mandou `error` e o navegador encerrou. Causa provável (teste reproduz): o servidor enviava `response.create` após CADA chamada; com duas chamadas paralelas a primeira retomada deixava a segunda sem resposta.
- Correção: as respostas das chamadas pendentes são juntadas e enviadas com UM `response.create`, ao chegar `response.completed`/`response.done` ou, se o provedor não sinalizar, após 3 s.
- O erro do provedor agora é registrado (tipo, código e mensagem sem chave): `live sideband error type=... code=...`. Hipótese ainda NÃO confirmada com sessão real.
- Testes: backend 259 OK.

## 2026-11-25 (14ª etapa) — Primeira sessão real com ferramentas
- Log real da OpenAI: o canal paralelo (`/attach`) conectou e recebeu `session.delegation.created` e `response.event`; nenhuma ferramenta rodou (conversa de 27 s terminou logo após a delegação). O `session.id` na resposta existe (tools=True).
- Correção: com ferramentas no servidor o navegador respondia a delegação com "nenhuma consulta disponível" (`answered_delegations=1`), contradizendo o servidor. A resposta da sessão agora traz `tools`, e o navegador só responde delegações quando o servidor não roda ferramentas.
- Log: cada tipo de evento do canal paralelo é registrado uma vez por sessão, com o tipo interno dos envelopes (`response.event>response.output_item.done`); antes eram centenas de linhas de áudio.
- Testes: backend 256 OK, frontend 55 OK, tsc e build OK.

## 2026-11-25 (13ª etapa) — Correção: GF_LIVE_* não chegavam à rota da Luiza
- `environment()` só repassa `GF_VOICE_*`, então `GF_LIVE_TOOLS`, `GF_LIVE_DELEGATE_MODEL`, `GF_LIVE_MODEL` e `GF_LIVE_VOICE` eram ignorados (a sessão de 23:52 mostrou `tools=False` com a chave ligada). A rota agora lê `{**os.environ, **environment()}`. Teste novo usa o ambiente real (os anteriores o substituíam por um dicionário).
- A conversa de 76 s foi gravada em `gf_voice_sessions` com o contato escolhido (confirmado no banco).

## 2026-11-24 (12ª etapa) — Painel da Luiza na Visão geral (visão do gerente)
- Backend: `gf_voice_sessions` (uma linha por conversa: quando, quanto tempo, com quem; nunca a fala) gravada ao encerrar; `luiza_stats()` para 7/30/90 dias (conversas, +30 s, tempo, contatos, qualificados, temperatura); `state.luiza` só para o gerente. Qualificado = contato que disse ao menos uma informação; a temperatura (frio/morno/quente) indica a chance de fechar. O roteiro da Luiza ganhou tratamento de excelência para todos.
- Frontend: `LuizaFunnel.tsx` na Visão geral (filtro de período, 4 cartões, funil em escada, 2 taxas, temperatura), no estilo do painel existente; nada do que existia foi removido.
- Correção: a tela de Ligações mostrava "Chave: ausente" e desabilitava o botão enquanto os dados carregavam; agora mostra "verificando…".
- Testes: backend 253 OK, frontend 54 OK, tsc e build OK. Agendamentos/mensagens (2b/2c) e ligações atendidas/horas de pico (telefonia) ficaram de fora do funil, sem números inventados.

## 2026-11-24 (11ª etapa) — Luiza fase 2a: temperatura do lead calculada pelo servidor
- Ferramenta trocada de `record_result` (classificação escolhida pelo modelo) para `record_info(field, value)`: a Luiza registra cada informação dita (empresa, atividade, dificuldade, processo, interesse, decisor, prazo, próximo passo); o servidor guarda a última resposta por campo (`gf_lead_info`) e calcula frio (0–2), morno (3–5) ou quente (6–8) em `commercial.temperature`. O modelo não pode atribuir a temperatura.
- Quando a temperatura muda, grava uma nota no contato ("Luiza (voz): lead morno (3 de 8 informações)"). O log registra só o campo e a contagem, nunca o valor.
- Limiares (2/5) são uma proposta minha, ajustáveis; temperatura ainda não aparece como selo na interface.
- Testes: backend 250 OK. Não validado com sessão real.

## 2026-11-24 (10ª etapa) — Luiza fase 2a: qualificar o lead (desligada por padrão)
- `voice/live.py`: com `GF_LIVE_TOOLS=1` e um contato escolhido, a sessão declara `delegation.responses` com a ferramenta `record_result` (esquema reaproveitado de `voice/tools.py`); o servidor abre o canal paralelo documentado (`/v1/live/sessions/{id}/attach`), executa as chamadas e devolve o resultado (`function_call_output` + `response.create`), deduplicando por `event_id`. A chave e o CRM não chegam ao navegador.
- A ferramenta grava só uma mensagem "Luiza · sugestão para revisão do vendedor" no contato (checa carteira do usuário). Não muda etapa, não envia, não agenda.
- Interface: seletor "Contato para a Luiza qualificar (opcional)"; `lead_id` só vai na requisição quando escolhido.
- Agenda continua BLOQUEADA (decisão de Igor); WhatsApp (2b) e Google Calendar (2c) não iniciados.
- Testes: backend 249 OK, frontend 51 OK, tsc e build OK. **Formato real dos eventos, local do `session.id` na resposta e disponibilidade do modelo de delegação NÃO validados com a OpenAI** (a documentação não traz exemplo de função customizada no Live).

## 2026-11-24 (9ª etapa) — Limpeza estrutural: menos arquivos, sem duplicação
- **Bug corrigido:** `requirements.txt` não listava `httpx`, que `voice/live.py` importa em produção; uma instalação limpa não subiria. Adicionado, e `requirements-dev.txt` (só `-r` + `httpx`) removido.
- **Bug corrigido (teste vermelho→verde):** o verificador do banco tinha uma lista própria de permissões sem `voice` e acusava FALHA em todo gerente válido. Agora usa `backend.team.PERMISSIONS`.
- Unidos em `ferramentas.py` (subcomandos `chave`, `config`, `diagnostico`, `banco`, `microfone`, `testes`): `configurar_voz_linux.py`, `verificar_config_voz.py`, `diagnosticar_voz.py`, `verificar_plataforma.py`, `diagnosticar_microfone_local.py`, `verificar_testes_offline.py`.
- `iniciar_voz_publica.py` → `iniciar.py --publica`. `seguranca_local.py` → `backend/security.py` (`load_mfa_key`, `load_voice_key`, `valid_voice_key`; 2 testes novos).
- Removidos: `configuracao_local.py` (cofre DPAPI do Windows; no Linux era um no-op chamado por 3 scripts) e seus 2 testes. Documentos obsoletos `INSTALAR_ATUALIZACAO_WINDOWS.md` e `LIMPEZA_PROJETO.md`.
- `PROJECT_STATUS.md` + `PENDING.md` + `DECISIONS.md` → `ESTADO.md`. `test_instalacao_voz.py` → `test_ferramentas.py`.
- Backups antigos (`backup_local`, `backup_atualizacoes`, 218 MB) arquivados em `~/GrupoFrancaSDR_backups_antigos_20261124.tar.gz` (verificado: 6.846 arquivos, gzip íntegro) e removidos do projeto.
- Comandos novos: `python3 ferramentas.py testes` (antes `verificar_testes_offline.py`); `python3 iniciar.py --publica`.
- Testes: backend 241 OK, frontend 48 OK, tsc e build OK.

## 2026-11-24 (8ª etapa) — Correções da auditoria e arquivos que deviam estar juntos
- **Bug corrigido (teste vermelho→verde):** a Luiza chamava a OpenAI de forma bloqueante dentro de uma rota `async`; o servidor inteiro parava até 20 s. Agora roda em `run_in_threadpool` (`voice/live.py`).
- Origens permitidas e limite de 1,2 MB agora vêm de `security.py` (`LOCAL_ORIGINS`, `MAX_JSON_BYTES`); removidas as cópias em `main.py` e na Luiza, e os cabeçalhos repetidos do filtro `local_session`.
- Backups de início (`antes_react_*`) agora mantêm só os 10 mais recentes (`main.prune_backups`, com teste). **Na próxima inicialização os mais antigos serão apagados** (hoje são 43).
- Mensagem de falta do conector WhatsApp cita Node 22.12 e `npm ci` (com teste).
- Arquivos unidos, sem mudar comportamento: `service.py` e `workspace.py` → `commercial.py`; `session_gate.py` e `events_log.py` → `voice/live.py`; `Brand.tsx` → `components.tsx`; `assets.d.ts` → `vite-env.d.ts`; `correcoes.css` → `visual.css`; `ARCHITECTURE.md` → `README.md`; `ROADMAP.md` → `PENDING.md`.
- `arquivo_local/` movida para `backup_local/`. `backup_atualizacoes/` continua na raiz (pasta somente leitura).
- Testes: backend 239 OK, frontend 48 OK, tsc e build OK.

## 2026-11-24 (7ª etapa) — Enxugamento do projeto (comportamento idêntico)
- Backup Git criado: repositório privado `igor1209/GrupoFrancaSDR` (a árvore ativa agora tem histórico Git).
- Documentação: 8 documentos históricos movidos para `docs/historico/`; `LEIA_PRIMEIRO.md` removido (conteúdo no `README.md`); criado `CLAUDE.md` com o essencial para novas sessões.
- Código: removidos 11 imports sem uso no frontend (+9 `import React` em testes) e imports sem uso em 12 arquivos do backend; `tsc --noUnusedLocals` limpo.
- CSS: removidas regras de 37 classes sem uso (105 KB → 91 KB). Visual conferido pelo usuário: sem mudança.
- Logs de diagnóstico antigos movidos para `backup_local/logs_antigos_20261124/`.
- Mantidos de propósito: `instant` em `voice/api.py` (alvo de `patch` em 70 testes), scripts de linha de comando da raiz, telefonia desativada, `tzdata`.
- Removidos por serem só Windows (o sistema agora é Linux): 7 `.bat`, `Aplicar-Atualizacao.ps1` e `atualizar_instalacao.py` (+ 4 testes do instalador). Mensagem de `whatsapp.py` agora manda rodar `npm ci` em `whatsapp_bridge`. `Caddyfile.voice.example` e `LICENCAS_DEPENDENCIAS.txt` foram para `docs/`.
- Testes: backend 236 OK, frontend 48 OK, build OK. Recuperáveis pelo commit `424d3a7` no GitHub.

## 2026-11-20 (6ª etapa) — Unificação da Luiza e remoção do teste antigo
- Removidos: `backend/voice/browser.py` (rota WebSocket `/api/voice-browser/session`), `browser_policy.py`, `frontend/src/browserVoice.ts`, `BrowserVoiceTest.tsx(+test)`, `frontend/public/voice-capture.js` (movido para `diagnostics/` para a sonda de microfone), rota `/voice-capture.js`, e os testes `test_browser_voice.py`, `test_voice_fluidity.py`, `test_voice_tuning.py`. Backup completo em `backup_local/unificacao_luiza_20261120/`.
- Criados: `backend/voice/session_gate.py` (origens, `snapshot`, `safe_diagnostic`, movidos sem alteração de lógica), `backend/voice/events_log.py` (log de eventos), `backend/tests/test_voice_access.py` (testes de acesso/config/telefonia preservados), `frontend/src/LuizaLive.test.tsx`, `README.md`.
- Alterados: `live.py` (imports; sem `BUSY`), `main.py`, `Voice.tsx` (uma única seção da Luiza, com estado da chave), `LuizaLive.tsx`, `api.ts` (sem `voiceSessionToken`), `diagnosticar_microfone_local.py`, docs.
- CSP, MFA, origem, token, sessão única, prazo absoluto e telefonia desativada: inalterados.
- Testes: backend 240 passed (eram 282; 42 eram do código removido); frontend 48 passed (eram 69), build OK. NÃO executada conversa real nesta etapa.
- `chmod u+w` em `frontend/public` (autorizado).

## 2026-11-20 (5ª etapa) — Latência/travamento da Luiza: instrumentação e recuperação
- `backend/voice/live.py`: id de correlação (`cid`) por sessão; `/stop` registra tipos de evento e tempos (nunca texto), latências e delegações respondidas; `/stop` só libera a sessão se o `cid` for o da sessão ativa. Prompt: "NÃO HÁ FERRAMENTAS", sem delegação, conversa simples responde direto, cargo declarado (CEO) não concede acesso.
- `frontend/src/liveVoice.ts`: linha do tempo de eventos do data channel, resposta imediata a `session.delegation.created` (`session.thinking.append`, formato não verificado), alerta após 5 s e encerramento após 25 s sem áudio de resposta (`SLOW_MS`, `STALL_MS`).
- Testes: backend 282 passed; frontend 69 passed (11 arquivos). Não validado com a API real.

## 2026-11-20 (4ª etapa) — Luiza (GPT-Live + WebRTC), fase 1: só voz, rota paralela
- Novo `backend/voice/live.py`: `POST /api/voice-live/session` (troca SDP com `POST /v1/live/sessions`; chave só no servidor) e `POST /api/voice-live/stop` (métricas de latência, sem conteúdo). Reusa `snapshot()` (cookie, permissão `voice`, MFA, roteiro aprovado, operação pausada), origem permitida, token `X-SDR-Token` do middleware e sessão única (900 s). Config: `GF_LIVE_MODEL` (padrão `gpt-live-1.1`), `GF_LIVE_VOICE` (`bossa`|`tempo`|`marin`), chave `GF_VOICE_OPENAI_API_KEY` (existente). Ligado em `backend/main.py`.
- Novo frontend: `liveVoice.ts` (WebRTC, data channel `oai-events`, eco/ruído do navegador, medição aproximada de latência), `LuizaLive.tsx` (aparece em Ligações quando a chave está configurada), ligado em `Voice.tsx`.
- Realtime atual (`browser.py`, `browserVoice.ts`) INTACTO como reserva. CSP/permissões NÃO alteradas.
- Testes: backend 275 passed (`test_voice_live.py`, 7 testes, 1 red→green); frontend 66/67 (3 novos em `liveVoice.test.ts`; 1 timeout de agenda por carga, passa isolado), build OK.
- Não testado: qualquer chamada real ao GPT-Live, áudio real, CSP com WebRTC no navegador. `chmod u+w frontend/src` (autorizado).

## 2026-11-20 (3ª etapa) — Ajuste configurável de VAD e papel pt-BR
- `backend/voice/browser.py`: `vad_silence_ms()` lê `GF_VOICE_VAD_SILENCE_MS` (limite 400–2000, padrão 1200); a sessão e o log de latência usam o valor efetivo. Prompt do modo teste ganha papel "profissional brasileiro, sotaque neutro de São Paulo".
- Novo `backend/tests/test_voice_tuning.py` (red→green). Backend: 268 passed. Servidor precisa reiniciar.
- Não testado: efeito real na latência e na naturalidade.

## 2026-11-20 (2ª etapa) — Isolamento do security.log e conferência do patch
- `backend/security.py`: caminho do log configurável por `GF_SECURITY_LOG` (padrão inalterado). `verificar_testes_offline.py` e `backend/tests/conftest.py` apontam para diretório temporário. Novo `backend/tests/test_security_log_isolation.py`.
- Copiados para `backend/tests/`: `conftest.py`, `test_voice_fluidity.py` (faltavam).
- `chmod u+w` em `backend`, `backend/tests`, `backend/voice` (autorizado).
- Testes: backend 264 passed; frontend vitest 64 passed, build OK. Não testado: sessão de voz real.

## 2026-11-20 — Fluidez do teste de voz (sem mudança de comportamento de segurança)
Arquivos: `backend/voice/browser.py`, `verificar_testes_offline.py`; novos `backend/tests/conftest.py`, `backend/tests/test_voice_fluidity.py`. Backup dos originais: `backup_local/fluidez_baseline_20261120/`.

- Baseline do eco passa a ignorar janelas com fala VAD; cai de imediato e sobe devagar; limiar com piso 0,12 e teto 0,25 (`barge_threshold`, `update_baseline`).
- `is_playback_echo(..., near_end_loud)`: respostas de 1–2 palavras com nível claramente acima do vazamento do alto-falante não são eco.
- Log de latência por turno e novos campos na linha de transcrição (somente métricas, sem conteúdo).
- Log de eventos configurável por `GF_VOICE_EVENT_LOG`; testes gravam em diretório temporário (pytest via conftest, runner offline via variável).
- Preservados: autenticação, MFA, origem, token, prazo absoluto, sessão única, limites de quadro, CSP, telefonia desativada.
- Testes: 262 passed, 52 subtests (baseline 253). Red→green demonstrado no código original (baseline 0,358; `tudo bem` = eco).
- Não testado: sessão real com provedor, frontend.
