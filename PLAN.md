# Plano

- [x] Verificar ambiente, versão do binário, fontes de integração e amostra JSON real.
- [x] Criar pacote Plasma 6, catálogo bilíngue, popup e representação de painel.
- [x] Implementar helper, serialização, cache, leitura, escrita e demonstração.
- [x] Implementar controles e ajuda dos ajustes listados no catálogo.
- [x] Implementar perfis, editor, prévia, backup e relatório por campo.
- [x] Adicionar configurações do widget, menus, notificações e diagnóstico.
- [x] Executar testes Python e Qt Quick Test, abrir em janela Wayland e verificar pacote em XDG isolado.
- [x] Verificar leitura e os três modos de ruído no hardware e restaurar o modo inicial.
- [ ] Validar outros ajustes físicos, alertas nativos e instalação no painel em ambas as orientações.
- [ ] Realizar medições prolongadas de desempenho e concluir a matriz de temas, escala e acessibilidade.
- [ ] Avaliar serviço D-Bus, atalhos globais por ação e distribuição RPM/KDE Store.

## Adaptive Audio Manager

- [x] Auditar instalação, código do widget, scripts KDE, backup e estado do áudio.
- [x] Integrar leitura WirePlumber, volume, mute e dispositivos padrão via wpctl.
- [x] Integrar servidor local EasyEffects, consulta de presets e bypass e solicitação de carregamento.
- [x] Expandir o instalador existente para dependências Fedora e bootstrap do N9Ctrl.
- [ ] Validar restauração em Fedora limpo, permissões udev e comportamento após reconexão.
- [ ] Importar filtros licenciados a partir das medições com ANC e ANC com Studio e validar os presets instalados.
- [ ] Integrar perfis combinados, automações, editor de regras e diagnóstico expandido.
- [ ] Validar roteamento por aplicativo, carregamento no EasyEffects nativo e Flatpak, latência e os cenários físicos.

O Fedora 45 usa Plasma 6.8.4, PipeWire 1.6.12, WirePlumber 0.5.19 e EasyEffects 8.2.8.
O N9Ctrl está em /usr/local/bin. O instalador dos dotfiles usa setup-common.sh.
A configuração KDE está nos scripts install-plasma-desktop-layout.sh e
configure-kde-system-preferences.sh. Presets antigos do EasyEffects existem no
perfil do usuário e não servem como medição rastreável. O servidor Qt 8.2.8
responde a comandos terminados em nova linha. O suporte Flatpak depende da
exposição do socket e ainda requer validação.

Fontes para equalização: https://fluideq.com/headphones/akg/n9-hybrid,
https://kuulokenurkka.com/en/akg-n9-hybrid/ e https://github.com/jaakkopasanen/AutoEq.
Não há validação física de filtros novos nesta etapa.

### Continuação da equalização

- [x] Fixar a origem das duas correções AutoEq com ANC e ANC + Studio.
- [x] Gerar presets EasyEffects, preservar o headroom e integrar ao instalador.
- [x] Exigir indicação da condição pelo usuário antes de carregar a correção.
- [x] Confirmar carregamento e leitura do nome das duas correções no EasyEffects 8.2.8 com PipeWire e D-Bus isolados.
- [ ] Avaliar roteamento até o AKG físico e medir latência e margem real de pico.
- [ ] Criar variantes de atividade e integrar os perfis combinados.

### Perfis combinados manuais

- [x] Associar presets de entrada, saída e bypass global aos perfis personalizados e à exportação existente.
- [x] Validar os presets antes de escrever no fone, comparar a prévia na confirmação e relatar falhas parciais.
- [x] Adicionar Original, Balanced AutoEq e Música AutoEq. Os perfis predefinidos preservam Hi-Res.
- [ ] Validar de ponta a ponta com o fone físico e o EasyEffects carregado na sessão.
- [ ] Completar variantes por atividade, volumes por aplicativo e automação.

### Variantes por atividade

- [x] Gerar variantes de jogos, cinema normal e noturno, música e reuniões sobre AutoEq ANC.
- [x] Adicionar alternativas de entrada RNNoise e direta e perfis de estudo e economia.
- [x] Confirmar carregamento dos 11 presets de saída e dois de entrada no EasyEffects 8.2.8 isolado.
- [ ] Medir desempenho, latência e picos com o AKG físico.
- [ ] Integrar detecção de atividade, regras e suspensão automática.

### Detecção de contexto em simulação

- [x] Ler streams ativos do PipeWire e estado Playing via Playerctl quando instalado.
- [x] Priorizar regras locais por captura, reprodução ou MPRIS e exibir os sinais utilizados.
- [x] Editar, persistir e excluir regras pela seção Automações.
- [ ] Implementar observação por eventos, prazos de estabilização, suspensão e aplicação automática.
- [x] Incorporar foco e tela cheia do KWin com adesão explícita.
- [x] Incorporar sinal opcional de abas audíveis para seis serviços, via Native Messaging.
- [ ] Validar MPRIS ao vivo com Playerctl e testar atividades simultâneas com aplicativos reais.

A simulação é sob demanda. O motor considera apenas identificadores de aplicativo,
tipo de stream, estado ativo e prioridade. A existência de um launcher ou de uma
janela de navegador não classifica uma atividade. O resultado do PipeWire
não é gravado, e os nomes e metadados de conteúdo ficam fora do relatório.
Os empates seguem a ordem das regras. A classificação de mpv e VLC como vídeo
é uma regra de exemplo ajustável, pois a identidade do player não prova o tipo do conteúdo.

Referências: https://docs.pipewire.org/page_man_pw-dump_1.html e
https://github.com/altdesktop/playerctl.

### Observação contínua em simulação

- [x] Observar eventos do PipeWire e acompanhar o estado do Playerctl quando instalado.
- [x] Compartilhar um observador por sessão, ativado por preferência explícita.
- [x] Consolidar eventos e exibir candidato e sugestão estabilizada com tempos configuráveis.
- [x] Suspender por 15, 30 ou 60 minutos, ou até o próximo login.
- [x] Validar exclusão de instâncias concorrentes e suspensão no Fedora.
- [ ] Testar eventos MPRIS em tempo real com Playerctl instalado.
- [ ] Integrar aplicação automática autorizada, estado de retorno e controle manual prioritário.

O observador permanece em simulação. Ele acompanha eventos e mantém um
estado temporário da sugestão. O painel consulta esse estado quando a página
está visível. Não há histórico permanente de atividades. Após o login, o
widget inicia novamente o observador somente se a opção estiver habilitada.

### Aplicação automática inicial

- [x] Aplicar ajustes seguros do fone somente após habilitação global e autorização por regra.
- [x] Registrar valores anteriores, restaurar na transição e preservar a proteção auditiva.
- [x] Priorizar ação manual e permitir fixar o estado atual até retomar.
- [x] Validar transição, restauração, bloqueio de ajustes perigosos e intervenção manual com N9Ctrl simulado.
- [ ] Autorizar e restaurar presets do EasyEffects automaticamente com verificação do estado anterior.
- [ ] Verificar aplicação por eventos com MPRIS e o fone físico.

A autorização salva uma cópia dos campos permitidos e não acompanha edições
posteriores do perfil. Uma escrita manual pelo plasmoide fixa o estado
resultante e encerra a responsabilidade da regra pelos valores anteriores.
Se o fone mudar externamente, o observador sinaliza o conflito e preserva
a leitura atual. A recuperação conserva somente ajustes ainda atribuíveis
à ação automática. Hi-Res, fonte, volume, mudo, efeitos experimentais e
EasyEffects ficam fora desta etapa da aplicação automática.

### EasyEffects nas regras autorizadas

- [x] Autorizar separadamente presets e bypass global por regra.
- [x] Verificar se os presets iniciais estão disponíveis para restauração antes de alterar o fone ou os efeitos.
- [x] Preservar um ajuste externo e fixar o controle manual quando o EasyEffects diverge do estado automático.
- [x] Confirmar em EasyEffects real isolado a troca de entrada direta para RNNoise, a restauração e a intervenção externa.
- [ ] Verificar transições combinadas no AKG físico e com aplicativos MPRIS reais.
- [ ] Ampliar roteamento e volume por aplicativo e validar o provisionamento após instalação limpa.

Uma regra que troca um preset exige que haja um preset anterior selecionado e
disponível. Uma correção AutoEq já ativa como ponto de partida pode impedir a troca
automática de saída quando sua condição interna não pode ser restaurada com
segurança. A regra salva a condição AutoEq confirmada pelo usuário. O verificador
do EasyEffects consulta o estado em intervalos de 15 segundos enquanto existe um
perfil em vigor, pois o socket de controle não oferece notificações de mudanças.

### Volume e roteamento por aplicativo

- [x] Listar streams de reprodução do servidor local PipeWire/PulseAudio.
- [x] Ajustar volume e mudo por stream e encaminhar para saídas físicas ou para o EasyEffects.
- [x] Restaurar a saída anterior enquanto o stream existe e o destino continua disponível.
- [x] Confirmar volume, mudo, mudança e restauração em PipeWire/PulseAudio isolado.
- [ ] Validar o roteamento até o AKG físico, monitorar eventos de streams na interface e testar reconexões.
- [ ] Avaliar roteamento de captura por aplicativo sem alterar o microfone padrão.

A restauração pertence ao stream atual. O identificador combina a geração
do servidor e o serial confirmado do stream. Mudanças de rota feitas por
outro aplicativo são preservadas. Streams auxiliares do EasyEffects e
destinos virtuais genéricos ficam fora da seleção para evitar loops.

### Captura por aplicativo e atualização por eventos

- [x] Separar reprodução e captura na seção Aplicativos.
- [x] Ajustar ganho e mudo por stream de captura e encaminhá-lo para um microfone físico ou para a entrada virtual do EasyEffects.
- [x] Restaurar a fonte anterior sem alterar o microfone padrão e excluir monitores de saída da seleção.
- [x] Observar eventos de reprodução e captura enquanto a seção está aberta, adiando a atualização durante a interação com os controles.
- [x] Validar ganho, mudo, roteamento, restauração e evento de captura com fontes sintéticas em um servidor PipeWire isolado.
- [ ] Validar aplicativos que capturam no AKG físico, roteamento completo pelo EasyEffects e reconexões.
- [ ] Validar o provisionamento e a restauração após instalação limpa.

A assinatura usa eventos locais do PipeWire-Pulse. Ela ignora mudanças de
clientes e observa somente os streams e dispositivos da aba selecionada.
As rotas são operáveis enquanto o servidor e o stream mantêm sua identidade.

### Diagnóstico de caminho físico

- [x] Identificar os nós físicos do N9 Hybrid pelo VID/PID do dispositivo PipeWire e consultar acesso hidraw.
- [x] Distinguir links conectados de links ativos, reprodução direta e reprodução processada pelo EasyEffects.
- [x] Expor diagnóstico legível e exportação JSON sem nomes de aplicativos, mídias, caminhos, IDs ou dados de usuário.
- [x] Confirmar no Fedora 45 que um stream silencioso chegou ao AKG físico via EasyEffects sem alterar a saída padrão.
- [x] Confirmar que o diagnóstico detecta outra fonte alimentando o EasyEffects na configuração atual.
- [ ] Validar captação do microfone AKG pelo EasyEffects com autorização e medir latência e XRuns.
- [ ] Testar reconexão física e restauração em Fedora limpo.

O ensaio prova os links ativos do PipeWire e a acessibilidade do dongle.
Como foi usado um sinal silencioso, não mede qualidade sonora ou latência.
O servidor local do EasyEffects respondeu com bypass desligado e sem nomes
de presets carregados. O grafo não comprova equalização ativa.

### Restauração portátil do ambiente

- [x] Exportar e revisar um backup versionado de perfis, regras, preferências e presets portáteis.
- [x] Restaurar somente arquivos ausentes, com verificação da prévia e escrita exclusiva.
- [x] Integrar restauração opcional no instalador por `AKG_N9_AUDIO_BACKUP`, antes de instalar os presets fornecidos.
- [x] Testar restauração, instalação e remoção de duplicidade com XDG isolado e reinstalação.
- [x] Desativar a seleção padrão do instalador legado e remover mudanças automáticas de volume e mudo dele.
- [ ] Repetir o provisionamento integral de RPMs, udev e sessão em uma VM Fedora limpa.
- [ ] Validar reconexão física, latência e o microfone do N9 no EasyEffects.

### Empacotamento e provisionamento Fedora

- [x] Montar bundle que instala o plasmoide, helper e presets da mesma versão.
- [x] Adicionar verificação de versão da tag e testes Python ao workflow.
- [x] Validar sintaxe da regra udev e localizar exatamente a interface AKG física para atualizar.
- [x] Medir o período do grafo PipeWire no AKG com um stream silencioso e registrar o contador de erros observado.
- [ ] Validar inicialização em sessão gráfica limpa com o dongle físico.
- [ ] Medir latência total com presets ativos e sob carga.

### Verificação em Fedora limpo

- [x] Instalar Plasma, RPMs de áudio e N9Ctrl a partir de um contêiner Fedora 45 novo.
- [x] Verificar sintaxe da regra udev instalada e exercício de instalação, reparo e remoção.
- [x] Restaurar um backup sintético, preservar um preset editado e verificar criação e remoção da entrada de início do EasyEffects.
- [x] Publicar a versão 0.2.0 com os dois arquivos da release e verificar o bundle baixado.
- [ ] Validar um login gráfico novo, inicialização efetiva do EasyEffects, aplicação de udev e reconexão física após formatar.

O contêiner roda sem o dongle e sem uma sessão gráfica do usuário. Nele
foram verificados resolução de RPMs, compilação do backend, instalação do
widget, arquivos de restauração e configuração de início de sessão.
O teste reproduzível está em `tests/test-akg-fedora-provision.py` nos dotfiles.

### Amostragem de desempenho e MPRIS

- [x] Expor período do grafo, tempo máximo de processamento e variação do contador ERR no diagnóstico.
- [x] Descartar nós que mudaram de identidade durante o ensaio e ignorar o quantum sugerido por seguidores.
- [x] Medir o caminho físico do AKG com sinal silencioso e comparar duas variantes em uma sessão EasyEffects isolada.
- [x] Verificar estado Playing e transição para Paused com Playerctl 2.4.1 dos RPMs Fedora em D-Bus isolado.
- [ ] Validar detecção com aplicativos reais e medir latência de ponta a ponta com o hardware.

O teste MPRIS usou um serviço de reprodução simulado e o Playerctl real.
A amostragem de desempenho é acionada sob demanda. O relatório exporta
apenas rótulos de componentes e números. O valor de ERR reúne erros e
XRuns. Nenhum fluxo de áudio é gravado pelo diagnóstico.

### Histórico local

- [x] Registrar aplicações, restaurações, falhas e controle manual quando o usuário habilitar o histórico.
- [x] Exibir filtros, paginação, retenção e opção de apagar.
- [x] Desabilitar o registro ao restaurar um backup em outra instalação.
- [ ] Verificar o histórico de uma sessão real com transições combinadas e o AKG físico.

O histórico não integra o backup portátil e permanece desligado por padrão.
Só regras efetivamente avaliadas para aplicação podem registrar o identificador
do aplicativo. O arquivo não reúne mídia, áudio capturado ou títulos.

### Condições combinadas

- [x] Combinar dois sinais locais com E ou OU mantendo regras previamente gravadas.
- [x] Restringir regras por horário local e bateria recente, inclusive regras só de limite.
- [x] Exibir as evidências do resultado de simulação.
- [x] Integrar foco e tela cheia do KWin com teste em uma sessão Wayland real.
- [x] Identificar seis serviços pelo domínio de abas audíveis, com regras opt-in.
- [x] Validar o fluxo completo do Native Messaging no Brave Origin com áudio local e perfil isolado.
- [ ] Validar serviços autenticados e ampliar cobertura de reuniões web.
- [x] Adicionar condição de janela aberta e suspensão até fechar a última janela do aplicativo no Wayland.

Horários que atravessam a meia-noite são aceitos. O horário final é
exclusivo. Sem uma leitura recente do AKG, o limite de bateria não
corresponde. A aprovação por regra continua obrigatória para executar ações.

### Confiabilidade do editor de automações

- [x] Preservar rascunho e seleção após erro ao salvar ou excluir.
- [x] Impedir gravação por índice quando outra instância atualiza a lista.
- [x] Preservar foco, texto e seletor de aplicativos quando o observador atualiza o estado.
- [x] Usar o identificador do perfil para manter a seleção após reordenação.
- [x] Testar o editor no Qt Quick Test em Wayland e offscreen.

### Notificações de automação

- [x] Notificar separadamente aplicação, restauração e falhas, com adesão explícita.
- [x] Distinguir aplicação parcial e mostrar ajustes confirmados, com falha e pendentes.
- [x] Evitar notificações duplicadas durante tentativas de recuperação ou uso de vários widgets.
- [x] Validar a chamada de notificação em um barramento D-Bus de teste.
- [ ] Validar o comportamento das notificações em uma sessão real com perfis e o AKG físico.

### Prioridade para alterações externas

- [x] Detectar divergência nos valores confirmados do fone sem aumentar a frequência de consultas.
- [x] Suspender antes de escrever ao detectar mudança externa numa transição ou restauração.
- [x] Validar controle manual, reconexão simulada e preservação do valor com N9Ctrl simulado.
- [ ] Validar a tomada de controle usando o botão físico do fone com um perfil ativo.

### Seleção do backend na automação

- [x] Compartilhar uma seleção explícita do executável com o observador de sessão.
- [x] Usar a mesma seleção na aplicação, verificação e restauração de regras.
- [x] Bloquear trocas enquanto houver uma restauração pendente e preservar portabilidade do backup.
- [x] Testar a seleção com um executável N9Ctrl simulado e um caminho indisponível.

### Tempos por regra de automação

- [x] Permitir que cada regra use tempos próprios ou herde os padrões da observação.
- [x] Validar permanência mínima, tolerância a pausas e precedência de regras com prioridades diferentes.
- [x] Testar gravação e remoção das configurações na interface em Wayland e fora da tela.

### Atalhos globais no KDE

- [x] Instalar ações nativas de bateria, modos de ruído, microfone, bypass e aplicação automática.
- [x] Abrir a configuração de atalhos pelo menu do widget e deixar as teclas sob controle do usuário.
- [x] Validar a entrada de desktop e executar uma ação usando um N9Ctrl simulado em um caminho com espaços.
- [x] Apresentar prévia e confirmação para os atalhos de Jogos competitivos, Cinema, Reunião e Estudos.
- [ ] Verificar acionamento por uma combinação gravada no KGlobalAccel.

### Indicadores no painel do Plasma

- [x] Mostrar opcionalmente o perfil confirmado, o estado da automação e o mudo do microfone padrão.
- [x] Sincronizar perfil manual entre instâncias e ignorar estados de automação expirados.
- [x] Adaptar a representação compacta para painéis horizontais e verticais.
- [x] Validar comportamento do indicador em Qt Quick Test com Wayland e offscreen.

### Comparação A/B

- [x] Alternar entre processamento e bypass pelo editor de perfis ou pela seção EasyEffects.
- [x] Confirmar o estado no servidor e recusar alterações baseadas em uma leitura obsoleta.
- [x] Verificar ida e volta no EasyEffects real com dois presets carregados e PipeWire isolado.
- [ ] Realizar uma comparação auditiva com o AKG, usando o mesmo conteúdo e volume.

### Biblioteca de presets

- [x] Listar presets instalados e importar ou exportar JSON individual por entrada e saída.
- [x] Rejeitar incompatibilidades e preservar arquivos existentes e o preset ativo.
- [x] Validar importação, exportação e carregamento em uma instância isolada do EasyEffects.
- [x] Favoritar e duplicar presets, preservando a condição acústica dos presets AutoEq identificados.
- [ ] Adicionar edição dos parâmetros de efeitos.

- [x] Editar a atenuação do ganho de entrada do equalizador em uma cópia revisável.
- [x] Atenuar o ganho de bandas Bell estéreo sem mudar os demais parâmetros.
- [x] Editar frequência central e Q de bandas Bell estéreo.
- [ ] Ampliar a edição para outros filtros e efeitos.

- [x] Editar limiar e taxa em presets com um compressor.
- [ ] Ampliar a edição para outros parâmetros do compressor e do RNNoise.

- [x] Editar a detecção de voz do RNNoise em presets de entrada, mantendo o ganho e o modelo.

- [x] Editar ataque e recuperação do compressor preservando os ajustes que o usuário não selecionou.

- [x] Comparar os tempos do Cinema Noturno por escuta no AKG físico e registrar o resultado.

- [x] Confirmar captação do microfone físico pelo EasyEffects e restaurar a entrada padrão.

- [x] Validar retorno do acesso HID, do estado do fone e da reprodução pelo EasyEffects em dois ciclos de reconexão física.
- [ ] Confirmar a apresentação do estado desconectado durante uma retirada prolongada.

- [x] Confirmar que a bateria some do painel enquanto o dongle está fora.
- [x] Reduzir o atraso observado na recuperação e testar a leitura imediata com o HID físico disponível.
- [ ] Repetir a reconexão no painel carregado com a nova versão para medir a recuperação visual.
