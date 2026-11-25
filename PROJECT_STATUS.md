# PROJECT_STATUS — GrupoFrancaSDR (inventário técnico, 20/11/2026)

Classificação: CONCLUÍDO · PARCIALMENTE IMPLEMENTADO · PENDENTE · BLOQUEADO · NÃO VALIDADO.
"Concluído" = código + testes automatizados passando. Nada abaixo foi validado com chamada telefônica, conta Google ou provedor reais, salvo onde dito.

Atualização 24/11: projeto enxugado (docs históricos em `docs/historico/`, imports e CSS sem uso removidos); backup Git em `igor1209/GrupoFrancaSDR`. Ver `CHANGELOG.md`.

## Fonte de verdade do código
| Local | Conteúdo | Situação |
|---|---|---|
| `~/Projetos/Geral/GrupoFrancaSDR/GrupoFranca_Plataforma` | Plataforma completa (backend, frontend, `backend/voice/`, testes, docs) | **Árvore ativa.** `.git` sem `config` legível: remoto e commits NÃO confirmados |
| `~/GRUPO-FRANCA-CLOUD` (clone de `igor1209/GRUPO-FRANCA`) | Plataforma 1.8.1 **sem** `backend/voice/`; `voice-capture.js` diferente (sem worklet) | **Defasado.** Um `pull`/push cruzado pode sobrescrever a voz |
| `~/backup-voz-local-20261118-075843` | `main.py` com voz + worklet antigo (3 arquivos) | Backup histórico |
| `~/GrupoFrancaSDR` | Somente `sdr.sqlite3` e 36 backups automáticos | Dados |

## Stack verificada
FastAPI 0.121.2 + SQLite; React/TypeScript/Vite; ponte WhatsApp em Node (`whatsapp_bridge`); Twilio 9.12.0, OpenAI Realtime por WebSocket; MFA TOTP; Argon2. Versão do app: 1.8.1.

## Inventário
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

## Testes (20/11, sandbox, Python 3.13)
- Baseline reproduzido: 253 passed, 52 subtests.
- Após esta etapa: **262 passed**, 52 subtests (pytest e `verificar_testes_offline.py`).
- 6ª etapa: backend **240 passed**; frontend **48 passed**, build OK. Teste antigo removido; Luiza GPT-Live é a única conversa por navegador. Reteste humano pendente.
- 5ª etapa: backend **282 passed**; frontend **69 passed**. Latência/travamento da Luiza: instrumentado, causa NÃO provada, sem validação real.
- 4ª etapa: backend **275 passed**; frontend vitest 66/67 (timeout de agenda sob carga), build OK. Luiza/GPT-Live: código e testes com doubles, **NÃO VALIDADO** com a API real.
- 3ª etapa: backend **268 passed** (inclui `test_voice_tuning.py`).
- 2ª etapa: backend **264 passed** (262 + 2 de isolamento do security.log). Frontend: vitest **64 passed**, `npm run build` OK (um teste de agenda estoura 5 s sob carga na 1ª execução; passa isolado).

## Problemas conhecidos
Ver `PENDING.md`.
