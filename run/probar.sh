#!/usr/bin/env bash
# Arranca la prueba de Xenoblade X nativa en Linux.
#   ./probar.sh                       sin ventana (por defecto en esta prueba)
#   ./probar.sh --gfx window          con ventana (¡pedir permiso antes!)
#   SEGUNDOS=60 ./probar.sh           corta a los N segundos
set -u
cd "$(dirname "$0")" || exit 1
export XC2_301_BOOTPARAM=1   # bloque de arranque del SDK (hilo principal), posiciones de XCX en xcx_boot.cpp
export XC2_301_VAMM=1        # gestor de memoria virtual del SDK
export NXRT_SYSTEM_LANGUAGE=${NXRT_SYSTEM_LANGUAGE:-LatinAmericanSpanish}
export NXRT_FS_SAVE_DIR="$PWD/save"
export NXRT_INI="$PWD/nxrt.ini"
GFX=headless
if [ "${1:-}" = "--gfx" ] && [ -n "${2:-}" ]; then GFX="$2"; shift 2; fi
if [ "$GFX" = "headless" ]; then export NXRT_AUDIO_SINK=${NXRT_AUDIO_SINK:-null}; fi
exec timeout -s INT "${SEGUNDOS:-90}" ../build/boot/xcx_boot --exefs "$(cd .. && pwd)/dump/exefs" --gfx "$GFX" "$@"
