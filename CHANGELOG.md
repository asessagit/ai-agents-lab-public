# Histórico do AI Agents Lab

## Edição pública · 31 de dezembro de 2026

A edição pública reúne o código da v1.1.0 e a [licença MIT](LICENSE) em um commit inicial. A verificação opcional com `--git` usa esse histórico independente. As notas abaixo descrevem a evolução do conteúdo. As tags originais permanecem fora desta cópia.

## v1.1.0 · 30 de dezembro de 2026

O laboratório passa à versão `1.1.0`. O cliente de auditoria lê [VERSION](VERSION) para se identificar ao servidor MCP. O servidor `redes_lab` mantém a versão `1.0.0`.

### Paginação e revisão de código · 30 de dezembro de 2026

- O PDF A4 calcula a altura dos trechos após a quebra das linhas. Mantém títulos junto ao início da seção e reúne exemplos e tabelas curtas. Tabelas extensas repetem o cabeçalho.
- O Word mantém juntos os exemplos curtos e agrupa as linhas de tabelas pequenas. Os estilos de impressão do HTML pedem ao navegador que evite cortes dentro desses blocos.
- A leitura rejeita entradas acima de 200 mil caracteres antes de compor os acentos. Isso evita aceitar um texto truncado. O limite de 600 caracteres por célula também vale para o cabeçalho. Caracteres incompatíveis com o XML do Word interrompem a geração antes da gravação.
- A gravação, o histórico e a conferência validam os mesmos metadados do manifesto, incluindo a data UTC correspondente ao ID, os tamanhos e o formato dos hashes. A conferência também lê os arquivos para verificar seu conteúdo.
- Novos [testes de regressão](tests/test_relatorios.py) cobrem as quebras de página, a conservação das linhas, os limites da entrada e os manifestos inválidos.
- O [README](README.md) explica como gerar outra cópia a partir de um Markdown arquivado. Os registros anteriores permanecem em suas pastas.

### Relatórios e auditoria

- O [guia de uso](docs/v1.1.0.md) explica como gerar relatórios e conferir planos IPv4 sem instalar pacotes.
- As habilidades `gerar-relatorio` e `auditar-lab` orientam a documentação da sessão e a conferência do plano. O perfil `auditor` oferece uma terceira análise quando solicitado.
- A ferramenta `scripts/lab.py` produz HTML, Markdown, PDF e DOCX, verifica as tabelas do Lab 03 ou um plano JSON e organiza eventos e manifestos em pastas exclusivas.
- Na distribuição original, a verificação com `--git` conferia as tags e a base da versão. A configuração específica de cada máquina permanece fora do Git.

## v1.0.0 · 28 de dezembro de 2026

A primeira versão reúne o laboratório de IPv4 testado no Ubuntu com WSL2. A [aula 01](labs/01-subredes.md) propõe uma decisão de endereçamento realista. A [verificação da versão](docs/v1.0.0.md) permite repetir o teste e conferir o registro no Git.

### Recursos disponíveis

- O Codex segue as instruções de [AGENTS.md](AGENTS.md) e pode executar o diagnóstico local com `$diagnostico-lab`.
- Os perfis `instrutor` e `revisor` analisam o mesmo problema por dois métodos. O primeiro usa o tamanho do bloco e o segundo aplica a máscara em binário.
- O servidor MCP `redes_lab` oferece a ferramenta `calcular_subrede` por entrada e saída padrão. A ferramenta calcula os limites de uma sub-rede e informa se o endereço pertence à faixa de hosts.
- O script de ativação gera a configuração do Codex com o caminho correto para cada computador. O Git ignora essa configuração local.

### Como conferir a versão

Em uma cópia da tag `v1.0.0`, o arquivo `VERSION` contém `1.0.0`. A partir da raiz dessa cópia, use o Bash do Ubuntu.

```bash
python3 -I -B -S scripts/ativar.py
python3 -I -B -S scripts/verificar_versao.py
```

O verificador executa os 14 testes originais e repete o caso da aula com duas chamadas MCP. A opção `--git` também confere a tag anotada, o commit e os arquivos rastreados.

### Limites desta versão

O cálculo é local. Ele não consulta uma rede para descobrir se um endereço está ocupado. O exercício com dois subagentes usa uma sessão do Codex. Os testes em Python são independentes dessa sessão.
