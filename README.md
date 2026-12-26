# Roteirizador genérico

Planejamento de rotas de entrega para qualquer operação: lojas, clientes, obras ou pontos de coleta.

**Situação:** etapa 1 de 5. Hoje o projeto lê e valida os dados. A geração de rotas ainda não existe.

## Como usar

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m roteirizador validar --dados exemplos\distribuidora-ficticia
.venv\Scripts\python -m pytest
```

O caminho dos dados vem, nesta ordem, de `--dados`, da variável `ROTEIRIZADOR_DADOS` ou da pasta `dados`.
Código de saída: `0` válido, `1` dados com erro, `2` não foi possível ler.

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

- O ponto de partida também é um local, sem demanda.
- `volume` e `capacidade` precisam usar a mesma unidade (caixas, kg, m³...).
- `prioridade` é um número inteiro: quanto maior, mais prioritário.
- `quantidade` vazia significa frota sem limite informado.
- O CSV aceita `;`, `,` ou tabulação, com vírgula ou ponto decimal.
- Datas: `2026-01-31` ou `31/01/2026`.

## Arquitetura

```
cli.py          linha de comando (só traduz e imprime)
adaptadores/    CSV, Excel, memória
aplicacao/      casos de uso e formato de entrada
portas/         contrato que toda fonte de dados cumpre
dominio/        conceitos do negócio
```

As dependências apontam para dentro. Uma tela ou API pode chamar `carregar_dados` do mesmo jeito que a
linha de comando, e uma nova fonte só precisa implementar `ler()`. Um teste protege essa regra.

## Próximas etapas

2. Regras e geração de rotas
3. Excel e CSV de saída
4. Comparação de cenários
5. Documentação de portfólio

Os dados de exemplo são fictícios.
