# DECISIONS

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
