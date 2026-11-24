# SDR de voz — configuração e uso

**Entrega Windows v3 (07/11/2026):** o pacote incremental e o configurador local estão documentados em `INSTALAR_ATUALIZACAO_WINDOWS.md`. Use `Aplicar-Atualizacao.ps1` para pré-verificação/backup/atualização da instalação existente. Após instalar, `configurar_voz_local.bat` salva as credenciais com DPAPI CurrentUser fora do projeto; os dois inicializadores carregam essa configuração. `diagnosticar_voz.bat` faz checagens locais, e `--online` solicita consultas externas sem chamadas, mensagens ou eventos. Não houve validação nativa Windows nem conexão real com provedores neste ambiente; detalhes e limitações no guia de instalação. O exemplo `.env.voice.example` continua sendo apenas referência e não é lido como arquivo de credenciais.

## Discador progressivo — operação atual por campanha

O sistema percorre a fila automaticamente, com **uma chamada simultânea por instalação**. É progressivo: não antecipa ligações enquanto a capacidade está ocupada. Capacidade maior que um é rejeitada nesta versão; discagem preditiva não foi implementada. O vendedor seleciona contatos da própria carteira, nomeia e revisa uma campanha; a confirmação cria um **rascunho**, sem discar. Em **Histórico → Ligações individuais** ou **Cadências**, use **Iniciar campanha** uma vez para percorrer toda a seleção. A instalação precisa da liberação do gerente para campanhas comerciais. Iniciar uma campanha não contorna a liberação global, orçamento, janela, bloqueios ou permissões.

Estados: rascunho → em execução ↔ pausada → concluída; encerrar cancela tarefas pendentes e não permite reabrir a mesma campanha. Uma campanha ativa pode estar esperando uma janela futura, intervalo ou orçamento. Pausar a campanha bloqueia novas aquisições e criações ainda não solicitadas após a checagem da IA; uma solicitação já em trânsito ou chamada ativa pode terminar normalmente. A ligação ativa tem encerramento explícito separado. A pausa preserva novas tentativas elegíveis; encerramento as cancela. Pausas individuais continuam independentes: retomar a campanha não reativa contatos que o operador pausou individualmente.

O worker reserva a vaga e o orçamento antes de pedir telefonia e checa uma sessão Realtime com o modelo, voz e configuração atuais, sem solicitar geração de fala. Se não receber confirmação da sessão, não faz POST de chamada, libera a tentativa/reserva e pausa por falha. Revalida autorização e campanha após a checagem. Essa confirmação é momentânea; não garante disponibilidade futura do serviço. Perda posterior de áudio usa o encerramento seguro já implementado. A entrada pública HTTPS/WSS ainda precisa ser configurada e conferida pelo operador; diagnósticos locais não provam acessibilidade externa. O estado de criação incerta continua ocupando a capacidade até reconciliação, sem rediscagem cega.

O gerente configura intervalos de ocupado (30–1440 minutos) e sem atendimento (mínimo 240, máximo 10080 minutos), além dos limites existentes. Sem atendimento/caixa postal confirmada continuam respeitando o próximo período permitido; não há ajuste silencioso de retorno verbal. Caixa postal só é marcada com o resultado AMD da Twilio; `unknown` não equivale a caixa postal. A configuração `concurrent_calls` aceita apenas 1; o seletor informa essa capacidade suportada. Mudanças da política exigem nova seleção/revisão, aprovação e teste conforme os controles existentes. Campanhas antigas com política diferente não são atualizadas silenciosamente.

A interface mostra campanhas, fila, chamada ativa visível na carteira, contagem de tentativas e humanos confirmados no período, itens em revisão e capacidade ocupada/livre. Contagens da fila independem do período das tentativas; testes estão identificados e continuam excluídos das métricas comerciais. Os diagnósticos são locais: modo progressivo, ocupação, gravação desativada e agenda/retorno desativados; não executam chamadas de diagnóstico por conta própria.

### Primeiro uma ligação; depois uma pequena fila controlada

1. Pare os processos, atualize fontes e dependências e reconstrua a interface, conforme as instruções deste guia. Use o banco e as chaves existentes. Não extraia dados de uma nova instalação por cima dos seus dados.
2. Configure no ambiente dos dois processos a pasta de dados existente, credenciais Twilio/OpenAI, número autorizado, origem HTTPS/WSS e `GF_VOICE_TEST_PHONES` com apenas telefones que o operador controla. Verifique cobertura, acesso aos modelos, tarifas e orçamento conservador. Nada disso foi contratado ou exposto nesta implementação.
3. Inicie painel e entrada pública. Entre como gerente, aprove roteiro/base/critério comercial e política financeira. Mantenha campanhas comerciais pausadas. Prepare uma única chamada com **Revisar chamada de teste**, confira os dados e confirme o rascunho. Na lista de campanhas, use **Iniciar campanha**: essa é a autorização operacional para discar, com custo real, quando o operador decidir realizar o teste. Não foi feito nesta sessão.
4. Confira áudio nos dois sentidos, apresentação virtual, interrupção, silêncio, recusa, registros, SID e encerramento. Pedidos de agenda/retorno devem ir para revisão, sem eventos ou programação automática. Confirme o teste no detalhe somente após conferir os resultados reais.
5. Após o teste individual validado, em **Configuração → Assistente**, selecione de dois a cinco contatos no campo **Pequena fila**. Todos devem estar na allowlist do servidor. Use **Revisar pequena fila de teste**, confira a lista inteira e nomeie a campanha. Confirme o rascunho e então **Iniciar campanha**. A fila progride sozinha; cada contato de teste recebe no máximo uma tentativa por item, com testes excluídos das métricas comerciais. Não atendimento em teste vai para revisão, sem rediscagem automática. Pausar/retomar atua na campanha inteira. Não use a base comercial como lista de teste.
6. Confira todas as tentativas e a campanha concluída; mantenha a operação comercial pausada até concluir a revisão operacional. Reinício pausa a instalação e campanhas ativas; testes pendentes também exigem confirmação de cada item pausado ou nova seleção explícita. Não há retomada automática após reinício.

As referências da 3C Plus foram usadas para o fluxo operacional de lista, campanha e acompanhamento; esta entrega não fornece modo preditivo, gravação, transferência ao vivo, rotas próprias ou garantias de desempenho da outra plataforma.

**Estado atual:** reserva, reagendamento, cancelamento e retorno automáticos por voz estão desativados no servidor, sem opção de reativação por variável ou interface. O agente encaminha esses pedidos para revisão humana. Retornos antigos enfileirados ou com lease também vão para revisão antes de discar. Os fluxos manuais existentes de Google Agenda não foram desativados. A comparação semântica de data/hora falada continua pendente; o bloqueio documentado não foi contornado.

O código integra Twilio Programmable Voice, Media Streams e OpenAI Realtime por WebSocket. Foi testado localmente com doubles; nenhuma chamada real, mensagem, convite ou evento externo foi criado durante esta implementação. A operação inicia pausada e sem configuração financeira aprovada não pode discar.

## Atualização no projeto existente

Pare o painel e a entrada de voz antes de atualizar. As alterações estão aplicadas neste repositório; não substitua a plataforma inteira nem apague dados. Preserve `frontend/src/App.test.tsx`, que já tinha alterações anteriores.

No Windows, abra PowerShell na pasta que contém `iniciar.py` e `requirements.txt`:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\reconstruir_interface.bat
```

Confira o código de saída de cada comando antes de continuar. Se ainda não houver ambiente Python, use `configurar.bat` e depois `reconstruir_interface.bat`: o configurador existente reaproveita uma interface compilada, por isso a reconstrução explícita é necessária nesta atualização. Não alteramos esse comportamento.

O início normal por `iniciar.bat` mantém o painel em `http://127.0.0.1:8780`. A inicialização faz backup SQLite e da chave Google existente antes da migração aditiva. As tabelas `voice_*` não substituem os dados anteriores. A migração 2 também atualiza a versão parcial da voz preservando chamadas e seus identificadores.

## Configuração do gerente

1. Configure no ambiente dos dois processos as variáveis de `.env.voice.example`. O arquivo é uma referência e não é carregado automaticamente. Nunca envie credenciais no chat ou as coloque no frontend. Use em `GF_SDR_DATA_DIR` a pasta de dados existente, que contém `sdr.sqlite3`; no Windows o padrão anterior é `%LOCALAPPDATA%\GrupoFrancaSDR`.
2. Na Twilio, verifique cobertura de chamadas para o Brasil, permissões geográficas, número de origem autorizado em E.164, restrições da conta e tarifas. O número conectado ao WhatsApp não concede autorização de telefonia. Configure limites verificáveis de exposição nos serviços quando disponíveis.
3. Confira acesso ao modelo Realtime e ao modelo de transcrição da OpenAI. Padrões desta implementação: `gpt-realtime-2.1`, `gpt-transcribe`, voz `marin`. O modelo e a voz efetivamente usados ficam registrados por chamada.
4. Prepare uma origem HTTPS com WSS e certificado válido, encaminhando apenas `/twilio/status/*`, `/twilio/answer/*` e `/twilio/media/*` à entrada local na porta 8781. `Caddyfile.voice.example` é uma referência. Não encaminhe a porta administrativa 8780. Preserve caminho, barra final do WebSocket e `X-Twilio-Signature`; a assinatura usa a origem exata de `GF_VOICE_PUBLIC_URL`, sem confiar em cabeçalhos de proxy.
5. Após iniciar o painel com a pasta correta, execute separadamente `.\.venv\Scripts\python.exe iniciar_voz_publica.py`. Ele escuta somente em `127.0.0.1:8781`. Ambos os processos precisam das mesmas variáveis. O código gera automaticamente as URLs de resposta e status por chamada; não cadastre um ID fixo na Twilio.
6. Em **Configuração → Assistente**, aprove a abertura e uma base comercial verdadeira, com critérios concretos de compatibilidade/exclusão. Defina horários, tentativas, duração, retenção e orçamento. Conceda a permissão de voz aos vendedores autorizados; reservas exigem também permissão de agenda e revisão de funil exige permissão de movimentação.

O orçamento reserva, em transação, um teto conservador por chamada. Inclua telefonia, IA de áudio/transcrição, duração máxima, impostos, câmbio e margens na fonte documentada, com prazo de validade. A aprovação do gerente é uma declaração local de verificação, não uma consulta automática de saldo ou de limite financeiro do provedor. Sem base confiável, mantenha pausado. O preço posterior da Twilio e o uso de tokens são separados; não representam uma fatura total consolidada. Reservas não são liberadas com base apenas no custo de telefonia.

## Teste real controlado — ainda não realizado

Somente após autorização operacional, coloque o telefone do operador em `GF_VOICE_TEST_PHONES`, crie/selecione esse contato e use **Revisar chamada de teste**. Confira telefone, origem, roteiro e reserva financeira antes de confirmar a inclusão. Testes também custam dinheiro, respeitam horários e limites e são excluídos dos indicadores comerciais.

Verifique na chamada: apresentação como assistente virtual, áudio nos dois sentidos, interrupção da resposta, identificação de retorno/recusa, persistência de transcrição, status técnico e encerramento dos dois lados. Confira no histórico os bytes de áudio e latências medidas. O gerente só pode validar um teste concluído com evidência de áudio bidirecional e stream encerrado. A confirmação do operador permanece necessária; bytes sozinhos não comprovam qualidade de conversa.

Ferramentas de agenda no modo de teste não criam eventos reais. Validação Google real é uma etapa posterior, separada e explicitamente autorizada, usando uma agenda controlada. Nesta entrega não há convites automáticos nem Google Meet. Alterar roteiro, política ou parâmetros de voz invalida o teste aprovado. Reiniciar pausa a operação e os testes pendentes; revise antes de ativar novamente.

**Pendência antes da ativação comercial:** a confirmação exige oferta válida, pergunta do assistente, nova concordância literal e validade temporal, mas ainda falta validação determinística adicional de correspondência entre a data/hora falada e a opção selecionada. Não considere o agendamento por voz integralmente validado enquanto essa revisão não estiver concluída.

### Primeira ligação controlada: sequência exata

1. Pare as instâncias existentes. Na pasta real do projeto (aquela que contém `iniciar.py`), instale `requirements.txt` no ambiente `.venv` e execute `reconstruir_interface.bat`, verificando sucesso de ambos. Preserve o banco existente.
2. Preencha localmente as variáveis listadas em `.env.voice.example`, incluindo `GF_SDR_DATA_DIR` com a pasta que já contém `sdr.sqlite3`. Exporte-as no processo do painel e no processo da entrada de voz. A simples edição desse arquivo não as exporta. Em PowerShell, a sintaxe é `$env:NOME_DA_VARIAVEL = 'valor local'`. As duas janelas devem receber os mesmos valores; não cole segredos no chat nem os grave no histórico compartilhado.
3. Configure `GF_VOICE_TEST_PHONES` com apenas o telefone E.164 do operador autorizado. Confirme que `GF_VOICE_FROM` é autorizado pela Twilio e que chamadas para o destino estão permitidas. Confirme acesso aos modelos indicados, saldo e limites. Não use um contato comercial para esse teste.
4. O administrador deve preparar o proxy HTTPS/WSS do exemplo e configurar `GF_VOICE_PUBLIC_URL` com a origem HTTPS exata. Esta etapa de infraestrutura é manual; nenhum endpoint foi publicado durante o desenvolvimento. Encaminhe somente os três caminhos Twilio para 8781; o painel 8780 continua local.
5. Inicie o painel com `.\.venv\Scripts\python.exe iniciar.py`. Em outra janela com o mesmo ambiente, execute `.\.venv\Scripts\python.exe iniciar_voz_publica.py`. A migração é automática no painel; inicie-o primeiro. Não use banco novo ou pasta de dados diferente no segundo processo.
6. Entre como gerente. Cadastre o contato controlado, atribuído ao gerente. Em **Configuração → Assistente**, salve e aprove o roteiro/base comercial e a política financeira com reserva suficiente para uma chamada de duração máxima, fonte, validade e verificação. Use uma janela permitida de `America/Sao_Paulo`. Mantenha a operação comercial pausada.
7. Use **Revisar chamada de teste**, selecione somente esse contato e confira origem, destino, roteiro, janela e reserva financeira. Confirme explicitamente a inclusão. Depois de criar o rascunho, use Iniciar campanha na lista de campanhas. O worker pode executar a tarefa marcada como teste sem ativar a operação comercial; testes comuns de software nunca fazem isso. Essa confirmação será uma ligação real e poderá gerar cobrança — não foi executada nesta sessão.
8. Atenda no telefone do operador, fale em português e interrompa uma resposta para conferir o cancelamento de áudio. Teste recusa, pedido de retorno e encerramento sem pedir mensagem ou evento real. O pedido de retorno deve resultar em revisão humana, sem programação automática. As alterações de agenda por voz estão desativadas também fora do modo de teste. Uma futura validação Google real requer resolver a pendência e obter autorização separada.
9. Aguarde o status terminal no histórico. Confira áudio bidirecional, stream encerrado, transcrição, versão, duração, latências, resultado técnico e ausência de efeitos externos. Confronte o SID com o console Twilio. Em criação incerta, não repita: reconcilie primeiro.
10. Se todos os itens forem satisfatórios, o gerente pode confirmar o teste no detalhe da chamada. Não ative listas comerciais enquanto a pendência de correspondência da fala estiver aberta. Após o teste, mantenha pausado e pare a entrada pública quando não for necessária. Nenhum teste desta entrega habilita automaticamente uma campanha comercial.

### Resultado da revisão de horários

**Pendência aberta no pacote:** falta comparar a data/hora pronunciada pelo agente com a opção selecionada e o instante reservado, incluindo dia, mês, ano, hora, minutos e fuso, bem como tratar referências ambíguas. Isso afeta reserva, reagendamento e retorno. Os testes atuais de oferta/fuso/reserva não comprovam essa comparação. O bloqueio foi na edição `apply_patch` de uma função de validação textual em `backend/voice/tools.py`; o registro informa filtro de conteúdo e `SyntaxError: Unexpected end`, sem causa específica do filtro. A edição não foi aplicada nem reapresentada por outro formato ou ferramenta. O escopo exato e a restrição estão em **Pendências reais** de `PROGRESSO_SDR.md`. Não há procedimento autorizado de desbloqueio disponível nesta sessão. Mantenha campanhas comerciais pausadas; não foi acrescentado um bloqueio global de ativação para essa pendência, além dos controles já existentes.

A oferta e o argumento de reserva precisam corresponder exatamente; trocar somente o fuso mantendo a hora do relógio é rejeitado. O instante selecionado é convertido para `America/Sao_Paulo` antes da persistência. Após sincronização bem-sucedida, a ferramenta retorna `confirmed_start`, `confirmed_end` e `timezone` a partir da reserva persistida. Em falha ou pendência Google esses campos não são retornados. O roteiro exige sucesso e esses campos antes de anunciar agendamento; isso é uma instrução do modelo, não prova de que uma conversa real a respeitou.

A edição anteriormente bloqueada era um `apply_patch` para acrescentar validação textual de data/hora falada. O registro disponível informa filtro de conteúdo e `SyntaxError: Unexpected end`, sem motivo específico adicional. Uma instrução explícita proíbe reaplicar ou contornar essa edição; ela não foi tentada novamente por outra ferramenta ou formato. A comparação semântica entre fala e seleção continua pendente, inclusive para retornos/reagendamentos. Os testes de sucesso usam execução real da ferramenta do servidor com um double Google; não comprovam criação de evento real ou qualidade de fala em produção.

## Uso pelo vendedor

Em contatos, selecione explicitamente os leads e use **Adicionar à discagem**. Revise números, responsáveis, rejeições e política e confirme. Importar contatos não inicia chamadas. Em **Histórico → Ligações individuais**, acompanhe fila, detalhes e tentativas; registre chamadas feitas fora da plataforma para que contem nos limites. Pausar/cancelar itens ou campanhas impede novas chamadas; encerrar uma chamada ativa exige ação explícita separada.

Em **Retornos**, acompanhe horários combinados. Em cada ligação, confira resultado técnico, avaliação sugerida, evidências, lacunas e próxima ação. Aplique uma classificação e eventual movimentação comercial somente após revisão. Ganho permanece manual. Sugestões de WhatsApp usam os templates existentes, com variáveis resolvidas; o envio continua no fluxo manual existente.

Os filtros e a exportação respeitam a carteira atual. Reatribuir um lead cancela tarefas antigas e interrompe a autorização da conversa anterior. Compartilhar uma agenda Google verificada preserva reuniões dos leads autorizados e não libera outras carteiras. Sem Google verificado, conflito ou falha externa, não há confirmação de reunião sincronizada.

## Política inicial e falhas

- Segunda a sexta, 09–12h e 13–18h, `America/Sao_Paulo`; uma chamada por instalação; 2 tentativas por telefone/dia, 4 em sete dias; toque 30s, conversa até 300s.
- Não atendeu/caixa postal: outro período permitido, mínimo 4h; ocupado: 30min, respeitando janela. Caixa postal não recebe mensagem. Número inválido confirmado fica suspenso até correção.
- Retorno automático por voz está desativado: pedido e tarefas antigas vão para revisão humana. Sem interesse encerra a sequência. Não contato bloqueia o telefone e cancela tarefas em todas as carteiras.
- Autenticação/configuração inválida pausa o motor. Criação incerta mantém a reserva e bloqueia novas chamadas até reconciliação; nunca redisque por suposição. O gerente pode associar um SID conferido, validado por número, origem e horário.
- Reinício conserva a fila, pausa o motor e reconcilia chamadas ativas antes de novas aquisições. Cancelar campanha não encerra automaticamente chamada ativa.
- Silêncio: verificação após 12s úteis, despedida após mais 12s; ferramentas têm timeout separado. Duas falhas de transcrição encerram para revisão.

## Retenção e reversão

Não há gravação de áudio nem arquivos temporários de áudio. Transcrição, evidências e conteúdo de ferramentas são restritos; limpeza padrão após 90 dias conserva tentativas, custos e auditoria mínima. Backups anteriores podem conter conteúdo antigo: o gerente precisa aplicar a política de retenção também às cópias e controlar acesso à pasta de dados.

Para reverter, pause a operação, encerre explicitamente chamadas ativas e pare os dois processos. Restaure os arquivos de código da versão anterior e reconstrua sua interface; as tabelas extras podem permanecer no banco. Preserve `sdr.sqlite3`, `private/google.key` e `whatsapp_sessions`. Não execute downgrade destrutivo nem restaure silenciosamente um banco antigo: isso perderia operações posteriores ao backup. Se uma restauração integral for necessária, arquive primeiro o banco atual com SQLite backup API e restaure banco e chave Google correspondentes sob revisão do responsável.

## Verificação local reproduzível

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe verificar_testes_offline.py "test_voice*.py"
.\.venv\Scripts\python.exe verificar_testes_offline.py
Push-Location frontend
npm test
npm run build
Pop-Location
```

O executor Python proíbe conexões de saída por audit hook. São usados bancos temporários e doubles para telefonia, Realtime, Google e WhatsApp. Os 13 cenários verificam regras e efeitos; não medem qualidade conversacional de um modelo real. Os comandos Windows estão documentados; não houve execução em Windows neste ambiente Linux.

Referências oficiais consultadas: [OpenAI voz WebSocket](https://developers.openai.com/api/docs/guides/voice-websockets), [eventos Realtime](https://developers.openai.com/api/reference/resources/realtime/client-events), [Twilio Media Streams](https://www.twilio.com/docs/voice/media-streams), [mensagens WebSocket](https://www.twilio.com/docs/voice/media-streams/websocket-messages), [assinaturas](https://www.twilio.com/docs/usage/webhooks/webhooks-security), [recurso Call](https://www.twilio.com/docs/voice/api/call-resource). Confira tarifas e disponibilidade na conta antes de configurar exposição financeira.
