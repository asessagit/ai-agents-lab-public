# Aula prática 01 • Uma resposta, três verificações

## O caso

Um computador usa `192.168.10.70/26`. O responsável pela sala quer atribuir `192.168.10.127/26` a uma segunda máquina. Esse endereço pode ser atribuído nessa LAN? Qual é o último endereço de host disponível segundo a máscara, desconsiderando alocações já feitas?

Antes de consultar a solução, estime o tamanho do bloco. Depois cole este pedido no Codex.

> Use dois subagentes independentes para avaliar uma LAN com 192.168.10.70/26 e a proposta de atribuir 192.168.10.127/26 a outro host. O instrutor deve resolver pelo tamanho do bloco. O revisor deve calcular com a máscara em binário. Não forneça o gabarito aos agentes. Aguarde ambos e consulte a ferramenta calcular_subrede de redes_lab para os dois endereços. Compare os limites, a quantidade de hosts e a validade da proposta. Registre quais chamadas aconteceram. Sinalize qualquer etapa indisponível. Não edite arquivos.

Abra `/subagents` para conferir os trabalhos separados. No histórico, procure as duas chamadas MCP. O coordenador deve distinguir o cálculo de cada agente do retorno da ferramenta.

## Gabarito comentado

**O endereço .127 é o broadcast desse bloco.** O último endereço de host é .126.

1. O prefixo /26 reserva 26 bits para a rede e deixa 6 bits para os endereços dentro do bloco. São 2⁶ = 64 endereços.
2. A máscara é `255.255.255.192`. Os blocos começam em 0, 64, 128 e 192 no último octeto. O valor 70 cai no intervalo 64–127.
3. Em binário, o último octeto do IP é `01000110` e o da máscara é `11000000`. O AND produz `01000000`, equivalente a 64. Colocar os seis bits finais em 1 produz `01111111`, equivalente a 127.
4. A faixa de hosts vai de `192.168.10.65` até `192.168.10.126`. Existem 62 endereços utilizáveis pelo cálculo. O cálculo não verifica se um endereço já está ocupado.

| Campo na resposta MCP | Entrada .70/26 | Entrada .127/26 |
|---|---|---|
| `rede` | 192.168.10.64/26 | 192.168.10.64/26 |
| `broadcast` | 192.168.10.127 | 192.168.10.127 |
| `utilizaveis` | 62 | 62 |
| `entrada_na_faixa_util` | true | false |

## Treino sem calculadora

Faça uma previsão para `172.16.70.12/20` e em seguida confira com o MCP. A máscara 255.255.240.0 cria blocos de 16 no terceiro octeto. O intervalo de 64 a 79 dá rede 172.16.64.0/20 e broadcast 172.16.79.255. São 4.094 endereços utilizáveis.

Experimente também `192.0.2.9/31` e `192.0.2.7/32`. O servidor interpreta /31 como enlace ponto a ponto, com dois extremos, e /32 como rota de um endereço. Nos dois casos o campo `broadcast` é nulo. Nos demais prefixos a contagem é aritmética, sem descontar reservas administrativas ou blocos especiais.
