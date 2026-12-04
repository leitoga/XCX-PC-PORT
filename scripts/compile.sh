#!/bin/bash
# Compila lo traducido (build/lift) a build/obj y arma build/lib/nxmod_<módulo>.a, con las banderas de tools/build/build.sh
# del port nativo del XC2 (salvo -O1, como el paquete, para acortar el tiempo).
set -euo pipefail
cd "$(dirname "$0")/.."
INC=$PWD/recomp/include
export INC
J=${JOBS:-$(( $(nproc) - 1 ))}
mkdir -p build/obj build/lib
: > build/obj/todo.txt
for s in build/lift/*/*.cpp; do
  m=$(basename "$(dirname "$s")"); o=build/obj/$m/$(basename "${s%.cpp}").o
  mkdir -p "$(dirname "$o")"
  [ -f "$o" ] && [ "$o" -nt "$s" ] && continue
  echo "$s $o" >> build/obj/todo.txt
done
echo "a compilar: $(wc -l < build/obj/todo.txt)"
c1() { set -- $1; ccache clang++ -std=c++20 -O1 -w -fno-exceptions -fno-rtti -fno-stack-protector -fno-strict-aliasing \
  -ffp-contract=off -fno-math-errno -mcx16 -I "$INC" -I "$(dirname "$1")" -c "$1" -o "$2" 2> "$2.err" || { echo "FALLO $1"; return 255; }; rm -f "$2.err"; echo "ok $1"; }
export -f c1
xargs -a build/obj/todo.txt -d '\n' -P "$J" -I{} bash -c 'c1 "$@"' _ {}
for m in main sdk subsdk0 rtld; do
  rm -f build/lib/nxmod_$m.a
  ar rcs build/lib/nxmod_$m.a build/obj/$m/*.o
done
ls -la build/lib
echo COMPILE_OK
