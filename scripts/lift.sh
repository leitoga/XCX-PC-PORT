#!/bin/bash
# Traduce los 4 módulos de Xenoblade X a C++ (build/lift/<módulo>).
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT=$PWD
export PYTHONPATH=$ROOT/recomp
J=${JOBS:-$(( $(nproc) - 2 ))}
for m in main sdk subsdk0 rtld; do
  case $m in main) b=0x7100000000;; sdk) b=0x7500000000;; subsdk0) b=0x7600000000;; rtld) b=0x7700000000;; esac
  s=$ROOT/sites/sites-$m.txt; [ -f "$s" ] || s=
  [ -f build/lift/$m/module_$m.cpp ] && { echo "$m ya traducido"; continue; }
  echo "== $m ($b)"
  .venv/bin/python -u -c "
import sys; from nxrecomp.program import lift_module
spec={'kind':'nso','path':sys.argv[1],'base':int(sys.argv[2],16),'name':sys.argv[3],'game':'xcxns2','patches':None,
      'sites':sys.argv[4] or None,'census':None,'counters':None,'fps_sites':None,'index':None}
lift_module(spec, sys.argv[5], jobs=int(sys.argv[6]), bucket=0x40000)
" dump/exefs/$m $b $m "$s" build/lift/$m $J
done
echo LIFT_OK
