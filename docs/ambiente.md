# Ambiente do laboratório

## Requisitos

Use Git e Python 3.11 ou superior. O roteiro foi testado em Ubuntu 24.04 com Python 3.12. Os exercícios locais de IPv4 e os testes usam apenas a biblioteca padrão do Python. Docker, Node.js, GitHub CLI e chaves de API são dispensáveis nessa etapa.

Para praticar com os agentes, abra o Codex CLI com sua própria conta. O projeto prevê duas análises simultâneas e uma auditoria posterior. As versões mostradas por `scripts/diagnostico.py` refletem a sua máquina. Não compartilhe tokens, códigos de acesso ou a saída integral de uma sessão.

## O que fazer se algo faltar

| Sintoma | Próxima verificação |
|---|---|
| A habilidade não aparece | Confirme que abriu o Codex na raiz com `pwd` no Bash. O arquivo fica em `.agents/skills/diagnostico-lab/SKILL.md`. Use `/skills`. |
| O servidor não aparece | Na raiz, confira se `.codex/config.toml` aponta para o arquivo local correto. Use `codex mcp get redes_lab` no Bash e `/mcp` na interface interativa. Confira a confiança da pasta e as políticas ativas. |
| A configuração tem outro caminho | Caso tenha movido o repositório, revise o caminho em `args` de `.codex/config.toml`. O gerador preserva arquivos diferentes. Em uma cópia nova use `python3 -I -B -S scripts/ativar.py`. |
| O Docker está bloqueado | Siga com as atividades em Python. Uma restrição do socket não mede a saúde do Engine. |
| A API do GitHub responde 401 | Verifique a conta local. Para testar sem variáveis de token, rode `env -u GH_TOKEN -u GITHUB_TOKEN gh api user --hostname github.com --jq '.login'`. Essa alteração se limita ao processo. |
| O Codex resolveu a conta sem a ferramenta | Confirme a presença do servidor em `/mcp` e peça a chamada explícita. O teste local comprova a ferramenta, mas não comprova a integração na sua sessão. |
| A delegação não aparece | Solicite os dois subagentes pelo nome. Verifique `/subagents` e as políticas da conta antes de atribuir o resultado a duas execuções. |

## Privacidade e escopo

Este servidor didático implementa um subconjunto do MCP por entrada e saída padrão, com uma única ferramenta. O Codex inicia o processo conforme a configuração do projeto. Use endereços de exercício nos prompts. O processamento de uma mensagem pelo modelo segue as condições da sua conta. Os scripts do laboratório não alteram a rede do computador nem criam repositórios remotos.
