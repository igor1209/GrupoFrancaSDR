# SDR de voz — estado verificado em 2026-11-05

## Entrega Windows v3 — 07/11/2026 (America/Sao_Paulo)

Preparado atualizador incremental com manifesto de hashes e versões anteriores reconhecidas, pré-verificação sem alterações, recusa de arquivos locais desconhecidos, backup de originais + SQLite + chave Google em pasta dos dados, preservação de credenciais/usuários/sessões, instalação de requisitos, cópia verificada e migração aditiva com operação pausada. Sem inicializar worker, bridge, painel ou serviços externos. `frontend/dist` atualizado incluído; assets antigos não são apagados. Falha retorna erro e mantém backup; sem restauração silenciosa de banco.

Novos: `atualizar_instalacao.py`, `Aplicar-Atualizacao.ps1`, `configuracao_local.py`, `configurar_voz_local.bat`, `diagnosticar_voz.py`, `diagnosticar_voz.bat`, `iniciar_voz_publica.bat`, `INSTALAR_ATUALIZACAO_WINDOWS.md`, `.gitignore`, `backend/tests/test_instalacao_voz.py`. `iniciar.py` e `iniciar_voz_publica.py` carregam configuração DPAPI antes de importar/iniciar a aplicação. Nenhuma outra autorização/funcionalidade comercial foi modificada nesta etapa.

Configurador persistente e diagnóstico CLI não existiam antes desta entrega; foram implementados agora. Segredos digitados sem eco, arquivo cifrado DPAPI CurrentUser em LOCALAPPDATA fora do projeto, backup cifrado da configuração anterior, prioridade do ambiente explícito e allowlist de nomes. Configuração incompleta não sobrescreve a anterior. Não guarda chaves no Git/frontend/.env. O mecanismo DPAPI nativo, o .bat e o wrapper PowerShell 5.1 não puderam ser executados em Windows: este ambiente é Linux e não contém PowerShell. Não confundir testes de regras com validação nativa do armazenamento.

Diagnóstico padrão somente local, com banco em modo somente leitura e sem criar arquivos de dados. `--online` é uma ação explícita do operador para GET de conta/número Twilio, confirmação de sessão Realtime sem resposta/áudio e GET HTTPS; não há criação de chamada, envio, reserva ou convite. Assinatura de callbacks, handshake WSS, cobertura, faturamento e áudio real não são comprovados por essas consultas. Nenhuma consulta real de credenciais foi executada aqui.

Testes direcionados: 8 passaram (0,216s), cobrindo backup/preservação, falha de instalação sem sucesso falso, conflitos/adulteração/traversal, prioridade de ambiente, recusa de chaves arbitrárias e diagnóstico sem ações externas. Regressão completa: **201 testes passaram em 70,386s** (`work/package-final-backend.log`). DPAPI e serviços externos usam doubles; nenhuma credencial real disponível. Frontend sem alterações nesta etapa: reaproveitados os 38 testes e build aprovados da etapa progressiva. Compilação Python e `git diff --check` passaram.

Validação do pacote incremental: pré-verificação e aplicação sobre cópia temporária do ZIP v2 passaram, com 59 arquivos no payload, backup real e migração SQLite real; usuário, lead, chave, sessão e `App.test.tsx` local preservados; índice compilado anterior no backup; operação pausada e zero chamadas criadas. Instalação pip substituída por double e executável de migração fornecido pelo ambiente de testes Linux; não é uma instalação Windows validada. Os ZIPs tiveram integridade CRC e todos os hashes do manifesto conferidos. A interface compilada está incluída. Pacote da instalação existente: `GrupoFranca_Discador_Progressivo_Atualizacao_Windows_v3.zip`; referência completa de código: `GrupoFranca_Discador_Progressivo_Codigo_v3.zip`. Não contém dados reais nem substitui os ZIPs anteriores.

Agenda/retorno automáticos por voz permanecem desativados. A validação de fala/data/hora e o bloqueio documentado permanecem pendentes, sem reaplicação ou contorno. Pacotes não incluem bancos, segredos, sessões, caches, node_modules ou .venv. Artefatos compilados da interface são incluídos para executar sem exigir novo build local.

## Mapeamento inicial — discador progressivo por campanha

Pronto: seleção explícita por carteira, fila SQLite, worker contínuo, aquisição atômica, reserva de orçamento/capacidade antes do POST, reconciliação de criação incerta, áudio bidirecional, limites e evidências/revisão manual. Capacidade instalada: uma chamada. Caixa postal usa AMD Twilio quando informado pelo provedor; não é inferida de transcrição vazia. Agenda e retorno por voz permanecem desativados.

Lacunas verificadas: seleção confirmada criava lote ativo imediatamente; faltavam rascunho/iniciar/pausar/retomar por campanha, fechamento claro ao esgotar fila, nome de campanha pelo vendedor, diagnóstico explícito de capacidade e visão operacional por campanha. Intervalos de ocupado/não atendimento eram fixos. Nenhuma telefonia real validada.

Etapa incremental: completar esses controles em modo progressivo, com capacidade máxima suportada de uma chamada; manter dados/permissões, suspender disparos em campanhas pausadas e testar a passagem automática por vários contatos com doubles. Preditivo e capacidade maior ficam para evolução com critérios próprios. Referências oficiais consultadas: https://3cplusnow.com/discador/ e https://alo.3cplusnow.com/help/configurando-a-discadora-preditiva-em-minutos-3c-plus-help-center . Inspiração no fluxo de listas/campanhas/gestão; sem copiar alegações de desempenho ou apresentar este modo como preditivo.

### Resultado desta etapa incremental

Implementado: confirmação da seleção cria campanha nomeada em `draft`; controles `start`, `pause`, `end` autorizados no backend; estados `active`, `paused`, `cancelled`, `completed`. O worker continua percorrendo tarefas sem clique por contato. Pausa é revalidada na aquisição, antes da criação persistida e após checagem da IA; solicitações já em trânsito/chamadas ativas podem terminar normalmente. Novas tentativas elegíveis são preservadas quando a campanha pausa. Encerramento cancela pendências e impede reabertura. Campanhas esgotadas são marcadas como concluídas; itens em revisão continuam identificados. Reinício pausa campanhas ativas, além dos controles anteriores da instalação/testes.

Capacidade: uma chamada, protegida pelo índice único e transação já existentes. Novo campo `concurrent_calls` aceita somente 1. Não há discagem antecipada, modo preditivo ou simultaneidade maior. Novos intervalos configuráveis: `busy_retry_minutes` (30–1440) e `no_answer_retry_minutes` (240–10080), com defaults anteriores e respeito às janelas. Nenhuma migração destrutiva: estados são texto e política é JSON com defaults. Política/roteiro antigos não são substituídos silenciosamente; seleções incompatíveis exigem revisão.

Pré-discagem: `check_realtime_capacity` abre sessão com modelo/voz/transcrição configurados e aguarda `session.updated`, sem pedir resposta/áudio. Falha impede POST Twilio, libera reserva/tentativa e pausa a instalação. Não é garantia de disponibilidade após a verificação: falha posterior usa encerramento seguro e auditoria existentes. Diagnósticos exibem capacidade, ocupação e limites/desativações; não comprovam HTTPS público nem telefonia real. A sessão do teste de disponibilidade é fechada antes da chamada; a ponte da conversa estabelece sua sessão própria.

Interface: nome da campanha, rascunho/iniciar/pausar/retomar/encerrar, fila, chamada atual visível na carteira e contagens de tentativas/humanos confirmados por campanha e período. Gestor configura intervalos e vê capacidade suportada. Indicadores comerciais continuam excluindo testes. A pequena fila controlada aceita 2–5 contatos da allowlist somente após o primeiro teste individual verificado; requer revisão/criação em rascunho e início explícito. Cada item de teste tem no máximo uma tentativa automática. O gerente não precisa ativar a base comercial para testar essa lista controlada.

Arquivos alterados nesta etapa: `backend/voice/policy.py`, `store.py`, `api.py`, `providers.py`, `worker.py`; `frontend/src/Voice.tsx`; `backend/tests/test_voice.py`, `frontend/src/Voice.test.tsx`; `GUIA_SDR_VOZ.md` e este progresso. A alteração anterior em `frontend/src/App.test.tsx` foi preservada. Contas, carteiras, contatos, WhatsApp e Google manual não foram substituídos. As seis ferramentas de agenda/retorno por voz continuam desativadas; o bloqueio da validação textual não foi contornado.

Testes com doubles: avanço automático em três contatos; rascunho sem discagem; capacidade ocupada impede segundo POST; pausa e retomada no meio da lista; conclusão e impedimento de reabertura; isolamento de campanha; pausa/encerramento após lease; pausa durante checagem da IA; indisponibilidade da IA sem chamada/tentativa consumida; checagem da sessão sem geração de fala; primeiro teste obrigatório e allowlist; intervalos e rejeição de capacidade >1; controles da interface não disparam chamadas por renderização.

Validação final: **74 testes de voz passaram em 6,263s; 193 testes backend passaram em 68,428s; 38 testes frontend em 7 arquivos passaram; TypeScript/Vite build passou (1,58s)**. Compilação Python e `git diff --check` passaram. Logs locais: `work/progressive-targeted.log`, `progressive-backend.log`, `progressive-frontend.log`, `progressive-build.log`. O executor Python proíbe conexões externas; provedores substituídos por doubles. Nenhuma ligação, mensagem, evento ou publicação real ocorreu.

Validação real: **não realizada**. Faltam credenciais locais Twilio/OpenAI, número autorizado/cobertura, acesso aos modelos, origem HTTPS/WSS pública e verificação de encaminhamento/assinatura, orçamento e base comercial aprovados, telefone controlado e autorização operacional explícita. O guia inclui teste individual e depois fila pequena controlada. Capacidade >1 e preditivo são evoluções futuras; agenda/retorno de voz dependem de resolver a validação semântica por via autorizada. Os pacotes anteriores no Drive não foram sobrescritos: não incluem esta etapa.

**Atualização vigente:** ações de agenda e retorno por voz desativadas no servidor enquanto a validação da fala permanece bloqueada. Ver a última seção deste registro. Resultados anteriores de reserva/reagendamento são regressões do motor interno com doubles; não significam funcionalidade de voz habilitada nem chamada real validada.

## Inspeção e preservação

Projeto existente FastAPI/React/SQLite, base Git `6723f84`. Diff revisto; nenhuma refatoração fora do escopo. A alteração anterior em `frontend/src/App.test.tsx` foi preservada. Sem agentes paralelos. Nenhuma chamada, mensagem, convite, evento real ou publicação realizada.

Persistência de voz, controle de tentativas, reserva de orçamento e `backend/voice/tools.py` foram conferidos no código e exercitados pelos testes. Não são considerados concluídos apenas por existirem arquivos.

## Implementado e testado localmente

- Migrações aditivas 1/2 com backup, configuração, versões aprovadas, seleção explícita, campanhas, fila com leases/transações, deduplicação global, justiça entre responsáveis e prioridade de retornos. Atualização de esquema parcial preserva chamadas.
- Worker com limites de horário/frequência/orçamento, pausa após reinício, reconciliação conservadora de criação incerta, bloqueios e cancelamentos. Consulta posterior de preço limitada mesmo quando o provedor falha.
- Adaptadores reais Twilio/OpenAI; entrada pública separada e assinada, associação de chamada e bloqueio de replay de stream; áudio PCMU bidirecional, interrupção/clear/truncate, descarte de texto não ouvido, silêncio, timeout e limpeza de recursos. Sem gravação.
- Ferramentas restritas ao lead/responsável atuais, evidências literais, qualificação determinística sugerida, revisão humana, retorno, bloqueio, agenda Google existente com idempotência e revalidação, sugestão WhatsApp sem envio.
- Interface nos menus existentes: seleção/revisão, fila, histórico, retornos, filtros, exportação, detalhes, tentativas manuais e configuração exclusiva do gerente. Indicadores excluem testes; ganho é manual.
- Autenticação, permissões, isolamento de carteiras e fluxos existentes de WhatsApp/Google preservados e cobertos pela regressão.

## Arquivos

Novos: `backend/voice/{__init__,policy,config,migration,store,providers,worker,tools,stream,public,api}.py`, `backend/voice/scenarios.json`; `backend/tests/test_voice.py`, `test_voice_scenarios.py`; `frontend/src/Voice.tsx`, `Voice.test.tsx`, `voice.css`; `iniciar_voz_publica.py`, `verificar_testes_offline.py`, `requirements-dev.txt`, `.env.voice.example`, `Caddyfile.voice.example`, `GUIA_SDR_VOZ.md` e registros de progresso.

Alterados: `backend/main.py`, `team.py`, `commercial.py`, `google_accounts.py`, `calendar_view.py`; `frontend/src/App.tsx`, `Platform.tsx`, `Sections.tsx`; `requirements.txt`, `PLANO_SDR_VOZ.md`. Interface recompilada em `frontend/dist`. `App.test.tsx` contém trabalho anterior, não atribuído a esta implementação.

## Validação

- Base anterior: 119 testes backend e 30 frontend passaram.
- Etapa de áudio/worker: suíte completa de 175 testes backend passou (70,542s).
- Após migração 2: 57 testes direcionados de voz passaram (3,794s), incluindo 13 cenários objetivos e a atualização incremental do esquema.
- Frontend: 37 testes em 7 arquivos passaram. `npm run build` passou (TypeScript e Vite, 1604 módulos). Erro anterior de tipagem de mock corrigido; não permanece falha de build.
- `git diff --check` passou. Logs completos locais em `work/`, sem dependências ou logs extensos neste registro.
- Suíte backend final com a migração 2: **176 testes passaram em 67,791s**, por `python verificar_testes_offline.py`; conexões externas proibidas. Log: `work/backend-final.log`.
- Compilação Python (`compileall`) passou. Verificação final do diff sem erros de whitespace.

## Pendências reais

### Escopo exato da validação de fala/data/hora ainda aberta

Não há comparação determinística entre a data/hora efetivamente pronunciada pelo agente (transcrição de fala reproduzida, não interrompida), a opção selecionada pelo modelo e o instante reservado. Uma pergunta contendo palavra de confirmação pode ser aceita sem demonstrar que mencionou a data/hora da opção escolhida. A presença de concordância literal recente não fecha essa lacuna. A pendência abrange reserva, reagendamento e retorno; não está concluída nem coberta pelos quatro testes de seleção/reserva/fuso.

A revisão futura deve rejeitar divergência de dia, mês, ano, hora, minutos e fuso; pedir esclarecimento em referências ambíguas; comparar instantes em `America/Sao_Paulo`; vincular a concordância ao horário apresentado e ao resultado efetivamente persistido/sincronizado. Deve testar fala divergente sem efeitos externos e confirmação após sucesso da ferramenta. O código atual confere oferta/seleção, horário persistido e sucesso da sincronização, mas o comportamento falado de um modelo real não foi validado.

Bloqueio registrado: tentativa de `apply_patch` para acrescentar uma função de validação textual (`mentions_datetime`) em `backend/voice/tools.py`, destinada a interpretar datas/horas em português. O histórico informa bloqueio pelo filtro de conteúdo e erro `SyntaxError: Unexpected end`; não contém justificativa específica do filtro. Esse erro não permite inferir a causa do bloqueio. A edição não foi aplicada. A instrução subsequente proíbe reproduzir, reformular, dividir ou trocar a ferramenta para reaplicar o conteúdo bloqueado. Nenhuma dessas alternativas foi tentada. Não há indicação disponível de procedimento autorizado de desbloqueio nesta sessão.

O pacote de código documenta essa restrição; não implementa um bloqueio adicional global de ativação por causa dela. A operação continua desativada por padrão e exige os controles existentes de configuração e teste. O gerente deve manter campanhas comerciais pausadas enquanto esta pendência permanecer aberta.

Essa descrição corresponde ao pacote anterior. Na retomada atual, acrescentou-se bloqueio específico das ferramentas e dos retornos por voz, descrito abaixo. Isso não é uma implementação alternativa da validação textual bloqueada.

## Retomada — desativação efetiva das ações pendentes

- Bloqueio conferido: a instrução explícita de não repetir nem contornar o conteúdo bloqueado continua vigente. Causa disponível: filtro de conteúdo com `SyntaxError: Unexpected end`; o registro não informa motivo específico nem procedimento autorizado de desbloqueio. A edição de validação textual não foi reproduzida.
- `backend/voice/tools.py`: removidas dos schemas e recusadas no servidor as ferramentas `book_meeting`, `prepare_meeting_change`, `reschedule_meeting`, `cancel_meeting`, `prepare_callback` e `request_callback`. A recusa precede leitura de resultados antigos em cache, marca revisão humana e registra auditoria. Execução interna e entrada de alteração de agenda também recusam essas ações. Não há variável de ambiente ou controle de gerente para contornar a desativação.
- `backend/voice/store.py`: tarefas de retorno prioritárias antigas são encaminhadas para revisão na aquisição e novamente antes da criação da chamada, incluindo lease obtido anteriormente. Nenhum retorno novo é programado por voz. A fila comum e suas proteções permanecem.
- `backend/voice/config.py`: roteiro informa desativação e encaminha pedidos ao vendedor, sem prometer reserva ou retorno automático e sem anunciar sucesso com resultado antigo, intenção ou reserva local.
- `backend/tests/test_voice.py`: cinco testes novos verificam ausência nos schemas, recusa de ações em fala divergente/ambígua/interrompida, recusa de sucesso antigo em cache, proteção de entradas internas e suspensão de retornos pendentes/com lease. Eles comprovam desativação, não interpretação semântica da fala. Os testes anteriores do motor interno preservam regressão com doubles e um mock de teste que remove a lista de desativação somente dentro da classe de regressão; nenhuma opção correspondente é fornecida na aplicação.
- Testes direcionados: **66 passaram em 4,902s**, por `python verificar_testes_offline.py 'test_voice*.py'`, com conexões externas proibidas. Log `work/voice-disabled-time.log`. Regressão backend completa: **185 testes passaram em 69,341s**, por `python verificar_testes_offline.py`; log `work/backend-disabled-time.log`. Compilação Python e `git diff --check` passaram.
- Nenhum teste frontend/build foi repetido: a interface não mudou; resultados anteriores permanecem 37 testes e build aprovados. Não houve chamadas, mensagens ou eventos externos reais. Autenticação, carteiras, permissões, WhatsApp e Google manual foram preservados.
- `GUIA_SDR_VOZ.md` atualizado. O ZIP e os arquivos enviados anteriormente ao Drive são fotografias da versão anterior; não foram sobrescritos nesta retomada.

Para uma única chamada controlada de áudio: faltam configurar credenciais locais Twilio/OpenAI e acesso aos modelos, número de origem autorizado/cobertura, telefone do operador na allowlist, origem HTTPS/WSS dos endpoints assinados, pasta de dados comum aos dois processos, roteiro e orçamento verificado aprovados pelo gerente. Manter campanhas comerciais pausadas, iniciar painel e entrada pública e confirmar explicitamente somente a tarefa de teste. Conferir áudio nos dois sentidos, interrupção, registros e encerramento. Pedidos de agenda/retorno devem ir para revisão; esse teste não validará agendamento por voz. Para validar agendamento real posteriormente, a pendência semântica terá de ser resolvida por uma via autorizada, coberta por testes e seguida de autorização separada para uma agenda controlada.

1. Credenciais de Twilio/OpenAI, número autorizado, cobertura/tarifas, origem HTTPS/WSS e infraestrutura. Sem contratação, exposição ou credenciais nesta sessão.
2. Aprovação gerencial da base comercial e de exposição financeira verificável; teste controlado confirmado; revisão e ativação explícita. Tudo permanece desativado.
3. Validação real de áudio, latência, detecção de atendimento, comportamento do modelo e encerramento. Nenhuma operação real validada.
4. Validação determinística adicional da correspondência entre a data/hora falada e o horário escolhido nas ferramentas. Existem oferta vinculada, pergunta de confirmação, concordância literal recente e limites temporais; isso ainda não prova correspondência semântica integral. Uma edição adicional para essa validação foi bloqueada pelo filtro de conteúdo da ferramenta e não foi reaplicada. Revisar antes de ativação comercial.
5. Google real e disponibilidade dos modelos precisam de teste autorizado separado. Testes de agenda da voz não criam eventos. Convites automáticos, Meet e classificação automática no funil continuam desativados/fora desta primeira versão.
6. Retenção de backups é responsabilidade operacional documentada; não há limpeza automática das cópias antigas. Orçamento é reserva conservadora documentada, não medidor exato de fatura nem verificação remota automática de saldo.

Próxima etapa funcional: concluir a revisão de correspondência de horário antes de qualquer ativação comercial; depois executar teste real controlado quando a infraestrutura estiver pronta. Instruções de atualização, gerente, vendedor, configuração e reversão em `GUIA_SDR_VOZ.md`.

## Retomada — revisão de horários (2026-11-05, America/Sao_Paulo)

Preservado o diff existente, incluindo `App.test.tsx`. Lidos somente os trechos de oferta, consentimento, reserva, sincronização e testes relevantes. Sem agentes paralelos e sem efeitos externos reais.

- Conferido: seleção fora da oferta é rejeitada; a conversão de instante para horário local precede a gravação. Mesmo horário do relógio com fuso diferente não equivale à opção oferecida.
- Alterado `backend/voice/tools.py`: sucesso de reserva/reagendamento retorna `confirmed_start`, `confirmed_end` e fuso, obtidos da reserva persistida após sincronização bem-sucedida. Pendência não fornece confirmação de horário.
- Alterado `backend/voice/config.py`: o roteiro orienta confirmar usando exclusivamente os horários retornados após sucesso da ferramenta; não anunciar sucesso de intenção/reserva local. Essa instrução ainda depende da validação de comportamento em chamada real.
- Acrescentados quatro testes em `backend/tests/test_voice.py`: seleção fora da oferta, divergência de fuso, correspondência com reserva persistida no sucesso e ausência de confirmação na falha Google.
- A edição bloqueada anteriormente era `apply_patch` para validação textual de datas/horas faladas. Registro: filtro de conteúdo e `SyntaxError: Unexpected end`; causa específica não informada. Não houve nova tentativa, alteração de formato ou ferramenta alternativa para contornar o bloqueio, conforme instrução explícita vigente.
- A comparação semântica fala → horário selecionado **não está concluída**. Não liberar operação comercial com essa pendência. A revisão independente seleção → reserva → resposta da ferramenta está coberta localmente.
- Primeira execução direcionada: 60 testes passaram em 4,775s. Após acrescentar o quarto teste (fuso), a suíte completa passou: **180 testes em 69,418s**, incluindo 61 de voz. Comando: `python verificar_testes_offline.py`; log `work/backend-time-review.log`. Compilação Python e `git diff --check` passaram. Frontend não foi alterado nesta retomada: permanecem os resultados anteriores de 37 testes e build aprovados, sem reexecução desnecessária.
- `GUIA_SDR_VOZ.md` atualizado com sequência exata de preparação, teste controlado e verificações. Credenciais, exposição HTTPS/WSS, custos e chamada real continuam dependências externas; nada foi ativado.
