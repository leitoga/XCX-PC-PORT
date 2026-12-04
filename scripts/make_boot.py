# Genera src/xcx_boot.cpp a partir de xc2_boot.cpp del port del XC2 (sin modificar el original).
# Quita los ganchos propios del ejecutable de XC2 y adapta los del sdk/rtld a las posiciones de XCX 2.0.0.
import re, sys
src = open(sys.argv[1], encoding='utf-8').read()

def sub(old, new, count=1):
    global src
    n = src.count(old)
    if n < 1 or (count == 1 and n != 1):
        sys.exit('no encontrado (o repetido %d veces): %r' % (n, old[:80]))
    src = src.replace(old, new)

sub('#include "xc2ns2/xc2ns2_game.h"', '#include "xcxns2/xcxns2_game.h"')
sub('nxrt_register_game_xc2ns2_core();', 'nxrt_register_game_xcxns2_core();')
sub('const char *logp = "xc2_boot.log";', 'const char *logp = "xcx_boot.log";')
# los idiomas del XC2 forzados por el arranque: los de XCX se toman del entorno/config
sub('    _putenv_s("NXRT_TITLE_SUPPORTED_LANGUAGES", "Japanese,BritishEnglish,French,German,Italian,Spanish,Chinese,Taiwanese,Korean,SimplifiedChinese,TraditionalChinese");',
    '    // (XCX: sin lista de idiomas fija del XC2)')
# todo el bloque de ganchos del main de XC2, desde la sonda de modelos hasta justo antes del arreglo del hilo principal
a = src.index('    if (std::getenv("XC2_MODEL_PROBE")) arm_model_probe(main_base);')
b = src.index('    // XC2_301_BOOTPARAM=1 (HANDOVER 89)')
src = src[:a] + '#if 0  // XCX: ganchos del ejecutable de XC2 (direcciones de su main), no aplican\n' + src[a:b] + '#endif\n' + src[b:]
# sdk: ThreadManagerImplByHorizon ctor y el puntero al bloque de parámetros de arranque
sub('g_sdk_base + 0x170030', 'g_sdk_base + 0x150244', count=2)
sub('const uint64_t pptr = g_sdk_base + 0xe75408;', 'const uint64_t pptr = g_sdk_base + 0xddfbd0;')
# sdk: VammManager::AllocateAddressRegion / InitializeIfEnabled
sub('g_sdk_base + 0x16dcc0', 'g_sdk_base + 0x14e040', count=2)
sub('g_sdk_base + 0x16daa0', 'g_sdk_base + 0x14de3c')
# rtld: el mismo punto (b.eq tras el prólogo de la función devuelta por el getter)
sub('hook_add_entry(g_rtld_base + 0x1470,', 'hook_add_entry(g_rtld_base + 0x16b0,')
sub('static_cast<uintptr_t>(g_rtld_base + 0x3000)) = 1;\n        std::fprintf(stderr, "rtld: flag helper -> [rtld+0x3000] = 1\\n");',
    'static_cast<uintptr_t>(g_rtld_base + 0x3000)) = 1;   // TODO XCX: confirmar la bandera\n        std::fprintf(stderr, "rtld: flag helper (XCX 0x16b0)\\n");')
# ganchos de depuración del main de XC2 después del de rtld, y los de audio/Opus (posiciones del sdk de XC2)
a = src.index('    nxrt::hook_add_entry(main_base + 0x77ef28,')
b = src.index('    // The game reaches NVN only through `nvnBootstrapLoader`')
src = src[:a] + '\n#if 0  // XCX: ganchos de depuración del main de XC2 y audio/Opus del sdk de XC2\n' + src[a:b] + '#endif\n' + src[b:]
open(sys.argv[2], 'w', encoding='utf-8').write(src)
print('ok')
