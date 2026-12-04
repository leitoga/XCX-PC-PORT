# Xenoblade Chronicles X (Switch 2 Edition) con el motor del port de Xenoblade 2: prueba de viabilidad

Fecha: 2026-11-27. Juego: tu volcado `Xenoblade Chronicles X Definitive Edition – Nintendo Switch 2 Edition
[0400453019AA8001][2.0.0].nup`. Todo vive en `~/xeno2switch2/xcx-port/`. No se tocó `~/xc2-ns2-recomp` ni
`~/xeno2switch2/xc2-launcher`: del port del XC2 solo se **leyeron** sus herramientas y su código.

## En una línea

**Sí se puede.** El ejecutable de Xenoblade X se tradujo entero, se compiló para Linux nativo y **arranca**: monta sus
datos, crea su partida, levanta todos sus hilos, reproduce el video de apertura (en la decodificadora de video de tu
placa), pasa por las pantallas de carga y llega a una pantalla nueva (casi seguro la de título). Dibuja de forma estable
a 30 cuadros por segundo durante 3 minutos, sin caerse. Lo que falta es el trabajo de siempre de un port (sombreadores,
sonido, arreglos propios del juego), no un muro. Todavía **no hay imagen** porque falta traducir los sombreadores.

## 1. Qué se hizo

| Paso | Resultado |
|---|---|
| Extraer el `.nup` con `herramientas/nup-extraer.py` | `dump/exefs` (4 módulos: main, sdk, subsdk0, rtld) y `dump/romfs` (15,6 GB: `sts.ard/.arh`, `stso.ard/.arh`, `movie`, `movie4`, `sound`) |
| Traducir el código ARM a C++ con el traductor del port (nxrecomp, copiado a `recomp/`) | **104.477 funciones de main, 47.871 de sdk, 2.707 de subsdk0, 39 de rtld; 8,3 millones de instrucciones; 0 sin traducir.** Tardó ~35 s |
| Compilar para Linux (clang, mismas banderas que el port nativo del XC2) | 131 archivos en 3 min 33 s, sin un solo error |
| Arranque propio `src/xcx_boot.cpp` | Generado por `scripts/make_boot.py` a partir de `xc2_boot.cpp`: se apagan los ~60 ganchos atados al ejecutable de XC2 y se adaptan los 3 arreglos del sistema a las posiciones del sdk/rtld de XCX |
| Ficha del juego `src/xcxns2/` | Id, nombre, carpeta de partidas, datos del `main.npdm` (idénticos a los del XC2: pila 1 MiB, prioridad 44, memoria del sistema 0x6000000) |
| Enlazar contra el motor nativo ya compilado (`~/xc2-port-build/build-gfx-025`, solo lectura) | `build/boot/xcx_boot` (207 MB), enlazó a la primera. Después se rearmó contra una copia propia del motor con VP9 (`build/runtime`, prueba 3) |
| Arrancar sin ventana (`run/probar.sh`) | Ver la sección 3 |

Se eligió el **camino nativo de Linux** (la rama `linux-port-025` del port, que ya armaste en `~/xc2-port-build`) en vez
del paquete de Windows bajo Wine. En el paquete, el arranque del XC2 viene ya compilado dentro de `xc2_rt.dll` con
todos sus ganchos al ejecutable del XC2 y no se puede quitar. En el nativo, el arranque se compila aparte y se pudo hacer
uno para XCX.

### Por qué el XC2 y el XCX encajan tan bien

- Mismo estudio, mismo motor y **el mismo sdk de Nintendo**: las funciones del sistema que el arranque del XC2 tiene que
  retocar existen en el de XCX con los mismos nombres, solo en otras posiciones (el sdk sí trae nombres de funciones).
- Mismos parámetros de arranque en `main.npdm`.
- Mismo formato de archivo de datos (`.ard` con registros `xbc1`): la herramienta de sombreadores del XC2 lo leyó
  sin cambios.
- El ejecutable de XCX trae casi tan pocos nombres de función como el del XC2 3.0.1 (395 contra 61), así que
  diagnosticar uno cuesta lo mismo que el otro.

## 2. Los arreglos del sistema adaptados a XCX

| Arreglo (en el XC2) | Qué hace | Posición en XC2 3.0.1 | Posición en XCX 2.0.0 |
|---|---|---|---|
| `XC2_301_BOOTPARAM` | Escribe el identificador del hilo principal donde el sdk lo busca | sdk+0x170030, puntero en sdk+0xe75408 | **sdk+0x150244, puntero en sdk+0xddfbd0** (funcionó: bloque escrito) |
| `XC2_301_VAMM` | Inicializa el gestor de memoria virtual antes de su primer uso | sdk+0x16dcc0 / +0x16daa0 | **sdk+0x14e040 / +0x14de3c** (funcionó) |
| ayudante del rtld | Atajo en el cargador | rtld+0x1470 | rtld+0x16b0 (no hizo falta: nunca se disparó) |

Los textos del registro siguen diciendo "sdk+0x170030" porque el mensaje se copió tal cual, pero las direcciones reales
son las de XCX.

## 3. Hasta dónde llegó (sin ventana)

### Prueba 1: 90 s sin tocar nada

- Carga los 4 módulos, entra por el rtld, ejecuta la inicialización del sdk de Nintendo y el `main` del juego.
- Monta los 15,6 GB de datos y **crea su partida** (`run/save`).
- Inicializa el sistema gráfico de Switch 2 (NVN2) sobre Vulkan y abre 1920x1080 (y objetivos de 3840x2160).
- **Dibuja de forma estable: 30 cuadros por segundo durante los 90 s**, unos 15.000 comandos gráficos por cuadro,
  sin una sola caída ni error grave.
- Pide 3.248 sombreadores distintos. Ninguno estaba traducido todavía, así que la imagen sale vacía o incompleta (por
  eso la prueba fue sin ventana).

### Prueba 2: 120 s pulsando A y + cada pocos segundos

- El juego **reacciona a los botones**: a los ~18 s arranca el video de apertura `movie4/xs00010100.webm`.
- Ese video es **VP9 en 4K**. El motor nativo que tenés compilado se armó **sin decodificador VP9** (el XC2 usa AV1 en
  sus videos, que sí está), así que el juego espera un cuadro de video que nunca llega y **deja de dibujar a los 20 s**.
  Es un problema de compilación del motor, no del juego: el paquete de Windows del XC2 trae FFmpeg con VP9, y tu sistema
  tiene libvpx (la búsqueda del motor solo miraba rutas de Windows).

### Prueba 3: igual que la 2, 180 s, con una copia propia del motor con VP9

Se compiló una copia propia del motor en `build/runtime` desde el mismo código (fuera del repositorio, sin tocarlo),
con `-DNXRT_LIBVPX_ROOT=/usr -DNXRT_VORBIS_ROOT=/usr` (1 min 32 s), y se volvió a enlazar XCX contra ella.

- El video de apertura **se reproduce**: el motor lo manda a la decodificadora de video por hardware de la placa NVIDIA
  (NVDEC), entrega los primeros cuadros 4K y el juego los lee. libvpx dio 8 errores al principio del video (queda para
  mirar).
- Con las pulsaciones de A el video **termina** y el juego libera el reproductor, pasa por **dos pantallas de carga**
  (26-31 s) y llega a una **pantalla nueva**, que pide **443 sombreadores más** (3.691 en total). Casi seguro es la
  pantalla de título.
- Ahí se queda, estable a 30 cuadros por segundo, hasta los 180 s. Las pulsaciones siguientes de A y + no cargan nada
  nuevo: sin imagen no se puede saber si espera otro botón, un aviso o si está trabada esperando algo.
- Memoria usada: 1,1-1,4 GB. Ninguna caída.

## 4. Lo que falla o falta

| # | Qué | Gravedad | Comentario |
|---|---|---|---|
| 1 | **Sombreadores sin traducir** | Alta, pero de proceso conocido | La extracción del archivo funciona tal cual: **8.257 sombreadores distintos** salieron de `sts.ard` (el XC2 tiene ~12.100), y el motor guarda los 3.248 que pide. El traductor (`spirv_harness.exe` del paquete del XC2) **no arranca hoy en esta PC** bajo Wine, ni siquiera imitando exactamente cómo lo llama el armado del XC2 (falla al cargar `System.Runtime.dll`). Es un problema de esa herramienta en este entorno; también afectaría a un nuevo armado del XC2. Hay que resolverlo (o compilar el traductor para Linux con .NET) antes de ver una imagen |
| 2 | **Videos VP9** | Resuelto en la prueba 3 | El motor con libvpx los reproduce por hardware. Quedan 8 errores de libvpx al empezar un video, a revisar |
| 2b | **La pantalla de título no avanza** con A/+ | Desconocida | Hace falta ver la imagen para saber qué espera |
| 3 | 2.178 de los 3.248 sombreadores pedidos están en `sts.ard`; los otros 1.070 vienen de otro lado | Media | Probablemente `stso.ard` u otro tipo de registro; con la recolección en vivo del motor (como el "prefill" del XC2) se juntan igual |
| 4 | 16 texturas que "no entran en su bloque de memoria" | Baja/media | El XC2 tiene 2 de estas; habrá que mirar el caso de XCX |
| 5 | Sonido | Desconocido | El XC2 necesitó arreglos propios de audio/Opus atados a su sdk (`x2_audio301.cpp`, `x2_opus301.cpp`); se apagaron. El juego pidió el decodificador Opus por hardware sin quejarse, pero no se probó si suena |
| 6 | Arreglos propios del juego | Desconocido hasta ver imagen | Velocidad de cuadros (el XC2 tiene ganchos para 60 fps), resolución nativa, DLSS, menús: en el XC2 son ~60 ganchos con direcciones de su ejecutable; para XCX habría que encontrarlos de nuevo |
| 7 | Limitaciones heredadas del port nativo del XC2 | Media | Las de `~/xc2-port-build/ESTADO.md` (texturas viejas en el escenario por la vigilancia de memoria, sin sonido) valen también acá |

## 5. Cómo seguir (si decidís seguir)

1. ~~Motor con VP9~~: hecho (`build/runtime`). Para volver a enlazar:
   `XCX_RUNTIME=$PWD/build/runtime XCX_EXTRA_LIBS="-lvpx -lvorbis -logg" ./scripts/link.sh`.
2. **Traductor de sombreadores**: averiguar por qué `spirv_harness.exe` ya no arranca bajo Wine, o compilarlo para Linux
   (está en el repositorio del port, necesita el SDK de .NET 10). Con eso: traducir los 8.257 del archivo y los que el
   motor recolecta en vivo.
3. **Primera imagen con ventana** (con tu permiso).
4. Recién ahí: sonido, 60 fps, menús, partida, y el lanzador propio.

## 6. ¿Vale la pena seguir hacia un port completo con su propio lanzador?

**Sí, con expectativas realistas.**

A favor:
- La parte que más miedo daba (traducir y arrancar el ejecutable) **funcionó al primer intento**, en una tarde, sin
  tocar el traductor ni el motor. El código de XCX no usa nada que el traductor no conozca.
- El motor ya entiende el sistema gráfico de Switch 2 de XCX: arranca, crea todo y dibuja estable.
- Las herramientas del XC2 (archivo de datos, extracción de sombreadores) sirven tal cual.
- Tu lanzador del XC2 se puede reaprovechar casi entero (instancias, Wine/Proton, mods, opciones): solo cambian el
  juego, sus rutas y su armado.

En contra / lo que va a costar:
- Todo lo que el XC2 tiene a medida (unos 60 ganchos en su ejecutable: 60 fps, resolución, DLSS, memoria, audio) hay que
  **rehacerlo para XCX**, y su ejecutable no trae nombres de funciones. El autor del port del XC2 tardó semanas en eso,
  con el juego ya andando.
- El port nativo de Linux todavía tiene sus propios problemas abiertos (texturas, sonido), que XCX hereda.
- XCX es un mundo abierto más grande que el del XC2: es esperable que aparezcan problemas de memoria y rendimiento que
  el XC2 no tuvo.

Estimación honesta: **días** para ver la pantalla de título con imagen (resolver sombreadores y VP9), **semanas** para
llegar a jugar la primera hora de forma estable, y **meses** para algo comparable al port del XC2 hoy. Lo
recomendable es dar el paso de la primera imagen antes de invertir en el lanzador.

## 7. Cómo repetir todo

```bash
cd ~/xeno2switch2/xcx-port
./scripts/lift.sh          # traduce (build/lift)
./scripts/compile.sh       # compila (build/lib/nxmod_*.a)
python3 -I scripts/make_boot.py ~/xc2-ns2-recomp/xc2/src/xc2_boot.cpp src/xcx_boot.cpp
cmake -S ~/xc2-ns2-recomp/third_party/fefw-recomp/runtime -B build/runtime -GNinja -DCMAKE_BUILD_TYPE=Release \
  -DNXRT_DEPS_DIR=$HOME/xc2-port-build/deps -DNXRT_BUILD_TESTS=OFF -DNXRT_BUILD_LIFT_TESTS=OFF -DNXRT_BUILD_GAMES=OFF \
  -DNXRT_LIBVPX_ROOT=/usr -DNXRT_VORBIS_ROOT=/usr
ninja -C build/runtime nxrt nxrt_gfx nxrt_imgui nxrt_tiling nxrt_volk nxrt_zstd nxrt_astc2bc7 SDL3-static
XCX_RUNTIME=$PWD/build/runtime XCX_EXTRA_LIBS="-lvpx -lvorbis -logg" ./scripts/link.sh   # enlaza build/boot/xcx_boot
SEGUNDOS=90 ./run/probar.sh   # sin ventana; registros en run/xcx_boot.log
```

Archivos: `recomp/games/xcxns2/config.py` (configuración del traductor), `sites/` (puntos de enganche del sdk/rtld),
`scripts/syms.py` y `scripts/dis.py` (buscar funciones y desensamblar), `run/nxrt.ini` (configuración del motor),
`run/prueba1.*`, `run/prueba2.*`, `run/prueba3.*` (registros de las pruebas), `run/missing/` (los 3.691 sombreadores
que pidió el juego), `build/shaders/` (índice del archivo y los 8.257 sombreadores extraídos), `tools/spirv_harness`
(envoltorio de Wine para el traductor; el prefijo de prueba se borró porque no sirvió).

Espacio: `dump/` 15 GB (se puede borrar y volver a extraer del `.nup`), `build/` 1,5 GB.
