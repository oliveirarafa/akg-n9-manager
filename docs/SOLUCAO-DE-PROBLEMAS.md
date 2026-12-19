# Solução de problemas

## N9Ctrl indisponível

Execute `./scripts/doctor.sh`. Para uma instalação fora do PATH, use `./scripts/doctor.sh /caminho/n9ctrl` e preencha esse caminho absoluto em **Backend**. Se o helper estiver ausente, use `./scripts/install.sh`.

## Dongle ausente ou fone sem resposta

Reconecte o dongle, ligue o fone e selecione o dongle como fonte. Se houver outra TUI N9Ctrl aberta, encerre-a e atualize o estado no widget. A comunicação retoma automaticamente após uma leitura bem-sucedida.

## Permissão USB

Siga a instalação da [regra udev publicada pelo N9Ctrl](https://github.com/FosioDev/n9ctrl/blob/main/udev/70-akg-n9.rules). Use os privilégios administrativos apenas para instalar a regra, se necessário. Depois reconecte o dongle na sessão local. O uso diário ocorre na sessão normal do KDE.

## Valor ausente ou desconhecido

Consulte **Diagnóstico**. A opção **Mostrar JSON bruto** em **Avançado** exibe a leitura original. Uma versão diferente do N9Ctrl ou firmware pode retornar valores que ainda não estão no catálogo.

## Alteração não confirmada

Revise o relatório em **Diagnóstico**. A seção **Backup** permite revisar a restauração dos valores anteriores e listar backups automáticos. Para uma reinicialização pendente, aguarde o retorno do fone e atualize manualmente se necessário.
