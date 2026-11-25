# PENDING — problemas, pendências e bloqueios (20/11/2026)


## Enxugamento (24/11)
- Pendente: mover `backup_local` (216 MB, já com `arquivo_local`), `backup_atualizacoes` e os backups da pasta pai para fora do projeto, depois do reteste da Luiza. `backup_atualizacoes` precisa de `chmod u+w`.
- Pendente (aguarda decisão): (proposta: unir os scripts Python da raiz em um único `ferramentas.py` com subcomandos; muda os comandos digitados); `ruff` em `requirements-dev.txt`; `chmod u+w` para limpar `__pycache__`.

## Corrigidos nesta etapa (aguardam reteste humano)
- Limiar de interrupção contaminado pela fala do usuário (log: 0,3583). → NÃO VALIDADO por humano.
- Resposta curta ("tudo bem") descartada como eco. → NÃO VALIDADO por humano.
- Testes poluíam `diagnostics/voice_events.log`. → corrigido e testado.

## Resolvido em 20/11 (2ª etapa)
- Patch de fluidez conferido: `browser.py` já idêntico ao backup; `conftest.py` e `test_voice_fluidity.py` ainda NÃO estavam em `backend/tests/` (pastas `backend*` estavam somente-leitura, modo 505; `chmod u+w` autorizado por Igor). Copiados: 262 passed.
- Poluição de `diagnostics/security.log` por testes: corrigida (`GF_SECURITY_LOG`; teste `test_security_log_isolation.py`, red→green). Runner: 264 passed; log não cresceu. Execução direta com `python -m unittest` (sem runner/pytest) ainda grava no log real.
- Frontend: vitest 64 passed (re-run), build OK. Na 1ª execução, 1–2 testes de `VisualAgenda.test.tsx` estouraram 5 s sob carga; isolados e na re-execução passam (flaky por tempo, causa não investigada).

## 20/11 — 2ª sessão humana
- Latência percebida ≈ 4,1 s no único turno limpo (ver `docs/historico/DIAGNOSTICO_FLUIDEZ_VOZ.md`). Falta reteste com `GF_VOICE_VAD_SILENCE_MS=800` e mais turnos (≥5 limpos, sem enfileirar respostas).
- Voz robótica: instrução de papel brasileiro adicionada, NÃO validada. Decisão de provedor/voz (GPT-Live `bossa`/`tempo`, ou TTS externo) pendente de Igor.
- `security.log` cresceu +2 linhas durante o uso real do servidor (esperado; não são testes).

## 20/11 — unificação
- Interface: "restaurar a original" = nenhuma regressão visual encontrada: o clone antigo só difere do atual por painéis de voz e UI de MFA/sessões; `.git` da árvore ativa é um diretório vazio (sem histórico). Mantidos os painéis (decisão de Igor).
- Reteste humano da Luiza após a unificação (botão único, voz, interrupção, latência) ainda NÃO feito.
- Perdida cobertura de testes do gate de eco/barge-in do Realtime (código removido de propósito; a rota GPT-Live não usa esse gate).
- CSP ainda permite `worker-src blob:` (era do worklet); apertar é mudança de segurança a decidir separadamente.
- Refatorações maiores (`Platform.tsx` 60 KB, `commercial.py` 58 KB, `Workplace.tsx`, `voice/store.py`, `Voice.tsx`) não feitas: sem necessidade comprovada e alto risco; fazer por tema, com testes.

## Luiza — travamento de 80–90 s (20/11)
- Causa NÃO provada (hipótese: delegação cliente sem resposta). Reteste humano: repita "Eu sou o CEO do Grupo França", depois 5 trocas e uma interrupção; envie as linhas `live event`/`live session` do log (cid). Se aparecer `delegation_answered` mas o travamento persistir, o formato de `session.thinking.append` está errado e precisa de verificação na documentação/erro `error` do canal.
- Teste de ferramenta externa e timeouts por ferramenta (testes E/F do pedido) ficam para a fase 2: não existem ferramentas nesta rota.

## Luiza GPT-Live (fase 1, aguardando teste humano)
- NÃO VALIDADO ponta a ponta: nenhuma chamada real foi feita (sem gasto). Itens não confirmados na documentação oficial lida: formato exato do corpo de `POST /v1/live/sessions` (seguido o descrito na guia WebRTC), acesso da sua organização ao `gpt-live-1.1`, formato de function tools, gatilho de saudação inicial (a pessoa fala primeiro: "alô"), existência de eventos de fala/cancelamento (a documentação lida não lista), CSP/`media-src` com áudio remoto WebRTC (não alterada; verificar no console).
- Barge-in no GPT-Live é do modelo (full duplex); não há `turn_detection`, eco ou cancelamento documentados. Nosso gate de eco/limiar NÃO se aplica a esta rota.
- Fase 2 (após validar voz): ferramentas de CRM/agenda/handoff, formato de function call a confirmar. Telefonia continua desativada.
- Teste `VisualAgenda` estoura 5 s na suíte completa (carga); passa isolado.

## Abertos
0. **Não existe log da sessão de teste pós-patch.** `voice_events.log` e `voice_events_sessao_20261120_1505.log` são idênticos (2421 linhas, 19/11 16:32–17:10), com 0 linhas `turn latency`: são da versão ANTERIOR ao patch. Sem esses números nada foi alterado em `silence_duration_ms` (1200), jitter (350 ms) e `NEAR_END_MIN_RMS` (0,08). Falta reiniciar o servidor com o código novo e repetir a sessão.
1. **Reteste humano da voz no navegador** (fone, interrupção marcada, 5 trocas, 2 sessões). Comparar no log `turn latency`, `peak_rms`, `near_end_loud`, `early pause suppressed`. PENDENTE.
2. **Latência percebida ~2,9 s** (1200 ms de silêncio VAD + espera de transcrição + 350 ms de jitter). Opções a decidir com dados: `silence_duration_ms` menor, `semantic_vad` (verificar na documentação oficial da OpenAI antes), jitter menor. Não alterado.
3. **Respostas longas** (~17 s de áudio) vs. instrução de brevidade: depende do roteiro aprovado pelo gerente.
4. **Repositório**: Igor decidiu (20/11) que a árvore ativa é a fonte de verdade. Falta confirmar remoto/commits (`.git` sem `config` legível); nenhum pull/push feito. Sincronizar o clone `GRUPO-FRANCA-CLOUD` só com autorização.
5. **BLOQUEADO — validação semântica de data/hora falada**: Igor decidiu (20/11) manter bloqueada. Não reaplicar.
6. **Telefonia real**: sem credenciais Twilio/OpenAI configuradas para chamada, número de origem, URL pública HTTPS/WSS, orçamento verificado. NÃO VALIDADO; não executar sem autorização.
9. Servidor em 8780 pode estar anterior às alterações de segurança (`docs/historico/SECURITY_AUDIT.md`); reiniciar para aplicar esta etapa também.
10. Ferramentas de análise estática (pip-audit, bandit, ruff, mypy, semgrep) não executadas.

## Roadmap (antes em ROADMAP.md)
1. Reiniciar o servidor e reteste humano da Luiza (enviar o trecho do log `live event`/`live session`).
2. Análise estática (pip-audit, bandit, ruff, mypy, semgrep) e estabilizar o timeout do teste de agenda.
3. Validação de data/hora falada: **bloqueada** por decisão de Igor.
4. Teste telefônico controlado (um número, ação explícita, orçamento aprovado): só com autorização.
5. Operação comercial: oferta, preços, critérios de qualificação.
