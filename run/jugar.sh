#!/usr/bin/env bash
# Lanza Xenoblade Chronicles X: Definitive Edition (Switch 2 Edition) nativo en Linux.
#   - 4K (3840x2160) a 60 fps con NVIDIA NGX DLSS 4 (Preset M + Halton jitter)
#   - Audio nativo Linux por SDL3 (PipeWire / PulseAudio / ALSA)
#   - Mando (Xbox / PlayStation / Pro Controller vía SDL3) + teclado
#   - Menú de opciones en juego: tecla ESC (o F1)
#   - Pantalla completa: F11 / Alt+Enter
set -u
cd "$(dirname "$0")" || exit 1

# MangoHud's Vulkan layer breaks the swapchain and crashes the port: off unless XCX_MANGOHUD=1
if [ "${XCX_MANGOHUD:-0}" != 1 ]; then export MANGOHUD=0 DISABLE_MANGOHUD=1; fi

export XC2_301_BOOTPARAM=1
export XC2_301_VAMM=1
export NXRT_SYSTEM_LANGUAGE=${NXRT_SYSTEM_LANGUAGE:-LatinAmericanSpanish}
export NXRT_FS_SAVE_DIR="$PWD/save"
export NXRT_INI="$PWD/nxrt.ini"
export NXRT_AUDIO_SINK=${NXRT_AUDIO_SINK:-auto}

exec ../build/boot/xcx_boot --exefs "$(cd .. && pwd)/dump/exefs" --gfx window "$@"
