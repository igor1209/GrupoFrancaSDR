# Atualização Windows v3 — discador progressivo

Data: 07/11/2026. Para a instalação existente use **GrupoFranca_Discador_Progressivo_Atualizacao_Windows_v3.zip**. O ZIP de código completo é uma referência separada; não o extraia por cima dos dados existentes.

## Conteúdo e estado

Discador progressivo com campanhas em rascunho, iniciar/pausar/retomar/encerrar, fila automática, capacidade máxima de uma chamada e intervalos configuráveis. Inclui interface compilada, scripts, fontes alteradas, migrações, testes e guias. Agenda e retorno automáticos por voz continuam desativados; a validação semântica de data/hora falada permanece pendente e seu bloqueio não foi contornado. Nenhuma chamada, mensagem, convite ou evento real foi feito nesta entrega.

Novos nesta entrega: atualizador incremental; configurador local de credenciais com DPAPI CurrentUser; carregamento automático da configuração pelos dois inicializadores; diagnóstico somente leitura, com modo externo opcional. São implementações novas, não funcionalidades existentes anteriormente. A execução nativa de PowerShell 5.1, .bat e DPAPI ainda não foi validada em Windows neste ambiente Linux. Os testes locais usam bancos temporários, mocks de DPAPI e doubles de serviços; não comprovam conexão real com provedores.

## Antes de aplicar

1. Feche o painel, a entrada de voz e os terminais que executam a plataforma. Não deve haver chamadas em andamento. Não pare uma chamada real por meio deste atualizador.
2. Extraia o ZIP incremental em uma pasta separada, por exemplo Downloads. Não use a pasta da instalação nem a pasta dos dados para extrair o pacote.
3. Use a mesma conta Windows da instalação existente. Requer o ambiente `.venv` já criado e acesso a pacotes Python para instalar `requirements.txt`. O frontend compilado está incluído, portanto a atualização não requer Node/npm. O conector WhatsApp instalado é preservado; o atualizador não instala nem inicia esse conector.
4. Confirme a pasta do projeto (contém `backend\main.py`, `frontend\package.json`, `requirements.txt`) e a pasta dos dados (contém **seu** `sdr.sqlite3`). O atualizador recusa pasta de dados vazia, arquivos de versão desconhecida ou payload adulterado. Não oferece um modo force para ignorar conflitos.

## Comandos exatos

Abra PowerShell na pasta extraída que contém `Aplicar-Atualizacao.ps1` e `MANIFESTO_INCREMENTAL.json`. Ajuste `$Projeto` se sua instalação tiver outro caminho:

```powershell
$Projeto = 'C:\Users\igorl\OneDrive\Desktop\GrupoFrancaSDR\GrupoFranca_Plataforma'
$Dados = Join-Path $env:LOCALAPPDATA 'GrupoFrancaSDR'

# Apenas validar: não altera arquivos, banco ou dependências.
.\Aplicar-Atualizacao.ps1 -ProjectPath $Projeto -DataPath $Dados

# Somente após sucesso da pré-verificação:
.\Aplicar-Atualizacao.ps1 -ProjectPath $Projeto -DataPath $Dados -Apply
```

Se você já usa `GF_SDR_DATA_DIR` diferente do padrão, `$Dados` precisa apontar àquela pasta real. Não aponte a outro banco apenas para passar na verificação. Os comandos retornam código diferente de zero em falha; não prossiga com uma etapa que falhou. Se a política local impedir scripts PowerShell, consulte o responsável; não modifique políticas por conta deste pacote. O núcleo também pode ser invocado diretamente com o Python existente, se permitido no ambiente:

```powershell
& (Join-Path $Projeto '.venv\Scripts\python.exe') .\atualizar_instalacao.py --project $Projeto --data-dir $Dados
& (Join-Path $Projeto '.venv\Scripts\python.exe') .\atualizar_instalacao.py --project $Projeto --data-dir $Dados --apply
```

## O que o atualizador faz

Verifica sentinelas, hashes de origem e destino e portas locais 8780/8781. Versões conhecidas dos pacotes anteriores/base são aceitas; alterações locais desconhecidas são recusadas antes de qualquer cópia. `frontend\src\App.test.tsx` foi intencionalmente excluído do payload incremental para preservar o trabalho anterior nesse arquivo. Arquivos gerados em `frontend\dist` podem ser substituídos mesmo com hash anterior desconhecido, mas são todos copiados ao backup antes. Assets antigos não são apagados: isso permite que uma restauração do índice anterior continue encontrando seus assets.

Com `-Apply`, cria backup em **`$Dados\backups_atualizacao_voz\<data_hora>`**, copia originais substituídos, faz snapshot com SQLite backup API e preserva uma cópia da chave Google existente. Esse backup local contém dados sensíveis; controle o acesso e sua retenção. Ele não é incluído em nenhum ZIP ou enviado ao Drive. A configuração DPAPI permanece em seu perfil e não é substituída. O atualizador instala requisitos no `.venv`, copia e confere o payload e executa somente a migração/inicialização pausada do VoiceStore. Não inicia painel, worker, bridge WhatsApp, servidor público nem ações externas.

O manifesto de hashes verifica integridade em relação ao pacote; não é uma assinatura digital de um editor. Não edite os manifestos para ignorar conflitos. Banco, credenciais, usuários e sessões existentes não são fornecidos nem substituídos pelo payload. A migração é aditiva, sobre o banco escolhido. Em falha, o atualizador informa **NÃO concluída**, preserva backup e retorna erro; não anuncia sucesso e não restaura silenciosamente um banco antigo.

## Configurador local de credenciais

Após sucesso da atualização:

```powershell
Set-Location $Projeto
.\configurar_voz_local.bat
```

O programa exige terminal interativo. Solicita a pasta do banco existente, Account SID, Auth Token Twilio, número de origem E.164, origem pública HTTPS, chave OpenAI, modelos, voz e telefones de teste. Auth Token e chave OpenAI são digitados sem eco. Enter preserva valores; `-` remove um valor. A validação exige configuração completa e ao menos um telefone controlado; em falha, a configuração anterior é preservada. Nada é enviado a provedores durante o cadastro.

O JSON é cifrado com DPAPI **CurrentUser** em `%LOCALAPPDATA%\GrupoFrancaVozLocal\config.dpapi`. A versão anterior, quando existente, é mantida em `config.dpapi.bak`, também cifrada. Nenhum valor é colocado no Git, .env, frontend, pacote ou manifesto. Não copie esse arquivo para outra conta esperando que ela consiga decifrá-lo; preserve o perfil Windows e guarde os valores originais em seu gerenciador de senhas. DPAPI protege o armazenamento; a aplicação precisa decifrar valores em memória ao usá-los. Não há garantia contra processos já executados sob a mesma conta.

`iniciar.py` e `iniciar_voz_publica.py` carregam os dados automaticamente no Windows. Variáveis explícitas do processo têm prioridade, inclusive valores vazios; remova variáveis antigas do terminal se quiser usar os valores persistidos. Iniciar pelo comando uvicorn diretamente não passa por esse carregador; nesse caso, forneça as variáveis ao processo conforme o guia anterior. No Linux o armazenamento DPAPI não é carregado e a configuração continua por ambiente. Nenhuma credencial é pedida no chat.

## Diagnóstico de conexão

```powershell
.\diagnosticar_voz.bat

# Opcional: operador autoriza expressamente consultas externas sem discagem.
.\diagnosticar_voz.bat --online
```

Sem `--online`: valida presença/formato das variáveis, existência/integridade do banco em modo somente leitura, presença da migração e do build. Não testa conectividade. Não cria banco, não migra e não ativa a operação.

Com `--online`: consulta a conta Twilio e o número de origem, abre uma sessão Realtime e aguarda confirmação sem solicitar resposta/áudio, e faz um GET HTTPS na rota pública de status. Usa timeouts e não imprime segredos nem respostas brutas de erro dos provedores. Um HTTP 405 sugere uma rota que exige POST; não prova que seja o servidor correto, nem valida assinatura ou WSS. A sessão confirma disponibilidade momentânea, não compreensão/geração efetiva de áudio. Consulte tarifas/termos dos serviços mesmo para verificações de sessão. O diagnóstico retorna zero apenas quando as checagens locais e as checagens externas solicitadas satisfazem as condições esperadas; um código de falha não significa que houve uma chamada.

Não faz POST de chamadas, mensagens ou eventos; não cria convites. Não valida cobertura de destino, detecção de caixa postal, permissões geográficas, orçamento faturado, recepção de callbacks assinados, áudio bidirecional ou qualidade comercial. Esses pontos ainda exigem conferência de conta/infraestrutura e chamada controlada explicitamente autorizada.

## Reinício e primeiro teste

Após conferir a configuração e o diagnóstico, use `iniciar.bat` e, separadamente, `iniciar_voz_publica.bat`. Os dois usam a configuração da mesma conta Windows. Nenhum script publica proxy/infraestrutura. Configure HTTPS/WSS com o responsável conforme `GUIA_SDR_VOZ.md`.

A instalação e campanhas existentes iniciam pausadas. Aprove roteiro/base e orçamento, mantenha a base comercial pausada e prepare somente um telefone controlado na allowlist. Criar o rascunho não disca: **Iniciar campanha** é a ação explícita que autoriza a chamada de teste e seu custo. Só depois de conferir e validar o primeiro resultado, prepare uma fila de 2–5 contatos controlados. Agenda e retorno por voz continuam indisponíveis e pedidos vão para revisão humana. Não trate diagnósticos ou testes com doubles como chamada real validada.

## Reversão sem perda silenciosa

Em qualquer falha, mantenha os processos parados. Use o caminho de backup exibido pelo atualizador. Para restaurar somente os arquivos substituídos (PowerShell 5.1):

```powershell
$Backup = 'CAMINHO_EXATO_DO_BACKUP_EXIBIDO'
$Estado = Get-Content -LiteralPath (Join-Path $Backup 'RESTAURACAO.json') -Raw | ConvertFrom-Json
foreach ($Item in $Estado.originals.PSObject.Properties) {
    if ($Item.Value) {
        $Origem = Join-Path (Join-Path $Backup 'arquivos') $Item.Name
        $Destino = Join-Path $Projeto $Item.Name
        Copy-Item -LiteralPath $Origem -Destination $Destino -Force
    }
}
& (Join-Path $Projeto '.venv\Scripts\python.exe') -m pip install -r (Join-Path $Projeto 'requirements.txt')
```

Arquivos novos podem permanecer sem uso; não execute exclusão ampla. Não restaure o snapshot SQLite nem a chave Google automaticamente: uma restauração integral perderia operações posteriores ao backup e exige arquivar o estado atual e restaurar banco/chave correspondentes sob revisão. Tabelas aditivas podem permanecer após reversão do código. Nunca apague usuários ou sessões para aplicar esta atualização.
