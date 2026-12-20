# Arquitetura

`PlasmoidItem` usa componentes Plasma e Kirigami. `Compact.qml` cuida do painel, `Full.qml` do popup, `Setting.qml` dos controles e da ajuda e `ProfileEditor.qml` do editor. `Controller.qml` acompanha a representação, o estado confirmado e a operação pendente.

O helper Python usa somente a biblioteca padrão. Para esta versão, `Plasma5Support.DataSource` executa o helper de forma assíncrona. O argumento de transporte contém JSON codificado em hexadecimal. A validação no helper limita cada operação, chave, faixa, enumeração e tipo. O binário N9Ctrl é iniciado com uma lista de argumentos e sem shell. O caminho absoluto é uma preferência local explícita. Arquivos JSON importados passam por validação e não definem executáveis.

O helper serializa por sessão com bloqueio de arquivo e consolida leituras recentes em cache compartilhado no diretório de execução XDG. Um bloqueio ocupado devolve o último estado disponível. As instâncias seguintes recebem alterações via cache ou nova leitura. Uma CLI aberta fora do widget pode disputar o dongle, pois o N9Ctrl externo não participa desse bloqueio.

O helper distingue campos ausentes, desconhecidos e confirmados. Leituras que falham preservam o último valor com qualidade desatualizada. A interface nunca mostra esse cache como uma leitura atual. A compatibilidade usa validação dos tipos dos campos conhecidos e ignora chaves extras. O catálogo central também fornece as informações de apresentação, opções, permissões, confirmação e dependências.

Uma escrita lê o estado antes da alteração e valida novamente após a execução. Operações em massa geram backup automático, aplicam somente diferenças e param após a primeira falha de comando. Cada relatório registra valores confirmados, falhas e pendências. Uma alteração para desativar Hi-Res vem antes de ajustes que dependem dele. A ativação vem por último. O retorno é confirmado por leitura, com tentativas espaçadas. Os níveis de ruído exigem o modo correspondente e o plano restaura o modo final. Se uma etapa intermediária falhar, o helper tenta restaurar o modo inicial.

A prévia de backup usa `n9ctrl import --dry-run --allow-reboot` com o JSON local. A confirmação volta a calcular as diferenças e executa as operações individualmente por meio do mesmo plano dos perfis. Isso mantém as restrições experimentais e permite relatório por campo. A exportação usa `n9ctrl export`. A restauração não altera a fonte, bateria ou ganho de microfone.

Perfis próprios usam JSON versionado em `XDG_STATE_HOME`. Preferências do widget são armazenadas pelo Plasma e podem ser exportadas em JSON versionado. Preferências de confiança local, como o caminho do executável e as liberações experimentais, ficam fora desse arquivo. Backups automáticos são gravados atomicamente e sujeitos à retenção configurada. A demonstração tem estado, bloqueio, perfis e backups próprios.

Uma evolução prevista é substituir o transporte de compatibilidade por uma interface de sessão D-Bus, mantendo o catálogo e a separação entre apresentação e estado.

## Sinais de janela no Wayland

Em Automações, habilite a observação contínua e marque **Detectar foco e tela cheia no KWin**.
O observador de sessão carrega um script pelo D-Bus do KWin quando a opção está ativa.
O script informa os identificadores declarados pelas janelas abertas e, para a
janela ativa, se ela está em tela cheia. O observador aceita mensagens do proprietário D-Bus do KWin e descarrega
o script quando a opção é desabilitada. Não há serviço de áudio adicional.

Use **Simular agora** para consultar o identificador que o KWin publicou. Uma
regra com tela cheia e reprodução de áudio pode combinar os dois sinais com E,
usando os identificadores específicos de cada fonte. O nome de uma janela não
aparece na simulação. Para o Brave, o identificador do aplicativo não distingue
serviços de streaming. Em Fedora, o adaptador usa o pacote `python3-gobject-base`.

### Serviços com áudio no navegador

A extensão Chromium opcional observa quais abas estão audíveis. Ela consulta a
origem HTTPS apenas para identificar os domínios declarados no manifesto. Pelo
Native Messaging, envia uma lista de identificadores de serviço, sem URLs,
títulos, dados de conta ou conteúdo. O host local rejeita campos adicionais e
mantém o estado no diretório da sessão. Abas anônimas e silenciadas ficam de fora.
Os sinais expiram se a extensão não renovar a comunicação.

A detecção representa áudio audível em um site. Ela pode corresponder a anúncios
ou prévias e não distingue o gênero de um vídeo. Use captura e MPRIS para os
casos em que esses sinais forem mais adequados.

### Suspensão vinculada a um aplicativo

Com a observação do KWin ativa, use **Suspender até fechar um aplicativo** e
selecione um identificador. O KWin comunica os identificadores das janelas
normais abertas, sem enviar seus títulos. A pausa permanece ao trocar o foco,
minimizar uma janela ou fechar apenas uma entre várias janelas do aplicativo.
O observador volta a avaliar regras após confirmar por dois segundos que a última
janela foi fechada. Se o KWin ficar indisponível, **Retomar agora** continua
disponível para desativar a pausa manualmente.

O mesmo sinal pode ser usado como condição **Aplicativo com janela aberta
(KWin)**. Para regras de jogos, combine a janela aberta com áudio em reprodução
ou tela cheia para evitar que apenas a janela do launcher acione o perfil.

### Notificações da automação

Em **Automações**, expanda **Notificações da automação**, escolha os avisos de
aplicação, restauração ou falha e clique em **Salvar observação**. As categorias
iniciam desativadas e são compartilhadas entre os widgets da sessão. O observador
envia os avisos ao daemon de notificações pelo D-Bus, inclusive quando o popup
está fechado. Uma falha repetida da mesma regra só é notificada novamente após
uma mudança significativa, como uma aplicação parcial ou a recuperação.
Se o daemon estiver indisponível, a automação continua e o resultado permanece
visível na interface.

### Alterações externas durante uma automação

O observador verifica os valores já confirmados pelo polling do widget. Isso
evita uma segunda consulta periódica ao dongle. Antes de escrever numa troca
ou restauração de perfil, o backend também usa a leitura de estado que a operação
já executa. Se um ajuste sob controle da automação tiver mudado no fone ou no
EasyEffects, ela suspende a aplicação e deixa os valores atuais intactos.
Leituras indisponíveis, desconhecidas ou desatualizadas por uma desconexão não
são tratadas como ajustes manuais. Use **Retomar agora** em Automações para
voltar a aplicar regras depois de revisar os valores.

### Executável do N9Ctrl no modo automático

O caminho em **Configurações → Backend** é aplicado à observação de sessão
quando você clica em **Automações → Salvar observação**. A escolha fica
compartilhada entre instâncias do widget e é usada para aplicar, verificar e
restaurar perfis automáticos. O widget sinaliza quando o seu caminho difere
da seleção compartilhada. Se houver uma restauração pendente, suspenda a
automação, aguarde o término da restauração e salve a nova escolha. Caminhos
personalizados ficam na máquina e são excluídos de backups portáteis.

### Tempos específicos por regra

Em **Automações**, selecione uma regra e marque **Usar tempos próprios nesta
regra**. **Ativação** é quanto tempo a nova condição deve permanecer válida.
**Tolerância ao encerrar** mantém o perfil por um intervalo curto se a condição
deixar de valer. **Permanência mínima** limita a frequência de trocas
automáticas depois que a regra entra em vigor.

Uma regra de prioridade maior ainda precisa cumprir sua ativação e a
permanência mínima da regra atual. Ela pode passar à frente sem aguardar a
tolerância ao encerrar da regra atual. Uma regra sem tempos próprios herda os
valores da observação contínua. **Simular agora** mostra a correspondência
imediata, enquanto o observador usa os temporizadores para aplicar regras.

### Prévia de perfis por atalhos

Os perfis predefinidos são fornecidos em `package/contents/data/profiles.json`.
O catálogo entrega essa lista ao widget e o backend usa a mesma lista nos atalhos,
com precedência para perfis editados e salvos. A prévia usa o fluxo normal
de comparação do backend. O bloqueio do dispositivo é liberado antes que a
janela do KDialog seja aberta. Após aprovação, o backend volta a verificar
as diferenças, a versão do perfil e a identidade do executável antes de gravar.

### Contexto no painel

O usuário pode habilitar os indicadores de perfil, automação e microfone em
**Configurar widget → Geral**. O estado é atualizado no intervalo de atualização
do widget. O tooltip detalha a regra, o aplicativo e o preset do EasyEffects
quando disponíveis. O indicador de mudo acompanha a entrada padrão do Linux.
A consulta específica do microfone só ocorre quando seu indicador é habilitado.

A última aplicação manual confirmada fica disponível para as instâncias do
widget nesta sessão. Uma leitura que confirme divergência invalida esse perfil.
Quando houver perfil automático ativo e informação recente do observador, ele
tem precedência. Em painéis verticais, o nome do perfil fica no tooltip.

### Comparação A/B do EasyEffects

Em **Perfis** ou na seção **EasyEffects**, escolha **A · Processado** para usar
os efeitos carregados, ou **B · Bypass** para ignorá-los. O bypass global
abrange entrada e saída. O controle preserva presets, volume, roteamento e
ajustes internos do fone. Quando a automação está habilitada, uma mudança
manual bem encaminhada fixa o estado manual. Use **Retomar agora** em
Automações para voltar às regras.

O botão selecionado representa a última leitura confirmada. O widget consulta
somente o bypass enquanto a seção está visível. Se outra interface alterá-lo
entre a leitura e o clique, o widget atualiza o estado e pede nova seleção.
