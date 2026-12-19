# AKG N9 Manager

Widget para KDE Plasma 6 que consulta e controla o AKG N9 Hybrid pelo dongle USB de 2,4 GHz. O popup oferece controle de ruído, áudio, chamadas, sistema, perfis, backups e ajuda contextual. A integração depende do [N9Ctrl](https://github.com/FosioDev/n9ctrl).

## Instalação no Fedora KDE

O ambiente de referência tem Fedora KDE 45, Plasma 6.8.4, Qt 6.12.1, Wayland, Python 3 de sistema, N9Ctrl, `zip` e `msgfmt` do gettext. Instale o N9Ctrl e a regra udev conforme o upstream. Se o N9Ctrl estiver fora do PATH, configure seu caminho absoluto em **Backend**.

```sh
cd modules/akg-n9-manager
./scripts/doctor.sh
./scripts/install.sh
```

No painel do Plasma, abra **Entrar no modo de edição**, selecione **Adicionar widgets** e procure **AKG N9 Manager**. Para abrir em janela separada:

```sh
plasmawindowed io.github.akgn9manager.plasmoid
```

O instalador copia o helper para `${XDG_DATA_HOME:-$HOME/.local/share}/akg-n9-manager` e instala o pacote do widget. A instalação direta do pacote exige o helper no mesmo caminho.

```sh
./scripts/package.sh
kpackagetool6 --type Plasma/Applet --install ./akg-n9-manager.plasmoid
```

Use **Configurar AKG N9 Manager → Backend → Ativar modo de demonstração** para explorar a interface sem o fone. Dados, perfis e backups de demonstração usam armazenamento separado. O catálogo aceita escolha entre português e inglês. Os demais textos acompanham o idioma da sessão KDE.

## Testar, atualizar e desinstalar

```sh
./scripts/test.sh
./scripts/update.sh
./scripts/uninstall.sh
```

Os testes de interface exigem `qmltestrunner` do Qt 6. O script aceita `QMLTESTRUNNER=/caminho/para/qmltestrunner`. A desinstalação preserva os dados em `${XDG_STATE_HOME:-$HOME/.local/state}/akg-n9-manager`. O instalador não reinicia o Plasma Shell.

- [Arquitetura](docs/ARQUITETURA.md)
- [Catálogo bilíngue](package/contents/data/catalog.json)
- [Compatibilidade e limitações](docs/COMPATIBILIDADE.md)
- [Relatório e checklist de testes](docs/TESTES.md)
- [Solução de problemas](docs/SOLUCAO-DE-PROBLEMAS.md)
- [Histórico de versões](CHANGELOG.md)
- [Licença MIT](LICENSE)
