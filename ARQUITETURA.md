# Arquitetura do Fly-In

Documento de arquitetura e fluxo de funcionamento do projeto **Fly-In**
(42). O objetivo é explicar como o código está organizado, como os dados
percorrem o programa e quais decisões de projeto sustentam o comportamento
observado na linha de comando e na interface gráfica.

---

## 1. Visão geral

O Fly-In resolve um problema de roteamento de drones em um grafo. Um arquivo
de mapa descreve zonas (nós), conexões bidirecionais (arestas), a quantidade de
drones, o `start_hub`, o `end_hub` e metadados de capacidade e tipo. O programa
lê esse arquivo, valida, planeja uma rota para cada drone e simula o movimento
**simultâneo** turno a turno, respeitando custos, capacidades e a semântica de
zonas restritas. O resultado é impresso no `stdout` e pode ser visualizado no
terminal (ANSI) ou em uma janela Tkinter.

O programa é um pipeline puro:

```
mapa -> parse/validação -> alcançabilidade -> planejamento -> simulação
     -> saída textual (stdout) -> visualização (stderr/GUI)
```

A camada visual **apenas lê** os turnos já calculados: ela nunca influencia o
planejamento nem a simulação.

---

## 2. Estrutura de arquivos

Todos os módulos de aplicação ficam na raiz do repositório, como pede o
subject:

```
fly_in.py          ponto de entrada e CLI
loader.py          pipeline reutilizável (parse -> plan -> simulate)
models.py          domínio: ZoneType, Zone, Connection, Network, link_key
parser.py          leitura e validação do arquivo de mapa
graph.py           grafo próprio e alcance start -> end
pathfinder.py      busca espaço-tempo e planejamento da frota
reservations.py    Step, Route e ReservationTable
simulation.py      validação das rotas e construção dos turnos
output.py          formatação da saída obrigatória
renderer.py        visualização ANSI no terminal
gui.py             visualização Tkinter (opcional)
scripts/           helpers de CI, Tkinter e verificação de memória
maps/              mapas de referência (easy/medium/hard/challenger)
tests/             suíte pytest
Makefile           install/run/render/gui/debug/test/lint/clean/help
```

Dependências entre módulos (as setas apontam para quem é usado):

```
fly_in.py
  ├── loader.py ──> parser.py, graph.py, pathfinder.py, simulation.py
  ├── output.py
  ├── renderer.py ──> models.py, simulation.py
  └── gui.py ──> loader.py, models.py, simulation.py

pathfinder.py ──> models.py, reservations.py
simulation.py ──> models.py, reservations.py
graph.py ──> models.py
```

Não há ciclo de importação: `loader.py` não conhece `fly_in.py` nem `gui.py`, e
`gui.py` importa `loader.py` apenas para recarregar mapas.

---

## 3. Fluxo principal

O ponto de entrada é `fly_in.main(argv)`:

```
main(argv)
  ├── _parse_args(argv)
  │     └── devolve (path, force_render, use_gui) ou None
  ├── load_map(path)
  │     ├── parse_map(path)        -> Network
  │     ├── ensure_path(network)   -> NoPathError se não houver caminho
  │     ├── plan_fleet(network)    -> list[Route]
  │     └── simulate(network, routes) -> list[Turn]
  ├── print(format_turns(turns))   -> stdout (formato obrigatório)
  ├── gui.run_gui(network, turns, path)   (se --gui)
  └── render_turns(...)            -> stderr (se --render ou TTY)
```

Separação importante:

- **`stdout`** contém apenas a saída de movimentos, uma linha por turno.
- **`stderr`** recebe a visualização ANSI e mensagens de erro.
- A GUI abre uma janela separada e não escreve no `stdout`.

Com isso, o programa continua seguro para pipes e redirecionamentos, mesmo
quando a visualização está ativa.

---

## 4. Modelo de domínio (`models.py`)

### `ZoneType`

Enumeração dos tipos de zona e do custo de entrada:

| Tipo | Custo | Observação |
|---|---|---|
| `NORMAL` | 1 | comportamento padrão |
| `PRIORITY` | 1 | preferida no desempate do planejamento |
| `RESTRICTED` | 2 | o drone ocupa a conexão no primeiro turno e chega no seguinte |
| `BLOCKED` | indisponível | não pode ser usada por nenhum caminho |

### `Zone`

Dataclass **imutável** (`frozen=True`) com `name`, `x`, `y`, `zone_type`,
`color`, `max_drones` e `is_special`. As propriedades `cost` e `capacity`
encapsulam a regra: `start_hub` e `end_hub` têm capacidade ilimitada
(`capacity is None`).

### `Connection`

Dataclass imutável com `a`, `b` e `max_link_capacity`. A propriedade `key`
devolve a chave canônica por meio de `link_key(a, b)`, que ordena os dois nomes.
Isso garante que `a-b` e `b-a` sejam a mesma conexão em todo o projeto.

### `Network`

Agrega `zones`, `connections`, `start`, `end` e `nb_drones`. A adjacência fica
em `_adjacency` (privada) e é atualizada por `add_zone`/`add_connection`;
`neighbors` devolve uma cópia da lista para evitar mutação externa. A rede é a
única fonte de verdade sobre o mapa já validado.

---

## 5. Parser e validação (`parser.py`)

`parse_map(path)` abre o arquivo com *context manager* e delega para
`parse_lines(lines)`. O parser é **linha a linha** e mantém `line_no` para
produzir mensagens de erro com linha e causa (`ParseError`).

Validações principais:

- primeira linha `nb_drones: <inteiro positivo>`;
- exatamente um `start_hub` e um `end_hub`;
- nomes únicos, sem `-` e sem espaço; coordenadas inteiras e únicas;
- conexões declaradas apenas entre zonas já definidas e sem duplicata
  (`a-b == b-a`);
- metadados sintaticamente válidos;
- `zone` pertence a `{normal, blocked, restricted, priority}`;
- capacidades inteiras positivas;
- `max_drones` em `start_hub`/`end_hub` é **ignorado**, não é erro.

Um mapa sintaticamente válido mas sem caminho **não** é erro de parsing: isso é
detectado depois por `graph.ensure_path`.

---

## 6. Alcançabilidade (`graph.py`)

`has_path(network)` faz uma BFS própria sobre a adjacência, ignorando zonas
`BLOCKED`, para decidir se o `end_hub` é alcançável a partir do `start_hub`.
`ensure_path(network)` levanta `NoPathError` quando não há caminho.

Essa separação é intencional: o parser não mistura erro de sintaxe com erro de
topologia. O programa nunca entra em loop infinito em mapa desconectado.

---

## 7. Planejamento (`pathfinder.py` + `reservations.py`)

O planejamento é **sequencial priorizado**: os drones são planejados em ordem
(`D1`, `D2`, ...), e cada rota reserva zonas e conexões para os turnos em que
serão usadas. Isso não garante o ótimo global, mas é determinístico e atende aos
mapas de referência.

### 7.1 Busca espaço-tempo

`find_route(network, reservations, ...)` busca no espaço de estados
`(zona, turno)`. Cada transição representa "estar na zona X no turno T" e
avançar para um vizinho, esperar ou iniciar a travessia de uma zona restrita.
O custo é o turno de chegada; o desempate favorece zonas `PRIORITY` e menos
movimentos. A fila de prioridade é `heapq` (biblioteca padrão), sem
`networkx`/`graphlib`.

Restrições aplicadas durante a busca:

- capacidade da zona de destino no turno de chegada;
- capacidade da conexão no turno de travessia;
- zona `BLOCKED` nunca é usada;
- `RESTRICTED` custa 2 turnos: ocupa a conexão no primeiro e chega no segundo,
  sem esperar na conexão;
- a conexão é liberada no turno da chegada, permitindo que outro drone comece
  a cruzá-la no mesmo turno.

### 7.2 Tabela de reservas (`reservations.py`)

- `Step`: um passo de uma rota (zona e turno, ou conexão e turno).
- `Route`: lista de `Step` de um drone; `arrival_turn` devolve o último turno.
- `ReservationTable`: mantém `zone_use` e `link_use` por turno e responde
  `can_use_zone` / `can_use_link`; `reserve_step` e `reserve_route` registram
  as reservas.

A tabela é a estrutura que conecta planejamento e validação: o planejador
consulta e reserva; a simulação revalida o resultado.

### 7.3 Complexidade

No pior caso, a busca espaço-tempo explora `O(V * T)` estados, onde `V` é o
número de zonas e `T` o horizonte de turnos; cada estado tem grau limitado pelo
número de vizinhos. Com `D` drones, o planejamento sequencial é
`O(D * V * T * log(V * T))` no pior caso. A memória é dominada pela tabela de
reservas e pelos estados visitados.

---

## 8. Simulação (`simulation.py`)

`simulate(network, routes)` transforma as rotas em uma lista de `Turn`. Cada
`Turn` contém os `Move` daquele turno. A simulação revalida as rotas contra as
regras, de modo que um erro de planejamento não vira saída inválida.

Regras centrais:

1. **Decisões simultâneas**: todos os movimentos de um turno são decididos a
   partir do estado do início do turno.
2. **Desocupar libera no mesmo turno**: quem sai libera a vaga para quem entra
   naquele turno.
3. **Capacidade de zona**: `max_drones` (padrão 1); `start`/`end` ilimitados.
4. **Capacidade de conexão**: `max_link_capacity` compartilhada nos dois
   sentidos.
5. **Zona restrita**: o drone ocupa a conexão no turno de partida e chega no
   turno seguinte; não pode esperar na conexão. A conexão é liberada no turno
   da chegada.
6. **Zona bloqueada**: nunca é usada.
7. **Drones entregues**: ao chegar ao `end_hub`, deixam de ser rastreados; a
   simulação termina quando todos chegam.

`Move` e `Turn` são dataclasses com validação em `__post_init__` e docstrings.
As funções internas (`_validate_*`, `_bump_*`, `_check_capacity`,
`_build_turns`) separam validação, contagem e montagem dos turnos.

---

## 9. Saída (`output.py`)

`format_turns(turns)` gera o texto obrigatório:

- uma linha por turno;
- movimentos separados por espaço;
- `D<ID>-<zone>` para chegada a zona;
- `D<ID>-<origem>-<destino>` para trânsito em conexão (ordem canônica);
- drones que não se movem são omitidos;
- drones entregues não aparecem mais.

O `stdout` recebe exatamente esse texto; qualquer visual vai para `stderr` ou
para a GUI.

---

## 10. Visualização ANSI (`renderer.py`)

`render_turns(network, turns, use_color=...)` desenha a linha do tempo no
`stderr`. O renderer:

- lê apenas `network` e `turns` já calculados;
- usa as cores declaradas no mapa quando existem (sem lista fixa de cores);
- destaca `start`, `end`, tipos de zona e drones;
- adapta-se ao TTY: por padrão desenha quando `stderr` é um terminal;
- com `--render`, força a visualização mesmo fora de um TTY.

`--render` e `--gui` podem ser combinados; o `stdout` permanece limpo.

---

## 11. Interface gráfica (`gui.py`)

A GUI é opcional e usa Tkinter. O import de `tkinter` é **preguiçoso**: o módulo
pode ser importado em ambientes sem toolkit, e `run_gui` levanta `GuiError` com
mensagem clara se a janela não puder ser aberta.

Componentes:

- `place_labels`: função pura que posiciona rótulos sem sobreposição, com
  linhas-guia quando o rótulo é deslocado; testável sem Tkinter.
- `list_maps`: helper puro que descobre os mapas em `maps/**/*.txt` e devolve
  pares `(label, path)` ordenados.
- `_GuiApp`: estado da janela (rede, turnos, índice, animação), canvas,
  cabeçalho, controles e seletor de mapa.
- `run_gui(network, turns, path=None)`: cria a janela, desenha o primeiro
  quadro e entra no loop.

Controles: `Anterior`, `Play`/`Pause`, `Próximo`, indicador de turno e
`Makespan`. A legenda mostra as cores e os tipos de zona. O seletor de mapa
recarrega o mapa escolhido via `loader.load_map`, para a animação, reseta o
turno e redesenha; erros são exibidos em um status inline, mantendo a
visualização anterior.

A GUI nunca altera o resultado da simulação: ela apenas apresenta os turnos já
calculados.

---

## 12. Erros e códigos de saída

| Situação | Canal | Exit |
|---|---|---|
| Uso incorreto da CLI | `stderr` | 1 |
| Arquivo inexistente/ilegível | `stderr` | 1 |
| Erro de parsing (com linha/causa) | `stderr` | 1 |
| Grafo desconectado / sem caminho | `stderr` | 1 |
| Erro de planejamento/simulação | `stderr` | 1 |
| Falha ao abrir a GUI | `stderr` | 1 |
| `KeyboardInterrupt` | `stderr` | 130 |
| Sucesso | — | 0 |

O `main` captura as exceções de domínio e nunca deixa um traceback cru escapar
em uso normal. A GUI captura erros de recarga e os mostra na própria janela.

---

## 13. Makefile e CI

O `Makefile` expõe:

- `install`, `run`, `render`, `gui`, `debug`, `test`, `memcheck`, `clean`,
  `lint`, `lint-strict` e `help` (alvo padrão);
- aliases de mapa (`linear`, `fork`, `capacity`, `trap`, `loop`, `puzzle`,
  `maze`, `hell`, `ultimate`, `challenger`) que funcionam como segundo
  argumento, por exemplo `make gui puzzle`;
- `MAP=` e `PYTHON=` para sobrescrever o mapa e o interpretador.

`scripts/ci.sh` roda as mesmas verificações do GitHub Actions: versão do
Python, bloqueio de `networkx`/`graphlib`, `flake8`, `mypy` com as flags do
subject e `pytest`. O workflow `.github/workflows/ci.yml` executa esse script
no job `checks` em pull requests para `main`.

`scripts/ensure_tk.sh` verifica o Tkinter antes de `make gui` e tenta instalar
`python3-tk` apenas quando há root ou `sudo` não interativo; caso contrário,
explica a limitação e sugere o modo ANSI.

`scripts/check_memory.py` (`make memcheck`) executa o pipeline repetidamente e
verifica que objetos de domínio não se acumulam, complementando
`tests/test_memory.py`.

---

## 14. Testes

A suíte cobre, entre outros:

- parser e validações;
- modelos e `link_key`;
- grafo e alcançabilidade;
- planejamento e reservas;
- simulação (capacidades, restrições, simultaneidade);
- saída;
- renderer (incluindo `stderr`, idle, vazio e `isatty`);
- regressão dos 10 mapas;
- loader;
- GUI sem Tkinter (helpers puros e flag `--gui`);
- memória (coletabilidade e não acúmulo).

Os testes de GUI não importam `tkinter`: o que é visual é testado por funções
puras; a janela em si é validada manualmente.

---

## 15. Decisões de projeto e extensibilidade

- **Grafo próprio**: nada de `networkx`/`graphlib`; a adjacência e a BFS são
  implementadas no projeto.
- **Modelos imutáveis** onde faz sentido (`Zone`, `Connection`) e `Network`
  mutável apenas durante a construção.
- **Chave canônica de conexão** centralizada em `link_key`, usada por parser,
  planejamento, reservas e simulação.
- **Pipeline reutilizável** em `loader.load_map`, o que permite CLI e GUI
  compartilharem exatamente a mesma lógica.
- **Visual separado** do núcleo: o renderer e a GUI leem `network`/`turns` e
  não influenciam o resultado.
- **Extensões naturais**: novas heurísticas de planejamento, novos renders ou
  novos formatos de mapa entram sem alterar a simulação.

---

## 16. Diagrama de sequência (visão resumida)

```
Usuário            fly_in            loader          pathfinder/simulation      visual
  |                  |                 |                     |                     |
  |-- mapa + flags ->|                 |                     |                     |
  |                  |-- load_map ---->|                     |                     |
  |                  |                 |-- parse/ensure ---->|                     |
  |                  |                 |-- plan_fleet ------>|                     |
  |                  |                 |-- simulate -------->|                     |
  |                  |<-- network,turns|                     |                     |
  |                  |-- format_turns -> stdout              |                     |
  |                  |-- run_gui/render -------------------->|-------------------->|
  |<-- visual --------|                 |                     |                     |
```

Esse desenho mantém o núcleo determinístico e testável, deixa a visualização
isolada e permite que a GUI recarregue mapas sem duplicar a lógica do
programa.
