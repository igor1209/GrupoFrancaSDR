# Regressão da voz e controles de segurança — 19/11/2026

## Comparação local

Comparei os arquivos ativos com `backup_local/voz_linux_20261118_171014/snapshot` (cópia local, sem restaurar o projeto). O `voice-capture.js` da cópia e o atual são idênticos. O projeto usa AudioWorklet PCM16 mono a 24 kHz, WebSocket local autenticado `/api/voice-browser/session` e OpenAI Realtime por WebSocket no backend; não usa WebRTC nesse teste. A saudação, captura e saída continuam no mesmo AudioContext do navegador.

O snapshot anterior interrompia em todo `input_audio_buffer.speech_started`. As alterações posteriores passaram a esperar a transcrição para evitar eco, e o marcador de reprodução passou a indicar o item realmente audível. Essa espera tornou uma fala contínua incapaz de parar imediatamente a saída: `speech_stopped` só vem quando o usuário para de falar. Respostas curtas e o áudio ainda na fila também podiam ser tratados como turno pendente, dando a impressão de que a IA não ouvia. Pausar toda a reprodução no primeiro sinal do VAD corrigiu a interrupção, mas provocou cortes por falsas detecções de eco.

Há uma mudança de segurança pertinente: o snapshot validava `idle_expires` a cada segundo de WebSocket. A sessão de voz ativa poderia ser fechada por inatividade HTTP, mesmo com PCM chegando. O código atual mantém validação de cookie, autorização, MFA e prazo absoluto, mas não aplica o prazo de inatividade HTTP ao WebSocket já estabelecido (`snapshot(..., enforce_idle=False)` no guard). Isso corrige aquele fechamento sem remover a segurança. **Não há evidência de que CORS, CSP ou rate limit estejam bloqueando os frames na sessão atual**: o servidor aceita o WebSocket, recebe PCM continuamente e obtém transcrições e respostas. Middleware HTTP não processa quadros binários do WebSocket.

## Evidência da sessão real (somente metadados)

- 16:57:51: PCM chegou ao backend; 49.152 bytes iniciais, RMS 0,0929. O backend encaminha cada quadro como `input_audio_buffer.append` em base64.
- 16:57:55: `speech_started` enquanto a IA tocava; RMS recente 0,3828, acima do limite de 0,1200. O navegador recebeu `speech_candidate` e parou a saída, mantendo captura.
- 16:57:58: `speech_stopped`, transcrição não vazia (34 caracteres), seguida por `response.create` e `response.created`. Essa troca prova entrada, detecção, transcrição e resposta real.
- 16:58:01: outro VAD durante a saída teve RMS 0,0955; a pausa antecipada foi suprimida para evitar corte por eco fraco.
- Em outras trocas houve `response.cancel` quando a geração ainda estava ativa, `conversation.item.truncate` do áudio não ouvido e novas respostas. O usuário confirmou que a IA parou e respondeu, mas relatou demora e, antes do filtro de energia, cortes falsos. A experiência final de cinco trocas e segunda sessão ainda precisa de confirmação humana.

Nenhum áudio, texto transcrito, chave ou cookie é escrito no log de eventos. `diagnostics/voice_events.log` contém somente horários, IDs efêmeros de resposta/item, contagens, RMS e decisões; tem permissão 0600 e rotação local.

## Ajustes aplicados

- `backend/voice/browser.py`: mantém recepção PCM e encaminhamento contínuos; acompanha estado de fala, item audível e resposta ativa; pausa somente após VAD com energia recente acima do nível de fundo; confirma interrupção persistente depois de a saída estar silenciosa; usa transcrição para respostas curtas; cancela resposta ativa, trunca o item ouvido e espera transcrição antes de criar a próxima. Resposta pendente aguarda a reprodução anterior drenar.
- `frontend/src/browserVoice.ts`: pausa somente os nós de saída e guarda o deslocamento já tocado, sem suspender AudioContext nem microfone; retoma desse ponto quando a detecção é eco; descarta somente o restante quando a fala humana é confirmada. Mantém cancelamento de eco do navegador ativo também com fone.
- `backend/tests/test_browser_voice.py` e `frontend/src/BrowserVoiceTest.test.tsx`: regressões direcionadas para interrupção sustentada, eco fraco, resposta curta, retomada sem perda de posição e sessão contínua.

## Proteções preservadas

Origem WebSocket em allowlist local, token de início, cookie de sessão, autorização por usuário, MFA, prazo absoluto, sessão única, validação de tamanho e frequência dos quadros, CSP restrita com `connect-src` local, headers, rate limit HTTP, segredos apenas no servidor e telefonia desativada. Nenhuma chamada, mensagem, campanha ou alteração comercial foi executada por esta correção.

## Validação e riscos residuais

Os testes direcionados passaram: 51 testes de backend e 7 subtestes; 31 testes de frontend; build TypeScript/Vite sem erro. A rota `/voice-capture.js` respondeu HTTP 200 e seu SHA-256 coincidiu com o fonte local. A sessão real provou PCM, VAD, transcrição e resposta, mas a qualidade perceptiva final depende do teste com voz humana no Firefox. O limite de energia pode atrasar uma interrupção feita muito baixo; a transcrição continua ativa e ainda pode confirmar a fala. Eco alto pode ultrapassar o limite; comparar o log de `early pause suppressed` e `speech_candidate` com a percepção do operador.

Para iniciar no Kali Linux: `cd "/home/igor/Projetos/Geral/GrupoFrancaSDR/GrupoFranca_Plataforma"` e `python3 iniciar.py`; abrir `http://127.0.0.1:8780` e recarregar com Ctrl+Shift+R após build novo. Testar com fone, opção de interrupção marcada, cinco trocas e reinício da sessão.
