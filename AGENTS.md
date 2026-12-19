# Desenvolvimento do AKG N9 Manager

- Mantenha a integração restrita à CLI pública do N9Ctrl. Valide argumentos e use subprocessos sem shell.
- Preserve a distinção entre valores confirmados, ausentes, desconhecidos e desatualizados.
- Mantenha as descrições em português e inglês no catálogo. Use i18n para a interface.
- Execute os testes e registre a versão do backend e as operações verificadas no hardware.
- Use demonstração ou teste simulado para cenários que interrompem áudio. Confirme mudanças reais e restaure valores originais em testes manuais.
- Preserve alterações externas ao módulo.
