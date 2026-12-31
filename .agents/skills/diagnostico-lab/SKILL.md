---
name: diagnostico-lab
description: Verificar o ambiente local do AI Agents Lab no WSL2 e resumir a prontidão de Git, Python, Node.js e Docker quando o aluno pedir o diagnóstico do laboratório. Usar apenas consultas locais de leitura.
---

# Conferir o ambiente do AI Agents Lab

1. Confirmar a raiz do repositório. Executar `python3 -I -B -S scripts/diagnostico.py` a partir dela e observar a saída. Se a execução for bloqueada, registrar a limitação e não tentar elevar os privilégios.
2. Separar o resultado atual da referência em `docs/ambiente.md`. Não converter uma medição anterior em confirmação de acesso na sessão atual.
3. Produzir em português uma tabela curta com componente, resultado observado e ação sugerida. Identificar o interpretador Python e a branch. Para GitHub e Docker, distinguir a presença do executável de uma consulta autenticada ou de acesso ao Engine.
4. Encerrar com o teste local mais útil. Não instalar pacotes, escrever arquivos, modificar permissões, ler credenciais, consultar a rede ou iniciar contêineres neste diagnóstico.
