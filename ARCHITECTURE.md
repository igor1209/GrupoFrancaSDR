# ARCHITECTURE (verificada no código em 20/11/2026)

- **Backend** `backend/`: `main.py` (FastAPI, middleware de sessão/origem/CSRF), `team.py` (usuários, sessões, permissões), `commercial.py` (leads, funil, cadências), `core.py`, `franca_ai.py`, `google_accounts.py` + `calendar_view.py`, `whatsapp.py` + `whatsapp_bridge/` (Node), `mfa.py`, `security.py`.
- **Voz** `backend/voice/`: `config`, `policy`, `store` (SQLite `voice_*`), `migration`, `worker` (despachante com lease), `providers` (Twilio/OpenAI), `public` (entrada pública assinada), `stream` (Twilio Media Streams ↔ OpenAI Realtime, `clear`/`truncate` imediatos), `tools`, `api`.
- **Conversa da Luiza no navegador** (GPT-Live por WebRTC): `frontend/src/liveVoice.ts` ↔ `POST /api/voice-live/session|stop` (`backend/voice/live.py`) ↔ OpenAI `/v1/live/sessions`. O servidor guarda a chave, autoriza com `session_gate.py` e só troca SDP; o áudio não passa pelo servidor. Interrupção é do modelo (full duplex). Sem ferramentas na fase 1; watchdog de 5 s/25 s no cliente. O antigo teste Realtime por WebSocket (`browser.py`) foi removido em 20/11 (backup em `backup_local/unificacao_luiza_20261120/`).
- **Frontend** React/TS/Vite (`frontend/src`, `Voice.tsx`, `BrowserVoiceTest.tsx`).
- **Persistência** SQLite em `GF_SDR_DATA_DIR` (padrão `~/GrupoFrancaSDR` no Linux).
- **Logs de diagnóstico**: `diagnostics/voice_events.log` (`GF_VOICE_EVENT_LOG`) e `diagnostics/security.log` (`GF_SECURITY_LOG`); testes redirecionam ambos para diretório temporário.
- **Telefonia** código completo, desativado por controle do banco (`voice_control.enabled=0`).
