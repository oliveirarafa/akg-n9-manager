# Correções AutoEq do AKG N9 Hybrid

Os arquivos de filtros são exportações de dez bandas do AutoEq, commit
`7ae0f56d53074872b028649617a22bbb4232feb7`, com medições de Kuulokenurkka.
Cada exportação registra tipo, frequência, ganho e Q. A curva-alvo numérica
de cada resultado está na coluna `target` do CSV correspondente na mesma
pasta upstream. A distribuição acompanha a licença MIT do AutoEq.

| Arquivo | Condição | Pré-amplificador no EasyEffects |
| --- | --- | --- |
| anc.txt | ANC ligado, condição sem Studio | −2,6 dB |
| studio.txt | ANC ligado com preset interno Studio | −2,0 dB |

O gerador mantém os filtros e usa a atenuação mais conservadora indicada
nos READMEs upstream para as dez bandas. A correção roda no computador.
Escolha a condição correspondente no widget. O preset interno é informado
pelo usuário porque o N9Ctrl não o identifica. Os arquivos existentes
com o mesmo nome são preservados durante a instalação.

- [Resultados AutoEq e curvas-alvo](https://github.com/jaakkopasanen/AutoEq/tree/7ae0f56d53074872b028649617a22bbb4232feb7/results/Kuulokenurkka/over-ear)
- [Medições do AKG N9 Hybrid](https://kuulokenurkka.com/en/akg-n9-hybrid/)

## Variantes por atividade

Os filtros adicionais ficam em `VOICINGS` no gerador. São sugestões de
tonalidade sobre o AutoEq com ANC, com frequência, ganho e Q explícitos.
O gerador reduz o pré-amplificador pela soma dos reforços adicionais.

| Variante | Ajuste adicional |
| --- | --- |
| Jogos competitivos | Graves mais contidos e presença discreta. Áudio espacial do fone desligado. |
| Jogos imersivos | Reforço moderado de graves. O modo Game depende da compatibilidade do Hi-Res e pode ser removido no editor se o jogo já espacializar o áudio. |
| Cinema | Graves e presença de diálogos. O modo Movie depende da compatibilidade do Hi-Res. |
| Cinema noturno | Graves mais contidos e compressor 2:1 a −20 dB, ataque 15 ms e recuperação 180 ms, sem ganho de compensação. |
| Música | Correção de referência e sugestões Graves, Voz, Rock e Eletrônica. |
| Reunião | Saída voltada à fala. Entrada com RNNoise ou direta, para combinar com a redução de ruído do aplicativo. |
| Estudos | Correção de referência, sem mudança de volume no sistema. |
| Economia | ANC desligado, desligamento automático e bypass global. O processamento no computador não determina a autonomia do fone. |

No EasyEffects 8.2.8, o servidor local confirmou os 11 presets de saída e
os dois presets de entrada em sessão isolada. O ensaio confirma o
carregamento dos arquivos. O efeito audível, a margem de pico e a latência
ainda precisam de medição no caminho físico.
