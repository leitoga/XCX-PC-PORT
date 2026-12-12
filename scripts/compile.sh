#!/bin/bash
# Compila lo traducido (build/lift) a build/obj y arma build/lib/nxmod_<módulo>.a con -O2 y SIMD del CPU local.
set -euo pipefail
cd "$(dirname "$0")/.."
INC=$PWD/recomp/include
export INC
if [ -z "${CXXC:-}" ]; then command -v ccache >/dev/null 2>&1 && CXXC="ccache clang++" || CXXC="clang++"; fi
export CXXC
J=${JOBS:-$(( $(nproc) - 1 ))}
# Low-RAM guard (e.g. 16 GB APU systems): cap parallel jobs so the build never runs out of memory. Only when JOBS is unset and RAM < 20 GB.
if [ -z "${JOBS:-}" ]; then
  _MEMG=$(awk '/^MemTotal:/{print int($2/1048576)}' /proc/meminfo 2>/dev/null || echo 0)
  if [ "${_MEMG:-0}" -gt 0 ] && [ "${_MEMG:-0}" -lt 20 ]; then
    _CAP=$(( _MEMG * 2 / 5 )); [ "$_CAP" -lt 2 ] && _CAP=2
    [ "$J" -gt "$_CAP" ] && { echo "RAM ${_MEMG} GB: limiting parallel jobs $J -> $_CAP"; J=$_CAP; }
  fi
fi
MODULES=${MODULES:-"main sdk subsdk0 rtld"}
mkdir -p build/obj build/lib
ARCHF=""
if [ -z "${NX_NO_FMA:-}" ] && [ -z "${NX_NO_SIMD_FLAGS:-}" ]; then
  grep -qw sse4_2 /proc/cpuinfo 2>/dev/null && ARCHF="$ARCHF -msse4.2"
  grep -qw popcnt /proc/cpuinfo 2>/dev/null && ARCHF="$ARCHF -mpopcnt"
  grep -qw avx2   /proc/cpuinfo 2>/dev/null && ARCHF="$ARCHF -mavx2"
  grep -qw fma    /proc/cpuinfo 2>/dev/null && ARCHF="$ARCHF -mfma"
  grep -qw f16c   /proc/cpuinfo 2>/dev/null && ARCHF="$ARCHF -mf16c"
  grep -qw bmi2   /proc/cpuinfo 2>/dev/null && ARCHF="$ARCHF -mbmi2"
fi
ARCHF="${ARCHF# }"
export ARCHF
HDR_HASH=$(cat "$INC/nxrecomp/neon.h" "$INC/nxrecomp/fpexact.h" 2>/dev/null | md5sum | cut -c1-12)
SIG="O2 $ARCHF $HDR_HASH"
if [ "$(cat build/obj/.flags 2>/dev/null)" != "$SIG" ]; then
  echo "banderas/headers nuevos ($SIG): se recompila todo"
  rm -f build/obj/*/*.o
fi
: > build/obj/todo.txt
for m in $MODULES; do
  [ -d "build/lift/$m" ] || continue
  for s in build/lift/$m/*.cpp; do
    o=build/obj/$m/$(basename "${s%.cpp}").o
    mkdir -p "$(dirname "$o")"
    [ -f "$o" ] && [ "$o" -nt "$s" ] && continue
    echo "$s $o" >> build/obj/todo.txt
  done
done
echo "a compilar: $(wc -l < build/obj/todo.txt) ($SIG)"
c1() { set -- $1; $CXXC -std=c++20 -O2 -w -fno-exceptions -fno-rtti -fno-stack-protector -fno-strict-aliasing \
  -ffp-contract=off -fno-math-errno -mcx16 $ARCHF -I "$INC" -I "$(dirname "$1")" -c "$1" -o "$2" 2> "$2.err" || { echo "FALLO $1"; cat "$2.err" | head -20; return 255; }; rm -f "$2.err"; }
export -f c1
xargs -a build/obj/todo.txt -d '\n' -P "$J" -I{} bash -c 'c1 "$@"' _ {}
echo "$SIG" > build/obj/.flags
for m in $MODULES; do
  [ -d "build/obj/$m" ] || continue
  rm -f build/lib/nxmod_$m.a
  ar rcs build/lib/nxmod_$m.a build/obj/$m/*.o
done
ls -la build/lib
echo COMPILE_OK
