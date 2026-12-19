# Backup portátil do ambiente

Em **Backup → Exportar ambiente de áudio**, escolha um novo arquivo JSON.
Ele reúne perfis, regras, configuração de observação, preferências portáteis
do widget e presets compatíveis do EasyEffects. O arquivo fica com você.
O backup do estado interno do fone continua disponível separadamente na mesma aba.

O formato portátil aceita presets de equalizador, compressor e RNNoise
com modelo padrão. Presets com outros efeitos ou recursos externos são
contabilizados no resultado da exportação. Bancos internos, logs, rotas
temporárias e caminhos do executável do N9Ctrl ficam fora do arquivo.

Em **Restaurar ambiente de áudio**, revise os arquivos que serão criados
e os que já existem. A restauração é aditiva por arquivo. Por exemplo,
um arquivo de perfis já presente é preservado por inteiro. As preferências
portáteis do widget podem ser restauradas selecionando a caixa correspondente.
Uma configuração de observação recriada começa com observação e aplicação
automática desligadas.

## Restauração pelo setup dos dotfiles

Guarde o JSON em um local acessível após a instalação do Fedora. Passe o
caminho ao setup que inclui o item **AKG N9 Manager**, ou execute o módulo
isoladamente a partir da raiz dos dotfiles:

```sh
AKG_N9_AUDIO_BACKUP=/caminho/para/audio.json \
  ./scripts/linux/install-akg-n9-manager.sh install
```

O setup lê o backup antes de criar os presets fornecidos pelo projeto.
Arquivos existentes são mantidos. Preferências vinculadas a uma instância
específica do painel podem ser restauradas pela interface do widget.
