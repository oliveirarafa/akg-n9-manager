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
