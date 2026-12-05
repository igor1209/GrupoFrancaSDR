# Grupo França — Estudo de Arquitetura de Agentes de IA (v0.1, 2026-11-27)

> Status: **proposta para validação**. Nada foi implementado. Nenhuma ação externa foi executada.

## 0. Transparência sobre as fontes

- **Vídeo:** só consegui ler o título ("Agentes de IA em 18 minutos (O que 95% não entendem)"). Transcrição, canal e capítulos **não foram acessíveis**. A síntese do item 1 usa a sua lista de tópicos + fontes técnicas; **não afirmo nada sobre o que o autor disse além disso**. Para fidelidade ao vídeo, cole a transcrição.
- **Pesquisa web:** vieram majoritariamente blogs e páginas de fornecedores. Itens marcados ⚠️ precisam ser verificados na documentação oficial antes da decisão final (versões, benchmarks e preços de modelos mudam em semanas).
- **Projeto existente:** `GrupoFranca_Plataforma/` (backend, frontend, WhatsApp bridge, voz, CRM/cadências, `CLAUDE.md`, `ESTADO.md`). **Ainda não li em profundidade**; a arquitetura deve se integrar a ele. Primeira ação pós-aprovação: auditar esse código.

## 1. Síntese técnica dos cinco níveis

| Nível | Ideia central | Implicação para o Grupo França |
|---|---|---|
| 1 Fundamentos | Agente = LLM + **loop** (planejar → chamar ferramenta → observar → repetir até concluir). Chatbot responde; agente **age e verifica**. **Harness** = software em volta do modelo (loop, ferramentas, permissões, contexto). | O diferencial é harness + processo, não o modelo. |
| 2 Contexto | `AGENTS.md` = instruções persistentes em Markdown lidas a cada sessão. Curto (~200 linhas; acima disso a aderência cai e o custo sobe). Difere de GPT personalizado: é arquivo versionável, portátil entre ferramentas. | Contexto global enxuto + contexto por agente, sob git. |
| 3 Memória | `MEMORY.md` + arquivos de memória: o agente registra aprendizados e a próxima sessão começa melhor (loop de automelhoria). | Memória é ativo da empresa, mas precisa de **curadoria humana** (memória errada se propaga). |
| 4 Ferramentas | **MCP** = protocolo padrão para plugar ferramentas/dados. **Skills** = procedimentos reutilizáveis (pasta com `SKILL.md`) carregados sob demanda. | A biblioteca de Skills é o "manual de operações" executável. |
| 5 Autonomia | Agente de **sessão** vs **24h** (daemon com agenda/gatilhos/canais). Modelo = cérebro trocável; aberto vs fechado; local vs nuvem; custo. | Começar em sessão; promover a 24h só o que provar valor e segurança. |

**O que continua atual** (fontes na seção 11):
- AGENTS.md é padrão aberto amplo. ⚠️ As fontes **discordam** se o Claude Code o lê nativamente. Solução consensual: `CLAUDE.md` contendo `@AGENTS.md` (import) ou symlink.
- Skills em `SKILL.md` existem no Claude Code e no Hermes (agentskills.io) → investir em Skills é **portável**.
- "Autoaprimoramento" do Hermes ≠ retreinar o modelo; é memória + skills criadas pelo agente (marketing do fornecedor). Mesma natureza do nosso MEMORY.md.

## 2. Plataformas

| Plataforma | O que é | Pontos fortes | Riscos / limites |
|---|---|---|---|
| **Claude Code** | Harness por sessão (CLI/desktop/IDE): CLAUDE.md, memória automática, Skills, subagentes, hooks determinísticos, MCP, modos de permissão. | Maduro; permissões e hooks fortes; já o usamos. | Atrelado a modelos Anthropic (⚠️ verificar gateways); custo por token; 24h exige agendador. |
| **OpenClaw** | Agente open-source **24/7**, auto-hospedado, via WhatsApp/Telegram/Slack/Discord, qualquer LLM, skills comunitárias (ClawHub). | Presença contínua; model-agnostic; grátis. | Fontes citam **segurança fraca por padrão**; skills de terceiros = risco de supply chain; hype. Não usar com dados de clientes sem hardening. |
| **Hermes Agent** (Nous Research) | Open-source com memória persistente, skills auto-criadas/refinadas, troca de modelo sem perder memória; opção de aprovar gravações de memória. | Aprende com a experiência. | Projeto jovem ⚠️; revisão humana das skills geradas é necessária. |
| Outras (⚠️ não pesquisadas a fundo) | LangGraph, CrewAI, OpenAI Agents SDK, Claude Agent SDK, n8n/Make. | n8n/Make: gatilhos e integrações prontas. | Frameworks = mais código para manter. |

**Modelos:** abertos (GLM, Kimi, DeepSeek, Qwen, MiniMax) reduziram a distância; o melhor aberto aparece ~5 pontos abaixo do melhor fechado em um índice (⚠️ rankings inconsistentes entre fontes). DeepSeek/MiniMax são os mais baratos por token. **Privacidade:** modelo aberto só é privado se rodar em infraestrutura nossa; via API de terceiros os dados saem igual. Local exige GPU — adiar.

## 3. Comparação de infraestrutura

| Opção | Custo | Esforço | Segurança | Veredito |
|---|---|---|---|---|
| A. Claude Code + repositório (Skills/MCP/subagentes) | Baixo–médio | Baixo | Alta | **Núcleo recomendado** |
| B. A + n8n/código existente p/ gatilhos e agendas | Médio | Médio | Média-alta | Fases 3–4 |
| C. OpenClaw/Hermes 24h em VPS | Médio | Alto (hardening) | Baixa por padrão | Só piloto isolado, sem dados sensíveis, depois de A estável |
| D. Modelo local | Alto | Alto | Máxima | Não agora |
| Modelos | Fechado como padrão; aberto barato para tarefas de volume (classificação, enriquecimento) via roteamento (Fase 5) | | | |

## 4. Arquitetura recomendada

Princípios: (1) arquivos como fonte da verdade (git); (2) **menos agentes, mais Skills** — Skill é barata, agente é caro; (3) humano aprova tudo que sai da empresa; (4) harness trocável, ativos portáveis.

1. **Harness/loop:** Claude Code (sessão); orquestrador = sessão principal delegando a subagentes.
2. **Contexto em camadas:** `AGENTS.md` global (<200 linhas) → `agents/<x>/AGENT.md` → Skills sob demanda → `knowledge/` consultado só quando preciso.
3. **Memória em 3 níveis:** global (`MEMORY.md`, curada), por agente, por cliente (isolada). Agentes **propõem**; humano promove.
4. **Skills:** uma pasta por skill com `SKILL.md`; catálogo em `skills/README.md`; criar só após a tarefa ser feita à mão 2–3 vezes.
5. **MCP:** só os necessários, mínimo privilégio (CRM/planilha, e-mail em modo rascunho, calendário, Drive, busca web). Registro em `mcp/` com escopo, dono e risco. Nada de MCP/skill de terceiros sem revisar o código.
6. **Delegação:** hub-and-spoke. Agentes trocam **artefatos** (arquivos em `workflows/` e `reports/`) via orquestrador, não conversam livremente.
7. **Permissões (4 níveis):** N0 leitura · N1 escreve rascunhos/arquivos internos · N2 altera sistemas internos (CRM) com log · N3 **ação externa** (mensagem a cliente, publicação, pagamento, contratação) = **sempre aprovação humana**, imposta por hooks (determinístico).
8. **Rastreabilidade/avaliação:** log por execução (objetivo, ferramentas, custo, resultado, aprovações); casos de teste em `evaluations/`; revisão semanal.
9. **Custos/latência:** contexto curto, Skills sob demanda, modelo menor para tarefas simples, limites de turnos e orçamento por tarefa, lote fora de horário.

## 5. Mapa visual

```mermaid
flowchart TD
  H[Humanos: Igor / sócios] -->|objetivos + aprovações N3| O[Orquestrador]
  O --> COM[Agente Comercial]
  O --> MKT[Agente Marketing]
  O --> OPS[Agente Operações e Clientes]
  O --> FIN[Agente Financeiro-Admin]
  O --> INT[Agente Inteligência e Pesquisa]
  INT -.pesquisa.-> COM
  INT -.pesquisa.-> MKT
  COM <-->|leads, funil| CRM[(CRM / Plataforma existente)]
  OPS -.diagnóstico/entregas.-> CRM
  subgraph Compartilhado
    K[(knowledge/)]
    S[skills/]
    M[(memory/ global)]
    L[(logs + evaluations)]
  end
  COM & MKT & OPS & FIN & INT --- Compartilhado
  COM -->|rascunhos de contato| H
```

## 6. Agentes: consolidação e prioridade

Das 17 possibilidades, **6 agentes iniciais**; o resto vira Skills ou papéis futuros:

| # | Agente | Absorve | Justificativa | Prioridade |
|---|---|---|---|---|
| 1 | **Orquestrador** | CEO/estratégico + gestão operacional | Planeja, delega, acompanha prazos, consolida relatórios. | Fase 3 (antes: você + a sessão) |
| 2 | **Comercial** | SDR + CRM + vendas + inteligência comercial | Fluxo único: pesquisar conta → qualificar → rascunhar abordagem → atualizar funil → proposta. Separar geraria handoffs inúteis. | **1º** |
| 3 | **Inteligência & Pesquisa** | inteligência empresarial + pesquisa de mercado + concorrentes | Serviço interno de leitura/análise, risco baixo. | 2º |
| 4 | **Marketing & Conteúdo** | estrategista + copy + posicionamento/branding | Pouca ferramenta externa; serve à marca da própria empresa. | 3º |
| 5 | **Operações & Clientes** | onboarding + diagnóstico + processos + resultados | Só quando houver clientes ativos. | 4º |
| 6 | **Financeiro-Admin** | financeiro + administrativo | Dados sensíveis, pouco volume; manter como Skills/planilha até haver receita. | 5º |

As 12 fichas completas (responsabilidades, ferramentas, memória, dados, KPIs, limites, aprovação) serão escritas só para os agentes aprovados. Exemplo, #2 Comercial:
- **Objetivo:** gerar pipeline qualificado com baixo custo por lead.
- **Autônomo (N0–N2):** pesquisar empresas, pontuar leads, rascunhar mensagens, atualizar CRM, relatório semanal.
- **Aprovação (N3):** enviar mensagem/e-mail/WhatsApp/ligação, enviar proposta, definir preço/desconto.
- **Dados:** leads e funil; sem acesso financeiro nem a clientes ativos.
- **Skills:** `pesquisa-empresa`, `qualificacao-lead`, `rascunho-abordagem`, `atualizar-crm`, `proposta`.
- **KPIs:** leads qualificados/semana, % rascunhos aprovados sem edição, taxa de resposta, custo por lead.
- **Comunica-se com:** Inteligência, Orquestrador, Marketing.

## 7. Estrutura de arquivos proposta

```
GRUPO-FRANCA/
├─ AGENTS.md        # contexto global (<200 linhas), fonte única
├─ CLAUDE.md        # apenas: @AGENTS.md
├─ MEMORY.md        # memória global curada
├─ README.md
├─ DECISIONS.md     # decisões técnicas e justificativas
├─ agents/<agente>/ # AGENT.md: papel, limites, KPIs
├─ skills/<skill>/  # SKILL.md + templates; skills/README.md = catálogo
├─ memory/<agente>/ # propostas -> promovidas
├─ knowledge/       # serviços, ICP, preços, playbooks, tom de voz
├─ mcp/             # servidores MCP: escopo, risco
├─ workflows/       # fluxos entre agentes
├─ clients/<c>/     # contexto isolado por cliente
├─ reports/  logs/  evaluations/
└─ .claude/         # agents/, skills/, settings, hooks
```
Adicionar agente = nova pasta + skills; nada existente muda. `knowledge/` e `clients/` com dados reais não vão a repositório remoto público.

## 8. Complexidade e custo (qualitativo)

| Item | Complexidade | Custo |
|---|---|---|
| Fundação (contexto, memória, skills) | Baixa | Baixo |
| Agente Comercial em modo rascunho | Média (integração com a plataforma existente é o gargalo) | Baixo–médio |
| Hooks/permissões/logs | Média | Baixo (alto retorno em segurança) |
| Multiagente com orquestrador | Média–alta | Médio (tokens crescem rápido) |
| 24h com gatilhos | Alta | Médio + infra |
| Modelos locais próprios | Alta | Alto (GPU) |

Custo dominante = tokens + tempo humano de revisão, não licenças. Sem valores de preço: variam e não foram validados nas fontes oficiais.

## 9. Plano por fases

| Fase | Entregáveis | Dependências | Tecnologia | Conclusão |
|---|---|---|---|---|
| 1 Fundação | Estrutura, AGENTS.md, MEMORY.md, DECISIONS.md, ICP/serviços, 3–5 Skills, auditoria da plataforma | Validação deste estudo; ICP e serviços | Claude Code, git | Uma tarefa real roda ponta a ponta, com log |
| 2 Primeiros agentes | Comercial (rascunhos), Inteligência; MCP mínimo | Fase 1; acesso ao CRM | Claude Code + MCP | ≥80% dos rascunhos aprovados sem reescrita em 20 casos de teste |
| 3 Integração | Orquestrador, workflows, relatórios, hooks N3, logs de custo | Fase 2 | Subagentes, hooks, n8n opcional | Fluxo Inteligência→Comercial→aprovação sem intervenção manual fora do N3 |
| 4 Operação | Tarefas reais, agendamentos, KPIs | Fase 3; política de aprovação testada | Agendador, monitoramento | 4 semanas estáveis, custo/lead medido, zero ação externa sem aprovação |
| 5 Escala | Marketing, Ops, Financeiro; roteamento de modelos; piloto 24h isolado se justificado | Resultados da Fase 4 | Modelos abertos p/ volume, VPS | Cada novo agente com ROI e avaliação próprios |

## 10. Primeiro agente: **Comercial (SDR + CRM), em modo rascunho**

1. Gera receita direta (aquisição é o gargalo).
2. Já existe plataforma de leads/cadências/WhatsApp para integrar.
3. Risco controlável: só rascunha e atualiza CRM; você aprova o envio.
4. Produz dados mensuráveis (taxa de resposta).
5. Suas Skills servem aos demais agentes.

**Cuidado:** prospecção em massa por WhatsApp/e-mail tem risco de bloqueio e de **LGPD** (base legal, opt-out). Começar com volume pequeno e revisão humana.

## 11. Fontes (secundárias, ⚠️ validar nas oficiais)
- OpenClaw: [builtin](https://builtin.com/articles/what-is-openclaw), [TechRadar](https://www.techradar.com/pro/what-is-openclaw), [openclaw.ai](https://openclaw.ai/)
- Hermes: [docs](https://hermes-agent.nousresearch.com/docs), [Better Stack](https://betterstack.com/community/guides/ai/hermes-agent/)
- AGENTS.md/CLAUDE.md: [Mintlify](https://www.mintlify.com/library/agents-md-vs-claude-md), [InfoWorld](https://infoworld.com/article/4224410/claude-code-now-also-accepts-instructions-in-openais-agents-md-format.html)
- Modelos abertos: [OpenRouter jun/2026](https://openrouter.ai/blog/insights/the-open-weight-models-that-matter-june-2026/), [Cline](https://cline.bot/blog/best-open-weight-models-that-matter-in-2026)

## 12. Decisões necessárias
1. Aprova **6 agentes** e começar só pelo Comercial?
2. Núcleo em **Claude Code**, com OpenClaw/Hermes só como piloto futuro?
3. Posso **auditar `GrupoFranca_Plataforma/`** para integrar (CRM, WhatsApp, voz)?
4. Qual o **ICP** e quais **serviços/preços**?
5. Pode colar a **transcrição do vídeo** para alinhar o estudo ao conteúdo real?
