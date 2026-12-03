# Inventário de Código — Fly-In

Documento de referência para a defesa do projeto **Fly-In** (42). Ele inventaria
todos os arquivos, classes, métodos, funções, constantes e testes do código
atual, com descrições curtas e fiéis ao comportamento observado.

> Observação sobre a branch: este documento pertence à branch **Guias**, que é
> material de estudo em português. Ela **não é mergeada na `main`** e não altera
> o código de produção. O código inventariado é o da branch
> `feat/gui-map-selector`, que já inclui `loader.py` e o seletor de mapa da GUI.

---

## 1. Convenções

| Símbolo | Significado |
| --- | --- |
| `F` | função livre (nível de módulo) |
| `C` | classe |
| `M` | método (de classe ou de instância) |
| `V` | variável, constante ou campo de dataclass |
| `T` | arquivo de teste |

As assinaturas nas tabelas são simplificadas: tipos longos e uniões foram
encurtados para manter a leitura. O código-fonte é a fonte de verdade.

---

## 2. Visão geral da arquitetura

O Fly-In é um pipeline puro de processamento de mapas:

```
mapa (.txt)
  -> parser.parse_map        validação sintática e semântica
  -> graph.ensure_path       alcançabilidade start -> end (BFS)
  -> pathfinder.plan_fleet   busca espaço-tempo + reservas por turno
  -> simulation.simulate     revalidação e montagem dos turnos
  -> output.format_turns     saída obrigatória no stdout
  -> renderer.render_turns   visual ANSI no stderr
  -> gui.run_gui             janela Tkinter opcional
```

A camada visual apenas lê `Network` e `list[Turn]`; ela nunca influencia o
planejamento nem a simulação. O `stdout` recebe somente as linhas de movimento.
O `stderr` recebe a visualização ANSI e as mensagens de erro. A GUI abre uma
janela separada e não escreve no `stdout`.

### 2.1 Estrutura de arquivos

```
fly_in.py              ponto de entrada e CLI
loader.py              pipeline reutilizável (parse -> plan -> simulate)
models.py              domínio: ZoneType, Zone, Connection, Network, link_key
parser.py              leitura e validação do mapa
graph.py               grafo próprio e BFS de alcançabilidade
pathfinder.py          busca espaço-tempo e planejamento da frota
reservations.py        Step, Route e ReservationTable
simulation.py          validação das rotas e construção dos turnos
output.py              formatação da saída obrigatória
renderer.py            visualização ANSI no terminal
gui.py                 visualização Tkinter opcional
Makefile               install/run/render/gui/debug/test/memcheck/lint/clean/help
README.md              documentação principal (inglês)
ARQUITETURA.md         arquitetura em português
.gitignore             artefatos ignorados pelo Git
scripts/ci.sh          verificações locais iguais às do GitHub Actions
scripts/ensure_tk.sh   verifica/instala python3-tk antes da GUI
scripts/check_memory.py verificação de vazamento de memória
maps/                  mapas de referência (easy/medium/hard/challenger)
tests/                 suíte pytest
```

### 2.2 Dependências entre módulos

As setas apontam para quem é importado:

```
fly_in.py
  -> loader.py -> parser.py, graph.py, pathfinder.py, simulation.py
  -> output.py -> simulation.py
  -> renderer.py -> models.py, simulation.py
  -> gui.py -> loader.py, models.py, simulation.py, parser.py, graph.py, pathfinder.py

pathfinder.py    -> graph.py, models.py, reservations.py
simulation.py    -> models.py, reservations.py
reservations.py  -> models.py
graph.py         -> models.py
parser.py        -> models.py
```

Não há ciclo de importação. `loader.py` não conhece `fly_in.py` nem `gui.py`.

---

## 3. `fly_in.py`

Ponto de entrada e CLI. Interpreta o caminho do mapa e as flags `--render` e
`--gui`, executa o pipeline e trata os erros de domínio sem vazar traceback.

### Constantes e variáveis

| Item | O que faz |
| --- | --- |
| `V _USAGE` | Texto de uso: `usage: fly_in.py <map> [--render] [--gui]`. |

### Funções

| Item | O que faz |
| --- | --- |
| `F _parse_args(argv)` | Percorre `argv`, aceita um caminho e as flags `--render` e `--gui`. Rejeita flags desconhecidas (`-...`), flags duplicadas e mais de um caminho. Devolve `(path, force_render, use_gui)` ou `None` em caso de uso inválido. |
| `F _stderr_is_tty()` | Devolve se `sys.stderr` é um terminal interativo. Protege contra `OSError`/`ValueError` e devolve `False` nesses casos. |
| `F main(argv) -> int` | Valida argumentos, chama `load_map`, imprime `format_turns(turns)` no `stdout`, abre a GUI se `--gui` e renderiza no `stderr` se `--render` ou se `stderr` for TTY. Devolve `0` no sucesso. |

### Tratamento de erros em `main`

| Situação | Saída | Código |
| --- | --- | --- |
| Argumentos inválidos | `_USAGE` no `stderr` | 1 |
| `FileNotFoundError` | `Error: file not found: <path>` | 1 |
| `KeyboardInterrupt` | `Interrupted` | 130 |
| `OSError`, `ParseError`, `NoPathError`, `PlanningError`, `SimulationError`, `gui.GuiError` | `Error: <mensagem>` | 1 |
| Sucesso | — | 0 |

### Bloco de execução

`if __name__ == "__main__": sys.exit(main(sys.argv[1:]))`.

---

## 4. `loader.py`

Encapsula o pipeline reutilizado pela CLI e pela GUI.

| Item | O que faz |
| --- | --- |
| `F load_map(path) -> (Network, list[Turn])` | Executa, nesta ordem: `parse_map(path)`, `ensure_path(network)`, `plan_fleet(network)` e `simulate(network, routes)`. Devolve a rede validada e os turnos simulados. Não escreve nada em `stdout`/`stderr`. |

---

## 5. `models.py`

Modelo de domínio: tipos de zona, zonas, conexões e rede.

### `C ZoneType(Enum)`

Valores e custo de travessia:

| Valor | String | Custo |
| --- | --- | --- |
| `NORMAL` | `"normal"` | 1 |
| `PRIORITY` | `"priority"` | 1 |
| `RESTRICTED` | `"restricted"` | 2 |
| `BLOCKED` | `"blocked"` | `None` (intransponível) |

| Item | O que faz |
| --- | --- |
| `M ZoneType.cost` (property) | Devolve `2` para `RESTRICTED`, `None` para `BLOCKED` e `1` para os demais. |

### `C Zone` (dataclass `frozen=True`)

Campos: `name: str`, `x: int`, `y: int`, `zone_type: ZoneType = NORMAL`,
`color: str | None = None`, `max_drones: int = 1`, `is_special: bool = False`.

| Item | O que faz |
| --- | --- |
| `M Zone.cost` (property) | Delega para `zone_type.cost`. |
| `M Zone.capacity` (property) | Devolve `None` quando `is_special` é verdadeiro (capacidade ilimitada); caso contrário devolve `max_drones`. |

### `F link_key(a, b)`

Devolve a chave canônica e independente de ordem `(menor, maior)` para um par de
zonas. É usada por parser, planejamento, reservas e simulação para que `a-b` e
`b-a` sejam a mesma conexão.

### `C Connection` (dataclass `frozen=True`)

Campos: `a: str`, `b: str`, `max_link_capacity: int = 1`.

| Item | O que faz |
| --- | --- |
| `M Connection.key` (property) | Devolve `link_key(a, b)`, a chave canônica do link. |

### `C Network` (dataclass mutável)

Campos: `zones: dict[str, Zone]`, `connections: dict[tuple[str, str], Connection]`,
`_adjacency: dict[str, list[str]]`, `start: str = ""`, `end: str = ""`,
`nb_drones: int = 0`.

| Item | O que faz |
| --- | --- |
| `M add_zone(zone)` | Registra a zona em `zones` e garante uma entrada vazia em `_adjacency`. |
| `M add_connection(connection)` | Registra a conexão pela chave canônica e atualiza a adjacência nos dois sentidos sem duplicar vizinhos. |
| `M neighbors(zone)` | Devolve uma **cópia** da lista de vizinhos (lista vazia se a zona não existe), evitando mutação externa. |

---

## 6. `parser.py`

Leitura linha a linha e validação estrita do arquivo de mapa. Cada erro carrega
o número da linha e uma mensagem.

### Constantes e variáveis

| Item | O que faz |
| --- | --- |
| `V _META_RE` | Regex `^(?P<body>.*?)\s+\[(?P<meta>[^\]]*)\]\s*$` que separa corpo e bloco `[...]`. |
| `V _ZONE_KEYS` | Conjunto `{"zone", "color", "max_drones"}` de metadados aceitos em zonas. |
| `V _CONNECTION_KEYS` | Conjunto `{"max_link_capacity"}` de metadados aceitos em conexões. |

### `C ParseError(Exception)`

| Item | O que faz |
| --- | --- |
| `M __init__(line_no, message)` | Guarda `self.line_no` e `self.message` e monta a mensagem `line <n>: <message>`. |

### Funções

| Item | O que faz |
| --- | --- |
| `F parse_map(path) -> Network` | Abre o arquivo em UTF-8 com context manager e delega para `parse_lines`. |
| `F _split_metadata(line_no, text) -> (body, meta)` | Separa o corpo do bloco de metadados. Sem colchetes, devolve `(text, "")`. Com colchetes malformados, levanta `ParseError("malformed metadata block")`. |
| `F _parse_metadata(line_no, meta) -> dict` | Quebra os tokens `chave=valor`, rejeita token sem `=`, chave/valor vazio e chave duplicada. |
| `F _parse_positive_int(line_no, value, what) -> int` | Converte para inteiro e exige valor estritamente positivo; caso contrário levanta `ParseError`. |
| `F _parse_zone(line_no, kind, body, meta) -> Zone` | Exige exatamente `nome x y`, nome sem `-`, coordenadas inteiras e metadados conhecidos. Aplica `ZoneType(value)`, `color` e `max_drones`. Marca `is_special` para `start_hub` e `end_hub`. |
| `F _parse_connection(line_no, body, meta) -> Connection` | Exige um único token `a-b`, rejeita self-connection e aplica `max_link_capacity` (padrão 1). |
| `F parse_lines(lines) -> Network` | Percorre as linhas com numeração, ignora linhas vazias e comentários (`#`), obriga `nb_drones` como primeira diretiva significativa e monta a rede com todas as validações. |

### Variáveis de estado em `parse_lines`

| Item | O que faz |
| --- | --- |
| `coordinates` | Mapa `(x, y) -> nome` para impedir coordenadas duplicadas. |
| `seen_nb_drones` | Garante exatamente um `nb_drones` e a obrigatoriedade dele. |
| `seen_start` / `seen_end` | Garantem exatamente um `start_hub` e um `end_hub`. |
| `seen_significant` | Garante que a primeira linha significativa seja `nb_drones`. |

### Validações cobertas

- primeira diretiva obrigatória `nb_drones` e valor inteiro positivo;
- exatamente um `start_hub` e um `end_hub`;
- nomes de zona únicos, sem `-`;
- coordenadas inteiras e únicas;
- metadados sintaticamente válidos, sem chave duplicada e sem chave desconhecida;
- tipos de zona restritos a `normal`, `priority`, `restricted`, `blocked`;
- capacidades (`max_drones`, `max_link_capacity`) inteiras e positivas;
- conexões apenas entre zonas já declaradas, sem self-connection e sem duplicata
  (`a-b` e `b-a` são a mesma);
- diretivas desconhecidas rejeitadas;
- ausência de `start_hub`/`end_hub` gera erro com `line_no == 0`.

Um mapa sintaticamente válido mas sem caminho **não** é erro de parsing; isso é
detectado depois por `graph.ensure_path`.

---

## 7. `graph.py`

Grafo próprio e alcançabilidade por BFS. Não usa `networkx` nem `graphlib`.

### `C NoPathError(Exception)`

Erro levantado quando não existe caminho entre `start` e `end`.

### Funções

| Item | O que faz |
| --- | --- |
| `F has_path(network) -> bool` | BFS a partir de `network.start` ignorando zonas `BLOCKED`. Devolve `False` se a zona inicial não existe ou está bloqueada; devolve `True` se `start == end`; devolve `True` ao encontrar `end`. |
| `F ensure_path(network) -> None` | Levanta `NoPathError("no path from '<start>' to '<end>'")` quando `has_path` é falso. |

---

## 8. `pathfinder.py`

Busca espaço-tempo com reservas por turno e planejamento sequencial da frota.
Estados são pares `(zona, turno)`. A fila de prioridade é `heapq`.

### `C PlanningError(Exception)`

Erro levantado quando nenhuma rota é encontrada dentro do horizonte.

### Funções

| Item | O que faz |
| --- | --- |
| `F _reconstruct(network, drone_id, end_turn, parent) -> Route` | Caminha pelos pais gravados na busca a partir de `(end, end_turn)`, reconstrói os `Step` e insere um `Step` de link no turno intermediário quando o custo de chegada foi 2 (zona restrita). Adiciona o `Step(0, zone=start)` e devolve a `Route`. |
| `F find_route(network, drone_id, reservations, horizon) -> Route` | Busca em largura de custo com `heapq` ordenado por `(turno, custo_non_priority, zona)`. Considera esperar um turno e mover para vizinhos. Respeita horizonte, capacidade de zona, capacidade de link e custo das zonas. Favorece `PRIORITY` no desempate. Levanta `PlanningError` se não houver rota. |
| `F plan_fleet(network, base_horizon=None, max_horizon=None) -> list[Route]` | Chama `ensure_path` e planeja os drones em ordem de `drone_id`. Para cada drone, tenta `find_route`; se falhar, dobra o horizonte até o limite. Reserva cada rota aprovada em `ReservationTable` antes de planejar o próximo drone. |

### Parâmetros e fórmulas de horizonte

| Item | O que faz |
| --- | --- |
| `base_horizon` | Horizonte inicial. Se `None`, usa `max(1, V + 2*D)`, com `V = len(zones)` e `D = nb_drones`. |
| `max_horizon` | Limite superior. Se `None`, usa `max(1000, 20*V + 20*D)`. |
| Dobra | Em caso de falha, `horizon = min(horizon * 2, limit)`; se `horizon >= limit`, relança `PlanningError`. |

### Estruturas internas de `find_route`

| Item | O que faz |
| --- | --- |
| `best` | Menor custo secundário conhecido para cada estado `(zona, turno)`. |
| `settled` | Estados já processados, evitando reprocessamento. |
| `parent` | Para cada estado, guarda `(zona_anterior, turno_anterior, tipo, link)`, com tipo `"wait"` ou `"move"`. |
| `heap` | Fila de prioridade de `(turno, custo_non_priority, zona)`. |
| `extra` | Custo secundário da transição: `0` para `PRIORITY`, `1` para os demais tipos. |

---

## 9. `reservations.py`

Estruturas de rota e tabela de reservas por turno.

### `C Step` (dataclass `frozen=True`)

Campos: `turn: int`, `zone: str | None = None`, `link: tuple[str, str] | None = None`.

| Item | O que faz |
| --- | --- |
| `M __post_init__()` | Garante que exatamente um entre `zone` e `link` está definido; caso contrário levanta `ValueError`. |

### `C Route` (dataclass `frozen=True`)

Campos: `drone_id: int`, `steps: tuple[Step, ...]`.

| Item | O que faz |
| --- | --- |
| `M arrival_turn` (property) | Devolve o turno do último passo, ou `0` se a rota estiver vazia. |

### `C ReservationTable` (dataclass mutável)

Campos: `network: Network`, `zone_use: dict[tuple[str, int], int]`,
`link_use: dict[tuple[tuple[str, str], int], int]`.

| Item | O que faz |
| --- | --- |
| `M can_use_zone(zone, turn) -> bool` | Sempre permite `start` e `end`. Para as demais, consulta `capacity` da zona (se `None`, ilimitada) e compara com `zone_use[(zone, turn)]`. |
| `M can_use_link(link, turn) -> bool` | Canoniza o link com `link_key`; devolve `False` se a conexão não existe e compara o uso com `max_link_capacity`. |
| `M reserve_step(step)` | Incrementa `zone_use` ou `link_use` para o passo. Não registra `start` nem `end`. |
| `M reserve_route(route)` | Reserva todos os passos e também o link implícito de cada movimento normal (dois `zone` consecutivos em turnos consecutivos e zonas diferentes). |

---

## 10. `simulation.py`

Revalidação independente das rotas e construção da linha do tempo simultânea.

### `C SimulationError(Exception)`

Erro levantado quando as rotas não podem ser simuladas com segurança.

### `C Move` (dataclass `frozen=True`)

Campos: `drone_id: int`, `zone: str | None = None`,
`link: tuple[str, str] | None = None`.

| Item | O que faz |
| --- | --- |
| `M __post_init__()` | Garante que exatamente um entre `zone` e `link` está definido. |

### `C Turn` (dataclass `frozen=True`)

Campos: `number: int`, `moves: tuple[Move, ...]`.

### Funções

| Item | O que faz |
| --- | --- |
| `F _other_endpoint(link, zone) -> str` | Devolve a outra ponta de um link em relação a `zone`; levanta `SimulationError` se `zone` não pertence ao link. |
| `F _validate_normal_move(network, source, target)` | Verifica que o destino custa 1, é vizinho de `source` e que a conexão existe. |
| `F _validate_link_departure(network, source, link)` | Verifica que o link existe e leva a uma zona de custo 2 (restrita). |
| `F _validate_link_arrival(network, link, source, target)` | Exige `source`, confere que `target` é a outra ponta do link e que a zona custa 2. |
| `F _validate_transition(network, previous, step, source_zone)` | Valida um par consecutivo: link após link é proibido; zona->zona exige turno consecutivo e movimento normal; zona->link exige partida no turno seguinte; link->zona exige chegada exatamente no turno seguinte. |
| `F _validate_routes(network, routes)` | Confere quantidade de rotas igual a `nb_drones`, IDs únicos, rota não vazia, início em `turn 0` na zona `start`, fim na zona `end`, turnos estritamente crescentes e todas as transições. |
| `F _bump_zone(network, zone_use, zone, turn)` | Incrementa o uso da zona e levanta `SimulationError` se exceder a capacidade. Ignora `start`/`end`. |
| `F _bump_link(network, link_use, link, turn)` | Canoniza o link, incrementa o uso e verifica existência e `max_link_capacity`. |
| `F _check_capacity(network, routes)` | Reúne o uso de zonas, passos de link e links implícitos de movimentos normais de toda a frota, chamando `_bump_zone`/`_bump_link`. |
| `F _build_turns(routes, total, max_idle_turns) -> list[Turn]` | Converte passos em movimentos visíveis por turno (esperas não viram `Move`), gera turnos de `1` até `total`, mantém turnos vazios e levanta `SimulationError("deadlock...")` após `max_idle_turns` turnos ociosos consecutivos. |
| `F simulate(network, routes, max_idle_turns=1000) -> list[Turn]` | Executa `_validate_routes`, `_check_capacity` e `_build_turns` até o maior `arrival_turn` da frota. |

### Regras centrais

- Todos os movimentos de um turno partem do estado do início do turno.
- Quem sai libera a vaga para quem entra no mesmo turno.
- `max_drones` limita ocupação por zona e por turno; `start`/`end` são ilimitados.
- `max_link_capacity` é compartilhada nos dois sentidos.
- Zona restrita custa 2 turnos: ocupa o link no turno de partida e chega no
  turno seguinte; não se espera no link.
- Zona bloqueada nunca é usada.
- A timeline sempre começa no turno 1 (o turno 0 é apenas o estado inicial).

---

## 11. `output.py`

Formatação da saída obrigatória consumida pela avaliação.

| Item | O que faz |
| --- | --- |
| `F _format_move(move) -> str` | Gera `D<id>-<zona>` para chegada a zona, `D<id>-<a>-<b>` para trânsito em link (extremos canônicos) e `D<id>` como fallback. |
| `F format_turns(turns) -> str` | Junta os movimentos de cada turno com espaço e os turnos com `\n`, sem newline final. Turno sem movimentos vira linha vazia. |

---

## 12. `renderer.py`

Visualização ANSI no terminal. Escreve no `stderr` por padrão e nunca no
`stdout`. Erros de I/O no stream são ignorados.

### Constantes

| Item | O que faz |
| --- | --- |
| `V _RESET` | Sequência ANSI de reset (`\x1b[0m`). |
| `V _NAMED_COLORS` | Dicionário de palavras de cor conhecidas para índices da paleta 256 cores (preto, cinza, vermelho, verde, azul, roxo, entre outras). |

### Funções e classe

| Item | O que faz |
| --- | --- |
| `F _color_code(word) -> int` | Devolve um índice de 256 cores para uma palavra. Nomes conhecidos usam `_NAMED_COLORS`; palavras desconhecidas são convertidas deterministicamente pela soma dos códigos dos caracteres. |
| `C _Painter` (dataclass `frozen=True`) | Aplica estilo ANSI opcional. Campo `enabled: bool`. |
| `M _Painter._wrap(text, code)` | Envolve o texto em um código SGR quando `enabled`; caso contrário devolve o texto puro. |
| `M _Painter.bold(text)` | Texto em negrito. |
| `M _Painter.dim(text)` | Texto esmaecido. |
| `M _Painter.zone(text, zone)` | Colore o texto com a cor declarada da zona, ou deixa neutro. |
| `M _Painter.drone(drone_id, zone)` | Renderiza `D<id>`, tingido pela cor da zona de destino quando houver. |
| `F _header(network, painter) -> str` | Monta a linha de título `FLY-IN · start → end · N drones`. |
| `F _move_token(painter, network, move) -> (plain, styled)` | Devolve as formas pura e estilizada de um movimento: `D<id>→zona` ou `D<id>⇢a↔b` para trânsito restrito. |
| `F _turn_prefix(painter, number, pad) -> (plain, styled, cont_plain, cont_styled)` | Monta os prefixos `T<n>` e de continuação para quebra de linha. |
| `F _pack_moves(plain_prefix, styled_prefix, plain_continuation, styled_continuation, tokens, width) -> list[str]` | Empacota tokens em linhas que cabem na largura do terminal. |
| `F _collect_zones(network, turns) -> (colored, uncolored, has_link)` | Coleta zonas usadas, agrupadas por palavra de cor; devolve também zonas sem cor e se houve trânsito em link. |
| `F register(name)` (aninhada em `_collect_zones`) | Registra uma zona uma única vez, separando-a em `uncolored` quando não tem cor ou agrupando pela palavra de cor normalizada. |
| `F _uniform_note(zones) -> (note, type_tag, capacity_tag)` | Devolve uma nota comum de tipo/capacidade quando todas as zonas do grupo compartilham o mesmo tipo/capacidade. |
| `F _zone_note(zone, type_tag, capacity_tag) -> str` | Nota individual de tipo/capacidade para grupos mistos. |
| `F _legend_lines(network, turns, painter) -> list[str]` | Monta a legenda compacta por cor, com marcadores, nomes e notas, além do aviso de trânsito restrito. |
| `F _render(network, turns, stream, painter)` | Compõe o cabeçalho, a régua, uma linha por turno (com `· idle` para turnos vazios), a legenda e a linha final `Makespan: N`. |
| `F render_turns(network, turns, stream=None, use_color=None)` | Ponto público. Usa `sys.stderr` quando `stream` é `None`. Se `use_color` é `None`, liga a cor apenas quando o stream é TTY. Engole `OSError`/`ValueError` para não falhar uma execução válida. |

### Elementos visuais textuais

- `→` indica chegada a zona; `⇢a↔b` indica trânsito dentro de um link.
- Turnos ociosos mostram `· idle`.
- A legenda agrupa por cor e mostra tipo/capacidade.
- A última linha mostra `Makespan: N`.

---

## 13. `gui.py`

Visualização Tkinter opcional. O `tkinter` só é importado dentro de `run_gui`,
portanto importar o módulo funciona em ambientes sem toolkit. A GUI inclui um
seletor de mapas que recarrega o mapa via `loader.load_map`.

### Constantes de estado e estilo

| Item | O que faz |
| --- | --- |
| `V _NEUTRAL` | `#9aa0a6`, cor neutra para zonas sem cor. |
| `V _INK` | `#1f2937`, cor principal de texto. |
| `V _MUTED` | `#64748b`, texto secundário. |
| `V _APP_BG` | `#e9eef6`, fundo da aplicação. |
| `V _PANEL_BG` | `#ffffff`, fundo de painéis. |
| `V _CANVAS_BG` | `#fbfcfe`, fundo do canvas. |
| `V _GRID` | `#e6ebf3`, cor da grade de pontos. |
| `V _EDGE` | `#94a3b8`, cor das conexões. |
| `V _ACCENT` | `#2563eb`, azul de destaque. |
| `V _SANS` | `"DejaVu Sans"`, fonte sem serifa. |
| `V _MONO` | `"DejaVu Sans Mono"`, fonte monoespaçada. |
| `V _CANVAS_W` / `V _CANVAS_H` | `1000` e `700`, dimensões do canvas. |
| `V _MAP_LEFT` / `V _MAP_RIGHT` | `70.0` e `930.0`, limites horizontais da área do mapa. |
| `V _MAP_TOP` / `V _MAP_BOTTOM` | `84.0` e `540.0`, limites verticais da área do mapa. |
| `V _MAP_PAD` | `48.0`, margem interna da projeção. |
| `V _LEGEND_TOP` | `590.0`, topo da legenda. |
| `V _DRONE_RADIUS` / `V _DRONE_SPREAD` | `10.0` e `14.0`, raio e afastamento dos drones. |
| `V _FRAME_MS` | `700`, intervalo de animação em milissegundos. |
| `V _LABEL_FONT_SIZE` | `9`, tamanho da fonte dos rótulos. |
| `V _LABEL_CHAR_WIDTH` | `5.4`, largura estimada por caractere. |
| `V _LABEL_HEIGHT` | `13.0`, altura estimada do rótulo. |
| `V _LABEL_REACH` | `32.0`, distância preferida do rótulo ao centro. |
| `V _LABEL_GAP` | `3.0`, espaçamento mínimo entre rótulos. |
| `V _LABEL_ROWS` | `24`, número de linhas candidatas acima/abaixo. |
| `V _LABEL_GRID_STEP` | `6.0`, passo da varredura em grade. |
| `V _LEADER` | `#cbd5e1`, cor das linhas-guia. |
| `V _REPO_ROOT` | Diretório do próprio `gui.py`, usado para descobrir mapas. |
| `V _Rect` / `V _Point` | Apelidos de tipo para retângulos e pontos. |

### `C GuiError(Exception)`

Erro levantado quando o visualizador não pode ser iniciado (sem Tkinter ou sem
display).

### Funções puras (testáveis sem Tkinter)

| Item | O que faz |
| --- | --- |
| `F _scale(value, low, high, start, end) -> float` | Projeta uma coordenada na área de desenho com margem fixa. Se `high == low`, devolve o centro. |
| `F _label_sizes(names) -> list[(w, h)]` | Estima o tamanho de cada rótulo sem usar Tk. |
| `F _rect(center, size) -> _Rect` | Retângulo alinhado aos eixos coberto por um rótulo centrado. |
| `F _inside(rect, bounds) -> bool` | Indica se um retângulo está totalmente contido nos limites. |
| `F _overlaps(first, second, gap) -> bool` | Indica se dois retângulos se sobrepõem considerando um espaçamento. |
| `F _label_candidates(anchor, size) -> list[_Point]` | Candidatos de posição na ordem de preferência: abaixo, acima, direita, esquerda e linhas verticais mais distantes. |
| `F _grid_candidates(size, bounds) -> list[_Point]` | Varredura determinística em grade de centros dentro dos limites. |
| `F _clamp_center(center, size, bounds) -> _Point` | Ajusta o centro para manter o retângulo dentro dos limites. |
| `F place_labels(anchors, sizes, bounds) -> list[_Point]` | Posiciona um rótulo por âncora sem sobreposição, mantendo tudo dentro dos limites. Determinístico; usa candidatos, grade e por fim `_clamp_center`. |
| `F list_maps(root) -> list[(label, path)]` | Descobre `*.txt` em `root/maps` (ou em `root` se `maps` não existir), devolve pares `(label, caminho absoluto)` ordenados por label. |
| `F _select_map_label(choices, path) -> str | None` | Devolve o label do seletor correspondente ao caminho ativo, ou `None`. |
| `F _reload_state(path) -> (Network, list[Turn], int)` | Chama `loader.load_map(path)` e devolve `(network, turns, 0)` com o índice resetado. |
| `F _derived_hex(word) -> str` | Gera uma cor hexadecimal estável a partir dos códigos dos caracteres da palavra. |

### `C _GuiApp`

Estado da janela, canvas, controles e animação.

| Item | O que faz |
| --- | --- |
| `M __init__(tk_module, ttk_module, root, network, turns, path=None)` | Guarda módulos, rede, turnos, caminho, índice, estado de reprodução e timer. Descobre mapas com `list_maps(_REPO_ROOT)`, monta `_path_by_label`, seleciona o label atual, calcula centros e constrói a raiz e os widgets. |
| `M start()` | Registra o fechamento da janela, desenha o primeiro quadro e entra no `mainloop`. |
| `M _compute_centers() -> dict[str, (x, y)]` | Projeta cada zona de `network.zones` no canvas com `_scale`. |
| `M _make_root()` | Configura título, fundo e tema `clam`; define estilos ttk (títulos, textos, botões, status, erro). |
| `M _build_widgets()` | Cria cabeçalho, seletor de mapa (`Combobox` readonly), canvas, botões Anterior/Play/Próximo, indicador de turno, Makespan e status. |
| `M _subtitle_text() -> str` | Texto do cabeçalho com `start → end · N drones`. |
| `M _on_map_selected(event)` | Lê o label escolhido, pausa, recarrega via `_reload_state`, atualiza rede/turnos/caminho/índice/centros, reseta rótulos e redesenha. Em erro, mostra status e restaura o seletor anterior. |
| `M _set_status(text, error)` | Define o texto de status e troca o estilo entre erro (vermelho) e normal. |
| `M _redraw()` | Limpa o canvas e redesenha fundo, conexões, rótulos, linhas-guia, zonas, legenda, drones e contador. |
| `M _layout_labels()` | Calcula posições sem colisão para todos os rótulos com `place_labels`. |
| `M _draw_leaders()` | Desenha linhas-guia finas entre zonas e rótulos deslocados. |
| `M _ray_point(start, target, distance) -> _Point` | Ponto a `distance` de `start` na direção de `target`. |
| `M _label_edge(label, size, target) -> _Point` | Ponto onde a reta do centro do rótulo encontra sua borda. |
| `M _zone_radius(zone) -> float` | Raio do marcador: `26.0` para zona especial, `22.0` caso contrário. |
| `M _draw_background()` | Desenha a grade de pontos de fundo. |
| `M _draw_connections()` | Desenha cada conexão como linha suave entre centros. |
| `M _draw_zones()` | Desenha todas as zonas com posição conhecida. |
| `M _draw_zone(zone, center)` | Desenha o marcador, o contorno, pistas de tipo (estrela de prioridade, X de bloqueada, contorno tracejado de restrita), anel e legenda `START`/`END`, além do nome. |
| `M _zone_style(zone) -> (outline, width, dash)` | Cor, espessura e tracejado do contorno conforme tipo e papéis de start/end. |
| `M _special_accent(zone) -> str` | Cor do anel de start (`#059669`) ou end (`#dc2626`). |
| `M _resolve_color(zone) -> str` | Cor Tk utilizável: cor declarada se válida, `_derived_hex` se desconhecida, `_NEUTRAL` se ausente. |
| `M _draw_legend()` | Desenha a legenda de cores e nomes abaixo do mapa, quebrando linha quando necessário. |
| `M _legend_name(zone) -> str` | Nome da zona, com o tipo entre parênteses quando não é `NORMAL`. |
| `M _draw_drones()` | Desenha cada drone na posição mais recente; drones no mesmo ponto são distribuídos em círculo. |
| `M _positions(index) -> dict[int, (x, y)]` | Recalcula a posição de cada drone após o turno `index`, aplicando os `Move` até ali. |
| `M _move_point(move) -> (x, y) | None` | Ponto do canvas de um `Move`: centro da zona ou ponto médio do link. |
| `M _makespan() -> int` | Número do último turno, ou `0`. |
| `M _update_labels()` | Atualiza o contador `T atual/makespan`. |
| `M _on_prev()` | Pausa e recua um turno, se possível, redesenha. |
| `M _on_next()` | Pausa e avança um turno, se possível, redesenha. |
| `M _on_play()` | Alterna reprodução; se estiver no fim, reinicia do turno 0; agenda o próximo quadro. |
| `M _pause()` | Para a reprodução, cancela o timer pendente e restaura o texto `Play`. |
| `M _schedule()` | Agenda `_tick` após `_FRAME_MS`. |
| `M _tick()` | Avança um quadro se estiver reproduzindo; para no fim. |
| `M _on_close()` | Pausa, cancela timers e destrói a janela. |

### `F run_gui(network, turns, path=None)`

Importa `tkinter` e `ttk` de forma preguiçosa. Levanta `GuiError("GUI requires
tkinter (install python3-tk)")` se o import falhar e `GuiError("cannot open
window (no display)")` se `tk.Tk()` falhar. Cria `_GuiApp` e chama `start`.

---

## 14. `Makefile`

Alvo padrão: `help`. Usa `.PHONY` para todos os alvos e aliases.

### Variáveis

| Item | O que faz |
| --- | --- |
| `V PYTHON ?= python3` | Interpretador usado nos alvos; pode ser sobrescrito. |
| `V MAP` | Caminho do mapa. Padrão `maps/easy/01_linear_path.txt`; `MAP=` na linha de comando tem prioridade sobre os aliases. |
| `V MAP_<alias>` | Caminho de cada um dos dez aliases (`MAP_linear`, `MAP_fork`, etc.). |
| `V MAP_ALIASES` | Lista `linear fork capacity trap loop puzzle maze hell ultimate challenger`. |
| `V _ALIAS_GOALS` | Filtra os aliases presentes em `MAKECMDGOALS`; o primeiro seleciona `MAP`. |

### Alvos

| Item | O que faz |
| --- | --- |
| `help` | Mostra ajuda em português com alvos, mapas, exemplos e variáveis. É o alvo padrão. |
| `install` | Instala `flake8`, `mypy` e `pytest` via `pip`. |
| `run` | Executa `$(PYTHON) fly_in.py $(MAP)`. |
| `render` | Executa com `--render`, forçando a visualização ANSI. |
| `gui` | Chama `scripts/ensure_tk.sh "$(PYTHON)"` e executa com `--gui`. |
| `debug` | Executa sob `pdb`. |
| `test` | Executa `python -m pytest -q`. |
| `memcheck` | Executa `scripts/check_memory.py`. |
| `clean` | Remove `__pycache__`, `.mypy_cache`, `.pytest_cache` e `tests/__pycache__`. |
| `lint` | `flake8 .` e `mypy` com as flags do subject. |
| `lint-strict` | `flake8 .` e `mypy --strict`. |
| `<alias>` | Alvo vazio (`@:`) que apenas seleciona `MAP` antes de outro alvo. |

### Aliases de mapa

| Alias | Arquivo | Drones | Turnos |
| --- | --- | ---: | ---: |
| `linear` | `maps/easy/01_linear_path.txt` | 2 | 4 |
| `fork` | `maps/easy/02_simple_fork.txt` | 4 | 4 |
| `capacity` | `maps/easy/03_basic_capacity.txt` | 4 | 4 |
| `trap` | `maps/medium/01_dead_end_trap.txt` | 5 | 8 |
| `loop` | `maps/medium/02_circular_loop.txt` | 6 | 10 |
| `puzzle` | `maps/medium/03_priority_puzzle.txt` | 5 | 6 |
| `maze` | `maps/hard/01_maze_nightmare.txt` | 8 | 13 |
| `hell` | `maps/hard/02_capacity_hell.txt` | 12 | 16 |
| `ultimate` | `maps/hard/03_ultimate_challenge.txt` | 15 | 26 |
| `challenger` | `maps/challenger/01_the_impossible_dream.txt` | 25 | 43 |

Exemplos: `make run puzzle`, `make render hell`, `make gui challenger`,
`make run MAP=maps/easy/02_simple_fork.txt`.

---

## 15. `README.md`

Documentação principal em inglês. Seções:

| Item | O que faz |
| --- | --- |
| Description | Explica o problema, as quatro camadas e a separação `stdout`/`stderr`. |
| Instructions | Requisitos, início rápido, alvos do Makefile, variável `MAP`, aliases, flags de CLI e Tkinter opcional. |
| Resources | Referências e declaração de uso de IA. |
| Algorithm & Implementation Strategy | Parsing, grafo próprio, busca espaço-tempo, tabela de reservas, planejamento sequencial priorizado, simulação, custos/capacidades e complexidade. |
| Visual Representation | Renderer ANSI, GUI Tkinter, seletor de mapa e justificativa das duas visões. |
| Example input and output | Mapa de exemplo com gargalo e a saída correspondente. |
| Team & Project Management | Equipe, planejamento, pontos fortes, melhorias e ferramentas. |

---

## 16. `ARQUITETURA.md`

Documento de arquitetura em português. Seções:

| Item | O que faz |
| --- | --- |
| 1. Visão geral | Pipeline puro e separação entre núcleo e visualização. |
| 2. Estrutura de arquivos | Lista de módulos e dependências entre eles. |
| 3. Fluxo principal | Passo a passo de `fly_in.main`. |
| 4. Modelo de domínio | `ZoneType`, `Zone`, `Connection`, `Network`. |
| 5. Parser e validação | Regras de sintaxe, unicidade e capacidades. |
| 6. Alcançabilidade | BFS de `graph.py`. |
| 7. Planejamento | Busca espaço-tempo, reservas e complexidade. |
| 8. Simulação | Regras de simultaneidade, capacidades e zonas restritas. |
| 9. Saída | Formato obrigatório. |
| 10. Visualização ANSI | Comportamento do renderer. |
| 11. Interface gráfica | Componentes e controles da GUI. |
| 12. Erros e códigos de saída | Tabela de situações, canais e exit codes. |
| 13. Makefile e CI | Alvos e scripts de verificação. |
| 14. Testes | Cobertura da suíte. |
| 15. Decisões de projeto | Grafo próprio, imutabilidade e chave canônica. |
| 16. Diagrama de sequência | Visão resumida do fluxo. |

---

## 17. `.gitignore`

Ignora artefatos de build, caches e ambientes locais:

| Item | O que faz |
| --- | --- |
| `__pycache__/` e `*.pyc` | Bytecode Python. |
| `.mypy_cache/` e `.pytest_cache/` | Caches de ferramentas. |
| `dist/`, `build/`, `*.egg-info/` | Artefatos de empacotamento. |
| `venv/`, `.venv/` | Ambientes virtuais. |
| `ROTEIRO_TESTES.md` | Roteiro local de testes, não versionado. |

---

## 18. `scripts/ci.sh`

Script de verificação local equivalente ao GitHub Actions. Usa
`set -euo pipefail` e a variável `PYTHON` (padrão `python3`).

| Item | O que faz |
| --- | --- |
| Versão do Python | Exige Python 3.10 ou superior. |
| Lista de arquivos | Coleta `*.py` rastreados via `git ls-files` ou, fora de um repositório Git, via `find` (ignorando `.git`, `venv`, `.venv`). |
| Sem arquivos | Se não houver `.py`, encerra com sucesso pulando lint/testes (fase inicial). |
| Bibliotecas proibidas | Rejeita importações de `networkx` ou `graphlib`. |
| flake8 | Executa `flake8` nos arquivos Python. |
| mypy | Executa as flags do subject: `--warn-return-any`, `--warn-unused-ignores`, `--ignore-missing-imports`, `--disallow-untyped-defs`, `--check-untyped-defs`. |
| pytest | Executa `pytest -q` se houver testes em `tests/` ou na raiz. |
| Mensagem final | Imprime confirmação de que todas as verificações passaram. |

O workflow `.github/workflows/ci.yml` roda esse script em pull requests e pushes
para `main`, e também por `workflow_dispatch`, em Ubuntu com Python 3.10.

---

## 19. `scripts/ensure_tk.sh`

Garante que o interpretador consegue importar `tkinter` antes de `make gui`.

| Item | O que faz |
| --- | --- |
| `V python_bin` | Primeiro argumento ou `python3` por padrão. |
| Verificação | Executa `"$python_bin" -c "import tkinter"`; se funcionar, sai com `0`. |
| Root | Se `id -u` for `0`, tenta `apt-get update` e `apt-get install -y python3-tk`. |
| Sudo | Se houver `sudo` e `sudo -n true` funcionar, repete a instalação com `sudo`. |
| Falha | Explica que `python3-tk` é pacote de sistema, sugere pedir instalação ao responsável e usar `make run` (ANSI), saindo com `1`. |

---

## 20. `scripts/check_memory.py`

Verificação de vazamento de memória executada por `make memcheck`.

### Constantes

| Item | O que faz |
| --- | --- |
| `V _MAP` | Mapa usado: `maps/hard/02_capacity_hell.txt`. |
| `V _WARMUP` | `3`, execuções de aquecimento antes da linha de base. |
| `V _ITERATIONS` | `30`, execuções medidas. |
| `V _TRACKED` | Classes monitoradas: `Network`, `Route`, `Step`, `Turn`, `Move`. |

### Funções

| Item | O que faz |
| --- | --- |
| `F _run_once()` | Executa o pipeline completo uma vez (`parse_map`, `ensure_path`, `plan_fleet`, `simulate`) e libera os resultados. |
| `F _count_tracked() -> dict[str, int]` | Faz `gc.collect()` e conta instâncias vivas de cada classe monitorada. |
| `F main() -> int` | Aquece, mede a linha de base, roda as iterações com `tracemalloc`, conta de novo e imprime baseline, contagem final e memória atual/pico. Se alguma contagem crescer, reporta vazamento e devolve `1`; caso contrário devolve `0`. |

O script insere a raiz do repositório em `sys.path` antes de importar os módulos.

---

## 21. `tests/`

Suíte com **120 testes** confirmados por
`PATH="$PWD/venv/bin:$PATH" pytest -q` (120 passed). Cada arquivo abaixo lista
os testes por nome quando isso ajuda na defesa.

### `tests/support.py`

| Item | O que faz |
| --- | --- |
| `V ROOT` | Raiz do repositório (`parents[1]` do arquivo). |
| `V MAPS` | Diretório `ROOT / "maps"`. |
| `F write_map(tmp_path, text) -> Path` | Escreve texto dedentado em UTF-8 em `tmp_path/map.txt`. |
| `F load_map(*parts) -> Network` | Parseia um mapa localizado em `MAPS.joinpath(*parts)`. |

### `tests/test_fly_in.py` (6 testes)

Cobre a CLI: execução válida, ausência de argumento, arquivo inexistente, mapa
inválido, mapa desconectado e `KeyboardInterrupt` (exit 130).

Testes: `test_main_easy_map`, `test_main_missing_argument`,
`test_main_file_not_found`, `test_main_invalid_map`,
`test_main_disconnected_map`, `test_main_keyboard_interrupt`.

### `tests/test_graph.py` (4 testes)

Cobre BFS e `ensure_path`: mapa conectado, desconectado, caminho que só passaria
por zona bloqueada e ligação direta start-end.

Testes: `test_connected_easy_map`, `test_disconnected_map`,
`test_only_path_through_blocked`, `test_direct_end`.

### `tests/test_gui.py` (10 testes)

Cobre a flag `--gui`, falha de GUI, parsing de flags, descoberta de mapas,
seleção de label, recarga de estado e posicionamento de rótulos (sobreposição,
limites e determinismo). Não importa `tkinter`.

Testes: `test_main_gui_calls_runner`, `test_main_gui_error_returns_1`,
`test_parse_args_gui_flag`, `test_list_maps_lists_reference_maps`,
`test_list_maps_accepts_maps_directory`, `test_select_map_label_matches_path`,
`test_reload_state_resets_index`, `test_place_labels_avoids_overlap`,
`test_place_labels_stay_inside_bounds`, `test_place_labels_deterministic`.

Helpers de teste (mocks e utilitários, não são código de produção):

| Item | O que faz |
| --- | --- |
| `F fake_runner(network, turns, path)` | Mock de `gui.run_gui` que registra a chamada para verificar a flag `--gui`. |
| `F boom(network, turns, path)` | Mock que levanta `gui.GuiError("boom")` para testar o tratamento de erro da GUI. |
| `F fake_load(path)` | Mock de `loader.load_map` que registra o caminho e devolve dados fixos. |
| `F _label_rects(positions, sizes)` | Utilitário que converte centros e tamanhos de rótulos em retângulos. |
| `F _intersects(first, second)` | Utilitário que indica se dois retângulos compartilham área. |

### `tests/test_loader.py` (4 testes)

Cobre o pipeline de `load_map`: equivalência com o pipeline direto, silêncio em
`stdout`/`stderr`, arquivo ausente e mapa desconectado.

Testes: `test_load_map_matches_direct_pipeline`, `test_load_map_is_silent`,
`test_load_map_missing_file`, `test_load_map_disconnected`.

### `tests/test_memory.py` (2 testes)

Cobre coletabilidade dos objetos do pipeline e ausência de acúmulo em execuções
repetidas.

Testes: `test_pipeline_objects_are_collectable`,
`test_repeated_runs_do_not_accumulate`.

Helpers de teste (utilitário, não é código de produção):

| Item | O que faz |
| --- | --- |
| `F _tracked_counts()` | Faz `gc.collect()` e conta instâncias vivas de `Network`, `Route` e `Turn` para comparar execuções. |

### `tests/test_models.py` (8 testes)

Cobre custos de `ZoneType`, capacidade padrão e especial de `Zone`, delegação de
`Zone.cost`, simetria de `Connection.key` e `link_key`, adjacência da `Network`
e cópia devolvida por `neighbors`.

Testes: `test_zone_type_costs`, `test_zone_default_capacity`,
`test_zone_special_capacity`, `test_zone_cost_delegates`,
`test_connection_key_symmetry`, `test_network_adjacency`,
`test_neighbors_returns_copy`, `test_link_key_symmetry`.

### `tests/test_output.py` (3 testes)

Cobre formatação do mapa fácil, formatação de trânsito restrito e turno vazio.

Testes: `test_easy_formatting`, `test_restricted_formatting`,
`test_empty_turn_formatting`.

### `tests/test_parser.py` (33 testes com parametrizações)

Cobre o exemplo oficial, comentários/linhas em branco, `nb_drones` ausente/fora
de ordem/duplicado/inválido, nomes e coordenadas duplicados, nome com dash,
formato de hub, tipo de zona inválido, metadados desconhecidos/duplicados/sem
`=`, bloco malformado, capacidades não positivas, metadados de conexão,
conexão com zona desconhecida, duplicata reversa, self-connection, formatos de
conexão, start/end ausentes ou duplicados, `max_drones` ignorado em start hub e
formatação de `ParseError`.

Testes: `test_official_example`, `test_comments_and_blank_lines`,
`test_missing_nb_drones`, `test_nb_drones_not_first`,
`test_duplicate_nb_drones`, `test_invalid_nb_drones` (4 casos),
`test_duplicate_zone_name`, `test_duplicate_coordinates`,
`test_zone_name_with_dash`, `test_zone_wrong_token_count`,
`test_invalid_zone_type`, `test_unknown_zone_metadata`,
`test_duplicate_metadata_key`, `test_metadata_token_without_equals`,
`test_malformed_metadata_block`, `test_max_drones_non_positive` (2 casos),
`test_max_link_capacity_non_positive` (2 casos),
`test_unknown_connection_metadata`, `test_connection_unknown_zone`,
`test_duplicate_connection_reversed`, `test_self_connection`,
`test_connection_format` (2 casos), `test_missing_start_hub`,
`test_missing_end_hub`, `test_duplicate_start_hub`,
`test_start_hub_max_drones_ignored`, `test_parse_error_string`.

### `tests/test_pathfinder.py` (5 testes)

Cobre rota linear, passo de trânsito restrito, desempate por prioridade, desvio
de zona bloqueada e horizonte insuficiente.

Testes: `test_easy_linear_route`, `test_restricted_transit_step`,
`test_priority_tie_break`, `test_blocked_zone_avoidance`,
`test_horizon_too_small`.

### `tests/test_planner.py` (6 testes)

Cobre os três mapas fáceis (makespan 4), rede desconectada, determinismo e
capacidade de link no medium 03. Inclui os helpers `makespan` e
`assert_reservations_valid`.

Testes: `test_easy_maps_finish_in_four_turns` (3 casos),
`test_disconnected_fleet_raises`, `test_planning_is_deterministic`,
`test_medium03_link_capacity`.

### `tests/test_regression.py` (10 testes)

Regressão de todos os mapas oficiais: cada um deve atingir o makespan esperado,
de forma determinística, com todas as reservas válidas. O helper
`assert_reservations_valid` refaz as reservas e confere capacidades.

Teste: `test_official_map_regression`, parametrizado com os dez mapas e os
makespans `4, 4, 4, 8, 10, 6, 13, 16, 26, 43`.

### `tests/test_renderer.py` (12 testes)

Cobre ausência de ANSI no modo puro, cor forçada, cor desligada fora de TTY,
determinismo, cor desconhecida, token de trânsito restrito, `stdout` intocado,
stream quebrado, destino padrão `stderr`, turno ocioso, timeline vazia
(makespan 0) e falha de `isatty`. Usa as classes auxiliares `_Broken` e
`_NoIsatty`.

Testes: `test_plain_render_has_no_ansi`, `test_forced_color_adds_ansi`,
`test_default_color_off_for_non_tty`, `test_render_is_deterministic`,
`test_unknown_color_is_deterministic`, `test_restricted_link_token`,
`test_render_never_writes_stdout`, `test_broken_stream_does_not_raise`,
`test_default_stream_is_stderr`, `test_idle_turn_renders_marker`,
`test_empty_turns_makespan_zero`, `test_isatty_error_disables_color`.

### `tests/test_reservations.py` (9 testes)

Cobre `Step` (exatamente um alvo), `arrival_turn`, capacidades de zona 1 e 2,
start/end sempre livres, capacidade e simetria de link, link inexistente e
reserva completa de uma rota. Usa o helper `make_network`.

Testes: `test_step_requires_exactly_one_target`, `test_route_arrival_turn`,
`test_zone_capacity_one`, `test_zone_capacity_two`,
`test_start_and_end_always_free`, `test_link_capacity_and_symmetry`,
`test_link_capacity_one_rejects_second`, `test_unknown_link_is_not_usable`,
`test_reserve_route_reserves_every_step`.

### `tests/test_simulation.py` (8 testes)

Cobre turnos exatos do easy 01, turnos exatos de trânsito restrito, overflow de
capacidade de link, rota que não termina no end, detecção de deadlock e os três
mapas fáceis com 4 turnos. Inclui `make_line_network` e as constantes
`EASY_EXPECTED` e `RESTRICTED_EXPECTED`.

Testes: `test_easy01_exact_turns`, `test_restricted_map_exact_turns`,
`test_link_capacity_overflow`, `test_route_not_ending_at_end`,
`test_deadlock_detection`, `test_all_easy_maps_have_four_turns` (3 casos).

### `tests/__init__.py`

Torna `tests` um pacote Python (docstring apenas).

---

## 22. `maps/` e `maps/README.md`

Organização em quatro categorias: `easy/`, `medium/`, `hard/` e `challenger/`.
São dez mapas de referência usados pelos testes de regressão.

| Mapa | Drones | Zonas | Conexões | Turnos |
| --- | ---: | ---: | ---: | ---: |
| `easy/01_linear_path.txt` | 2 | 4 | 3 | 4 |
| `easy/02_simple_fork.txt` | 4 | 5 | 5 | 4 |
| `easy/03_basic_capacity.txt` | 4 | 4 | 3 | 4 |
| `medium/01_dead_end_trap.txt` | 5 | 6 | 5 | 8 |
| `medium/02_circular_loop.txt` | 6 | 7 | 7 | 10 |
| `medium/03_priority_puzzle.txt` | 5 | 7 | 7 | 6 |
| `hard/01_maze_nightmare.txt` | 8 | 17 | 22 | 13 |
| `hard/02_capacity_hell.txt` | 12 | 15 | 21 | 16 |
| `hard/03_ultimate_challenge.txt` | 15 | 31 | 37 | 26 |
| `challenger/01_the_impossible_dream.txt` | 25 | 54 | 70 | 43 |

O `maps/README.md` descreve as categorias, os tipos de desafio (becos sem saída,
ciclos, capacidades de zona/link, tipos de zona e topologias complexas), a
estratégia de teste (fácil -> médio -> difícil -> ultimate) e benchmarks
esperados. Ele também alerta que o mapa challenger é um desafio de pesquisa e
que o recorde da implementação de referência é 45 turnos.

---

## 23. Fluxo detalhado `main -> load_map -> ... -> saída`

```
fly_in.main(argv)
  |
  +-- _parse_args(argv)
  |     -> (path, force_render, use_gui) ou None
  |
  +-- loader.load_map(path)
  |     |
  |     +-- parser.parse_map(path)        -> Network (zonas, conexões, start/end, nb_drones)
  |     +-- graph.ensure_path(network)    -> NoPathError se start e end não se ligam
  |     +-- pathfinder.plan_fleet(network)-> list[Route] (busca espaço-tempo + reservas)
  |     +-- simulation.simulate(network, routes)
  |           -> list[Turn] (validação + timeline simultânea)
  |
  +-- print(output.format_turns(turns))   -> stdout (uma linha por turno)
  |
  +-- se use_gui:
  |     gui.run_gui(network, turns, path) -> janela Tkinter (seletor de mapas incluso)
  |
  +-- se force_render:
  |     renderer.render_turns(network, turns, use_color=True) -> stderr
  |   senão se _stderr_is_tty():
  |     renderer.render_turns(network, turns)                -> stderr
  |
  +-- retorno: 0 no sucesso; 1 em erro de domínio; 130 em KeyboardInterrupt
```

### Recarga pela GUI

```
_GuiApp._on_map_selected(event)
  -> _reload_state(path) = loader.load_map(path), índice 0
  -> _compute_centers / _layout_labels / _redraw
  -> atualiza subtítulo, Makespan e status
```

Em erro de recarga, o status mostra a mensagem e a visualização anterior é
mantida.

---

## 24. Observações finais

- A branch **Guias** é documentação em português e **não é mergeada na `main`**.
- O código inventariado está na branch `feat/gui-map-selector` do worktree
  principal, incluindo `loader.py`, `tests/test_loader.py`, `ARQUITETURA.md` e o
  seletor de mapas em `gui.py`.
- Todos os `def` e `class` dos módulos Python listados foram conferidos por AST.
- A suíte atual tem **120 testes** e passa integralmente.
</content>
