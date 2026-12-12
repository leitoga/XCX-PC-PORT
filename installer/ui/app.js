/* Xenoblade Chronicles X Switch 2 Edition — Installer UI Logic */

const I18N = {
  es: {
    subtitle: "Switch 2 Edition · Instalador y Lanzador Linux",
    check_upd: "Actualizar",
    update_now: "Actualizar ahora",
    open_folder: "Carpeta",
    close: "Cerrar",
    tab_install: "Instalar",
    tab_play: "Jugar",
    tab_mods: "Mods",
    tab_saves: "Saves",
    tab_settings: "Ajustes",
    sec_mods: "Gestor de Mods (run/mods)",
    import_mod_zip: "Importar .zip",
    import_mod_dir: "Importar Carpeta",
    open_mods_dir: "Abrir mods/",
    refresh: "Actualizar",
    mods_empty: "No hay mods instalados todavía.",
    sec_saves: "Gestor de Partidas y Backups",
    active_save: "Partida activa",
    create_backup: "Crear Backup",
    import_save: "Importar Save",
    open_save_dir: "Abrir save/",
    sec_xc2_editor: "Editor de Save XC2 (bf2savefile.sav)",
    ed_money: "Dinero (Gold)",
    ed_common: "Cristales Comunes",
    ed_rare: "Cristales Raros",
    ed_legendary: "Cristales Legendarios",
    ed_overdrive: "Protocolos Overdrive",
    save_edits: "Guardar en Save",
    sec_backups: "Copias de Seguridad (.zip)",
    backups_empty: "Todavía no hay backups creados.",
    sec_source: "Origen del Dump (Tu copia legal)",
    source_type: "Formato del dump",
    mode_dir: "Carpeta extraída",
    source_path: "Archivo .nup o carpeta",
    dest_path: "Carpeta de instalación",
    browse: "Examinar",
    force_rebuild: "Forzar recompilación completa (ignorar caché)",
    mod_lin_install: "Instalar mod: Versión Ultra Censurada",
    mod_normal_install: "Instalar mod: Versión Sin Censura",
    bundled_mods: "Mods incluidos (se generan desde tu juego)",
    bundled_install: "Instalar",
    bundled_rebuild: "Regenerar",
    bundled_working: "Generando...",
    bundled_ready: "Generado",
    bundled_missing: "Sin generar",
    sec_pipeline: "Pipeline de Instalación (Reanudable)",
    step_extract: "1. Extraer Dump (ExeFS + RomFS)",
    step_lift: "2. Traducir Binarios ARM64 + Hooks del Port",
    step_compile: "3. Compilar C++ y Enlazar Runtime DLSS 4",
    step_prepare: "4. Preparar Shaders (9,351 SPIR-V) y Recursos",
    ready: "Listo para instalar o verificar el port.",
    sec_launch: "Listo para Jugar — Port Nativo Linux",
    install_state: "Estado de la instalación",
    shader_cache: "Caché de Shaders SPIR-V validados",
    desktop_shortcut: "Acceso directo en el menú (.desktop)",
    create_shortcut: "Crear Acceso",
    regen_shaders: "Regenerar shaders",
    regen_shaders_btn: "Regenerar",
    in_game_menu: "Menú de opciones dentro del juego",
    sec_avatar: "Personalización de Personajes (Busto y Glúteos)",
    avatar_bust: "Busto del Avatar",
    party_bust: "Busto del Grupo (Fem.)",
    avatar_glutes: "Glúteos del Avatar",
    party_glutes: "Glúteos del Grupo (Fem.)",
    sec_display: "Pantalla, Idioma, DLSS 4 y FSR 3.1",
    upscaler_lbl: "Reescalador (NVIDIA / AMD / Intel)",
    perf_lbl: "Perfil de rendimiento",
    dlss_preset_lbl: "Preset del modelo DLSS 4",
    sharpness_lbl: "Nitidez RCAS (FSR / Espacial)",
    game_lang: "Idioma del juego",
    out_res: "Resolución de salida",
    dlss_quality: "Calidad de Escalado (DLSS / FSR)",
    win_mode: "Modo de ventana",
    show_fps: "Mostrar contador de FPS",
    live_status: "Estado del Sistema y Port",
    btn_install: "Instalar Port",
    btn_save: "Guardar Ajustes",
    btn_launch: "Jugar Ahora",
    cancel: "Cancelar",
    tip: "Tip: cada paso completado se guarda en xcx-install.json para reanudar al instante",
    descs: {
      desc_source_mode: ["Formato del dump", "Soporta dumps Switch 2 (.nup) con extracción automática vía nup-extraer.py, o una carpeta ya extraída que contenga exefs/ y romfs/."],
      desc_source_path: ["Archivo .nup o carpeta", "Seleccioná tu copia dumpeada de Xenoblade Chronicles X: Definitive Edition (Switch 2 Edition Ver. 2.0.0)."],
      desc_dest_path: ["Carpeta de instalación", "Carpeta grabable donde se extraerá el dump, se compilará el binario nativo xcx_boot y se guardarán los shaders y partidas."],
      desc_force: ["Recompilación completa", "Por defecto el instalador reutiliza pasos ya completados en xcx-install.json. Activá esto para rehacer todo desde cero."],
      desc_mod_lin: ["Versión Ultra Censurada", "Muchas prendas femeninas tienen una versión que solo usa Lin. Con esto, todas las chicas usan la versión ultra censurada. Podés instalar ambos mods juntos y alternar entre ellos (o ninguno) en la pestaña Mods."],
      desc_mod_normal: ["Versión Sin Censura", "Lin y el resto vuelven a usar la versión sin censura de esas prendas. Podés instalar ambos mods juntos y alternar entre ellos (o ninguno) en la pestaña Mods; en juego no pueden estar activos a la vez."],
      desc_step_extract: ["Paso 1 · Extracción", "Extrae los módulos ejecutables (main, sdk, subsdk0, rtld) y el RomFS de 15.6 GB desde tu dump."],
      desc_step_lift: ["Paso 2 · Levantado ARM64", "Traduce los binarios de Switch 2 a C++ nativo e inyecta automáticamente el hook de personalización del avatar."],
      desc_step_compile: ["Paso 3 · Compilación y Enlace", "Compila en paralelo usando todos los núcleos de tu CPU y enlaza xcx_boot con el runtime Vulkan + NVIDIA NGX DLSS 4."],
      desc_step_prepare: ["Paso 4 · Shaders y Recursos", "Prepara los 9,351 shaders SPIR-V pre-validados, los recursos visuales del menú y la configuración óptima 4K 60 FPS."],
      desc_bust: ["Busto del Avatar (Cross)", "Escala exclusivamente el busto de tu Avatar femenino (70% ~ 140%, 100% default) sin afectar al resto del grupo."],
      desc_party_bust: ["Busto del Grupo (Femeninas)", "Escala el busto del resto de personajes femeninos del grupo (Elma, Lin, etc.) de forma independiente (70% ~ 140%)."],
      desc_glutes: ["Glúteos del Avatar (Cross)", "Aumenta o reduce la plenitud de glúteos y caderas solo en tu Avatar femenino (85% ~ 135%) sin deformar las piernas."],
      desc_party_glutes: ["Glúteos del Grupo (Femeninas)", "Ajusta la plenitud de glúteos y caderas de forma independiente para el resto de personajes femeninos (85% ~ 135%)."],
      desc_game_lang: ["Idioma del juego", "Elige el idioma de textos y menús de Xenoblade Chronicles X (Español, Inglés, Japonés, etc.). Se aplica al iniciar el juego."],
      desc_res: ["Resolución de salida", "Resolución final de renderizado del port (4K 3840×2160 recomendada con DLSS 4)."],
      desc_upscaler: ["Reescalador (Auto / DLSS 4 / FSR 3.1)", "Auto elige NVIDIA NGX DLSS 4 en RTX y AMD FidelityFX FSR 3.1 nativo Vulkan en GPU AMD Radeon, Intel Arc o GTX."],
      desc_perf: ["Perfil de rendimiento", "Auto detecta la GPU: en GPU dedicada deja todo como está (4K); en APU / gráficos integrados (ej. Ryzen 5700G con Vega 8) configura 1080p + FSR 3.1 Balanced, anisotropía 4 y texturas ASTC rápidas. Se puede cambiar luego en Ajustes."],
      desc_dlss_preset: ["Preset DLSS 4", "Controla el modelo Transformer de DLSS 4 (M recomendado para máxima estabilidad temporal)."],
      desc_sharpness: ["Nitidez RCAS", "Ajusta el filtro AMD FidelityFX RCAS de nitidez (25% recomendado para FSR 3.1)."],
      desc_dlss: ["NVIDIA NGX DLSS 4", "Usa el modelo Transformer nativo de DLSS 4 en Linux para máxima nitidez y 60 FPS estables."],
      desc_wmode: ["Modo de ventana", "Borderless permite cambiar instantáneamente con Alt+Enter / F11."],
      desc_vsync: ["VSync", "Mantiene frame pacing suave a 60 FPS con triple buffering."],
      desc_fps: ["Contador de FPS", "Muestra los FPS y milisegundos por cuadro en la esquina superior izquierda."],
      desc_launch_status: ["Estado del Port", "Indica si el dump, el ejecutable xcx_boot y los shaders están listos para jugar."],
      desc_shaders: ["Caché SPIR-V", "9,351 shaders pre-traducidos y validados con spirv-val para evitar tirones durante el juego."],
      desc_shortcut: ["Acceso directo", "Agrega Xenoblade Chronicles X (Switch 2 Port) al menú de aplicaciones de Linux con el emblema oficial."],
      desc_regen_shaders: ["Regenerar shaders", "Borra los shaders instalados y los cachés armados con ellos (paquete de precarga y caché de pipelines) y vuelve a copiar los del AppImage. Sirve después de cambios en los shaders. El próximo arranque tarda más mientras se vuelve a armar todo."],
      desc_controls_tip: ["Menú en juego", "Presioná ESC en teclado o Minus + Plus en el mando para abrir el menú en vivo."]
    }
  },
  en: {
    subtitle: "Switch 2 Edition · Linux Installer & Launcher",
    check_upd: "Updates",
    update_now: "Update Now",
    open_folder: "Folder",
    close: "Close",
    tab_install: "Install",
    tab_play: "Play",
    tab_mods: "Mods",
    tab_saves: "Saves",
    tab_settings: "Settings",
    sec_mods: "Mod Manager (run/mods)",
    import_mod_zip: "Import .zip",
    import_mod_dir: "Import Folder",
    open_mods_dir: "Open mods/",
    refresh: "Refresh",
    mods_empty: "No mods installed yet.",
    sec_saves: "Save Manager & Backups",
    active_save: "Active Save",
    create_backup: "Create Backup",
    import_save: "Import Save",
    open_save_dir: "Open save/",
    sec_xc2_editor: "XC2 Save Editor (bf2savefile.sav)",
    ed_money: "Gold (Money)",
    ed_common: "Common Cores",
    ed_rare: "Rare Cores",
    ed_legendary: "Legendary Cores",
    ed_overdrive: "Overdrive Protocols",
    save_edits: "Save Changes",
    sec_backups: "Backups (.zip)",
    backups_empty: "No backups created yet.",
    sec_source: "Game Dump Source (Your Legal Copy)",
    source_type: "Dump format",
    mode_dir: "Extracted Folder",
    source_path: "Dump file / folder",
    dest_path: "Install folder",
    browse: "Browse",
    force_rebuild: "Force full rebuild (ignore cache)",
    mod_lin_install: "Install mod: Ultra Censored Version",
    mod_normal_install: "Install mod: Uncensored Version",
    bundled_mods: "Included mods (built from your game)",
    bundled_install: "Install",
    bundled_rebuild: "Rebuild",
    bundled_working: "Building...",
    bundled_ready: "Built",
    bundled_missing: "Not built",
    sec_pipeline: "Installation Pipeline (Resumable)",
    step_extract: "1. Extract Dump (ExeFS + RomFS)",
    step_lift: "2. Lift ARM64 Binaries & Apply Port Hooks",
    step_compile: "3. Compile C++ & Link Native DLSS 4 Runtime",
    step_prepare: "4. Prepare Shaders (9,351 SPIR-V) & Assets",
    ready: "Ready to install or verify port.",
    sec_launch: "Ready to Play — Native Linux Port",
    install_state: "Installation Status",
    shader_cache: "Pre-validated SPIR-V Shader Cache",
    desktop_shortcut: "Application Menu Shortcut (.desktop)",
    create_shortcut: "Create Shortcut",
    regen_shaders: "Regenerate Shaders",
    regen_shaders_btn: "Regenerate",
    in_game_menu: "In-Game Port Settings Menu",
    sec_avatar: "Character Customization (Bust & Glutes)",
    avatar_bust: "Avatar Bust Size",
    party_bust: "Party Female Bust",
    avatar_glutes: "Avatar Glutes Size",
    party_glutes: "Party Female Glutes",
    sec_display: "Display, Language, DLSS 4 & FSR 3.1",
    upscaler_lbl: "Upscaler (NVIDIA / AMD / Intel)",
    perf_lbl: "Performance profile",
    dlss_preset_lbl: "DLSS 4 Model Preset",
    sharpness_lbl: "RCAS Sharpness (FSR / Spatial)",
    game_lang: "Game Language",
    out_res: "Output Resolution",
    dlss_quality: "Upscaling Quality (DLSS / FSR)",
    win_mode: "Window Mode",
    show_fps: "Show FPS Counter",
    live_status: "System & Port Status",
    btn_install: "Install Port",
    btn_save: "Save Settings",
    btn_launch: "Launch Game",
    cancel: "Cancel",
    tip: "Tip: Completed steps are cached in xcx-install.json for instant resume",
    descs: {
      desc_source_mode: ["Dump format", "Supports Switch 2 .nup dumps (auto-extracted via nup-extraer.py) or an already-extracted folder containing exefs/ and romfs/."],
      desc_source_path: ["Dump file / folder", "Select your dumped copy of Xenoblade Chronicles X: Definitive Edition (Switch 2 Edition Ver. 2.0.0)."],
      desc_dest_path: ["Install folder", "Writable directory where the dump will be extracted, xcx_boot compiled, and shaders/saves stored."],
      desc_force: ["Force full rebuild", "By default completed steps in xcx-install.json are reused. Enable this to rebuild from scratch."],
      desc_mod_lin: ["Ultra Censored Version", "Many female gear pieces have a version only Lin wears. With this, every character wears the ultra-censored version. You can install both mods together and switch between them (or neither) anytime in the Mods tab."],
      desc_mod_normal: ["Uncensored Version", "Lin and everyone else use the uncensored version of those gear pieces again. You can install both mods together and switch between them (or neither) in the Mods tab; only one can be active in-game at a time."],
      desc_step_extract: ["Step 1 · Extraction", "Extracts Switch 2 executables (main, sdk, subsdk0, rtld) and the 15.6 GB RomFS from your dump."],
      desc_step_lift: ["Step 2 · ARM64 Lifting", "Lifts Switch 2 binaries to native C++ and injects the live Avatar Bust Size hook."],
      desc_step_compile: ["Step 3 · Compile & Link", "Compiles lifted modules across all CPU threads and links xcx_boot with Vulkan + NVIDIA NGX DLSS 4."],
      desc_step_prepare: ["Step 4 · Shaders & Assets", "Verifies 9,351 pre-validated SPIR-V shaders, menu assets, and 4K 60 FPS configuration."],
      desc_bust: ["Avatar Bust Size", "Adjusts bust scale exclusively for your female Avatar (70%..140%, 100% default) without affecting other party members."],
      desc_party_bust: ["Party Female Bust", "Independently adjusts bust scale for other female party members and NPCs (Elma, Lin, etc.) from 70% to 140%."],
      desc_glutes: ["Avatar Glutes Size", "Adjusts glutes & hip fullness exclusively for your female Avatar (85%..135%) without distorting leg proportions."],
      desc_party_glutes: ["Party Female Glutes", "Independently adjusts glutes & hip fullness for other female party members and NPCs (85%..135%)."],
      desc_upscaler: ["Upscaler (Auto / DLSS 4 / FSR 3.1)", "Auto uses NVIDIA NGX DLSS 4 on RTX GPUs and native Vulkan AMD FidelityFX FSR 3.1 on AMD Radeon, Intel Arc, or GTX GPUs."],
      desc_perf: ["Performance profile", "Auto detects the GPU: on a dedicated GPU everything stays as is (4K); on an APU / integrated graphics (e.g. Ryzen 5700G with Vega 8) it sets 1080p + FSR 3.1 Balanced, anisotropy 4 and fast ASTC textures. Can be changed later in Settings."],
      desc_dlss_preset: ["DLSS 4 Model Preset", "Selects the DLSS 4 Transformer model preset (Preset M recommended for crisp motion)."],
      desc_sharpness: ["RCAS Sharpness", "Controls AMD FidelityFX RCAS sharpening strength (25% recommended for FSR 3.1)."],
      desc_game_lang: ["Game Language", "Choose the in-game text and menu language for Xenoblade Chronicles X (Spanish, English, Japanese, etc.). Applies on next launch."],
      desc_res: ["Output Resolution", "Final rendering output resolution (4K 3840x2160 recommended with DLSS 4)."],
      desc_dlss: ["NVIDIA NGX DLSS 4", "Native Linux NGX DLSS 4 Transformer upscaling for crisp 4K 60 FPS gameplay."],
      desc_wmode: ["Window Mode", "Borderless allows instant Alt+Enter / F11 switching."],
      desc_vsync: ["VSync", "Smooth 60 FPS frame pacing with triple buffering."],
      desc_fps: ["FPS Counter", "Displays live FPS and frame time in the top-left corner."],
      desc_launch_status: ["Installation Status", "Shows whether your dump, xcx_boot binary, and shaders are ready to play."],
      desc_shaders: ["SPIR-V Cache", "9,351 pre-translated and spirv-val verified shaders for stutter-free exploration."],
      desc_shortcut: ["Desktop Shortcut", "Adds Xenoblade Chronicles X (Switch 2 Port) to your Linux application menu."],
      desc_regen_shaders: ["Regenerate Shaders", "Deletes the installed shaders and the caches built from them (preload pack and pipeline cache) and copies the AppImage's shaders again. Use it after shader changes. The next start takes longer while everything is rebuilt."],
      desc_controls_tip: ["In-Game Menu", "Press ESC on keyboard or Minus + Plus on gamepad to open the live settings menu."]
    }
  }
};

let lang = "es";
let activeTab = "install";
let sourceMode = "nup";
let forceRebuild = false;
let installModLin = false;
let installModNormal = false;
let currentSettings = {};
let settingsLoaded = false;

async function api(path, method = "GET", body = null) {
  const opts = { method, headers: {} };
  if (body !== null) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  const r = await fetch(path, opts);
  return await r.json();
}

function applyLang() {
  const dict = I18N[lang];
  document.getElementById("lang-label").textContent = lang.toUpperCase();
  document.querySelectorAll("[data-i18n]").forEach(el => {
    const k = el.getAttribute("data-i18n");
    if (dict[k]) el.textContent = dict[k];
  });
  updatePrimaryButton();
}

function updatePrimaryButton() {
  const dict = I18N[lang];
  const lbl = document.getElementById("btn-primary-label");
  const sec = document.getElementById("btn-secondary");
  if (activeTab === "settings") {
    lbl.textContent = dict.btn_save;
    if (sec) sec.style.display = "inline-flex";
  } else if (activeTab === "play") {
    lbl.textContent = dict.btn_launch;
    if (sec) sec.style.display = "none";
  } else {
    lbl.textContent = dict.btn_install;
    if (sec) sec.style.display = "inline-flex";
  }
}

function setDesc(key) {
  const entry = I18N[lang].descs[key];
  if (!entry) return;
  document.getElementById("desc-title").textContent = entry[0];
  document.getElementById("desc-body").textContent = entry[1];
}

// Tabs
document.querySelectorAll(".tab-pill").forEach(btn => {
  btn.addEventListener("click", () => {
    activeTab = btn.dataset.tab;
    document.querySelectorAll(".tab-pill").forEach(b => b.classList.toggle("active", b === btn));
    document.querySelectorAll(".tab-view").forEach(v => v.classList.toggle("active", v.id === `view-${activeTab}`));
    updatePrimaryButton();
    if (activeTab === "mods") loadMods();
    if (activeTab === "saves") loadSaves();
  });
});

// Hover descriptions
document.querySelectorAll("[data-desc]").forEach(el => {
  el.addEventListener("mouseenter", () => setDesc(el.getAttribute("data-desc")));
});

// Dump format toggle
document.getElementById("mode-nup").addEventListener("click", () => {
  sourceMode = "nup";
  document.getElementById("mode-nup").classList.add("active");
  document.getElementById("mode-dir").classList.remove("active");
  document.getElementById("input-source").placeholder = "/path/to/xcx-switch2.nup";
});
document.getElementById("mode-dir").addEventListener("click", () => {
  sourceMode = "dump_dir";
  document.getElementById("mode-dir").classList.add("active");
  document.getElementById("mode-nup").classList.remove("active");
  document.getElementById("input-source").placeholder = "/path/to/dump (contains exefs/ & romfs/)";
});

// Browse buttons (native file/folder picker)
document.getElementById("btn-browse").addEventListener("click", async () => {
  try {
    document.getElementById("ftr-tip").textContent = (lang === "es") ? "Abriendo selector de archivos..." : "Opening file picker...";
    const res = await pickPath(sourceMode, document.getElementById("input-source").value.trim());
    if (res.ok && res.path) {
      document.getElementById("input-source").value = res.path;
      document.getElementById("ftr-tip").textContent = res.path;
    } else if (res.error) {
      document.getElementById("ftr-tip").textContent = `Error: ${res.error}`;
    } else {
      document.getElementById("ftr-tip").textContent = I18N[lang].tip;
    }
  } catch (e) {
    document.getElementById("ftr-tip").textContent = `Error: ${e.message || e}`;
  }
});
document.getElementById("btn-browse-dest").addEventListener("click", async () => {
  try {
    document.getElementById("ftr-tip").textContent = (lang === "es") ? "Abriendo selector de carpeta..." : "Opening folder picker...";
    const res = await pickPath("install_dir", document.getElementById("input-dest").value.trim());
    if (res.ok && res.path) {
      document.getElementById("input-dest").value = res.path;
      document.getElementById("ftr-tip").textContent = res.path;
    } else if (res.error) {
      document.getElementById("ftr-tip").textContent = `Error: ${res.error}`;
    } else {
      document.getElementById("ftr-tip").textContent = I18N[lang].tip;
    }
  } catch (e) {
    document.getElementById("ftr-tip").textContent = `Error: ${e.message || e}`;
  }
});

// Toggles
function wireToggle(id, onChange) {
  const el = document.getElementById(id);
  el.addEventListener("click", () => {
    const on = !el.classList.contains("on");
    el.classList.toggle("on", on);
    el.setAttribute("aria-pressed", String(on));
    onChange(on);
  });
}
wireToggle("toggle-force", v => { forceRebuild = v; });
wireToggle("toggle-mod-lin", v => { installModLin = v; });
wireToggle("toggle-mod-normal", v => { installModNormal = v; });
wireToggle("toggle-vsync", v => { currentSettings.vsync = v; });
wireToggle("toggle-fps", v => { currentSettings.fps_show = v; });

// Character scale sliders (Avatar Bust, Party Female Bust, Avatar Glutes, Party Female Glutes)
const BODY_SLIDERS = [
  { rngId: "rng-bust", valId: "val-bust", key: "avatar_bust" },
  { rngId: "rng-party-bust", valId: "val-party-bust", key: "party_bust" },
  { rngId: "rng-glutes", valId: "val-glutes", key: "avatar_glutes" },
  { rngId: "rng-party-glutes", valId: "val-party-glutes", key: "party_glutes" }
];
function renderScaleLabel(valId, v) {
  const el = document.getElementById(valId);
  if (el) el.textContent = (Number(v) === 100) ? "100% (Default)" : `${v}%`;
}
BODY_SLIDERS.forEach(s => {
  const r = document.getElementById(s.rngId);
  if (!r) return;
  r.addEventListener("input", () => {
    currentSettings[s.key] = Number(r.value);
    renderScaleLabel(s.valId, r.value);
  });
});

// Header buttons
document.getElementById("btn-lang").addEventListener("click", () => {
  lang = (lang === "es") ? "en" : "es";
  applyLang();
});
document.getElementById("btn-folder").addEventListener("click", () => api("/api/open_folder", "POST"));
document.getElementById("btn-close").addEventListener("click", async () => {
  try { await api("/api/shutdown", "POST"); } catch (e) {}
  window.close();
});
window.addEventListener("beforeunload", () => {
  try { navigator.sendBeacon("/api/shutdown"); } catch (e) {}
});
document.getElementById("btn-check-upd").addEventListener("click", async () => {
  await api("/api/update/check", "POST");
  document.getElementById("ftr-tip").textContent = (lang === "es")
    ? "Buscando actualizaciones en GitHub (leitoga/XCX-PC-PORT)..."
    : "Checking GitHub for updates (leitoga/XCX-PC-PORT)...";
});
document.getElementById("btn-apply-upd").addEventListener("click", async () => {
  await api("/api/update/apply", "POST");
});


async function launchGameAndClose() {
  const tip = document.getElementById("ftr-tip");
  tip.textContent = (lang === "es") ? "Lanzando Xenoblade Chronicles X..." : "Launching Xenoblade Chronicles X...";
  try {
    const res = await api("/api/launch", "POST");
    if (!res.ok) {
      tip.textContent = res.error || "Error";
      return;
    }
    if (window.__IS_WINDOWS) {
      setTimeout(() => { api("/api/shutdown", "POST").catch(() => {}); window.close(); }, 600);
    }
  } catch (e) {
    tip.textContent = String(e);
  }
}

// Shortcut button
document.getElementById("btn-shortcut").addEventListener("click", async () => {
  const res = await api("/api/shortcut", "POST");
  if (res.ok) {
    const extra = res.start_menu_path ? ` + ${res.start_menu_path}` : "";
    document.getElementById("ftr-tip").textContent = (lang === "es")
      ? `Acceso directo creado: ${res.path}${extra}`
      : `Shortcut created: ${res.path}${extra}`;
  } else if (res.error) {
    document.getElementById("ftr-tip").textContent = res.error;
  }
});

// Regenerate shaders: fresh copy of the AppImage's shaders, caches built from the old ones deleted
document.getElementById("btn-regen-shaders").addEventListener("click", async () => {
  const es = lang === "es";
  const tip = document.getElementById("ftr-tip");
  if (!confirm(es ? "¿Borrar los shaders instalados y sus cachés y volver a copiarlos del AppImage? El próximo arranque va a tardar más."
                  : "Delete the installed shaders and their caches and copy them again from the AppImage? The next start will take longer.")) return;
  const btn = document.getElementById("btn-regen-shaders");
  btn.disabled = true;
  tip.textContent = es ? "Regenerando shaders..." : "Regenerating shaders...";
  try {
    const res = await api("/api/regen_shaders", "POST");
    if (res.ok) {
      tip.textContent = es ? `Shaders regenerados: ${res.shaders} listos, ${res.freed_mb} MB de cachés viejos borrados.`
                           : `Shaders regenerated: ${res.shaders} ready, ${res.freed_mb} MB of old caches deleted.`;
    } else {
      const msg = {
        game_running: es ? "Cerrá el juego antes de regenerar los shaders." : "Close the game before regenerating shaders.",
        busy: es ? "Ya se están regenerando los shaders." : "Shaders are already being regenerated.",
        no_bundled_shaders: es ? "Este AppImage no trae shaders para copiar." : "This AppImage carries no shaders to copy.",
      }[res.error];
      tip.textContent = msg || res.error || "Error";
    }
  } catch (e) {
    tip.textContent = String(e);
  } finally {
    btn.disabled = false;
  }
});

// Footer primary / secondary / cancel
document.getElementById("btn-primary").addEventListener("click", async () => {
  if (activeTab === "settings") {
    currentSettings.game_language = document.getElementById("sel-glang").value;
    currentSettings.out_height = Number(document.getElementById("sel-res").value);
    currentSettings.upscaler = document.getElementById("sel-upscaler").value;
    currentSettings.dlss_quality = document.getElementById("sel-dlss").value;
    currentSettings.dlss_preset = document.getElementById("sel-dlss-preset").value;
    currentSettings.sharpness = Number(document.getElementById("rng-sharpness").value) / 100.0;
    currentSettings.window_mode = document.getElementById("sel-wmode").value;
    BODY_SLIDERS.forEach(s => {
      const r = document.getElementById(s.rngId);
      if (r) currentSettings[s.key] = Number(r.value);
    });
    await api("/api/settings", "POST", currentSettings);
    document.getElementById("ftr-tip").textContent = (lang === "es") ? "Ajustes guardados en controls.ini y nxrt.ini." : "Settings saved to controls.ini & nxrt.ini.";
  } else if (activeTab === "play") {
    await launchGameAndClose();
  } else {
    const src = document.getElementById("input-source").value.trim();
    const dst = document.getElementById("input-dest").value.trim();
    const glang = document.getElementById("sel-glang-install").value;
    const upsc = document.getElementById("sel-upscaler-install").value;
    const extraMods = [];
    if (installModLin) extraMods.push("VersionUltraCensurada");
    if (installModNormal) extraMods.push("VersionSinCensura");
    const res = await api("/api/install", "POST", { source: src, mode: sourceMode, force: forceRebuild, dest: dst, game_language: glang, upscaler: upsc, perf_profile: (document.getElementById("sel-perf-profile")?.value || "auto"), extra_mods: extraMods });
    if (!res.ok) document.getElementById("ftr-tip").textContent = res.message || "Error";
  }
});

document.getElementById("btn-secondary").addEventListener("click", async () => {
  await launchGameAndClose();
});

document.getElementById("btn-cancel").addEventListener("click", () => api("/api/cancel", "POST"));

// Live status polling
async function poll() {
  try {
    const d = await api("/api/status");
    const sys = d.system;
    const port = d.port;
    const job = d.job;

    const destInput = document.getElementById("input-dest");
    if (destInput && !destInput.value && port.port_root) destInput.value = port.port_root;
    if (port.is_windows) {
      const badgeEl = document.getElementById("desc-badge-text");
      if (badgeEl && badgeEl.textContent.includes("Linux")) {
        badgeEl.textContent = badgeEl.textContent.replace("Linux", "Windows");
      }
      const subEl = document.querySelector(".hdr-sub");
      if (subEl && subEl.textContent.includes("Linux")) {
        subEl.textContent = subEl.textContent.replace("Linux", "Windows");
      }
    }

    const recTag = sys.recommended_upscaler === "fsr3" ? "FSR 3.1" : "DLSS 4";
    document.getElementById("sys-gpu").textContent = (sys.vram_mb ? `${sys.gpu_name} (${sys.vram_mb} MiB)` : sys.gpu_name) + ` · ${recTag}` + (sys.is_igpu ? " · APU" : "");
    document.getElementById("sys-cpu").textContent = `${sys.cpu_threads} threads · ${sys.ram_gb} GB RAM`;
    document.getElementById("sys-dump").textContent = port.dump_ready ? "OK (ExeFS + RomFS)" : "Missing";
    document.getElementById("sys-bin").textContent = port.binary_ready ? "OK (xcx_boot)" : "Not built yet";
    document.getElementById("sys-spv").textContent = `${port.shader_count.toLocaleString()} SPIR-V`;

    document.getElementById("play-status-val").textContent = port.installed
      ? (lang === "es" ? "Instalado y Listo (4K 60 FPS)" : "Installed & Ready (4K 60 FPS)")
      : (lang === "es" ? "Pendiente de instalación" : "Not installed yet");
    document.getElementById("play-shader-val").textContent = `${port.shader_count.toLocaleString()} SPIR-V`;
    document.getElementById("btn-secondary").disabled = !port.installed;

    // Pipeline status
    const stepIds = ["extract", "lift", "compile", "prepare"];
    for (const sid of stepIds) {
      const el = document.getElementById(`step-${sid}`);
      const stEl = document.getElementById(`st-${sid}`);
      let st = job.steps[sid];
      if (!job.running && job.step === "idle") {
        if (sid === "extract" && port.dump_ready) st = "done";
        if (sid === "compile" && port.binary_ready) st = "done";
        if (sid === "prepare" && port.shader_count > 0 && port.binary_ready) st = "done";
        if (sid === "lift" && port.binary_ready) st = "done";
      }
      el.classList.remove("active", "done", "error");
      if (st !== "pending") el.classList.add(st);
      stEl.textContent = st === "done" ? "OK" : st === "active" ? "Running..." : st === "error" ? "Error" : "Pending";
    }

    document.getElementById("job-msg").textContent = job.running || job.step !== "idle"
      ? job.message
      : (port.installed ? (lang === "es" ? "Port listo para jugar o actualizar." : "Port ready to play or update.") : I18N[lang].ready);
    const pct = (job.running || job.step !== "idle") ? job.progress : (port.installed ? 100 : 0);
    document.getElementById("job-pct").textContent = `${Math.round(pct)}%`;
    document.getElementById("job-bar").style.width = `${pct}%`;
    document.getElementById("btn-cancel").style.display = job.running ? "inline-flex" : "none";

    if (job.logs && job.logs.length) {
      const box = document.getElementById("log-box");
      box.textContent = job.logs.join("\n");
      box.scrollTop = box.scrollHeight;
    }

    if (d.updater) {
      const u = d.updater;
      const banner = document.getElementById("upd-banner");
      const msg = document.getElementById("upd-banner-msg");
      const applyBtn = document.getElementById("btn-apply-upd");
      if (u.update_available || u.downloading || u.applied) {
        banner.style.display = "flex";
        if (u.downloading) {
          msg.textContent = `${u.message} (${Math.round(u.progress)}%)`;
          applyBtn.style.display = "none";
        } else if (u.applied) {
          msg.textContent = u.message;
          applyBtn.style.display = "none";
        } else {
          msg.textContent = (lang === "es")
            ? `Nueva versión disponible en GitHub: v${u.latest} (actual: v${u.current})`
            : `New GitHub release available: v${u.latest} (current: v${u.current})`;
          applyBtn.style.display = "inline-flex";
        }
      } else {
        banner.style.display = "none";
      }
    }

    if (!settingsLoaded && d.settings) {
      settingsLoaded = true;
      currentSettings = d.settings;
      BODY_SLIDERS.forEach(s => {
        const r = document.getElementById(s.rngId);
        const v = d.settings[s.key] ?? 100;
        if (r) r.value = String(v);
        renderScaleLabel(s.valId, v);
      });
      document.getElementById("sel-glang").value = d.settings.game_language || "auto";
      document.getElementById("sel-glang-install").value = d.settings.game_language || "auto";
      document.getElementById("sel-res").value = String(d.settings.out_height);
      const upVal = d.settings.upscaler || "auto";
      document.getElementById("sel-upscaler").value = upVal;
      document.getElementById("sel-upscaler-install").value = upVal;
      document.getElementById("sel-dlss").value = d.settings.dlss_quality || "native";
      document.getElementById("sel-dlss-preset").value = d.settings.dlss_preset || "M";
      const shPct = Math.round(Number(d.settings.sharpness ?? 0.25) * 100);
      document.getElementById("rng-sharpness").value = String(shPct);
      document.getElementById("val-sharpness").textContent = `${shPct}%`;
      updateUpscalerRows(upVal, sys.gpu_vendor);
      document.getElementById("sel-wmode").value = d.settings.window_mode;
      document.getElementById("toggle-vsync").classList.toggle("on", !!d.settings.vsync);
      document.getElementById("toggle-fps").classList.toggle("on", !!d.settings.fps_show);
    }
  } catch (e) {
    // ignore transient poll error
  }
}

// Sync Game Language dropdown between Install and Quick Settings tabs
document.getElementById("sel-glang-install").addEventListener("change", e => {
  document.getElementById("sel-glang").value = e.target.value;
});
document.getElementById("sel-glang").addEventListener("change", e => {
  document.getElementById("sel-glang-install").value = e.target.value;
});

function updateUpscalerRows(upVal, vendor) {
  const showPreset = (upVal === "dlss") || (upVal === "auto" && vendor !== "amd" && vendor !== "intel");
  const presetRow = document.getElementById("row-dlss-preset");
  if (presetRow) presetRow.style.display = showPreset ? "" : "none";
  const showSharp = upVal !== "bilinear" && upVal !== "dlss";
  const sharpRow = document.getElementById("row-sharpness");
  if (sharpRow) sharpRow.style.display = showSharp ? "" : "none";
}
document.getElementById("sel-upscaler-install")?.addEventListener("change", e => {
  const el = document.getElementById("sel-upscaler");
  if (el) el.value = e.target.value;
  updateUpscalerRows(e.target.value);
});
document.getElementById("sel-upscaler")?.addEventListener("change", e => {
  const el = document.getElementById("sel-upscaler-install");
  if (el) el.value = e.target.value;
  updateUpscalerRows(e.target.value);
});
document.getElementById("rng-sharpness")?.addEventListener("input", e => {
  const lbl = document.getElementById("val-sharpness");
  if (lbl) lbl.textContent = `${e.target.value}%`;
});

applyLang();
poll();
setInterval(poll, 1000);


// ---- Mod Manager & Save Manager (+ XC2 Save Editor) ----
function escHtml(s) {
  return String(s || "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

async function loadMods() {
  const list = document.getElementById("mods-list");
  if (!list) return;
  try {
    const res = await api("/api/mods");
    renderBundledMods(res.bundled || []);
    const mods = res.mods || [];
    if (!mods.length) {
      list.innerHTML = `<div class="mgr-empty">${escHtml(I18N[lang].mods_empty)}</div>`;
      return;
    }
    list.innerHTML = mods.map(m => {
      const tag = m.has_romfs ? "RomFS" : (m.has_exefs ? "ExeFS" : "Files");
      return `
        <div class="opt-row">
          <div class="mgr-title">
            <span class="mgr-name">${escHtml(m.name)}</span>
            <span class="mgr-meta">${m.files} files · ${m.size_mb} MB · ${tag}</span>
          </div>
          <div class="mgr-actions">
            <button class="toggle-switch ${m.enabled ? "on" : ""}" data-mod-toggle="${escHtml(m.name)}" aria-pressed="${m.enabled}"><span class="knob"></span></button>
            <button class="mini-pill mini-danger" data-mod-del="${escHtml(m.name)}">✕</button>
          </div>
        </div>`;
    }).join("");
    list.querySelectorAll("[data-mod-toggle]").forEach(btn => {
      btn.addEventListener("click", async () => {
        const name = btn.getAttribute("data-mod-toggle");
        const nextOn = !btn.classList.contains("on");
        await api("/api/mods/toggle", "POST", { name, enabled: nextOn });
        loadMods();
      });
    });
    list.querySelectorAll("[data-mod-del]").forEach(btn => {
      btn.addEventListener("click", async () => {
        const name = btn.getAttribute("data-mod-del");
        await api("/api/mods/delete", "POST", { name });
        document.getElementById("ftr-tip").textContent = (lang === "es") ? `Mod eliminado: ${name}` : `Mod removed: ${name}`;
        loadMods();
      });
    });
  } catch (e) {
    list.innerHTML = `<div class="mgr-empty">Error: ${escHtml(e.message || e)}</div>`;
  }
}

function renderBundledMods(items) {
  const box = document.getElementById("bundled-mods-list");
  if (!box) return;
  const t = I18N[lang];
  const avail = items.filter(b => b.available);
  document.getElementById("bundled-mods-head")?.classList.toggle("hidden", !avail.length);
  box.innerHTML = avail.map(b => `
    <div class="opt-row">
      <div class="mgr-title">
        <span class="mgr-name">${escHtml((b.title || {})[lang] || b.name)}</span>
        <span class="mgr-meta">${escHtml((b.desc || {})[lang] || "")} · ${escHtml(b.built ? t.bundled_ready : t.bundled_missing)}</span>
      </div>
      <div class="mgr-actions">
        <button class="mini-pill" data-bundled="${escHtml(b.name)}">${escHtml(b.built ? t.bundled_rebuild : t.bundled_install)}</button>
      </div>
    </div>`).join("");
  box.querySelectorAll("[data-bundled]").forEach(btn => {
    btn.addEventListener("click", async () => {
      const name = btn.getAttribute("data-bundled");
      btn.disabled = true;
      btn.textContent = t.bundled_working;
      const r = await api("/api/mods/bundled", "POST", { name });
      document.getElementById("ftr-tip").textContent = r.ok ? (r.message || name) : `Error: ${r.error || "?"}`;
      loadMods();
    });
  });
}

async function loadSaves() {
  const list = document.getElementById("saves-backup-list");
  if (!list) return;
  try {
    const res = await api("/api/saves");
    const infoEl = document.getElementById("save-active-info");
    if (infoEl) {
      infoEl.textContent = res.active_files && res.active_files.length
        ? `${res.active_files.length} archivos · ${res.active_size_kb} KB${res.last_modified ? " · " + res.last_modified : ""}`
        : (lang === "es" ? "Sin partida guardada todavía" : "No save data yet");
    }

    const edWrap = document.getElementById("xc2-save-editor");
    if (edWrap) {
      if (res.xc2_editor_supported) {
        edWrap.style.display = "block";
        const sav = res.xc2_save || {};
        const stEl = document.getElementById("xc2-editor-status");
        const writeBtn = document.getElementById("btn-xc2-save-write");
        if (sav.ok && sav.values) {
          document.getElementById("ed-money").value = sav.values.money;
          document.getElementById("ed-common").value = sav.values.common;
          document.getElementById("ed-rare").value = sav.values.rare;
          document.getElementById("ed-legendary").value = sav.values.legendary;
          document.getElementById("ed-overdrive").value = sav.values.overdrive;
          stEl.textContent = (lang === "es") ? "bf2savefile.sav cargado (crea .bak automático)" : "bf2savefile.sav loaded (auto .bak)";
          writeBtn.disabled = false;
        } else {
          stEl.textContent = sav.error || (lang === "es" ? "Guardá partida en el juego primero." : "Save in-game first.");
          writeBtn.disabled = true;
        }
      } else {
        edWrap.style.display = "none";
      }
    }

    const backups = res.backups || [];
    if (!backups.length) {
      list.innerHTML = `<div class="mgr-empty">${escHtml(I18N[lang].backups_empty)}</div>`;
      return;
    }
    list.innerHTML = backups.map(b => `
      <div class="opt-row">
        <div class="mgr-title">
          <span class="mgr-name">${escHtml(b.name)}</span>
          <span class="mgr-meta">${escHtml(b.date)} · ${b.size_kb} KB</span>
        </div>
        <div class="mgr-actions">
          <button class="mini-pill" data-bak-restore="${escHtml(b.name)}">${lang === "es" ? "Restaurar" : "Restore"}</button>
          <button class="mini-pill mini-danger" data-bak-del="${escHtml(b.name)}">✕</button>
        </div>
      </div>`).join("");
    list.querySelectorAll("[data-bak-restore]").forEach(btn => {
      btn.addEventListener("click", async () => {
        const name = btn.getAttribute("data-bak-restore");
        const r = await api("/api/saves/restore", "POST", { name });
        document.getElementById("ftr-tip").textContent = r.ok
          ? ((lang === "es") ? `Backup restaurado: ${name}` : `Restored backup: ${name}`)
          : (r.error || "Error");
        loadSaves();
      });
    });
    list.querySelectorAll("[data-bak-del]").forEach(btn => {
      btn.addEventListener("click", async () => {
        const name = btn.getAttribute("data-bak-del");
        await api("/api/saves/delete", "POST", { name });
        loadSaves();
      });
    });
  } catch (e) {
    list.innerHTML = `<div class="mgr-empty">Error: ${escHtml(e.message || e)}</div>`;
  }
}

document.getElementById("btn-mod-zip")?.addEventListener("click", async () => {
  const pick = await pickPath("mod_zip");
  if (pick.ok && pick.path) {
    const r = await api("/api/mods/import", "POST", { path: pick.path });
    document.getElementById("ftr-tip").textContent = r.ok ? `Mod importado: ${r.imported}` : (r.error || "Error");
    loadMods();
  }
});
document.getElementById("btn-mod-dir")?.addEventListener("click", async () => {
  const pick = await pickPath("install_dir");
  if (pick.ok && pick.path) {
    const r = await api("/api/mods/import", "POST", { path: pick.path });
    document.getElementById("ftr-tip").textContent = r.ok ? `Mod importado: ${r.imported}` : (r.error || "Error");
    loadMods();
  }
});
document.getElementById("btn-mod-open")?.addEventListener("click", async () => {
  const r = await api("/api/open_folder", "POST", { sub: "run/mods" });
  document.getElementById("ftr-tip").textContent = r.ok
    ? (r.path || "run/mods")
    : (r.error || "Error");
});
document.getElementById("btn-mod-refresh")?.addEventListener("click", loadMods);

document.getElementById("btn-save-backup")?.addEventListener("click", async () => {
  const r = await api("/api/saves/backup", "POST", {});
  document.getElementById("ftr-tip").textContent = r.ok
    ? ((lang === "es") ? `Backup creado: ${r.name}` : `Backup created: ${r.name}`)
    : (r.error || "Error");
  loadSaves();
});
document.getElementById("btn-save-import")?.addEventListener("click", async () => {
  const pick = await pickPath("save_file");
  if (pick.ok && pick.path) {
    const r = await api("/api/saves/import", "POST", { path: pick.path });
    document.getElementById("ftr-tip").textContent = r.ok ? `Save importado: ${r.imported}` : (r.error || "Error");
    loadSaves();
  }
});
document.getElementById("btn-save-open")?.addEventListener("click", async () => {
  const r = await api("/api/open_folder", "POST", { sub: "run/save" });
  document.getElementById("ftr-tip").textContent = r.ok
    ? (r.path || "run/save")
    : (r.error || "Error");
});
document.getElementById("btn-save-refresh")?.addEventListener("click", loadSaves);

document.getElementById("btn-xc2-save-write")?.addEventListener("click", async () => {
  const payload = {
    money: Number(document.getElementById("ed-money").value || 0),
    common: Number(document.getElementById("ed-common").value || 0),
    rare: Number(document.getElementById("ed-rare").value || 0),
    legendary: Number(document.getElementById("ed-legendary").value || 0),
    overdrive: Number(document.getElementById("ed-overdrive").value || 0),
  };
  const r = await api("/api/saves/xc2/write", "POST", payload);
  document.getElementById("ftr-tip").textContent = r.ok
    ? ((lang === "es") ? "bf2savefile.sav actualizado (backup .bak creado)." : "bf2savefile.sav updated (.bak created).")
    : (r.error || "Error");
  loadSaves();
});

// ---- Built-in Web File/Folder Picker Fallback (for Linux systems without zenity/kdialog) ----
function _fpFmtSize(bytes) {
  if (!bytes || bytes <= 0) return "";
  const units = ["B", "KB", "MB", "GB", "TB"];
  let v = bytes, i = 0;
  while (v >= 1024 && i < units.length - 1) { v /= 1024; i++; }
  return `${v.toFixed(i === 0 ? 0 : 1)} ${units[i]}`;
}

function openWebFilePicker(mode, initial) {
  return new Promise(resolve => {
    const modal = document.getElementById("fp-modal");
    if (!modal) return resolve({ ok: false, cancelled: true });
    const isEs = (typeof lang !== "undefined" && lang === "es");
    const isDirMode = !["nup", "mod_zip", "image", "save_file"].includes(mode);
    const titles = isEs ? {
      nup: "Seleccionar dump (.nup)",
      mod_zip: "Seleccionar archivo de mod (.zip)",
      image: "Seleccionar imagen",
      save_file: "Seleccionar partida o respaldo (.zip / .sav)",
      dump_dir: "Seleccionar carpeta del dump extraído (exefs/ y romfs/)",
      install_dir: "Seleccionar carpeta",
    } : {
      nup: "Select Dump (.nup)",
      mod_zip: "Select Mod Archive (.zip)",
      image: "Select Image",
      save_file: "Select Save File or Backup (.zip / .sav)",
      dump_dir: "Select Extracted Dump Folder (exefs/ & romfs/)",
      install_dir: "Select Folder",
    };

    const elTitle = document.getElementById("fp-title");
    const elPath = document.getElementById("fp-path");
    const elUp = document.getElementById("fp-up");
    const elGo = document.getElementById("fp-go");
    const elHidden = document.getElementById("fp-hidden");
    const elHiddenTxt = document.getElementById("fp-hidden-txt");
    const elPlaces = document.getElementById("fp-places");
    const elList = document.getElementById("fp-list");
    const elStatus = document.getElementById("fp-status");
    const elSelect = document.getElementById("fp-select");
    const elCancel = document.getElementById("fp-cancel");
    const elClose = document.getElementById("fp-close");

    elTitle.textContent = titles[mode] || (isEs ? "Seleccionar ruta" : "Select Path");
    elGo.textContent = isEs ? "Ir" : "Go";
    elHiddenTxt.textContent = isEs ? "Ocultos" : "Hidden";
    elCancel.textContent = isEs ? "Cancelar" : "Cancel";
    elSelect.textContent = isDirMode ? (isEs ? "Usar esta carpeta" : "Select Folder") : (isEs ? "Seleccionar" : "Select");

    let curPath = initial || "";
    let parentPath = "";
    let selectedPath = "";
    let selectedIsDir = false;

    const cleanup = (result) => {
      modal.classList.add("hidden");
      document.removeEventListener("keydown", onKey);
      elUp.onclick = null;
      elGo.onclick = null;
      elHidden.onchange = null;
      elSelect.onclick = null;
      elCancel.onclick = null;
      elClose.onclick = null;
      modal.onclick = null;
      elPath.onkeydown = null;
      resolve(result);
    };

    const onKey = (ev) => {
      if (ev.key === "Escape") cleanup({ ok: false, cancelled: true });
    };

    const updateSelectBtn = () => {
      if (isDirMode) {
        const chosen = (selectedPath && selectedIsDir) ? selectedPath : curPath;
        elSelect.disabled = !chosen;
        elStatus.textContent = chosen || "";
      } else {
        const valid = Boolean(selectedPath && !selectedIsDir);
        elSelect.disabled = !valid;
        elStatus.textContent = valid ? selectedPath : (isEs ? "Elegí un archivo de la lista" : "Choose a file from the list");
      }
    };

    const loadDir = async (targetPath) => {
      elList.innerHTML = `<div class="fp-empty">${isEs ? "Cargando..." : "Loading..."}</div>`;
      const res = await api("/api/fs/list", "POST", {
        path: targetPath || "",
        mode,
        show_hidden: elHidden.checked,
      });
      if (!res || !res.ok) {
        elList.innerHTML = `<div class="fp-empty">${(res && res.error) || "Error"}</div>`;
        return;
      }
      curPath = res.path || "";
      parentPath = res.parent || "";
      selectedPath = "";
      selectedIsDir = false;
      elPath.value = curPath;
      elUp.disabled = !parentPath;

      elPlaces.innerHTML = "";
      (res.places || []).forEach(pl => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "fp-place" + (pl.path === curPath ? " active" : "");
        b.textContent = pl.label;
        b.title = pl.path;
        b.onclick = () => loadDir(pl.path);
        elPlaces.appendChild(b);
      });

      elList.innerHTML = "";
      const entries = res.entries || [];
      if (!entries.length) {
        elList.innerHTML = `<div class="fp-empty">${isEs ? "Carpeta vacía o sin archivos compatibles" : "Empty folder or no matching files"}</div>`;
      } else {
        entries.forEach(item => {
          const row = document.createElement("div");
          row.className = "fp-row";
          const nameWrap = document.createElement("div");
          nameWrap.className = "fp-row-name";
          nameWrap.textContent = (item.is_dir ? "📁 " : "📄 ") + item.name;
          row.appendChild(nameWrap);
          if (!item.is_dir && item.size) {
            const sz = document.createElement("span");
            sz.className = "fp-row-size";
            sz.textContent = _fpFmtSize(item.size);
            row.appendChild(sz);
          }
          row.onclick = () => {
            elList.querySelectorAll(".fp-row.selected").forEach(x => x.classList.remove("selected"));
            row.classList.add("selected");
            selectedPath = item.path;
            selectedIsDir = item.is_dir;
            updateSelectBtn();
          };
          row.ondblclick = () => {
            if (item.is_dir) {
              loadDir(item.path);
            } else if (!isDirMode) {
              cleanup({ ok: true, path: item.path });
            }
          };
          elList.appendChild(row);
        });
      }
      updateSelectBtn();
    };

    elUp.onclick = () => { if (parentPath) loadDir(parentPath); };
    elGo.onclick = () => loadDir(elPath.value.trim());
    elPath.onkeydown = (ev) => { if (ev.key === "Enter") loadDir(elPath.value.trim()); };
    elHidden.onchange = () => loadDir(curPath);
    elCancel.onclick = () => cleanup({ ok: false, cancelled: true });
    elClose.onclick = () => cleanup({ ok: false, cancelled: true });
    modal.onclick = (ev) => { if (ev.target === modal) cleanup({ ok: false, cancelled: true }); };
    elSelect.onclick = () => {
      if (isDirMode) {
        const chosen = (selectedPath && selectedIsDir) ? selectedPath : curPath;
        if (chosen) cleanup({ ok: true, path: chosen });
      } else if (selectedPath && !selectedIsDir) {
        cleanup({ ok: true, path: selectedPath });
      }
    };

    document.addEventListener("keydown", onKey);
    modal.classList.remove("hidden");
    loadDir(curPath);
  });
}

async function pickPath(mode, initial = "") {
  const res = await api("/api/pick", "POST", { mode, initial });
  if (res && (res.fallback || (!res.ok && !res.cancelled && /zenity|kdialog|native file picker/i.test(res.error || "")))) {
    return await openWebFilePicker(mode, res.start || initial || "");
  }
  return res || { ok: false, cancelled: true };
}
