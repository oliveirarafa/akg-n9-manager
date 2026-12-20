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

## Detecção opcional de streaming no navegador

1. Abra a página de extensões do navegador, ative o modo de desenvolvedor e
   carregue a pasta `${XDG_DATA_HOME:-$HOME/.local/share}/akg-n9-manager/browser`
   como extensão sem compactação.
2. Copie o ID mostrado na página e associe-o ao host local. Para Brave Origin:

   ```bash
   "${XDG_DATA_HOME:-$HOME/.local/share}/akg-n9-manager/browser-integration.sh" brave-origin ID_DA_EXTENSAO
   ```

   Para os diretórios de perfil padrão do Brave, Chrome e Chromium, use
   `brave`, `chrome` ou `chromium`. Navegadores Flatpak e perfis com diretório
   personalizado exigem validação própria.
3. Recarregue a extensão. Reproduza áudio no site e clique em **Simular agora**.
   Para criar uma regra, selecione **Serviço com áudio no navegador** e use
   `netflix`, `prime-video`, `disney-plus`, `youtube`, `spotify-web` ou `twitch`.
   Por exemplo, associe `netflix,prime-video,disney-plus` ao perfil Cinema.
4. Para revogar a integração, desative ou remova a extensão e execute o mesmo
   script com `--remove` no lugar do ID.

O instalador disponibiliza os arquivos localmente. A autorização do navegador e
a aplicação automática de regras continuam opcionais.

## Atalhos globais no KDE

1. Clique com o botão direito no widget do painel e selecione **Atalhos de teclado**.
2. Na página **Atalhos** das Configurações do Sistema, escolha **Adicionar aplicativo**
   e localize **AKG N9 Manager — Atalhos de áudio**.
3. Escolha uma combinação e aplique para cada ação que desejar usar.

As ações incluem consultar bateria, alternar ou selecionar um modo de ruído,
silenciar a entrada padrão do Linux, alternar o bypass do EasyEffects e
habilitar ou suspender a aplicação de regras autorizadas. Para usar a última
ação, habilite a observação contínua no plasmoide. Uma pausa manual continua
sob seu controle até selecionar **Retomar agora**.

O instalador registra as ações sem atribuir combinações de teclas. Se preferir
criar um atalho na opção **Adicionar comando ou script**, use o caminho absoluto
de `akg-n9-manager/manager.py` no diretório de dados do usuário, seguido de
`--shortcut` e da ação. Por exemplo, na instalação padrão:

```bash
"$HOME/.local/share/akg-n9-manager/manager.py" --shortcut cycle-noise
```

As ações do fone usam o executável compartilhado em **Automações → Salvar
observação**. A ação do microfone silencia apenas a entrada padrão do Linux.

Os atalhos de **Jogos competitivos**, **Cinema**, **Reunião** e **Estudos**
abrem uma prévia no KDialog. O perfil só é aplicado após **Aplicar**. A
prévia usa a edição salva do perfil, quando houver, e inclui os efeitos do
EasyEffects. Se o estado do fone, o perfil ou o executável mudar enquanto
a janela estiver aberta, execute o atalho novamente para revisar a nova prévia.

O instalador Fedora dos dotfiles inclui o pacote `kdialog`. Em instalações
manuais, a seleção de perfis por atalhos precisa desse componente. Perfis
com ajustes de reinicialização, experimentais ou que desativam a proteção
auditiva precisam ser revisados no widget.

### Biblioteca de presets do EasyEffects

Abra **EasyEffects → Biblioteca de presets**, selecione **Efeitos de saída**
ou **Efeitos de entrada** e escolha **Importar preset** ou **Exportar preset**.
Um preset importado fica disponível para seleção posterior. A biblioteca
aceita JSON portátil com equalizador, compressor e RNNoise sem modelo externo.
Escolha um nome diferente se já houver um preset instalado ou um arquivo no destino.

Na biblioteca, use a estrela para colocar o preset entre os primeiros da lista
da sua direção. Os favoritos ficam no backup portátil do ambiente. **Duplicar
preset** cria um JSON com outro nome para edição posterior. As cópias de
presets AutoEq identificados preservam a indicação de ANC e, quando aplicável,
Studio. O preset em uso continua carregado durante a duplicação.

**Editar ganho do EQ** abre uma prévia da atenuação adicional. O ajuste
reduz o nível antes da equalização, deixando mais margem para filtros que
reforçam frequências. Salve com um nome novo e selecione depois a cópia para
experimentar. O controle oferece de 1 a 12 dB de atenuação adicional,
respeitando o limite de −36 dB do equalizador do EasyEffects 8.2.8.

O mesmo editor pode atenuar uma banda Bell com parâmetros iguais nos dois
canais. Selecione a frequência na lista. O ajuste mantém a frequência e o
Q da banda, o ganho de entrada e os demais filtros. A prévia usa o arquivo
atual e pede nova revisão se ele mudar antes de salvar.

Ao selecionar uma banda Bell, você também pode alterar sua frequência central
em Hz e o fator Q. O Q controla a largura da banda. Quanto maior o valor,
mais estreita a região afetada. O editor usa as faixas do EasyEffects 8.2.8,
de 10 a 24.000 Hz para frequência e de 0 a 100 para Q.

Use **Editar compressor** em um preset com um único compressor, como Cinema
Noturno. O **limiar** define quando o compressor começa a atuar. A **taxa**
define quanto os aumentos acima do limiar serão reduzidos. O editor aceita
−60 a 0 dB e 1:1 a 100:1, conforme o esquema do EasyEffects 8.2.8. O widget
mantém os outros parâmetros e grava em uma cópia.

Em um preset de entrada com RNNoise, **Editar RNNoise** permite habilitar a
detecção de atividade de voz e ajustar seu limiar. Um limiar maior exige um
sinal de fala mais evidente e pode cortar sílabas baixas. A edição preserva
o ganho do microfone e salva uma cópia do preset.

No editor do compressor, **Ataque** ajusta a rapidez da reação ao sinal que
passa do limiar. **Recuperação** ajusta quanto tempo a redução de ganho leva
para diminuir. Os campos usam milissegundos e seguem as faixas do EasyEffects
8.2.8, de 0 a 2.000 ms e de 0 a 5.000 ms, respectivamente.
