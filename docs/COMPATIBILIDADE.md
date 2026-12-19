# Compatibilidade e limitações

| Item | Evidência |
| --- | --- |
| Fedora KDE 45, Plasma 6.8.4, Qt 6.12.1, Wayland | Ambiente utilizado para empacotamento, instalação e abertura em janela |
| N9Ctrl instalado | `/usr/local/bin/n9ctrl`, módulo Go `v0.0.0-20261203195920-a0d834309af6` |
| Código correspondente | FosioDev `a0d834309af645f5f84883ead9b12beff941268a` |
| SHA-256 do binário | `5f362693c38628180ee961fd9184e1c51b0bf260ca4f86b2dcbb9df9acfbd44a` |
| Projeto original consultado | johnsigma `0baea4ecc604d008504aef08b8f5056c3cc8af70` |
| USB | Dongle `0ecb:20d9`, bateria, fonte USB e modos de ruído lidos no hardware |
| Outros firmwares e distribuições | Ainda sem validação |

## Divergências observadas

- O documento do protocolo classifica a fonte como somente leitura. O código e a ajuda da CLI instalada expõem `source [bt|dongle|aux]`. A fonte USB foi lida no fone. A escrita exige confirmação e verificação da ajuda da CLI, e a troca efetiva continua pendente de teste físico.
- O JSON de status tem `mode` e `battery` no objeto principal. Os demais ajustes ficam em `settings`. Os pares usam `level`, `type`, `latency` ou `min`. O estado de `auto_off.on` observado é booleano. Os outros pares observados usam números inteiros para `on`.
- A unidade do Smart Talk continua incerta. O editor usa os valores da TUI e o dongle exige liberação explícita.
- A TUI indica 84 à esquerda e 116 à direita no balanço. A direção acústica aguarda confirmação física.
- O fone reportou Hi-Res e áudio espacial ativos no mesmo instantâneo. A eficácia simultânea permanece desconhecida. O widget preserva a leitura e restringe o uso simultâneo pela interface padrão.
- O valor zero do timer é aceito pela CLI. Seu efeito no aparelho permanece incerto. O campo personalizado de uso normal começa em um minuto.
- A informação de carga em andamento está ausente no JSON observado. O ícone de bateria apresenta nível e alerta.

## Cobertura atual

Os atalhos de navegação do Qt estão disponíveis no popup. O Plasma oferece o atalho nativo de ativação do widget. Atalhos globais por ação, histórico de bateria, automações, integração PipeWire, RPM e distribuição pelo KDE Store estão pendentes. A sincronização de estado usa cache compartilhado, e a indicação de perfil aplicado pertence à instância que o aplicou. O aplicativo ainda precisa de uma rodada completa de validação em painel horizontal e vertical, nos dois temas e com escala fracionária.

## Referências

- [N9Ctrl para Linux](https://github.com/FosioDev/n9ctrl)
- [Referência da CLI](https://github.com/FosioDev/n9ctrl/blob/main/docs/CLI.md)
- [Notas do protocolo](https://github.com/FosioDev/n9ctrl/blob/main/docs/PROTOCOL.md)
- [Projeto N9Ctrl original](https://github.com/johnsigma/n9ctrl)
- [Tutorial de widgets KDE](https://develop.kde.org/docs/plasma/widget/)
- [Estrutura de pacotes Plasma](https://develop.kde.org/docs/plasma/widget/setup/)
- [Migração para Plasma 6](https://develop.kde.org/docs/plasma/widget/porting_kf6/)
- [AKG N9 Hybrid](https://br.akg.com/AKG-N9-HYBRID.html)
