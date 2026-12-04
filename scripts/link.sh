#!/bin/bash
# Enlaza build/boot/xcx_boot: nuestro arranque + los módulos traducidos + el runtime nativo ya compilado del port del XC2
# (~/xc2-port-build/build-gfx-025, solo lectura). Misma receta que tools/build/build-boot.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
R=${XCX_RUNTIME_SRC:-$PWD/runtime-src}
G=${XCX_RUNTIME:-$PWD/build/runtime-ngx}
OUT=build/boot; mkdir -p $OUT/obj
INC=(-I "$R/include" -I "$PWD/recomp/include" -I "$PWD/src" -I "$G/_deps"
     -I "$G/_deps/volk-src" -I "$G/_deps/vulkan_headers-src/include" -I "$G/_deps/vma-src/include")
for f in $(pkg-config --cflags-only-I sdl3 2>/dev/null); do INC+=("$f"); done
FL=(-std=c++23 -O2 -w -fno-strict-aliasing -DXCX_DEFAULT_EXEFS="\"$PWD/dump/exefs\"" -DUNICODE -D_UNICODE)
clang++ "${FL[@]}" "${INC[@]}" -c src/xcx_boot.cpp -o $OUT/obj/xcx_boot.o
clang++ "${FL[@]}" "${INC[@]}" -c src/xcxns2/xcxns2_game.cpp -o $OUT/obj/xcxns2_game.o
L=()
for n in nxrt_gfx nxrt nxrt_imgui nxrt_tiling nxrt_volk nxrt_zstd nxrt_astc2bc7; do L+=("$G/lib$n.a"); done
NGX_LIB=()
if [ -f "$PWD/third_party/ngx-sdk/lib/libnvsdk_ngx.a" ]; then NGX_LIB+=("$PWD/third_party/ngx-sdk/lib/libnvsdk_ngx.a"); fi
clang++ $OUT/obj/xcx_boot.o $OUT/obj/xcxns2_game.o \
  -Wl,--start-group build/lib/nxmod_main.a build/lib/nxmod_sdk.a build/lib/nxmod_subsdk0.a build/lib/nxmod_rtld.a -Wl,--end-group \
  "${L[@]}" "${NGX_LIB[@]}" "$G/_deps/sdl3-build/libSDL3.a" $(pkg-config --libs dav1d) ${XCX_EXTRA_LIBS:--lvpx -lvorbis -logg -lopus} -pthread -ldl -lm -rdynamic \
  "-Wl,-Map=$OUT/xcx_boot.map" -o $OUT/xcx_boot
ls -la $OUT/xcx_boot
echo LINK_OK
