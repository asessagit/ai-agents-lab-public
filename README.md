# AI Agents Lab • Redes IPv4

Aprenda a calcular sub-redes, encontrar conflitos em um plano IPv4 e comparar os resultados dos agentes do Codex com os de uma ferramenta local. Ao final, você pode guardar os cálculos e as evidências da sessão em quatro formatos.

**AI Agents Lab v1.1.0** · O servidor MCP `redes_lab` permanece na versão `1.0.0`. Consulte o [guia da v1.1.0](docs/v1.1.0.md), o [histórico de alterações](CHANGELOG.md) e o [guia da versão anterior](docs/v1.0.0.md).

[Licença MIT](LICENSE) · Copyright (c) 2026 Alexandre Di Sessa

## 1. Prepare a versão 1.1.0

Use o Bash do Ubuntu no WSL2, Git e Python 3.11 ou superior. Os scripts usam apenas a biblioteca padrão. Para os exercícios com agentes, abra uma sessão autenticada no Codex CLI. As delegações usam a franquia da sua conta.

Para começar, use uma pasta nova. Se já estiver na raiz da cópia pública, comece pela linha `cat VERSION`.

~~~bash
git clone https://github.com/asessagit/ai-agents-lab-public.git
cd ai-agents-lab-public
cat VERSION
python3 -I -B -S scripts/ativar.py
python3 -I -B -S scripts/verificar_versao.py
~~~

O resultado esperado é de 48 testes aprovados e duas chamadas locais ao MCP. Para repetir o exemplo do vídeo, rode a auditoria do Lab 03 na seção 2.

A ativação cria `.codex/config.toml` com o caminho local do [servidor IPv4](mcp/ipv4.py). Se encontrar outra configuração, o script a preserva e avisa. O servidor troca mensagens pela entrada e saída padrão (stdio) e dispensa Docker e portas de rede.

## 2. Escolha o exercício

| Laboratório | O que fazer | Como conferir |
|---|---|---|
| [01 · Sub-redes](labs/01-subredes.md) | Decida se `192.168.10.127/26` pode ser o segundo computador de uma LAN. | Compare o tamanho do bloco, a máscara binária e a resposta da ferramenta. |
| [03 · Planejamento VLSM](labs/03-vlsm.json) | Confira o plano resolvido com máscaras de tamanho variável. | Verifique a sobreposição com o Financeiro e o espaço livre após a expansão. |
| 04 · Auditoria multiagentes | Use o plano do Lab 03 e os três perfis no Codex, conforme a seção 3. | Separe os cálculos dos agentes, as consultas MCP e o parecer do coordenador. |

Para executar a auditoria do plano **no Bash**, use o comando abaixo. Ele inicia o processo MCP local, compara cada resposta com um cálculo independente e exibe o resultado. Acrescente `--registrar` para salvar uma nova execução.

~~~bash
python3 -I -B -S scripts/lab.py auditar labs/03-vlsm.json
~~~

O exemplo deve retornar **APROVADO**. Das dez consultas, uma avalia a proposta descartada `192.168.10.208/28`. Os 16 endereços já pertencem ao Financeiro. Com Monitoramento em `192.168.11.16/28`, o plano aceita nove redes e deixa 224 dos 512 endereços livres. O cálculo avalia o plano lógico. A disponibilidade dos dispositivos depende da rede real.

## 3. Coordene os agentes no Codex

Na raiz do projeto, execute `codex` no Bash. Confira as [instruções do projeto](AGENTS.md) e a configuração local antes de confiar na pasta. **Dentro do Codex**, use `/mcp` para localizar `redes_lab` e `/skills` para conferir as habilidades. Envie os pedidos abaixo separadamente.

~~~text
$diagnostico-lab Verifique o ambiente em modo de leitura. Diferencie instalação, acesso e autenticação.
~~~

~~~text
$auditar-lab Execute o Laboratório 04 com labs/03-vlsm.json.
Envie o mesmo enunciado e as demandas ao instrutor e ao revisor em paralelo.
Aguarde os dois e passe ao auditor somente o enunciado, as demandas e o plano.
Registre a auditoria local com as dez consultas MCP.
Faça uma consulta direta a redes_lab.calcular_subrede para 192.168.11.17/28.
Compare os resultados e informe o que ocorreu e o que ficou pendente.
Salve os registros em resultados/ e preserve o código e o Git.
~~~

Use `/subagents` para acompanhar os perfis. O [instrutor](.codex/agents/instrutor.toml) usa o tamanho do bloco, o [revisor](.codex/agents/revisor.toml) aplica a máscara binária e o [auditor](.codex/agents/auditor.toml) compara intervalos e capacidades. A consulta direta avalia o gateway de Monitoramento e fica separada das dez consultas do lote.

~~~text
$gerar-relatorio Documente o Laboratório 04 com o modelo de 16 seções.
Diferencie registros de ferramentas e observações da conversa.
Use os resultados existentes, sem repetir o exercício.
Confira a integridade e mostre o ID da nova pasta.
~~~

O [modelo de 16 seções](.agents/skills/gerar-relatorio/modelo.md) orienta o relatório da sessão. A conversão de um Markdown já escrito preserva a estrutura fornecida.

## 4. Encontre, confira e regenere um relatório

De volta ao **Bash**, liste o histórico e informe o ID do relatório que deseja verificar.

~~~bash
python3 -I -B -S scripts/lab.py historico
read -r -p 'ID do relatório ' id
python3 -I -B -S scripts/lab.py conferir "$id"
~~~

Cada execução salva recebe uma pasta própria em `resultados/historico/ID/`. O histórico lê os manifestos. O comando `conferir` também compara tamanho e SHA-256 dos arquivos com o manifesto local. Essa verificação não comprova autoria nem execução de agentes.

| Operação | O que fica registrado |
|---|---|
| `gerar` | Markdown, HTML offline, PDF A4 e Word editável, com os eventos da conversão. |
| `auditar --registrar` | Relatório da auditoria, argumentos e respostas das novas chamadas MCP locais. |
| `capturar` | Metadados filtrados de uma nova execução de `codex exec --json`. Veja o [guia de captura](docs/v1.1.0.md). |

Para aplicar a nova paginação a um relatório já conferido, mantenha o mesmo terminal e o ID informado acima. A conversão lê o Markdown, gera um novo ID e preserva a pasta anterior. Escolha um registro do tipo `relatorio` ou `auditoria`, pois uma captura só contém eventos e manifesto.

~~~bash
python3 -I -B -S scripts/lab.py conferir "$id" &&
  python3 -I -B -S scripts/lab.py gerar "resultados/historico/$id/relatorio.md"
~~~

No PDF, procure o bloco de cálculos do revisor e a tabela de redes livres. Cada trecho curto deve ficar inteiro na respectiva página. Tabelas extensas continuam nas páginas seguintes com o cabeçalho repetido. A paginação no Word e na impressão do HTML pode variar com o aplicativo e as fontes.

## 5. Confira uma alteração no gerador

~~~bash
python3 -I -B -S tests/test_relatorios.py
git status --short --branch
~~~

A [suíte de relatórios](tests/test_relatorios.py) verifica geração, paginação, integridade, auditoria e captura. Para testar o laboratório após uma alteração, execute `python3 -I -B -S scripts/verificar_versao.py`. Em um clone completo da edição pública inicial, acrescente `--git` para conferir o commit raiz e os arquivos rastreados. Em versões posteriores, ou se baixou o ZIP, rode sem essa opção.

Mantenha `resultados/` e `.codex/config.toml` fora do Git. Revise os dados pessoais antes de compartilhar qualquer relatório. Consulte o [guia de formatos e limites](docs/v1.1.0.md) e o [diagnóstico do ambiente](docs/ambiente.md) para resolver dúvidas.

## Referências para continuar

- [Instruções de projeto no Codex](https://learn.chatgpt.com/docs/agent-configuration/agents-md)
- [Habilidades e localização no repositório](https://learn.chatgpt.com/docs/build-skills)
- [Subagentes](https://learn.chatgpt.com/docs/agent-configuration/subagents)
- [MCP no Codex](https://learn.chatgpt.com/docs/extend/mcp)
- [Transporte MCP por stdio](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) e [ferramentas](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
- [Python e IPv4](https://docs.python.org/pt-br/3/library/ipaddress.html) e [RFC 3021 para enlaces /31](https://www.rfc-editor.org/rfc/rfc3021.html)
