*Este projeto foi criado como parte do currículo da 42 por dilferre.*

> **Nota:** a versão oficial exigida pelo subject é o `README.md` em inglês; este arquivo é a versão em português para a branch `Guias`.

# Fly-In

## Descrição

Fly-In é um simulador de tráfego de drones construído em torno de um problema
de roteamento em grafo. Um mapa descreve uma rede de zonas conectadas por
links bidirecionais. Todo drone parte de um `start_hub` comum e deve alcançar
um `end_hub` comum, enquanto a simulação impõe tipos de zona, capacidades de
zona, capacidades de link e movimento simultâneo.

O objetivo é produzir uma linha do tempo de movimentos válida e manter o
**makespan** o menor possível. O makespan é o número do último turno em que
qualquer drone se move; um makespan menor significa que a frota terminou mais
cedo. Uma solução só é válida quando todo drone segue conexões existentes,
respeita cada capacidade em cada turno e chega ao hub final. Esperar é
permitido e muitas vezes necessário para evitar colisões em gargalos.

O projeto tem quatro camadas:

1. um parser e validador estrito para o formato de mapa;
2. um grafo próprio e verificação de alcançabilidade;
3. um planejador espaço-tempo que reserva zonas e links turno a turno;
4. um simulador simultâneo mais dois visualizadores (terminal ANSI e GUI
   Tkinter opcional).

As linhas de movimento legíveis por máquina são sempre escritas na saída
padrão, enquanto as visualizações voltadas a humanos vão para a saída de erro
ou para uma janela gráfica. Isso mantém a saída exigida limpa e scriptável.

## Instruções

### Requisitos

- Python 3.10 ou mais recente.
- `make` para os alvos de conveniência.
- `flake8`, `mypy` e `pytest` para as verificações. `make install` instala com
  `pip`.
- Tkinter é **opcional** e só é necessário para o visualizador gráfico. No
  Debian e Ubuntu é um pacote do sistema, `python3-tk`, não uma dependência
  regular do `pip`.

### Início rápido

```bash
make install
make run
```

`make run` usa `maps/easy/01_linear_path.txt` por padrão. As linhas de
movimento vão para a saída padrão. Quando a saída de erro é um terminal
interativo, a linha do tempo ANSI também é desenhada lá automaticamente.

O ponto de entrada também pode ser chamado diretamente:

```bash
python3 fly_in.py maps/easy/01_linear_path.txt
python3 fly_in.py maps/medium/03_priority_puzzle.txt --render
python3 fly_in.py maps/hard/01_maze_nightmare.txt --gui
```

### Alvos do Make

| Alvo | O que faz |
| --- | --- |
| `make help` | Mostra a ajuda interna. Este é o alvo padrão. |
| `make install` | Instala `flake8`, `mypy` e `pytest` com `pip`. |
| `make run` | Executa o simulador e imprime as linhas de movimento. |
| `make render` | Executa o simulador e força a visualização ANSI. |
| `make gui` | Abre o visualizador Tkinter. Tenta instalar `python3-tk` quando possível. |
| `make debug` | Executa o simulador sob o `pdb`. |
| `make test` | Roda a suíte `pytest`. |
| `make lint` | Roda `flake8` mais `mypy` com as flags exigidas pelo subject. |
| `make lint-strict` | Roda `flake8` mais `mypy --strict`. |
| `make memcheck` | Roda uma verificação de vazamento de memória com pipeline repetido. |
| `make clean` | Remove caches do Python e das ferramentas. |

As variáveis `MAP` e `PYTHON` são descritas em Variáveis abaixo.

### Aliases de mapa

Aliases curtos podem ser passados como um alvo extra, o que torna os comandos
mais fáceis de digitar. O primeiro alias reconhecido seleciona o mapa; um valor
explícito de `MAP=` tem prioridade.

| Alias | Arquivo do mapa | Drones | Makespan |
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

Exemplos:

```bash
make run puzzle
make render hell
make gui maze
make gui challenger
make debug loop
```

Os dez mapas acima são os mapas de referência usados pelos testes de
regressão. Os mapas de avaliação usados pela escola podem diferir desses
arquivos. O parser não se limita ao conjunto de referência: ele aceita
qualquer mapa que siga a gramática do subject, então mapas extras ou de
substituição podem ser passados diretamente por caminho.

### Variáveis

Duas variáveis do Makefile controlam os comandos:

- `MAP=<file>` sobrescreve o caminho do mapa. Tem prioridade sobre um alias de
  mapa.
- `PYTHON=<bin>` seleciona o interpretador usado por todos os alvos. O padrão é
  `python3`.

Exemplos:

```bash
make run MAP=maps/easy/02_simple_fork.txt
make run PYTHON=python3.11
make render hell PYTHON=python3.11
```

### Flags de linha de comando

`fly_in.py` aceita um caminho de mapa mais as seguintes flags opcionais:

- `--render` força a visualização ANSI na saída de erro, mesmo quando o stream
  não é um terminal.
- `--gui` abre a janela Tkinter depois que as linhas de movimento são
  impressas.

As duas flags podem ser combinadas. Nesse caso, a GUI abre primeiro e, como o
mainloop do Tk bloqueia até a janela ser fechada, a visão ANSI só é emitida
depois que a janela fecha. Flags desconhecidas, flags duplicadas ou caminho de
mapa ausente produzem uma mensagem curta de uso e código de saída 1.

### Tkinter é opcional

Tkinter não é importado quando `gui.py` é importado: o `import tkinter` de fato
acontece dentro de `gui.run_gui`, apenas quando uma janela está prestes a
abrir. `fly_in.py` importa o módulo `gui` no topo do arquivo, mas isso também
não importa Tkinter. Em uma máquina sem Tkinter, use `make run` ou
`make render` para obter a visão ANSI no terminal.
`make gui` chama `scripts/ensure_tk.sh`, que tenta instalar o pacote do sistema
`python3-tk` quando executado como root ou quando há `sudo` sem senha
disponível. Quando isso não é possível, o script explica que `python3-tk` exige
privilégios de administrador e aponta de volta para `make run`.

## Recursos

### Referências (sem Wikipedia)

#### Grafos, BFS, DFS, Dijkstra e A*

- [Diestel, *Graph Theory*](https://diestel-graph-theory.com/)
- [Dasgupta, Papadimitriou and Vazirani, *Algorithms*, ch. 4](https://people.eecs.berkeley.edu/~vazirani/algorithms/chap4.pdf)
- [MIT OCW 6.006, Introduction to Algorithms](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/)
- [MIT OCW 6.006, lecture notes](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/pages/lecture-notes/)
- [MIT OCW 6.006, BFS](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/resources/mit6_006s20_lec9/)
- [MIT OCW 6.006, Dijkstra](https://ocw.mit.edu/courses/6-006-introduction-to-algorithms-spring-2020/resources/mit6_006s20_lec13/)
- [CP-Algorithms, BFS](https://cp-algorithms.com/graph/breadth-first-search.html)
- [CP-Algorithms, Dijkstra](https://cp-algorithms.com/graph/dijkstra.html)
- [CP-Algorithms, Dijkstra for sparse graphs](https://cp-algorithms.com/graph/dijkstra_sparse.html)
- [Dijkstra (1959), A note on two problems in connexion with graphs](https://link.springer.com/article/10.1007/BF01386390)
- [Hart, Nilsson and Raphael (1968), A Formal Basis for the Heuristic Determination of Minimum Cost Paths](https://ieeexplore.ieee.org/document/4082128)
- [MIT 6.4110, L08 Search](https://airr.mit.edu/_static/spring26/lectures/lec08/L08-Search.pdf)
- [McGill COMP-424, Informed Search](https://www.cs.mcgill.ca/~dprecup/courses/AI/Lectures/ai-lecture03.pdf)
- [Russell and Norvig, *Artificial Intelligence: A Modern Approach*](https://aima.cs.berkeley.edu/)

#### MAPF, Cooperative A*, CBS e PBS

- [Silver, Cooperative Pathfinding, AIIDE 2005](https://ojs.aaai.org/index.php/aiide/article/view/18726)
- [Silver, Cooperative Pathfinding, PDF](https://cdn.aaai.org/ojs/18726/18726-52-22369-1-10-20210928.pdf)
- [Stern et al., MAPF: Definitions, Variants, and Benchmarks, AAAI 2019](https://cdn.aaai.org/ojs/18510/18510-77-22026-1-2-20210717.pdf)
- [Sharon et al., Conflict-Based Search for Optimal Multi-Agent Pathfinding, Artificial Intelligence 219 (2015)](https://doi.org/10.1016/j.artint.2014.11.006)
- [Conflict-Based Search, PDF AAAI 2012](https://cdn.aaai.org/ojs/8140/8140-13-11667-1-2-20201228.pdf)
- [Ma et al., Searching with Consistent Prioritization for MAPF, AAAI 2019](https://doi.org/10.1609/aaai.v33i01.33017643)
- [Priority-Based Search, PDF](https://www2.cs.sfu.ca/~hangma/pub/aaai19a.pdf)
- [Erdmann and Lozano-Pérez, On Multiple Moving Objects (1987)](https://dl.acm.org/doi/10.1007/BF01840371)
- [Ford and Fulkerson, Constructing Maximal Dynamic Flows from Static Flows (1958)](https://doi.org/10.1287/opre.6.3.419)

#### Python e projeto

- [Python `heapq` documentation](https://docs.python.org/3/library/heapq.html)
- [Python `enum` documentation](https://docs.python.org/3/library/enum.html)
- [Python `dataclasses` documentation](https://docs.python.org/3/library/dataclasses.html)
- [Python `sys.exit` documentation](https://docs.python.org/3/library/sys.html#sys.exit)
- [Python `argparse` documentation](https://docs.python.org/3/library/argparse.html)
- `Guias/ORIENTACAO.md` e `Guias/TAREFAS_MANDATORIO.md` (guias do projeto, na branch `Guias`)
- `maps.tar.gz` (pacote original de mapas, extraído em `maps/`); veja `maps/README.md`
- Mapa challenger: `maps/challenger/01_the_impossible_dream.txt`

### Como a IA foi usada

A assistência de IA veio do OpenCode, um assistente de código com IA usado
dentro do editor. Ele atuou como parceiro de pair-programming e revisão, não
como fonte de verdade não revisada. Exemplos concretos incluem:

- usar o OpenCode para discutir o design da busca espaço-tempo e da tabela de
  reservas, e depois conferir as transições de estado propostas contra as
  regras de validação do simulador;
- pedir ao OpenCode para revisar os testes de edge case para turnos idle,
  streams de saída quebrados, metadados de mapa inválidos e Tkinter ausente, e
  depois executá-los.

O OpenCode também ajudou a rascunhar e refatorar código, type hints e
documentação. Toda sugestão foi lida, adaptada e validada pelo autor humano por
meio da execução da suíte completa de testes, `flake8`, `mypy --strict` e das
regressões dos mapas oficiais. O autor humano é responsável pelo design final,
pela correção da implementação e por todo o conteúdo submetido.

## Algoritmo e Estratégia de Implementação

### Pipeline de carregamento reutilizável

`loader.py` expõe `load_map(path)`, o pipeline único compartilhado pela CLI
(`fly_in.py`) e pela GUI (`gui.py`). Ele executa a sequência completa
`parse -> reachability -> plan -> simulate` e retorna o `Network` mais os
turnos simulados. Manter esse pipeline em um só lugar garante que a visão de
terminal e a visão gráfica sempre operem sobre dados idênticos e validados.

### Parsing e validação

`parser.py` lê um arquivo de mapa UTF-8 e o valida estritamente antes de
qualquer roteamento acontecer. A primeira diretiva significativa deve ser
`nb_drones`. Zonas são declaradas como `start_hub`, `end_hub` ou `hub`, com
metadados opcionais como `[zone=priority color=blue max_drones=2]`. Conexões
são declaradas como `connection: a-b` com um `[max_link_capacity=N]` opcional.

A validação rejeita metadados malformados, chaves duplicadas, nomes de zona
duplicados, coordenadas duplicadas, conexões duplicadas, zonas desconhecidas,
autoconcexões, tipos de zona inválidos, capacidades não positivas, start ou end
hubs ausentes e diretivas desconhecidas. Os erros carregam o número da linha de
origem, o que torna mapas ruins fáceis de corrigir.

### Grafo próprio

`models.py` armazena a adjacência da rede em `Network._adjacency`, junto com as
zonas e conexões. `graph.py` implementa a camada de alcançabilidade sobre essa
estrutura: uma busca em largura verifica se o hub final é alcançável a partir
do hub inicial, ignorando zonas bloqueadas, e `ensure_path` levanta
`NoPathError` cedo, antes do planejamento, quando o mapa está desconectado. As
conexões são bidirecionais e cada uma é indexada pelo par ordenado de
extremidades. Nenhuma biblioteca de grafo de terceiros é usada.

### Busca espaço-tempo

`pathfinder.py` busca em um espaço de estados cujos estados são pares
`(zone, turn)`. Isso é necessário porque dois drones podem passar pela mesma
zona em momentos diferentes, e um link restrito ocupa um turno intermediário.

A busca usa `heapq` como fila de prioridade ordenada por
`(turn, non_priority_cost, zone)`. Para cada estado, considera:

- **esperar** na mesma zona por um turno;
- **mover** para um vizinho, chegando após o custo de travessia da zona de
  destino.

`best` mantém o menor custo secundário encontrado para cada estado
`(zone, turn)`, e `settled` impede reprocessamento. O custo secundário conta
transições não priority, de modo que, para o mesmo turno de chegada, zonas
priority são preferidas. Movimentos restritos verificam o link no turno
intermediário e a zona de destino no turno de chegada.

Quando o hub final é alcançado, os links de parent são percorridos de trás
para frente para reconstruir a rota, incluindo um passo de link no turno
intermediário de um trânsito restrito. Um horizonte por drone limita a busca;
se nenhuma rota é encontrada, ele é dobrado (até um limite seguro) antes de
desistir. Isso evita uma busca sem limite em mapas impossíveis ou muito
apertados.

### Tabela de reservas

`reservations.py` fornece uma `ReservationTable` que registra quantas vezes
cada zona e cada link é usado em cada turno. `can_use_zone` e `can_use_link`
impõem a capacidade da zona e a capacidade da conexão. Os hubs inicial e final
são ilimitados, e zonas especiais têm capacidade ilimitada. `reserve_route`
registra cada passo mais o link implícito em cada movimento normal, para que
drones posteriores não criem conflito em um turno já ocupado.

### Planejamento sequencial priorizado

`plan_fleet` planeja um drone por vez em ordem crescente de drone-id. Cada rota
é calculada contra as reservas de todos os drones previamente planejados e
depois adicionada à tabela. Este é um planejador sequencial priorizado e
determinístico: é rápido e fácil de raciocinar, mas não é um otimizador de
frota globalmente ótimo. A ordenação por prioridade mais a busca espaço-tempo
produzem os makespans de referência mantendo a implementação previsível.

### Simulação simultânea

`simulation.py` revalida as rotas independentemente do planejador. Verifica a
quantidade de rotas, identificadores, início no turno 0, fim no hub final,
turnos estritamente crescentes e cada transição (adjacência normal, partida
restrita, chegada restrita). Depois, revalida todas as capacidades de zona e de
link para a frota inteira.

Por fim, expande as rotas em objetos `Turn` numerados de 1 até a última
chegada. Turnos sem movimento são mantidos como turnos vazios para que a linha
do tempo permaneça sincronizada, e um deadlock é reportado se ocorrerem muitos
turnos idle consecutivos. `output.py` formata cada turno não idle como tokens
`D<id>-<zone>` (trânsitos restritos usam `D<id>-<a>-<b>`), enquanto drones que
esperam são simplesmente omitidos da linha daquele turno.

### Custos e capacidades

| Tipo de zona | Custo | Significado |
| --- | ---: | --- |
| `normal` | 1 | Zona padrão, movimento comum. |
| `priority` | 1 | Mesmo custo que normal, preferida pelo custo secundário da busca. |
| `restricted` | 2 | Entrar leva dois turnos; o link fica ocupado no turno intermediário. |
| `blocked` | nenhum | Não pode ser entrado de forma alguma; ignorada pela alcançabilidade. |

- **Capacidade de zona** (`max_drones`) limita quantos drones podem ocupar uma
  zona no mesmo turno. O hub inicial, o hub final e hubs especiais são
  ilimitados.
- **Capacidade de link** (`max_link_capacity`) limita quantos drones podem
  atravessar a mesma conexão no mesmo turno. Metadado ausente tem valor padrão
  1.

### Complexidade

Sejam `V` o número de zonas, `E` o número de conexões, `H` o horizonte de busca
e `D` o número de drones.

- Parsing e validação: `O(V + E)`.
- BFS de alcançabilidade: `O(V + E)`.
- Uma busca espaço-tempo: `O((V + E) H log(V H))` no pior caso, porque até
  `V * H` estados são finalizados e cada relaxamento de aresta toca o heap.
- Planejamento da frota: repetido uma vez por drone, com dobra do horizonte,
  então aproximadamente `O(D * H * (V + E) * log(V H))` no pior caso.
- Simulação e formatação: `O(total de passos + total de turnos)`.
- Memória: `O(V H + E H)` para mapas de distância e reservas, mais o
  armazenamento das rotas.

Na prática, os horizontes e mapas são pequenos, então o planejador roda bem
abaixo de um segundo para os dez mapas de referência.

## Representação Visual

### Visão ANSI no terminal

`renderer.py` produz uma linha do tempo compacta e colorida em um stream de
texto. Por padrão, esse stream é a saída de erro, então as linhas de movimento
exigidas na saída padrão permanecem limpas byte a byte. `--render` /
`make render` forçam as cores; sem a flag, as cores são habilitadas apenas
quando o stream de destino se reporta como terminal.

A visão contém:

- um cabeçalho com a rota (`start → end`), a quantidade de drones e o título;
- uma régua dimensionada ao terminal, limitada entre 20 e 100 colunas;
- uma linha por turno, prefixada com `T<number>`, contendo tokens
  `D<id>→zone` coloridos pela cor declarada da zona;
- trânsitos restritos mostrados como `D<id>⇢a↔b`, com uma seta tracejada e as
  cores de ambas as extremidades;
- um marcador explícito de idle (`· idle`) para turnos sem movimentos;
- uma legenda agrupando as zonas usadas por palavra de cor, com notas de tipo
  de zona e capacidade (priority, restricted, blocked, capacidades
  compartilhadas);
- uma linha final `Makespan: N turns`, renderizada como `Makespan: 1 turn`
  quando há exatamente um turno.

Palavras de cor conhecidas mapeiam para uma paleta fixa de 256 cores. Palavras
desconhecidas são transformadas deterministicamente em um índice da paleta,
então o mesmo mapa sempre renderiza da mesma forma. Erros de renderização de um
stream fechado ou quebrado são engolidos, então um problema de visualização
nunca falha uma execução válida.

O estado da zona é transmitido por mais do que cor: a legenda reporta tipos de
zona e capacidades, trânsitos restritos usam o token de seta tracejada, e zonas
bloqueadas não podem aparecer como chegadas. Isso ajuda a correlacionar o
visual com as regras de roteamento sem alterar a saída legível por máquina.

### GUI Tkinter

`gui.py` fornece um visualizador gráfico opcional. Importar `gui` não importa
`tkinter`; o toolkit é carregado dentro de `run_gui` apenas quando uma janela
está prestes a abrir. `--gui` / `make gui` abre uma janela depois que as linhas
de movimento foram impressas.

A janela contém:

- um cabeçalho com `FLY-IN`, a rota e a quantidade de drones;
- um canvas grande (1000 por 700 pixels) com uma grade pontilhada suave;
- zonas projetadas de suas coordenadas de mapa para o canvas;
- conexões desenhadas como linhas suaves entre os centros das zonas;
- zonas preenchidas com suas cores declaradas, com cores de fallback
  determinísticas para palavras desconhecidas;
- pistas visuais para tipos de zona: uma estrela para priority, um contorno
  violeta tracejado para restricted, um X vermelho para blocked, além de anéis
  verde/vermelho e legendas `START`/`END` para os hubs especiais;
- rótulos sem colisão com linhas-guia para mapas densos;
- drones numerados desenhados como círculos escuros com borda âmbar,
  distribuídos em leque quando vários drones compartilham a mesma posição;
- uma legenda abaixo do mapa e um indicador `Makespan: N`;
- uma barra de controles com `Anterior` (previous), `Play`/`Pause` e `Próximo`
  (next), além de um contador de turno `T current/makespan`. Os rótulos dos
  botões estão em português, acompanhando a interface.

A reprodução avança a linha do tempo a cada 700 ms e para no fim. `Anterior` e
`Próximo` pausam a reprodução e movem um turno por vez. Fechar a janela cancela
timers pendentes de forma limpa.

Erros de inicialização são reportados sem traceback. Um toolkit ausente produz
`GUI requires tkinter (install python3-tk)`; um display ausente produz
`cannot open window (no display)`. O wrapper de linha de comando captura esses
casos como `GuiError` e imprime uma mensagem curta de erro com código de saída
1.

### Seleção de mapa dentro da GUI

A GUI inclui um seletor de mapa na própria janela para que uma execução possa
ser explorada sem voltar ao terminal. O cabeçalho contém um `ttk.Combobox`
somente leitura, rotulado `Mapa` e com 34 caracteres de largura. Seus valores
vêm de `gui.list_maps`, que varre recursivamente o diretório `maps/` do
repositório em busca de arquivos `*.txt`, converte cada caminho em um rótulo
ordenado no estilo POSIX sem o sufixo (por exemplo, `easy/01_linear_path`) e
retorna pares `(label, path)`. Neste repositório, ele encontra os dez mapas de
referência; qualquer mapa `.txt` válido adicional colocado em `maps/` apareceria
automaticamente. Quando o mapa ativo é uma das entradas descobertas, ele é
pré-selecionado quando a janela abre; caso contrário, o combobox começa vazio.

Selecionar outra entrada pausa a reprodução e chama `_reload_state`, que delega
para `loader.load_map` (`parse -> reachability -> plan -> simulate`). Em caso de
sucesso, a janela troca a rede e os turnos, reinicia o índice de animação em 0
para que o visualizador recomece no primeiro turno exibido, recalcula a
projeção de coordenadas e o posicionamento dos rótulos, atualiza o subtítulo do
cabeçalho e o indicador `Makespan: N`, escreve `Carregado: <label>` na linha de
status e redesenha o canvas e a legenda.

Se o carregamento falhar, `_on_map_selected` captura `OSError`, `ParseError`,
`NoPathError`, `PlanningError` e `SimulationError`, mostra uma mensagem de
status inline em vermelho `Erro ao carregar <label>: <reason>`, restaura o
combobox para o rótulo ativo anterior e mantém a rede e a visão antigas.
Nenhum traceback é mostrado. A linha de status fica abaixo dos controles e
reporta tanto carregamentos bem-sucedidos quanto erros.

Isso torna o visualizador um pequeno ambiente interativo de trabalho: a mesma
janela pode comparar um mapa fácil com um difícil, inspecionar como as
capacidades mudam o timing e pular entre cenários de referência sem reiniciar o
processo.

### Como isso melhora a experiência

As duas visões atendem a necessidades diferentes. A linha do tempo ANSI é
rápida, sem dependências e ideal por SSH ou dentro de um terminal; ela preserva
o contrato de stdout limpo exigido pelo subject. A GUI é melhor para entender
movimento e conflitos: cores, formas das zonas, posições dos drones e reprodução
tornam gargalos e problemas de timing óbvios à primeira vista. O seletor de
mapa remove o ciclo usual de editar-executar-editar, e o tratamento de erros
consistente mantém ambas as visões amigáveis quando um mapa ou o ambiente não
está pronto.

## Exemplo de entrada e saída

### Entrada

Um mapa pequeno com uma zona de gargalo cuja capacidade é um:

```text
nb_drones: 2

start_hub: start 0 0 [color=green]
hub: middle 1 0 [color=blue max_drones=1]
end_hub: goal 2 0 [color=red]

connection: start-middle
connection: middle-goal
```

### Saída

```text
D1-middle
D1-goal D2-middle
D2-goal
```

Cada linha é um turno. No turno 1, somente o drone 1 se move, porque o drone 2
está esperando no hub inicial; drones que esperam são omitidos da linha. O
drone 1 chega ao objetivo no turno 2, enquanto o drone 2 entra no gargalo, e o
drone 2 chega ao objetivo no turno 3. O makespan é 3. Um turno totalmente idle
ainda ocuparia uma linha, vazia, então os números dos turnos nunca são
ambíguos.

## Equipe e Gestão do Projeto

### Equipe

Este é um projeto individual de **Dilaine Oliveira** (`dilferre`). A mesma
pessoa cobriu os principais papéis:

- **Desenvolvedor:** parser, grafo, planejador, simulador, saída e renderer.
- **Desenvolvedor da GUI:** projeção no canvas, desenho, controles de animação
  e integração opcional com Tkinter.
- **Testador e revisor:** testes unitários, mapas de regressão, edge cases e
  revisão manual.
- **Redator técnico:** este README, notas de mapas e exemplos de uso.
- **Mantenedor:** alvos do Makefile, workflow de CI e higiene do repositório.

### Planejamento

O trabalho foi dividido em fases e acompanhado com issues e pull requests no
GitHub. Cada fase teve uma branch focada e um PR para `main`. As fases cobriram
primeiro o parser e os modelos, depois o grafo e o planejador, depois a
simulação e a saída, e por fim os renderizadores, testes, documentação e
melhorias da GUI. Manter cada PR pequeno facilitou a revisão e manteve `main`
executável.

### O que funcionou

- Construir o parser estrito e os modelos de domínio antes do planejador tornou
  bugs posteriores muito mais fáceis de localizar.
- Separar planejamento, simulação e renderização manteve cada camada testável
  isoladamente.
- Testes de regressão fixaram o makespan esperado de cada mapa de referência e
  pegaram mudanças acidentais imediatamente.
- Rodar `flake8`, `mypy --strict` e `pytest` localmente antes de cada PR manteve
  o job de CI verde.
- O renderer ANSI e a GUI compartilham os mesmos dados, então uma correção de
  planejamento é visível nas duas visões.

### O que melhorar

- O planejador sequencial priorizado é determinístico e rápido, mas não
  globalmente ótimo; um planejador conjunto ou de reparo iterativo poderia
  reduzir ainda mais o makespan em mapas difíceis.
- Os testes da GUI cobrem descoberta de mapas, correspondência de rótulos e
  estado de recarga, mas não um loop de eventos Tk real; interações de widget
  como a seleção no combobox ainda merecem cobertura headless ou de integração.
- Mais testes baseados em propriedades poderiam explorar mapas gerados e
  combinações de capacidade em vez de apenas fixtures escritas à mão.
- A integração mais cedo do seletor de mapa teria evitado uma branch de feature
  tardia.
- A documentação poderia incluir tempos de benchmark por mapa em uma máquina
  fixa.

### Ferramentas

- **pytest** para testes unitários, de regressão e de edge cases.
- **flake8** para estilo, incluindo o limite de 79 colunas.
- **mypy --strict** para type hints completos.
- **GitHub Actions** (`.github/workflows/ci.yml`) roda em Ubuntu com Python
  3.10 e executa `scripts/ci.sh`.
- **Makefile** para um fluxo de trabalho local consistente.
- **`scripts/ci.sh`** também rejeita os imports proibidos de
  `networkx`/`graphlib` e pula verificações de forma graciosa enquanto o
  repositório não tem arquivos Python.
- **`scripts/check_memory.py`** executa o pipeline completo repetidamente e
  sinaliza objetos de domínio retidos.
