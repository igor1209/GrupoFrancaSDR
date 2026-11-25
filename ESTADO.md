# ESTADO — GrupoFrancaSDR

Inventário, pendências e decisões vivos do projeto. Histórico de mudanças: `CHANGELOG.md`.

## Inventário técnico

Classificação: CONCLUÍDO · PARCIALMENTE IMPLEMENTADO · PENDENTE · BLOQUEADO · NÃO VALIDADO.
"Concluído" = código + testes automatizados passando. Nada abaixo foi validado com chamada telefônica, conta Google ou provedor reais, salvo onde dito.

Atualização 24/11: projeto enxugado (docs históricos em `docs/historico/`, imports e CSS sem uso removidos); backup Git em `igor1209/GrupoFrancaSDR`. Ver `CHANGELOG.md`.

### Fonte de verdade do código
| Local | Conteúdo | Situação |
|---|---|---|
| `~/Projetos/Geral/GrupoFrancaSDR/GrupoFranca_Plataforma` | Plataforma completa (backend, frontend, `backend/voice/`, testes, docs) | **Árvore ativa.** `.git` sem `config` legível: remoto e commits NÃO confirmados |
| `~/GRUPO-FRANCA-CLOUD` (clone de `igor1209/GRUPO-FRANCA`) | Plataforma 1.8.1 **sem** `backend/voice/`; `voice-capture.js` diferente (sem worklet) | **Defasado.** Um `pull`/push cruzado pode sobrescrever a voz |
| `~/backup-voz-local-20261118-075843` | `main.py` com voz + worklet antigo (3 arquivos) | Backup histórico |
| `~/GrupoFrancaSDR` | Somente `sdr.sqlite3` e 36 backups automáticos | Dados |

### Stack verificada
FastAPI 0.121.2 + SQLite; React/TypeScript/Vite; ponte WhatsApp em Node (`whatsapp_bridge`); Twilio 9.12.0, OpenAI Realtime por WebSocket; MFA TOTP; Argon2. Versão do app: 1.8.1.

### Inventário
| Área | Status | Evidência |
|---|---|---|
| Contatos, funil, carteiras, usuários, permissões, distribuição | CONCLUÍDO (testes) | `test_team.py`, `test_commercial.py`, `test_core.py` |
| Importação CSV com prévia/duplicados | CONCLUÍDO (testes) | `test_commercial.py` |
| Google Agenda (OAuth, visões, reservas, conflitos, 1.8.1) | CONCLUÍDO (testes com doubles); **NÃO VALIDADO** com conta real nem atualizador Windows | `test_google_accounts.py`, `test_calendar_view.py`, `ENTREGA_AGENDA_1_8_1.md` |
| WhatsApp (sessões separadas) | PARCIALMENTE: código e ponte existem; **NÃO VALIDADO** em sessão real nesta auditoria | `whatsapp.py`, `whatsapp_bridge/` |
| Segurança local (MFA, CSP, rate limit, origem, sessão) | CONCLUÍDO (testes); riscos residuais em `docs/historico/SECURITY_AUDIT.md`; servidor ativo em 8780 pode estar anterior às mudanças | `test_security.py` |
| SDR de IA por texto/cadência | PARCIALMENTE (código existe; qualidade conversacional não medida) | `franca_ai.py`, `commercial.py` |
| Teste de voz no navegador (OpenAI Realtime, local) | PARCIALMENTE: transporte e transcrição provados em log real; **fluidez NÃO VALIDADA por humano** | `browser.py`, `browserVoice.ts`, `voice_events.log` |
| SDR de voz telefônico (Twilio Media Streams + Realtime, fila, worker, orçamento, bloqueios) | PARCIALMENTE: implementado e testado com doubles; **nenhuma chamada real** | `stream.py`, `public.py`, `worker.py`, `store.py`, `test_voice.py` |
| Reserva/reagendamento/retorno por voz | **BLOQUEADO/desativado** no servidor (validação semântica de data/hora falada pendente) | `docs/historico/PROGRESSO_SDR.md` |
| Banco de dados local | Voz migrada (migrações 1–2), operação **pausada**, 4 versões aprovadas, 0 chamadas, orçamento 0, `exposure_verified=False` | `sdr.sqlite3` (somente leitura) |

### Testes (20/11, sandbox, Python 3.13)
- Baseline reproduzido: 253 passed, 52 subtests.
- Após esta etapa: **262 passed**, 52 subtests (pytest e `ferramentas.py testes`).
- 6ª etapa: backend **240 passed**; frontend **48 passed**, build OK. Teste antigo removido; Luiza GPT-Live é a única conversa por navegador. Reteste humano pendente.
- 5ª etapa: backend **282 passed**; frontend **69 passed**. Latência/travamento da Luiza: instrumentado, causa NÃO provada, sem validação real.
- 4ª etapa: backend **275 passed**; frontend vitest 66/67 (timeout de agenda sob carga), build OK. Luiza/GPT-Live: código e testes com doubles, **NÃO VALIDADO** com a API real.
- 3ª etapa: backend **268 passed** (inclui `test_voice_tuning.py`).
- 2ª etapa: backend **264 passed** (262 + 2 de isolamento do security.log). Frontend: vitest **64 passed**, `npm run build` OK (um teste de agenda estoura 5 s sob carga na 1ª execução; passa isolado).

### Problemas conhecidos
Ver `PENDING.md`.

## Pendências e bloqueios

### Enxugamento (24/11) — concluído
- Backups antigos arquivados e removidos do projeto: `~/GrupoFrancaSDR_backups_antigos_20261124.tar.gz` (76 MB, 6.846 arquivos, integridade verificada). Há também `BACKUP_ANTES_SDR_20261105_230935` na pasta pai (fora do projeto).
- Pendente (decisão): `chmod u+w` para limpar `__pycache__`; `ruff` como ferramenta de desenvolvimento.

### Corrigidos nesta etapa (aguardam reteste humano)
- Limiar de interrupção contaminado pela fala do usuário (log: 0,3583). → NÃO VALIDADO por humano.
- Resposta curta ("tudo bem") descartada como eco. → NÃO VALIDADO por humano.
- Testes poluíam `diagnostics/voice_events.log`. → corrigido e testado.

### Resolvido em 20/11 (2ª etapa)
- Patch de fluidez conferido: `browser.py` já idêntico ao backup; `conftest.py` e `test_voice_fluidity.py` ainda NÃO estavam em `backend/tests/` (pastas `backend*` estavam somente-leitura, modo 505; `chmod u+w` autorizado por Igor). Copiados: 262 passed.
- Poluição de `diagnostics/security.log` por testes: corrigida (`GF_SECURITY_LOG`; teste `test_security_log_isolation.py`, red→green). Runner: 264 passed; log não cresceu. Execução direta com `python -m unittest` (sem runner/pytest) ainda grava no log real.
- Frontend: vitest 64 passed (re-run), build OK. Na 1ª execução, 1–2 testes de `VisualAgenda.test.tsx` estouraram 5 s sob carga; isolados e na re-execução passam (flaky por tempo, causa não investigada).

### 20/11 — 2ª sessão humana
- Latência percebida ≈ 4,1 s no único turno limpo (ver `docs/historico/DIAGNOSTICO_FLUIDEZ_VOZ.md`). Falta reteste com `GF_VOICE_VAD_SILENCE_MS=800` e mais turnos (≥5 limpos, sem enfileirar respostas).
- Voz robótica: instrução de papel brasileiro adicionada, NÃO validada. Decisão de provedor/voz (GPT-Live `bossa`/`tempo`, ou TTS externo) pendente de Igor.
- `security.log` cresceu +2 linhas durante o uso real do servidor (esperado; não são testes).

### 20/11 — unificação
- Interface: "restaurar a original" = nenhuma regressão visual encontrada: o clone antigo só difere do atual por painéis de voz e UI de MFA/sessões; `.git` da árvore ativa é um diretório vazio (sem histórico). Mantidos os painéis (decisão de Igor).
- Reteste humano da Luiza após a unificação (botão único, voz, interrupção, latência) ainda NÃO feito.
- Perdida cobertura de testes do gate de eco/barge-in do Realtime (código removido de propósito; a rota GPT-Live não usa esse gate).
- CSP ainda permite `worker-src blob:` (era do worklet); apertar é mudança de segurança a decidir separadamente.
- Refatorações maiores (`Platform.tsx` 60 KB, `commercial.py` 58 KB, `Workplace.tsx`, `voice/store.py`, `Voice.tsx`) não feitas: sem necessidade comprovada e alto risco; fazer por tema, com testes.

### Luiza — travamento de 80–90 s (20/11)
- Causa NÃO provada (hipótese: delegação cliente sem resposta). Reteste humano: repita "Eu sou o CEO do Grupo França", depois 5 trocas e uma interrupção; envie as linhas `live event`/`live session` do log (cid). Se aparecer `delegation_answered` mas o travamento persistir, o formato de `session.thinking.append` está errado e precisa de verificação na documentação/erro `error` do canal.
- Teste de ferramenta externa e timeouts por ferramenta (testes E/F do pedido) ficam para a fase 2: não existem ferramentas nesta rota.

### Luiza fase 2 (ferramentas)
- 2a qualificar (frio/morno/quente pelo servidor; código pronto, desligado por padrão, NÃO validado com sessão real): ver CHANGELOG 10ª e 11ª etapas. Falta: selo de temperatura na interface e conferir os limiares com Igor. Próximo: reteste humano com `GF_LIVE_TOOLS=1`; depois 2b WhatsApp (envio só com consentimento e números permitidos) e 2c Google Calendar (depende de liberar o bloqueio de data/hora).

### Luiza GPT-Live (fase 1, validada por Igor em 24/11)
- NÃO VALIDADO ponta a ponta: nenhuma chamada real foi feita (sem gasto). Itens não confirmados na documentação oficial lida: formato exato do corpo de `POST /v1/live/sessions` (seguido o descrito na guia WebRTC), acesso da sua organização ao `gpt-live-1.1`, formato de function tools, gatilho de saudação inicial (a pessoa fala primeiro: "alô"), existência de eventos de fala/cancelamento (a documentação lida não lista), CSP/`media-src` com áudio remoto WebRTC (não alterada; verificar no console).
- Barge-in no GPT-Live é do modelo (full duplex); não há `turn_detection`, eco ou cancelamento documentados. Nosso gate de eco/limiar NÃO se aplica a esta rota.
- Fase 2 (após validar voz): ferramentas de CRM/agenda/handoff, formato de function call a confirmar. Telefonia continua desativada.
- Teste `VisualAgenda` estoura 5 s na suíte completa (carga); passa isolado.

### Abertos
0. **Não existe log da sessão de teste pós-patch.** `voice_events.log` e `voice_events_sessao_20261120_1505.log` são idênticos (2421 linhas, 19/11 16:32–17:10), com 0 linhas `turn latency`: são da versão ANTERIOR ao patch. Sem esses números nada foi alterado em `silence_duration_ms` (1200), jitter (350 ms) e `NEAR_END_MIN_RMS` (0,08). Falta reiniciar o servidor com o código novo e repetir a sessão.
1. **Reteste humano da voz no navegador** (fone, interrupção marcada, 5 trocas, 2 sessões). Comparar no log `turn latency`, `peak_rms`, `near_end_loud`, `early pause suppressed`. PENDENTE.
2. **Latência percebida ~2,9 s** (1200 ms de silêncio VAD + espera de transcrição + 350 ms de jitter). Opções a decidir com dados: `silence_duration_ms` menor, `semantic_vad` (verificar na documentação oficial da OpenAI antes), jitter menor. Não alterado.
3. **Respostas longas** (~17 s de áudio) vs. instrução de brevidade: depende do roteiro aprovado pelo gerente.
4. **Repositório**: Igor decidiu (20/11) que a árvore ativa é a fonte de verdade. Falta confirmar remoto/commits (`.git` sem `config` legível); nenhum pull/push feito. Sincronizar o clone `GRUPO-FRANCA-CLOUD` só com autorização.
5. **BLOQUEADO — validação semântica de data/hora falada**: Igor decidiu (20/11) manter bloqueada. Não reaplicar.
6. **Telefonia real**: sem credenciais Twilio/OpenAI configuradas para chamada, número de origem, URL pública HTTPS/WSS, orçamento verificado. NÃO VALIDADO; não executar sem autorização.
9. Servidor em 8780 pode estar anterior às alterações de segurança (`docs/historico/SECURITY_AUDIT.md`); reiniciar para aplicar esta etapa também.
10. Ferramentas de análise estática (pip-audit, bandit, ruff, mypy, semgrep) não executadas.

### Roadmap (antes em ROADMAP.md)
1. Reiniciar o servidor e reteste humano da Luiza (enviar o trecho do log `live event`/`live session`).
2. Análise estática (pip-audit, bandit, ruff, mypy, semgrep) e estabilizar o timeout do teste de agenda.
3. Validação de data/hora falada: **bloqueada** por decisão de Igor.
4. Teste telefônico controlado (um número, ação explícita, orçamento aprovado): só com autorização.
5. Operação comercial: oferta, preços, critérios de qualificação.

## Decisões

- **2026-11-20 — Trabalhar sobre `~/Projetos/Geral/GrupoFrancaSDR`.** É a única árvore com `backend/voice/`. O clone do GitHub está defasado; nenhuma sincronização foi feita.
- **2026-11-20 — Correção orientada por medição.** Alterados só mecanismos comprovados no log e reproduzidos em teste (limiar, eco curto, poluição do log). `silence_duration_ms`, jitter buffer e roteiro não foram mexidos: dependem de teste humano / aprovação do gerente.
- **2026-11-20 — Evidência acústica + texto para eco curto.** Texto sozinho não distingue "tudo bem" do usuário de eco; usa-se o pico de captura relativo ao baseline. Limite: `NEAR_END_MIN_RMS=0,08`, fator 1,5 (valores iniciais, a calibrar).
- **2026-11-20 — Bloqueio de data/hora falada respeitado.** Não reaplicado sem decisão de Igor.
- **2026-11-20 — Fonte de verdade do Git: árvore ativa** (decisão de Igor). Nenhuma sincronização feita; remoto ainda não confirmado.
- **2026-11-20 — Data/hora falada: permanece BLOQUEADA** (decisão de Igor).
- **2026-11-20 — Parâmetros de latência não alterados:** o log disponível é anterior ao patch e sem `turn latency`; decidir só com dados novos.
- **2026-11-20 — Padrão de VAD mantido em 1200 ms; tornado configurável.** Só 1 turno limpo medido; mudar o padrão seria palpite.
- **2026-11-20 — Voz: sem troca de provedor/modelo/voz.** Fatos (docs OpenAI): Realtime tem alloy, ash, ballad, coral, echo, sage, shimmer, verse, marin, cedar; recomendadas marin/cedar; nenhuma documentada como pt-BR nativa. Vozes pt-BR (`bossa`, `tempo`) existem no GPT-Live (`gpt-live-1`, API `/v1/live/sessions`, outro protocolo, exigiria novo adaptador). Voz personalizada por descrição só no GPT-Live; por gravação só para clientes elegíveis. Alternativa: TTS externo (ElevenLabs/Google/Azure) com pipeline STT→LLM→TTS: custo e latência a levantar. Nada contratado. Aguardando Igor.
- **2026-11-20 — Luiza: rota paralela, só voz na fase 1** (decisão de Igor). Realtime atual fica como reserva; ferramentas de CRM só após validação por áudio real. Chave nunca no navegador: o navegador envia o SDP ao nosso servidor, que chama a OpenAI (fluxo documentado do GPT-Live; não há client secret documentado para GPT-Live).
- **2026-11-20 — Sem troca de modelo/voz para a latência.** Mantidos `gpt-live-1.1`/`bossa`; correção por prompt, resposta a delegação e watchdog, após o log mostrar mediana de ~1,5 s nos turnos normais.
- **2026-11-20 — Unificação (decisão de Igor):** manter painéis de voz/telefonia; remover o teste Realtime antigo (UI, rota e testes); o controle de sessão e o log de eventos foram unidos em `live.py`. Refatoração ampla adiada (YAGNI/risco).
- **Mantido (decisão anterior do projeto):** SDR é uso interno, não SaaS; conversas ficam no WhatsApp; sem chamadas/mensagens reais em teste.
