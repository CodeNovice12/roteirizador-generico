# Roteirizador logístico

Recebe locais, demandas e frota em CSV ou Excel e devolve as rotas de entrega do dia, com custo, ocupação e a
lista do que não coube. Também compara cenários: *e se dois caminhões ficarem na oficina?*

Python 3.11+ · uma única dependência (`openpyxl`) · 318 testes · dados de exemplo 100% fictícios

## O problema

Muita operação de entrega é planejada em planilha. Isso costuma trazer três dores:

- **Entregas somem sem aviso** quando não cabem em nenhuma rota.
- **Regras presas no código:** mudar a frota ou atender outra empresa exige reescrever o programa.
- **Falta comparação:** ninguém sabe quanto custa perder um caminhão ou separar regiões.

## A solução em um exemplo

```powershell
python -m roteirizador comparar --dados exemplos/distribuidora-ficticia --cenarios exemplos/cenarios
```

| Cenário | Rotas | Ocupação | Km | Custo | Não atendido |
|---|---|---|---|---|---|
| **Base** (melhor) | 6 | 89% | 261,9 | 2.454,97 | 40 |
| Frota reduzida | 7 | 96% | 292,2 | 2.344,13 | **130** |
| Regiões separadas | 7 | 87% | 278,2 | 2.518,57 | 40 |

A frota reduzida parece a mais barata, mas só porque deixa de entregar 90 de volume a mais que os outros. Por isso
o programa destaca o cenário mais barato **entre os que mais atendem**.

Os 40 que faltam em todos são do L011, que só tem endereço: sem latitude e longitude, ele ainda não entra em rota.

## Como usar

No Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"

python -m roteirizador validar  --dados exemplos/distribuidora-ficticia
python -m roteirizador gerar    --dados exemplos/distribuidora-ficticia
python -m roteirizador comparar --dados exemplos/distribuidora-ficticia --cenarios exemplos/cenarios
python -m pytest
```

No Linux ou macOS, troque a ativação por `source .venv/bin/activate`.

### Tela de demonstração

Mostra as rotas dos dados de exemplo em um mapa, com o resumo, os não atendidos e o Excel para baixar. Roda só no
seu computador e precisa de internet para o mapa de fundo. Na pasta do projeto, com o ambiente ativado:

```powershell
cd caminho\para\roteirizador-generico
.venv\Scripts\Activate.ps1
python -m pip install -e ".[demo]"   # só na primeira vez
python -m streamlit run demo/app.py
```

O navegador abre em `http://localhost:8501`. Escolha o cenário, clique em **Gerar rotas** e, para encerrar, use
`Ctrl+C` no terminal. O cenário *Frota reduzida* mostra um local atendido só em parte, marcado no mapa.

As linhas são retas entre as paradas. É uma demonstração: não recebe planilhas, para isso use a linha de comando.

O caminho dos dados vem, nesta ordem, de `--dados`, da variável `ROTEIRIZADOR_DADOS` ou da pasta `dados`.
Opções do `gerar`: `--origem`, `--max-paradas` (padrão 10), `--raio-km`, `--separar-regioes`, `--saida` e `--so-tela`.
Código de saída: `0` deu certo (confira os não atendidos), `1` dados com erro, `2` não foi possível ler, planejar
ou gravar.

## Arquitetura

Ports & Adapters: o núcleo não sabe se os dados vêm de CSV, Excel ou de uma API.

```mermaid
flowchart LR
    CLI[Linha de comando] --> APP
    DEMO[Tela de demonstração] --> APP
    FUT[API futura] -.-> APP
    DEMO --> ENT
    DEMO --> SAI
    CLI --> ENT[Leitores<br/>CSV, Excel, TOML, memória]
    CLI --> SAI[Gravadores<br/>Excel, CSV]
    ENT --> APP
    SAI --> APP
    subgraph Núcleo
        APP[Aplicação<br/>validar, gerar, comparar] --> POR[Portas<br/>contratos de entrada e saída]
        APP --> DOM[Domínio<br/>regras, rotas, conferência]
    end
```

As setas mostram quem depende de quem. Um teste automático falha se o núcleo importar um leitor, a linha de
comando ou uma biblioteca externa.

## Decisões técnicas

- **Nenhum local some.** Ou entra em uma rota, ou aparece como não atendido, com o motivo.
- **Conferência independente.** Todo plano é verificado por um código separado do que gerou as rotas: volume,
  capacidade, frota, coordenadas, km e custo. Se algo não fecha, o plano não sai.
- **Testes com cenários sorteados.** 150 operações aleatórias passam por todas as regras a cada execução.
- **Heurística própria, e medida.** Encaixa cada carga onde o custo sobe menos, melhora trocando paradas e fica
  com o melhor de 30 planos. A mesma entrada dá sempre o mesmo resultado.
- **Erros que ajudam.** `demandas, linha 3, local: 'L999' não existe em locais`, e todos de uma vez.
- **Configuração errada é recusada.** Uma opção digitada errado em um cenário não passa em silêncio.
- **Nada é sobrescrito.** A entrada só é lida, e cada execução cria uma pasta nova.

### Qualidade e tempo

Medidos com `python ferramentas/medir_qualidade.py`, em um computador pessoal:

| Medida | Resultado |
|---|---|
| Comparação com a solução ótima (60 casos de 7 locais) | 56 ótimos; em média 0,29% acima; pior caso 6,45% acima |
| Tempo com 50 / 100 / 200 locais | cerca de 1 s / 3 s / 13 s |

## Limitações

- Não garante a melhor solução. A distância até o ótimo só foi medida em casos pequenos.
- Sem distâncias informadas, usa linha reta x 1,3. Serve para comparar cenários, não para fechar frete.
- Cada veículo faz uma rota por dia. Não há janela de horário, jornada do motorista nem tempo de descarga.
- `historico` e `fretes` são lidos e validados, mas ainda não influenciam as rotas.
- Ainda não transforma endereço em coordenada. Local só com endereço fica em Não atendidos.
- A tela é só uma demonstração com dados de exemplo. Para dados próprios, use a linha de comando.

## Formato de entrada

Uma pasta com um CSV por tabela, ou um `.xlsx` com uma aba por tabela.

| Tabela | Colunas obrigatórias | Colunas opcionais |
|---|---|---|
| `locais` | id, nome e a localização (ver abaixo) | latitude, longitude, endereco, cidade, uf, cep, regiao, veiculo_maximo, prioridade, atendimento_exclusivo |
| `demandas` | local, volume | data |
| `veiculos` | tipo, capacidade | quantidade, custo_fixo, custo_km |
| `distancias` (opcional) | origem, destino, km | minutos |
| `historico` (opcional) | rota, ordem, local | |
| `fretes` (opcional) | local, veiculo, valor | |

- Cada local precisa de `latitude` e `longitude` ou, sem elas, de `endereco`, `cidade` e `uf`. O `cep` é opcional.
- Local sem coordenada gera um aviso e vai para Não atendidos, mesmo com distâncias informadas.
- `uf` é a sigla do estado. `cep` tem 8 dígitos, com ou sem hífen; o zero inicial que o Excel remove é recuperado.
- O ponto de partida também é um local, sem demanda e com coordenada. Se houver mais de um assim, use `--origem`.
- `volume` e `capacidade` precisam usar a mesma unidade (caixas, kg, m³...).
- `veiculo_maximo` também libera os veículos de capacidade menor.
- `prioridade` é um número inteiro: se faltar veículo, os maiores são atendidos primeiro. Não muda a ordem de visita.
- `quantidade` vazia significa frota sem limite.
- Carga que não cabe em um veículo disponível é dividida em mais de uma viagem.
- Se faltar uma distância, usa a do sentido contrário; se também faltar, a linha reta.
- O CSV aceita `;`, `,` ou tabulação, com vírgula ou ponto decimal. Datas: `2026-01-31` ou `31/01/2026`.

## Cenários

Cada cenário é um arquivo `.toml`. Tudo em `[rotas]` e `[frota]` é opcional:

```toml
nome = "Frota reduzida"
descricao = "Um caminhão TRUCK parado na oficina"

[rotas]
max_paradas = 8
raio_entre_locais_km = 25
separar_regioes = true
fator_estrada = 1.3
origem = "CD01"

[frota]                # quantidade por dia; o que não aparecer fica como nos dados
TRUCK = 1
VUC = "ilimitada"
```

O primeiro arquivo em ordem alfabética é a referência das diferenças de km e custo.

## Resultado

Cada execução cria uma pasta em `saidas`, com data e hora no nome.

| Comando | Arquivos |
|---|---|
| `gerar` | `rotas.xlsx` com Resumo, Rotas, Paradas, Não atendidos e Validação, e as mesmas tabelas em `csv/` |
| `comparar` | `comparacao.xlsx` com Comparação, Frota, Não atendidos e Configuração, os CSVs e um `rotas_<cenário>.xlsx` para cada cenário |

A aba Validação mostra, local por local, que o volume pedido é igual ao roteirizado mais o não atendido.

## Próximos passos

- Usar histórico e tabela de frete na escolha das rotas.
- Janelas de horário e mais de uma viagem por veículo.
- Coordenadas a partir do endereço e distâncias reais por um serviço de mapas.
- Tela web completa, com envio de planilha, sobre o mesmo núcleo.
