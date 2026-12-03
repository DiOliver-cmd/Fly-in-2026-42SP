.DEFAULT_GOAL := help

.PHONY: help install run render gui debug test memcheck clean lint lint-strict

PYTHON ?= python3

# Map aliases (short names usable as extra goals).
MAP_linear := maps/easy/01_linear_path.txt
MAP_fork := maps/easy/02_simple_fork.txt
MAP_capacity := maps/easy/03_basic_capacity.txt
MAP_trap := maps/medium/01_dead_end_trap.txt
MAP_loop := maps/medium/02_circular_loop.txt
MAP_puzzle := maps/medium/03_priority_puzzle.txt
MAP_maze := maps/hard/01_maze_nightmare.txt
MAP_hell := maps/hard/02_capacity_hell.txt
MAP_ultimate := maps/hard/03_ultimate_challenge.txt
MAP_challenger := maps/challenger/01_the_impossible_dream.txt

MAP_ALIASES := linear fork capacity trap loop puzzle maze hell ultimate challenger
.PHONY: $(MAP_ALIASES)

# Pick the first map alias passed as a goal. A command-line MAP= wins.
_ALIAS_GOALS := $(filter $(MAP_ALIASES),$(MAKECMDGOALS))
ifneq ($(_ALIAS_GOALS),)
MAP := $(firstword $(foreach alias,$(_ALIAS_GOALS),$(MAP_$(alias))))
endif

MAP ?= maps/easy/01_linear_path.txt

# Alias goals are no-ops; they only select MAP above.
$(MAP_ALIASES):
	@:

help:
	@echo "Fly-In — alvos e flags do Makefile"
	@echo ""
	@echo "Uso: make <alvo> [mapa] [VAR=valor]"
	@echo ""
	@echo "Alvos:"
	@echo "  help         Mostra esta ajuda (padrão)"
	@echo "  install      Instala flake8, mypy e pytest"
	@echo "  run          Executa o simulador (stdout padrão)"
	@echo "  render       Executa forçando a visualização ANSI"
	@echo "  gui          Abre a interface gráfica (Tkinter)"
	@echo "  debug        Executa sob o depurador pdb"
	@echo "  test         Roda a suíte pytest"
	@echo "  memcheck     Verifica vazamento de memória"
	@echo "  lint         flake8 + mypy (flags do subject)"
	@echo "  lint-strict  flake8 + mypy --strict"
	@echo "  clean        Remove caches"
	@echo ""
	@echo "Mapas (segundo argumento; ex.: make gui puzzle):"
	@echo "  linear       $(MAP_linear)"
	@echo "  fork         $(MAP_fork)"
	@echo "  capacity     $(MAP_capacity)"
	@echo "  trap         $(MAP_trap)"
	@echo "  loop         $(MAP_loop)"
	@echo "  puzzle       $(MAP_puzzle)"
	@echo "  maze         $(MAP_maze)"
	@echo "  hell         $(MAP_hell)"
	@echo "  ultimate     $(MAP_ultimate)"
	@echo "  challenger   $(MAP_challenger)"
	@echo ""
	@echo "Exemplos:"
	@echo "  make run puzzle"
	@echo "  make render hell"
	@echo "  make gui challenger"
	@echo "  make run MAP=maps/easy/02_simple_fork.txt"
	@echo ""
	@echo "Variáveis:"
	@echo "  MAP=<arquivo>  Sobrescreve o mapa (tem prioridade sobre o alias)"
	@echo "  PYTHON=<bin>   Interpretador (padrão: python3)"

install:
	$(PYTHON) -m pip install flake8 mypy pytest

run:
	$(PYTHON) fly_in.py $(MAP)

render:
	$(PYTHON) fly_in.py $(MAP) --render

gui:
	@scripts/ensure_tk.sh "$(PYTHON)"
	$(PYTHON) fly_in.py $(MAP) --gui

debug:
	$(PYTHON) -m pdb fly_in.py $(MAP)

test:
	$(PYTHON) -m pytest -q

memcheck:
	$(PYTHON) scripts/check_memory.py

clean:
	rm -rf __pycache__ .mypy_cache .pytest_cache tests/__pycache__

lint:
	flake8 .
	mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports \
	       --disallow-untyped-defs --check-untyped-defs

lint-strict:
	flake8 .
	mypy . --strict
