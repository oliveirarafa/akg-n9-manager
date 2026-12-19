# Instalação no Fedora KDE

O pacote `akg-n9-manager-install.tar.gz` da release contém o plasmoide,
o helper e os presets. Extraia o pacote em um diretório novo e execute:

```sh
./scripts/install.sh --package
```

O caminho pelos dotfiles prepara também as dependências do Fedora, instala
o N9Ctrl quando ausente e configura o udev. Execute a partir do repositório
dos dotfiles, na conta que vai usar o Plasma:

```sh
./scripts/linux/install-akg-n9-manager.sh install
```

Use `AKG_N9_AUTOSTART_EFFECTS=1` para criar uma entrada de início de sessão
do EasyEffects quando não houver outra ativa. Use o valor `0` para remover
a entrada criada pelo instalador. A ausência da variável preserva a
configuração atual. A opção usa o modo de serviço informado pelo próprio
EasyEffects. A opção `AKG_N9_AUDIO_BACKUP` aceita o caminho de um
[backup do ambiente](RESTAURACAO.md).

Depois da instalação, adicione **AKG N9 Manager** pelo seletor de widgets do
painel quando ele ainda não estiver presente. O instalador prepara a
versão instalada sem reiniciar a sessão. O widget já aberto pode continuar
exibindo a versão anterior até recarregar.

Para gerar os dois arquivos a partir do código, rode
`./scripts/package.sh --bundle` com `zip`, `tar` e `gettext` instalados.
O pacote `.plasmoid` sozinho instala só a parte visual no KDE.
