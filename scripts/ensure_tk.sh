#!/usr/bin/env bash
# Ensure the Python interpreter can import tkinter, installing the
# distribution package when privileges allow it.
#
# Usage: ensure_tk.sh [python-executable]
# Exit status: 0 when tkinter is available, 1 otherwise.

set -u

python_bin="${1:-python3}"

if "$python_bin" -c "import tkinter" >/dev/null 2>&1; then
    exit 0
fi

echo "tkinter não encontrado; tentando instalar python3-tk..." >&2

if [ "$(id -u)" = "0" ]; then
    apt-get update && apt-get install -y python3-tk
    exit 0
fi

if command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then
    sudo apt-get update && sudo apt-get install -y python3-tk
    exit 0
fi

echo "Não foi possível instalar python3-tk automaticamente." >&2
echo "python3-tk é um pacote do sistema e exige root/sudo." >&2
echo "Opções: peça a instalação ao responsável, ou use 'make run'" >&2
echo "(visual ANSI no terminal, sem dependências)." >&2
exit 1
