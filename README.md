# Roteirizador genérico

Planejamento de rotas de entrega para qualquer operação: lojas, clientes, obras ou pontos de coleta.

**Situação:** etapa 4 de 5. O projeto lê e valida os dados, gera as rotas, compara cenários e grava em Excel e CSV.

## Como usar

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m roteirizador validar --dados exemplos\distribuidora-ficticia
.venv\Scripts\python -m roteirizador gerar --dados exemplos\distribuidora-ficticia
.venv\Scripts\python -m roteirizador comparar --dados exemplos\distribuidora-ficticia --cenarios exemplos\cenarios
.venv\Scripts\python -m pytest
```

O caminho dos dados vem, nesta ordem, de `--dados`, da variável `ROTEIRIZADOR_DADOS` ou da pasta `dados`.
Código de saída: `0` deu certo (confira a lista de não atendidos), `1` dados com erro, `2` não foi possível ler, planejar ou gravar.

## Formato de entrada

Uma pasta com um CSV por tabela, ou um `.xlsx` com uma aba por tabela. A entrada nunca é alterada.

| Tabela | Colunas obrigatórias | Colunas opcionais |
|---|---|---|
| `locais` | id, nome, latitude, longitude | regiao, veiculo_maximo, prioridade, atendimento_exclusivo |
| `demandas` | local, volume | data |
| `veiculos` | tipo, capacidade | quantidade, custo_fixo, custo_km |
| `distancias` (opcional) | origem, destino, km | minutos |
| `historico` (opcional) | rota, ordem, local | |
| `fretes` (opcional) | local, veiculo, valor | |

- O ponto de partida também é um local, sem demanda. Se houver mais de um assim, use `--origem`.
- `volume` e `capacidade` precisam usar a mesma unidade (caixas, kg, m³...).
- `prioridade` é um número inteiro: se faltar veículo, os maiores são atendidos primeiro. Não muda a ordem de visita.
- `veiculo_maximo` também libera os veículos de capacidade menor.
- `quantidade` vazia significa frota sem limite informado.
- O CSV aceita `;`, `,` ou tabulação, com vírgula ou ponto decimal.
- Datas: `2026-01-31` ou `31/01/2026`.

## Como as rotas são geradas

- **Nenhum local some:** ou entra em uma rota, ou aparece como não atendido, com o motivo.
- **Carga grande é dividida:** se não cabe em um veículo disponível, vira mais de uma viagem.
- **Frota é o limite:** cada veículo faz uma rota por dia.
- **A volta conta:** km e custo incluem o retorno à origem.
- **Distâncias:** usa a informada; se faltar, a do sentido contrário; se faltar, linha reta x 1,3.

Opções do comando `gerar`: `--origem`, `--max-paradas` (padrão 10), `--raio-km`, `--separar-regioes`,
`--saida` e `--so-tela`.

O método é uma heurística: monta as rotas pelo menor aumento de custo, melhora trocando paradas e fica com
o melhor de 30 planos. Não garante o ótimo. Todo plano passa por uma conferência independente antes de sair.

`historico` e `fretes` já são lidos e validados, mas ainda não influenciam as rotas.

## Resultado

Cada execução cria uma pasta nova em `saidas`, com data e hora no nome. Nada é sobrescrito.

| Aba do `rotas.xlsx` | Conteúdo |
|---|---|
| Resumo | rotas, paradas, volume, ocupação, km e custo por dia |
| Rotas | uma linha por rota, com o trajeto |
| Paradas | cada entrega, na ordem de visita |
| Não atendidos | o que ficou de fora e o motivo |
| Validação | volume pedido = roteirizado + não atendido, por local |

As mesmas tabelas saem em `csv/`, com `;` e vírgula decimal.

## Comparar cenários

O comando `comparar` roda os mesmos dados com configurações diferentes. Cada cenário é um arquivo `.toml`:

```toml
nome = "Frota reduzida"
descricao = "Um caminhão TRUCK parado na oficina"

[rotas]                      # tudo aqui é opcional
max_paradas = 8
raio_entre_locais_km = 25
separar_regioes = true
fator_estrada = 1.3
origem = "CD01"

[frota]                      # quantidade por dia; o que não aparecer fica como nos dados
TRUCK = 1
VUC = "ilimitada"
```

- O primeiro arquivo em ordem alfabética é a referência das diferenças de km e custo.
- O destaque "Melhor" vai para o mais barato **entre os que mais atendem**: deixar entrega para trás não conta como economia.
- Opção com nome errado é recusada, para o cenário não sair igual à base sem ninguém notar.
- O resultado é um `comparacao.xlsx`, os CSVs e um `rotas_<cenário>.xlsx` completo para cada cenário.

## Arquitetura

```
cli.py          linha de comando (só traduz e imprime)
adaptadores/    CSV, Excel, memória e TOML (entrada) e CSV, Excel (saída)
aplicacao/      casos de uso, formato de entrada e relatório
portas/         contratos de entrada e de saída
dominio/        conceitos do negócio, geração e conferência das rotas
```

As dependências apontam para dentro. Uma tela ou API pode chamar `carregar_dados` do mesmo jeito que a
linha de comando, e uma nova fonte só precisa implementar `ler()`. Um teste protege essa regra.

## Próximas etapas

5. Documentação de portfólio

Os dados de exemplo são fictícios.
