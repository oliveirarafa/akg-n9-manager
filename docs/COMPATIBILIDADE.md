# Compatibilidade de modelos

O suporte de protocolo está limitado ao **AKG N9 Hybrid** e ao dongle USB de 2,4 GHz associado. A identificação observada pelo N9Ctrl é `0ecb:20d9`. A declaração oficial de conformidade identifica o fone como `N9 HYBRID` e o dongle como `N9HYBRIDTM`.

| Produto | Compatibilidade | Evidência |
| --- | --- | --- |
| AKG N9 Hybrid com dongle USB correspondente | Confirmada para operações N9Ctrl testadas | Status, bateria e modos ANC, Ambiente e Desativado verificados em uma unidade |
| Cores e regiões comerciais do AKG N9 Hybrid | Esperada, não testada individualmente | Mesmo modelo na documentação regional |
| AKG N5 Hybrid | Não confirmada | Produto diferente, sem validação deste protocolo |
| Outros fones AKG ou JBL | Não confirmada | Sem identificação USB ou protocolo validado |

Não presuma compatibilidade com fones de nome semelhante. Firmware pode alterar respostas. A versão testada foi N9Ctrl `a0d834309af645f5f84883ead9b12beff941268a`, Fedora KDE 45, Plasma 6.8.4 e Wayland.

Referências: [AKG N9 Hybrid](https://global.akg.com/AKGN9HYBRIDBLK.html), [especificação oficial](https://support.akg.com/on/demandware.static/-/Sites-masterCatalog_Harman/default/dw60453e33/pdfs/AKG-N9-HYBRID_%20Specsheet_EN.pdf), [declaração do modelo e dongle](https://www.akg.com/on/demandware.static/-/Sites-masterCatalog_Harman/default/dw46957be2/pdfs/AKG_N9_HYBRID_EU_UK%20DOC_V8.0_20231215.pdf), [dongle AKG](https://jp.akg.com/AKGN9-DONGLE.html), [N9Ctrl](https://github.com/FosioDev/n9ctrl).
