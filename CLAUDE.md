# GrupoFrancaSDR — leia isto primeiro

Plataforma comercial: FastAPI + SQLite (`backend/`), React/TS/Vite (`frontend/`), ponte WhatsApp em Node (`whatsapp_bridge/`).
Voz: **Luiza**, via OpenAI GPT-Live (`gpt-live-1.1`, voz `bossa`, WebRTC). Detalhes e arquitetura em `README.md`.

## Comandos
- Iniciar: `cd frontend && npm run build && cd .. && python iniciar.py` (porta 8780; `GF_SDR_DATA_DIR` deve apontar para o diretório de dados EXISTENTE).
- Testes backend: `python3 ferramentas.py testes` (unittest sem rede; isola os logs). Outros utilitários: `python3 ferramentas.py --help`.
- Testes frontend: `cd frontend && node node_modules/vitest/vitest.mjs run`. Tipos/uso: `node node_modules/typescript/bin/tsc --noEmit --noUnusedLocals`.
- Build: `cd frontend && npm run build`.

## Onde está o quê
- `backend/voice/live.py` (Luiza: rota, autorização de sessão, log só de metadados).
- `frontend/src/liveVoice.ts` + `LuizaLive.tsx` (cliente WebRTC), `Voice.tsx` (tela de Ligações).
- Telefonia (`voice/stream.py`, `tools.py`, `public.py`): existe, mas está DESATIVADA. Não ativar.
- Estado, pendências, decisões e roadmap: `ESTADO.md`. Histórico: `CHANGELOG.md`. Documentos antigos: `docs/historico/` (não ler, salvo pedido).

## Regras do dono do projeto
- Nunca expor chaves, `.env` ou `private/`. Sem chamadas, mensagens ou ações externas reais.
- Preservar segurança: MFA, origem, token `X-SDR-Token`, CSP, prazo absoluto e sessão única.
- Não trocar modelo/voz da Luiza nem de provedor sem autorização.
- Validação semântica de data/hora falada: **BLOQUEADA**. Não reaplicar nem contornar.
- Alterar de forma incremental, com teste que falha antes e passa depois. Não declarar teste passado sem executar. Áudio real só o usuário valida.
- Recuperação: Git (repositório privado `igor1209/GrupoFrancaSDR`, `main`). Antes de remover algo, commitar. Snapshots extras vão em `backup_local/` (ignorado). Backups antigos: `~/GrupoFrancaSDR_backups_antigos_20261124.tar.gz`. Sem `pull`/`push` com `~/GRUPO-FRANCA-CLOUD`.
- Armadilhas: `backend*` e `frontend/src` podem estar somente leitura (pedir `chmod u+w`); `voice/api.py` e `tests/test_ferramentas.py` usam CRLF; testes fazem `patch` de `voice.api.instant` (não remover o import).
