# GrupoFrancaSDR — leia isto primeiro

Plataforma comercial: FastAPI + SQLite (`backend/`), React/TS/Vite (`frontend/`), ponte WhatsApp em Node (`whatsapp_bridge/`).
Voz: **Luiza**, via OpenAI GPT-Live (`gpt-live-1.1`, voz `bossa`, WebRTC). Detalhes em `README.md` e `ARCHITECTURE.md`.

## Comandos
- Iniciar: `cd frontend && npm run build && cd .. && python iniciar.py` (porta 8780; `GF_SDR_DATA_DIR` deve apontar para o diretório de dados EXISTENTE).
- Testes backend: `python3 verificar_testes_offline.py` (unittest; isola os logs).
- Testes frontend: `cd frontend && node node_modules/vitest/vitest.mjs run`. Tipos/uso: `node node_modules/typescript/bin/tsc --noEmit --noUnusedLocals`.
- Build: `cd frontend && npm run build`.

## Onde está o quê
- `backend/voice/live.py` + `session_gate.py` (Luiza e autorização), `events_log.py` (log só de metadados).
- `frontend/src/liveVoice.ts` + `LuizaLive.tsx` (cliente WebRTC), `Voice.tsx` (tela de Ligações).
- Telefonia (`voice/stream.py`, `tools.py`, `public.py`): existe, mas está DESATIVADA. Não ativar.
- Estado e histórico: `PROJECT_STATUS.md`, `PENDING.md`, `DECISIONS.md`, `CHANGELOG.md`, `ROADMAP.md`. Documentos antigos: `docs/historico/` (não ler, salvo pedido).

## Regras do dono do projeto
- Nunca expor chaves, `.env` ou `private/`. Sem chamadas, mensagens ou ações externas reais.
- Preservar segurança: MFA, origem, token `X-SDR-Token`, CSP, prazo absoluto e sessão única.
- Não trocar modelo/voz da Luiza nem de provedor sem autorização.
- Validação semântica de data/hora falada: **BLOQUEADA**. Não reaplicar nem contornar.
- Alterar de forma incremental, com teste que falha antes e passa depois. Não declarar teste passado sem executar. Áudio real só o usuário valida.
- Não apagar: mover para `backup_local/` (ignorado pelo Git). Sem `pull`/`push` com `~/GRUPO-FRANCA-CLOUD`.
- Backup Git: repositório privado `igor1209/GrupoFrancaSDR` (branch `main`).
- Armadilhas: `backend*` e `frontend/src` podem estar somente leitura (pedir `chmod u+w`); `voice/api.py` e `tests/test_instalacao_voz.py` usam CRLF; testes fazem `patch` de `voice.api.instant` (não remover o import).
