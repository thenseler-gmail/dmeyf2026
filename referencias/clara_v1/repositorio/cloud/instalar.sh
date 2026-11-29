#!/usr/bin/env bash
set -euo pipefail
umask 077
CHURN_REPO=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
CHURN_ROOT=$(dirname -- "$CHURN_REPO")
CHURN_PYTHON=''
CHURN_SYSTEM=0
while (($#)); do
  case "$1" in
    --sistema) CHURN_SYSTEM=1; shift ;;
    --python) CHURN_PYTHON=${2:?Falta ruta de Python}; shift 2 ;;
    *) echo "Uso: bash cloud/instalar.sh [--sistema] [--python /ruta/python3.14]" >&2; exit 2 ;;
  esac
done
[[ $(uname -m) == x86_64 && $(uname -s) == Linux ]] || { echo 'Se requiere Linux x86_64'; exit 1; }
if ((CHURN_SYSTEM)); then
  sudo apt-get update
  sudo apt-get install -y build-essential pkg-config libssl-dev zlib1g-dev libbz2-dev libreadline-dev libsqlite3-dev libffi-dev liblzma-dev libgomp1 libncurses-dev uuid-dev ca-certificates python3
fi
python3 "$CHURN_REPO/cloud/preparar.py"
if [[ -z "$CHURN_PYTHON" ]]; then
  CHURN_PYTHON="$CHURN_ROOT/runtime/python-3.14.4/bin/python3.14"
  if [[ ! -x "$CHURN_PYTHON" ]]; then
    python3 "$CHURN_REPO/cloud/preparar.py" --python-source
    (
      cd "$CHURN_ROOT/runtime/build/Python-3.14.4"
      ./configure --prefix="$CHURN_ROOT/runtime/python-3.14.4" --with-ensurepip=install
      make -j 6
      make install
    )
  fi
fi
"$CHURN_PYTHON" -c 'import sys,ssl,sqlite3,bz2,lzma,ctypes; assert sys.version_info[:3] == (3,14,4), sys.version'
"$CHURN_PYTHON" -m venv "$CHURN_ROOT/.venv"
"$CHURN_ROOT/.venv/bin/python" -m pip install --no-index --find-links "$CHURN_ROOT/runtime/paquete/wheelhouse" --require-hashes -r "$CHURN_REPO/codigo/requirements-linux-py314.lock"
"$CHURN_ROOT/.venv/bin/python" -m pip check
mkdir -p "$CHURN_ROOT/evidencia"
(
  cd "$CHURN_REPO/codigo"
  "$CHURN_ROOT/.venv/bin/python" -m unittest discover -v
) 2>&1 | tee "$CHURN_ROOT/evidencia/tests_instalacion.log"
"$CHURN_ROOT/.venv/bin/python" -m unittest discover -s "$CHURN_REPO/cloud" -p 'test_*.py' -v 2>&1 | tee "$CHURN_ROOT/evidencia/tests_cloud.log"
"$CHURN_ROOT/.venv/bin/python" "$CHURN_REPO/codigo/operar.py" verificar --instance "$CHURN_ROOT/runtime/paquete/snapshot_201912"
echo 'Instalación terminada. Falta ejecutar: ./churn aceptar'
