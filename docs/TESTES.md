# Relatório de testes

## 19 de dezembro de 2026

| Ensaio | Resultado |
| --- | --- |
| N9Ctrl instalado | Leitura real de `status --json`, `battery`, `source` e `export` |
| Hardware | Bateria lida em 100%. Trocas ANC → Ambiente → Desativado → ANC confirmadas com estado JSON novo. Modo inicial ANC restaurado |
| Python + N9Ctrl simulado | 11 testes. Validação, todos os campos graváveis simulados, reconexão Hi-Res simulada, falha parcial, timeout, campos ausentes, JSON inválido, cache, bloqueio, restauração e arquivos de perfis |
| Qt Quick Test | 3 casos. Ajuda em português e inglês, seleção por teclado, indisponibilidade do controle e invariantes dos perfis |
| Pacote Plasma | Instalação, atualização e remoção via `kpackagetool6` em diretórios XDG isolados |
| Plasma Wayland | Abertura em `plasmawindowed` e consulta pelo helper instalado em XDG isolado |

O teste físico verifica a leitura de volta pelo protocolo. A comparação acústica e os demais campos físicos ainda precisam da validação manual abaixo.

## Desempenho observado

Medições pontuais no Fedora KDE 45, com o fone disponível. `n9ctrl status --json` levou 3,195 s de relógio, com 0,01 s em modo usuário e 0,03 s em modo kernel. `n9ctrl battery` levou 0,93 s e usou 7.508 KiB de RSS máximo. `n9ctrl export` levou 3,16 s e usou 8.008 KiB de RSS máximo.

Os padrões são 10 s com popup aberto, 40 s para a bateria fora do popup e 60 s como idade mínima para a próxima leitura completa em segundo plano. O teste de bloqueio confirmou exclusão entre helper concorrente e sessão ocupada. A medição prolongada de CPU e memória do Plasma, incluindo várias instâncias no painel, continua pendente.

## Checklist manual com hardware

Antes de alterar um campo, faça backup e anote o valor inicial. Após cada alteração, confira a nova leitura, verifique o efeito físico e restaure o valor original. Para os testes de fonte e Hi-Res, confirme a interrupção de áudio no diálogo antes de prosseguir.

- [x] Consultar bateria, fonte USB, status completo e exportação.
- [x] Alternar os três modos de ruído e restaurar o modo inicial.
- [ ] Verificar intensidades ANC e ambiente, ANC adaptativo, compensação e direção do balanço.
- [ ] Verificar níveis ANC enquanto o adaptativo está ativo.
- [ ] Validar Hi-Res e reconexão, áudio espacial, EQ dinâmico e proteção auditiva.
- [ ] Validar perfil interno, otimizador de volume e efeitos de voz recebida e enviada.
- [ ] Conferir leitura de ganho do microfone e abertura das configurações de áudio do KDE.
- [ ] Avaliar experimentalmente otimizador de conversas e Smart Talk nas fontes disponíveis.
- [ ] Verificar avisos por voz, tempo de desligamento e preservação do tempo quando desativado.
- [ ] Trocar a fonte com confirmação, observar a desconexão e retornar ao dongle.
- [ ] Testar perfil com os dois níveis de ruído, reinicialização, alteração externa e recuperação de uma restauração parcial.
- [ ] Testar painel horizontal e vertical, temas claro e escuro, escala fracionária, traduções e teclado.
- [ ] Testar entrega e histerese de notificações com limiares configuráveis.

## Período do grafo no AKG físico

No Fedora 45, um stream de silêncio alimentou o EasyEffects e o AKG
durante cinco amostras do `pw-top`. Três amostras mostram a saída
AKG rodando como driver com período de 2.048 quadros a 48 kHz,
cerca de 42,7 ms por ciclo. Os nós observados apresentaram contador
`ERR` zero nessas amostras. O EasyEffects da sessão não reportou
presets ativos nesse ensaio.

O período do grafo é uma medida de agendamento, conforme
[a documentação de pw-top](https://docs.pipewire.org/page_man_pw-top_1.html).
A latência total, a comparação com presets ativos e o desempenho durante
jogos e chamadas continuam por medir.

## Diagnóstico sob demanda

**Diagnóstico → Medir período e erros** captura cinco leituras de pw-top,
restringe o relatório ao AKG e ao EasyEffects e descarta nós que mudaram
de identidade durante a medição. O contador ERR reúne erros e XRuns.
O tempo de processamento é o maior valor observado em um nó. Para grupos
de etapas, o relatório mostra o maior valor de uma etapa. Esses valores
não são a latência total nem o uso de CPU do processo.

Com um stream silencioso a 48 kHz, o AKG físico ficou em 42,67 ms por
período nas quatro leituras ativas, com variação ERR zero. Em sessão
isolada com fonte e saída sintéticas, Gaming Competitive e Cinema
Noturno foram carregados e medidos com o mesmo tipo de stream. Foram
observadas três e quatro etapas de saída, respectivamente. O maior
tempo de processamento de uma etapa foi 116,8 µs e 91,1 µs nesses
ensaios, ambos com variação ERR zero. Amostras curtas de silêncio não
estabelecem uma comparação de desempenho sob carga.

## Evento MPRIS no observador

O Playerctl 2.4.1 do Fedora foi executado em um barramento D-Bus
isolado com um serviço MPRIS de teste. O observador sugeriu o perfil
Música ao receber `Playing` e retirou a sugestão após `Paused`.
O ensaio usou a integração real do Playerctl e o modo de simulação;
a origem dos eventos era sintética.

### Foco e tela cheia no Wayland

Fedora 45, Plasma e KWin 6.8.4. A execução do adaptador com o KWin da
sessão detectou uma janela do Brave em foco e outra do Konsole em tela cheia.
Ao encerrar o Konsole, o sinal deixou de corresponder. O teste unitário cobre
a combinação de tela cheia com reprodução e a rejeição de identificadores inválidos.
O teste de sessão não aplicou perfis e não fez escritas no dispositivo.

### Contexto de streaming

Os testes usam eventos de abas simulados para conferir a seleção pelo serviço,
a exclusão de abas anônimas ou silenciadas e o encerramento do canal ao parar.
O teste de integração executa o host Python real, envia quadros Native Messaging
por stdin e confere a regra, a expiração e a limpeza. O teste ao vivo no Brave Origin 159.1.101.63, em modo headless com um perfil
temporário, carregou a extensão e o host reais. O áudio de uma página HTTP local,
autorizada apenas na cópia de teste da extensão, acionou a regra Cinema.
Ao parar o áudio ou fechar a aba, o sinal foi removido. Nenhum perfil foi aplicado
ao fone.

```bash
/usr/bin/python3 tests/integration/browser_origin.py
```

O teste usa `/opt/brave.com/brave-origin/brave` por padrão. Informe o caminho do
binário como argumento se a instalação usar outro diretório. Mantenha o fone em
volume confortável, pois a página reproduz um tom breve. A validação com serviços
comerciais e com o perfil gráfico normal ainda está pendente.

### Suspensão até fechar um aplicativo

Fedora 45, Plasma e KWin 6.8.4. Em uma sessão Wayland, um observador isolado
detectou duas janelas do Konsole. Fechar a primeira manteve a pausa, e fechar
a segunda permitiu retomar as regras após a confirmação. O teste não aplicou
perfis. Os testes automatizados cobrem a validação de sinais recentes e a
preservação de uma pausa posterior quando a solicitação de retomada está obsoleta.

### Editor de automações

O Qt Quick Test exercita a nova tentativa após uma falha de gravação, a
exclusão rejeitada, o conflito causado por uma lista atualizada, a reordenação
de perfis e a preservação da digitação durante as respostas do observador.
A suíte passou no Fedora 45 com Qt 6.12.1 em Wayland e offscreen, sem
avisos de ciclo de altura no editor.

### Notificações de automação

Um daemon de teste no barramento isolado recebeu a chamada real de notificação
com o nome do aplicativo, ícone, título e corpo esperados. Os testes unitários
cobrem adesão explícita, tentativas repetidas, aplicação parcial e restauração.
Nenhum perfil do AKG foi alterado nesses ensaios.

### Mudanças externas com automação ativa

O teste de integração executa o N9Ctrl simulado como processo separado para
alterar o modo de ruído sem usar o widget. Confere que o estado em cache só
provoca a suspensão após uma leitura confirmada, que o verificador não faz uma
consulta adicional e que a restauração não sobrescreve o valor externo.
Também foi testado o mesmo bloqueio ao restaurar um preset do EasyEffects
alterado externamente, usando um adaptador simulado. Os testes não gravam no
fone físico.

### Executável do N9Ctrl na automação

O teste salva um executável simulado e aplica e restaura um perfil por meio
de solicitações sem caminho. Uma segunda instância com caminho diferente
recebe aviso e a troca é rejeitada enquanto houver ajustes a restaurar.
Com o caminho indisponível salvo, a aplicação retorna erro em vez de usar
outro executável. O teste de backup confere a exclusão do caminho na
exportação e a remoção de caminhos recebidos por importação.

### Temporização por regra

Testes com relógio controlado cobrem o tempo de entrada, a permanência mínima,
a tolerância ao encerrar, prioridades, regras com nomes iguais e o retorno
durante uma pausa breve. Os testes Qt Quick verificam salvar tempos próprios e
voltar aos padrões no editor. As suítes passaram em Wayland e offscreen.
Os cenários são simulados e não alteram configurações do AKG físico.

### Ações de desktop

`dbus-run-session -- /usr/bin/python3 tests/integration/desktop_shortcuts.py`
valida a entrada instalada, consulta a bateria e dispara a ação de modo de
ruído via GIO. O teste usa um diretório com espaços, confirma o modo ambiente
no N9Ctrl simulado e evita mudanças nas teclas do KDE e no fone físico.
Os testes de integração também conferem o mudo unidirecional e o bypass
com adaptadores simulados. A captura de uma combinação física no KGlobalAccel
permanece pendente.

### Confirmação de perfis por atalho

Os testes verificam que o cancelamento não aplica a prévia, alterações
simultâneas do perfil ou do fone invalidam uma confirmação antiga e a
aplicação confirmada usa o perfil salvo. Os testes também cobrem alterações
de Hi-Res e de proteção auditiva bloqueadas para atalhos. O diálogo é
simulado nesses ensaios e o fone físico não é alterado.

### Indicadores do painel

O teste Qt Quick verifica os indicadores opcionais e o layout horizontal e
vertical. Os testes Python confirmam a expiração do estado do observador,
a prioridade do perfil automático e a invalidação do perfil manual após
uma alteração externa. A leitura do microfone foi simulada e conferida
apenas quando a opção estava habilitada.

### Comparação A/B

No Fedora 45 com EasyEffects 8.2.8, o teste em PipeWire e D-Bus isolados
carregou os presets Gaming Competitive na saída e Meeting Direto na entrada.
O teste alternou o bypass, recusou uma solicitação baseada no estado anterior,
restaurou o bypass inicial e confirmou que os dois presets continuaram carregados.

```bash
dbus-run-session -- /usr/bin/python3 tests/integration/easyeffects_comparison.py
```

O ensaio verifica protocolo e estado, sem reproduzir áudio no fone físico.
O Qt Quick Test verifica que o destaque acompanha a resposta confirmada
e que os botões ficam indisponíveis em demonstração.

### Presets individuais

O ensaio isolado do EasyEffects 8.2.8 importou uma cópia do preset Cinema,
exportou o JSON e confirmou o carregamento da cópia na saída. A suíte cobre
conflitos de nome, direção incorreta e preservação do preset ativo na importação.
O teste usa a sessão PipeWire isolada descrita na seção de comparação A/B.

Os testes da biblioteca verificam persistência dos favoritos, preservação
da seleção após reordenação, proteção contra nomes em conflito e cópia
preservando os arquivos originais. O ensaio isolado carrega o JSON duplicado
no EasyEffects antes de confirmar o ciclo de bypass.

O teste do ganho confere a alteração no JSON e a rejeição de uma prévia
obsoleta. O EasyEffects 8.2.8 isolado confirma o carregamento da cópia.
A consulta do ganho ao vivo pelo servidor local não respondeu nessa versão,
então o teste não infere o ganho efetivo do processamento.

A edição de bandas verifica a atenuação nos dois canais, a preservação da
frequência, Q e ganho de entrada e a rejeição de uma banda indisponível.
O teste de integração carrega a cópia editada no EasyEffects isolado.

A suíte verifica a gravação da frequência e do Q nos dois canais e rejeita
frequências fora da faixa. O servidor isolado do EasyEffects confirmou o
carregamento da cópia que inclui os dois ajustes.

O teste do compressor verifica que limiar e taxa são gravados em uma cópia,
que ataque e compensação de ganho são preservados e que uma prévia antiga
é rejeitada. O EasyEffects isolado confirmou o carregamento de uma variante
do Cinema Noturno com os ajustes.

A variante de microfone com detecção de voz foi carregada no EasyEffects
8.2.8 isolado. A suíte confere os valores escritos e o ganho preservado.
A comparação da qualidade da voz com captação real segue pendente.

A suíte verifica a edição parcial dos tempos, a preservação dos outros
campos e a rejeição de ataque acima do limite. O EasyEffects isolado
confirmou o carregamento de uma variante do Cinema Noturno com ataque
e recuperação modificados.

### Escuta no AKG N9 Hybrid — tempos do Cinema Noturno

Dois trechos de 9,71 s foram renderizados no EasyEffects 8.2.8 com
PipeWire isolado. A mesma fala sintética com um impacto breve foi
processada com a equalização, o limiar e a taxa do Cinema Noturno.
Variaram ataque e recuperação, comparando 15/180 ms e 10/200 ms.
Os dois arquivos mediram −25,1 LUFS integrados. A reprodução chegou
ao AKG pela sessão do usuário, com ANC e Hi-Res ativos.

Na primeira rodada, 10/200 ms pareceu um pouco mais alto. Na segunda,
a ordem foi invertida e essa versão foi reproduzida 0,7 dB abaixo da
outra. O ouvinte relatou volumes parecidos e nenhuma diferença de
clareza. Esse ensaio com um ouvinte e um trecho não mostrou vantagem
de clareza para a variante. O preset distribuído manteve 15/180 ms.

### Microfone físico pelo EasyEffects

Fedora 45, PipeWire 1.6.12, WirePlumber 0.5.19, EasyEffects 8.2.8 e
N9Ctrl no commit `a0d834309af645f5f84883ead9b12beff941268a`.
O microfone padrão foi alterado temporariamente do Ryzen para o AKG.
Uma captura explícita na fonte virtual do EasyEffects, descartada em
`/dev/null`, confirmou links ativos do microfone físico até o EasyEffects
e do EasyEffects até o aplicativo. A entrada padrão anterior foi
restaurada e verificada. O ensaio confirma o caminho de captação.

### Reconexão física do dongle

Dois ciclos manuais de retirada e recolocação foram observados no Fedora 45.
O HID voltou acessível sem privilégios administrativos, e o gerenciador
confirmou bateria de 90% e modo ANC com entrada e saída reaparecidas no
PipeWire. Entre detectar o HID acessível e confirmar esses resultados,
foram medidos 3,26 s e 2,76 s, incluindo leitura e espera do verificador.
Um stream silencioso confirmou a rota de reprodução EasyEffects → AKG após
a reconexão. As consultas ao N9Ctrl terminaram depois da volta do dongle
nos dois ciclos, portanto não foi observado o estado desconectado no popup.

### Desconexão visível no painel

O usuário confirmou que o indicador de bateria desapareceu durante a retirada
e reapareceu sozinho após a reconexão.
Na versão 0.2.21, o cache do widget declarou dongle ausente cerca de 21 s após
a retirada e só voltou a conectado cerca de 42 s após a recolocação.
A versão 0.2.22 passa a procurar a volta do dongle em até 10 s entre
consultas quando o USB está ausente e libera a leitura assim que o HID
volta a estar acessível. Depois da correção, o backend físico recuperou
a bateria em uma consulta normal com um cache isolado que simulava
120 s de espera. O tempo do painel após a instalação ainda precisa de
uma nova retirada com a interface atualizada carregada.
