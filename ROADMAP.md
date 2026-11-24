# ROADMAP

1. **Agora** — reiniciar o servidor, reteste humano da voz no navegador (ver `PENDING.md` item 1), enviar o trecho do log com `turn latency`.
2. Com os números do passo 1: decidir `silence_duration_ms`/VAD semântico e jitter (consultar documentação oficial OpenAI); calibrar `NEAR_END_MIN_RMS`.
3. Fonte de verdade decidida (árvore ativa); confirmar remoto/commits e sincronizar o clone defasado sem perder `backend/voice/`.
4. Frontend reexecutado (OK em 20/11); falta análise estática (pip-audit, bandit, ruff, mypy, semgrep) e estabilizar timeout do teste de agenda.
5. Validação de data/hora falada: mantida bloqueada por decisão de Igor.
6. Preparar teste telefônico controlado (um número, ação explícita, orçamento aprovado) — somente com autorização e infraestrutura.
7. Operação comercial: formalizar oferta, preços, critérios de qualificação.
