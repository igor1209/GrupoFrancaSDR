# Fluidez do teste de voz local

## Evidência e mudança

### Interrupções falsas com a opção de voz marcada

O backend anterior interrompia a resposta após 300 ms de `input_audio_buffer.speech_started`, mesmo sem transcrição confirmada. O microfone continuava enviando áudio durante a fala da IA; eco do alto-falante podia acionar esse VAD. Além disso, `current_item` permanecia apontando para o último trecho da IA depois que a resposta terminava. Agora o frontend informa ao backend qual trecho está realmente audível, e o backend só interrompe após receber a transcrição da fala capturada. Trechos que reproduzem as palavras da IA são identificados como eco, descartados da conversa e não geram resposta. O VAD não cria respostas automaticamente; uma transcrição útil cria uma única resposta. O reconhecimento introduz alguma latência na interrupção, mas evita cortar a própria fala da IA por uma detecção de 300 ms. Logs registram o item audível, o tamanho da transcrição e a decisão de eco, sem registrar conteúdo de fala ou credenciais.

O código anterior iniciava o próximo `AudioBufferSourceNode` somente no callback `onended` do nó atual. Qualquer atraso nesse callback ou na chegada do próximo chunk podia abrir uma lacuna. O backend também enviava `interrupt` e descartava o restante da resposta no primeiro evento `input_audio_buffer.speech_started`, inclusive para detecções breves. Esses são dois mecanismos concretos de corte encontrados no fonte; não existe um log anterior com timestamps que permita atribuir a pausa observada de aproximadamente um segundo exclusivamente a um deles.

O frontend retém o primeiro chunk por 350 ms, agenda todos os buffers recebidos em tempos consecutivos no mesmo `AudioContext` e deixa `onended` apenas para limpeza. O `AudioBuffer` permanece a 24 kHz; o `AudioBufferSourceNode` faz a conversão para a taxa do contexto na thread de áudio. `finish_audio` espera a fila esvaziar. O VAD não corta a resposta; no modo de interrupção, o backend confere a transcrição antes de interromper. O provedor não cancela nem cria respostas automaticamente no modo navegador. Um pedido de parada ou erro real continua encerrando imediatamente.

## Logs e validação

### Correção da falsa fila de 45 segundos

Depois do agendamento antecipado, `bufferedSeconds()` somava o tempo até o início de cada nó futuro junto com a duração dele. Isso contava os mesmos segundos repetidamente: uma resposta de poucos segundos podia parecer exceder 45 segundos e encerrar a sessão. Agora a fila é a soma dos buffers ainda não agendados com **uma única distância** entre `AudioContext.currentTime` e o fim agendado (`playbackCursor`). O log `limite real da fila excedido` inclui a duração calculada se ocorrer um excesso verdadeiro. Um teste reproduz 30 chunks chegando durante a reprodução sem encerramento; outro confirma que 46 segundos realmente enfileirados continuam protegidos pelo limite.

O console do navegador mostra `chunk recebido`, `chunk agendado`, `chunk concluído`, `fila sem áudio disponível` e `reprodução interrompida`, com timestamps e tamanhos, sem áudio bruto nem chave. O terminal do servidor mostra os eventos Realtime e os intervalos entre deltas. O build servido em `127.0.0.1:8780` respondeu 200 e corresponde ao novo asset; `/voice-capture.js` corresponde ao fonte.

Passaram 15 testes direcionados do frontend (incluindo 30 segundos de PCM sintético agendados continuamente, jitter inicial, drenagem de `finish_audio`, interrupção e segunda sessão), 24 testes direcionados do backend e 53 testes do frontend em execução completa com timeout de teste ampliado. O build Vite passou. A primeira execução da suíte completa em paralelo com o build teve um timeout isolado de agenda; a execução separada passou integralmente.

Em 19/11, 28 testes direcionados do backend e 57 testes do frontend passaram; a suíte ampliada de backend passou com 102 testes. O build TypeScript/Vite passou. O servidor local foi reiniciado com a configuração já presente no processo, sem exibir a chave, e respondeu 200 para `/`, `/voice-capture.js` e o novo asset. Nenhuma sessão real com o provedor foi iniciada; a validação com voz humana precisa ser feita pelo operador e pode consumir créditos. Recarregue a página antes do teste e compare `speech_started`, `transcription completed` e `confirmed barge-in` no log local com `estado da reprodução` no console. Não copie valores de credenciais ou transcrições para relatórios.

## Reteste com fone em 19/11

O diagnóstico isolado no Firefox capturou 70 quadros PCM em seis segundos, RMS de 0,3660, contexto único a 48 kHz. O log da sessão real confirmou PCM no backend (RMS de 0,0399 em uma tentativa e 0,1334 em outra) e transcrições úteis de 28 e 36 caracteres. Portanto, o microfone e o transporte local funcionam. O sistema usa o dispositivo de entrada padrão do Linux sem `deviceId` fixo; o PipeWire apresentou uma única entrada analógica. Não foi necessária alteração global de dispositivo.

O mesmo log mostrou transcrições curtas de 6 e 10 caracteres durante a fala da IA que acionaram `confirmed barge-in`, cancelaram a resposta e descartaram deltas seguintes. A correção exige frase com quatro ou mais palavras e pelo menos 16 caracteres, ou um pedido explícito de parada, para interromper uma fala em andamento. Respostas curtas entram na conversa sem cortar o áudio; o backend espera a resposta atual terminar antes de criar outra. O detector de silêncio do teste de navegador passou de 600 para 1200 ms para reduzir fragmentação. Quando a transcrição da própria IA ainda não está disponível, o filtro de eco deixa de presumir que toda fala capturada é eco. A transcrição útil agora aparece somente na tela local como `Você disse`, sem ser gravada em logs ou no banco.

Validação automatizada após essas mudanças: 248 testes de backend e 52 subtestes passaram, 20 testes direcionados da captura/frontend passaram, e build TypeScript/Vite passou. A validação humana com fone foi solicitada e deve confirmar se as respostas permanecem completas; resultados anteriores ao reinício não validam o novo backend.

### Interrupção voluntária após alguns segundos

No reteste com fone, o operador confirmou que a frase apareceu corretamente em `Você disse`, mas a IA continuou falando mesmo após pedido de interrupção. A causa no código era o limite de 0,5 s aplicado ao marcador de áudio audível: após meio segundo, o backend ignorava o `playing_item` ainda informado pelo navegador e tratava “espere” como fala fora da reprodução. O marcador agora permanece válido até o navegador informar que o trecho deixou de tocar. Um teste reproduziu o defeito com mais de dois segundos de reprodução antes de “Espere” (falhou antes, passou após a correção). A suíte completa passou com 249 testes e 52 subtestes. Falta o reteste humano com o novo processo para confirmar a interrupção voluntária e a resposta subsequente.

No reteste seguinte, o usuário informou ter dito “Consegue me escutar?”: a tela mostrou a frase, mas a IA continuou. Essa pergunta tinha três palavras e a regra anterior exigia quatro para interrupção. A regra passou a aceitar três palavras com ao menos 16 caracteres, preservando a rejeição dos fragmentos de 6 e 10 caracteres observados como falsos disparos. Um comando isolado “espere” agora interrompe o trecho e deixa a sessão em escuta, sem `response.create` imediato. Testes reproduziram ambos os defeitos antes das mudanças e passaram depois. Resultado local: 250 testes de backend e 52 subtestes, 22 testes de voz do frontend e build Vite/TypeScript aprovados. A validação real destas duas alterações está pendente do reteste com o operador.

## 20/11/2026 — Evidência medida no log e correções

Fonte: `diagnostics/voice_events.log` (somente metadados). Dos ~2.400 registros, a maior parte era de execuções automatizadas de teste; as sessões humanas são poucas (16:48–16:58 e 17:10 de 19/11). A partir desta versão os testes gravam em arquivo temporário (`GF_VOICE_EVENT_LOG`).

**Fato 1 — limiar de interrupção contaminado.** Na sessão de 16:58 o log mostra `threshold=0.3583`, o que só é alcançável com baseline 0,224; com fone e IA falando, o usuário calado mede 0,012–0,057. O baseline era atualizado por janelas de 2 s que continham a própria fala do usuário (primeira amostra sem suavização) e decaía só 20% por janela. Resultado: interrupção mais suave (rms 0,034–0,096) suprimida por vários segundos. Reproduzido no código original: baseline 0,358 → limiar 0,573. Correção: janelas com fala VAD não atualizam o baseline; ele cai de imediato e sobe devagar; o limiar tem teto de 0,25.

**Fato 2 — eco por texto descartava resposta curta legítima.** `is_playback_echo("tudo bem", "…Tudo bem? …")` retornava eco independentemente do nível de voz. Correção: para transcrições de 1–2 palavras, se o pico de captura durante a fala ficou acima de max(0,08; 1,5×baseline), é fala do usuário. Três ou mais palavras mantêm a regra anterior. **Hipótese não provada:** o trecho de 17:10:18 (18 caracteres, `echo=True`) pode ter sido eco real ou fala do usuário; o log não distingue. Os novos campos `peak_rms`, `baseline_rms` e `near_end_loud` na linha de transcrição permitirão decidir no próximo teste.

**Fato 3 — latência medida (sessão 17:10).** Do fim da fala (VAD, +1200 ms de silêncio configurado) até o primeiro áudio no servidor: ~1,7 s (transcrição ~0,57 s, criação ~0,22 s, 1º delta ~0,4 s), mais ~0,35 s de jitter buffer no navegador. Estimativa do que o usuário percebe: ~2,9 s, dos quais ~2,1 s são escolhas locais (1200 ms de silêncio, espera pela transcrição, buffer). Nenhum valor foi alterado: o aumento de 600 para 1200 ms foi feito para reduzir fragmentação e a troca exige teste humano. Agora cada turno registra `turn latency vad_silence_ms / stop_to_transcript_ms / stop_to_created_ms / stop_to_first_audio_ms`.

**Fato 4 — respostas longas.** Na sessão de 17:10 a resposta somou ~17 s de áudio (828 kB PCM), contra a instrução de respostas curtas; não alterado por depender do roteiro aprovado.

**Validação:** 262 testes de backend (253 anteriores + 9 novos) e 52 subtestes passaram em pytest e em `verificar_testes_offline.py`. Nenhuma sessão com o provedor foi iniciada. **Depende de reteste humano com fone:** interrupção de fala suave, resposta curta sobre a saudação e comparação das latências no log.


## 20/11/2026 (2ª sessão humana, pós-patch) — latência e voz
**Fato (log, 15:43–15:44, 2 linhas `turn latency`):**
| Turno | VAD (fixo) | fala→transcrição | fala→response.created | fala→1º áudio | +jitter | Percebido* |
|---|---|---|---|---|---|---|
| 1 (limpo) | 1200 | 611 | 838 | 2582 | 350 | ≈ 4,1 s |
| 2 (contaminado: resposta enfileirada atrás de outra, 1962 ms até created) | 1200 | 810 | 1962 | 5068 | 350 | ≈ 6,6 s (não representativo) |
*Percebido = 1200 + fala→1º áudio + 350. `speech_stopped` só chega depois dos 1200 ms de silêncio.
Só 1 turno limpo: amostra insuficiente para medir média. No turno 1: VAD 29%, espera da transcrição 611 ms (15%), tempo do modelo de `response.created` ao 1º áudio ≈ 1744 ms (42%, não controlável localmente), jitter 350 (8%). `near_end_loud=True` com peak 0,593 vs baseline 0,175 (fala do usuário passou a ser reconhecida); `speech_candidate` com limiar 0,25 (teto) funcionou.
Dois trechos de 0 chars/`echo=True` (15:43:52 e :56) com peak 0,186 e 0,377: possível eco/ruído; não analisado além disso.
**Documentação oficial (developers.openai.com, lida 20/11):** `silence_duration_ms` padrão 500; menor = responde antes, mas pode entrar em pausas curtas. `semantic_vad` existe (`eagerness` low/medium/high; máx. 8/4/2 s) e aceita `create_response`/`interrupt_response`; a página não afirma ganho de latência nem modelo usado. Não encontrei `noise_reduction` na página de VAD.
**Implementado:** `GF_VOICE_VAD_SILENCE_MS` (400–2000; padrão 1200 inalterado) e log com o valor efetivo. NÃO mudei o padrão: não há dados sobre pausas internas dos falantes.
**Recomendações (ordem ganho/risco), a testar por você:** (1) `GF_VOICE_VAD_SILENCE_MS=800` (−400 ms, risco de cortar pausas; o filtro de pausa precoce e o eco continuam); (2) jitter 350→200 ms (−150 ms, risco de picotar; checar `gap_ms` nos `audio.delta`); (3) testar `semantic_vad` (sem ganho comprovado, exige reescrever o gate de eco/barge-in); (4) iniciar resposta sem esperar a transcrição ganharia ~600 ms mas remove a proteção contra eco/corte falso: NÃO recomendado sem novo desenho.
**Voz:** ver DECISIONS.md. Realtime tem 10 vozes (marin/cedar recomendadas); nenhuma declarada como brasileira. As vozes pt-BR `bossa`/`tempo` são do GPT-Live (outra API). Só instrução de papel pt-BR/São Paulo foi adicionada: efeito NÃO validado.

## 20/11/2026 — travamento de 80–90 s na Luiza (frase "Eu sou o CEO...")
**Fato (log 16:27:47–16:29:22, 95 s):** 7 turnos medidos, 344/1540/569/2800/2088/961/1737 ms (mediana 1540; métrica aproximada: último delta de transcrição → primeiro áudio audível). O turno do travamento não aparece: nunca houve áudio audível depois dele. O servidor não registrou nada no intervalo: o tráfego é navegador↔OpenAI e os eventos do data channel não eram logados.
**Fato (código):** a sessão não definia `delegation` (documentação: omitido = `client`), não registrava ferramentas, e o prompt base mandava usar `lead_context`/`human_review`/`end_conversation`. O cliente ignorava `session.delegation.created`.
**HIPÓTESE (não provada):** o modelo delegou a frase ao cliente e ficou esperando resposta que nunca veio. É compatível com o sintoma, mas o ponto exato do atraso NÃO foi identificado; a instrumentação nova serve para provar ou descartar isso no próximo teste (procure `live event ... type=session.delegation.created` e `slow_response`/`stalled`).
**Mitigações (não validadas em áudio real):** prompt sem ferramentas e com conversa simples direta; resposta imediata a delegação; alerta em 5 s; encerramento em 25 s.
**Não observável pela API documentada:** início do processamento do modelo, início de reprodução e cancelamento (não há eventos documentados); esses itens ficam aproximados pelo analisador de áudio do navegador.

## 20/11/2026 — diagnóstico solicitado para a Luiza (evidência do repositório e do log)
- Implementação atual: OpenAI Realtime (`gpt-realtime-2.1`) por WebSocket do servidor, captura AudioWorklet PCM16 24 kHz, reprodução própria. Não usa Web Speech API nem sintetizador do navegador.
- A premissa "a IA fala mas falha ao ouvir/receber interrupção" NÃO se confirma nos logs de 20/11: há `transcription completed` com `near_end_loud=True` e `confirmed barge-in` (sessão coral/VAD 800). CSP `connect-src` inclui `ws://127.0.0.1:8780`, `Permissions-Policy: microphone=(self)`; nada de CORS/WebRTC foi alterado. O que ocorreu: 2 trechos `chars=0 echo=True` (15:43:52/:56) e uma sessão que terminou durante fala (`speech_pending=True`).
- GPT-Live (docs oficiais): sem `turn_detection`, eco ou cancelamento configuráveis; interrupção é do modelo. Latência não declarada. Ver `DECISIONS.md`.
