// SPDX-License-Identifier: GPL-3.0-or-later
// Play mode settings menu: two-pane card-row UI (left option cards, right live description & status),
// bilingual Simplified Chinese / English, with XC2 Aegis Deep Ocean + Emerald / Gold styling.
//
// Two-pane card-row interaction & layout adapted from totk-pc-recomp (runtime/ui/option_rows.cpp & menu.cpp,
// MIT License, https://github.com/valentderah/totk-pc-recomp) and SavageWindRecomp (MIT License).
#include "play_ui.h"

#include <algorithm>
#include <cfloat>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>

#include "imgui.h"
#include "imgui_internal.h"
#include "nxrt/audio_sink.h"
#include "nxrt/extras.h"
#include "extras/hdr_pattern.h"
#include "extras/temporal.h"
#include "nxrt/frame_limiter.h"
#include "nxrt/input_source.h"
#include "nxrt/lowlat.h"
#include "nxrt/nvn_backend.h"
#include "nvn/nvn_mirror_cap.h"
#include "nxrt/overlay.h"
#include "nxrt/platform.h"
#include "nxrt/play.h"
#include "play_game.h"
#include "play_hints.h"

namespace nxrt::play {

namespace {

namespace hid = nxrt::hid;

// ---- Dark Taupe + Glowing Emerald Glass palette (custom XCX Switch 2 mockup) --------------------------------------------------------
const ImVec4 kGold(0.110f, 0.910f, 0.710f, 1.0f);       // #1CE8B5 luminous emerald highlight
const ImVec4 kEmerald(0.078f, 0.788f, 0.627f, 1.0f);    // #14C9A0 primary emerald
const ImVec4 kOrange(0.950f, 0.760f, 0.340f, 1.0f);     // warm gold-amber (restart / unsaved notice)
const ImVec4 kDimText(0.680f, 0.700f, 0.695f, 1.0f);    // cool-warm muted secondary text
const ImVec4 kPressed(0.055f, 0.560f, 0.445f, 1.0f);    // pressed emerald
const ImVec4 kReleased(0.165f, 0.180f, 0.178f, 1.0f);   // dark charcoal-taupe surface

const ImU32 kColGold = IM_COL32(28, 232, 181, 255);     // #1CE8B5 luminous emerald accent
const ImU32 kColGoldLine = IM_COL32(255, 255, 255, 28); // subtle glass divider
const ImU32 kColEmerald = IM_COL32(20, 201, 160, 255);  // #14C9A0 primary emerald
const ImU32 kColOrange = IM_COL32(242, 194, 86, 255);   // warm gold-amber
const ImU32 kColWhite = IM_COL32(244, 246, 245, 255);   // crisp off-white
const ImU32 kColDim = IM_COL32(174, 179, 177, 255);     // muted grey
const ImU32 kColGrey = IM_COL32(118, 124, 122, 255);    // disabled grey

// ---- Language state -----------------------------------------------------------------------------------------------------------------
bool g_zh = false;
const char* tr(const char* zh, const char* en) { return g_zh ? zh : en; }

// ---- Static option tables -----------------------------------------------------------------------------------------------------------
constexpr int kWindowModeCount = 3;
constexpr const char* kWindowModeKeys[kWindowModeCount] = {"windowed", "borderless", "exclusive"};
constexpr const char* kWindowModeZh[kWindowModeCount] = {"窗口模式", "无边框全屏", "独占全屏"};
constexpr const char* kWindowModeEn[kWindowModeCount] = {"Windowed", "Borderless", "Exclusive"};

constexpr int kSizePresets[][2] = {{0, 0}, {1280, 720}, {1600, 900}, {1920, 1080}, {2560, 1440}, {3840, 2160}};
constexpr const char* kSizeLabelsZh[] = {"自动 (显示器 / 上限 1440p)", "1280 x 720", "1600 x 900", "1920 x 1080", "2560 x 1440", "3840 x 2160"};
constexpr const char* kSizeLabelsEn[] = {"Auto (Display / max 1440p)", "1280 x 720", "1600 x 900", "1920 x 1080", "2560 x 1440", "3840 x 2160"};
constexpr int kSizePresetCount = static_cast<int>(sizeof kSizePresets / sizeof kSizePresets[0]);

constexpr int kFpsChoices[] = {-1, 0, 30, 60, 72, 90, 120, 144, 165, 240, 360};
constexpr int kFpsChoiceCount = static_cast<int>(sizeof kFpsChoices / sizeof kFpsChoices[0]);

constexpr const char* kAnisoZh[] = {"游戏默认", "2x", "4x", "8x", "16x"};
constexpr const char* kAnisoEn[] = {"Game default", "2x", "4x", "8x", "16x"};
constexpr int kAnisoValues[] = {0, 2, 4, 8, 16};
constexpr int kAnisoCount = static_cast<int>(sizeof kAnisoValues / sizeof kAnisoValues[0]);

constexpr const char* kAstcValues[] = {"fast", "high", "uncompressed"};
constexpr const char* kAstcZh[] = {"快速 (BC7)", "高质量 (后台重编码)", "无压缩 (RGBA8)"};
constexpr const char* kAstcEn[] = {"Fast (BC7)", "High (background)", "Uncompressed (RGBA8)"};
constexpr int kAstcCount = static_cast<int>(sizeof kAstcValues / sizeof kAstcValues[0]);

constexpr const char* kCornerZh[] = {"左上角", "右上角", "左下角", "右下角"};
constexpr const char* kCornerEn[] = {"Top left", "Top right", "Bottom left", "Bottom right"};
constexpr int kCornerCount = 4;

constexpr const char* kFpsDetailZh[] = {
    "仅显示帧率",
    "帧率 + 帧时间",
    "简洁统计 (含 1% Low / 最慢帧)",
    "详细性能监控面板 (全参数 + 曲线图)",
};
constexpr const char* kFpsDetailEn[] = {
    "FPS only",
    "FPS & frame time",
    "Compact (1% low & worst)",
    "Detailed Performance HUD (+ Graph)",
};
constexpr int kFpsDetailCount = 4;

constexpr const char* kHdrModeZh[] = {"关闭 (SDR)", "自动", "强制开启", "Switch 2 原生 HDR"};
constexpr const char* kHdrModeEn[] = {"Off (SDR)", "Auto", "On", "Native HDR"};

constexpr const char* kHdrPatternZh[] = {"关闭", "峰值亮度", "亮度阶梯", "黑位"};
constexpr const char* kHdrPatternEn[] = {"Off", "Peak brightness", "Brightness staircase", "Black level"};
constexpr extras::HdrPattern kHdrPatternKinds[] = {extras::HdrPattern::None, extras::HdrPattern::Peak, extras::HdrPattern::Staircase,
                                                   extras::HdrPattern::Black};

constexpr const char* kHdrFmtZh[] = {"自动", "HDR10", "scRGB"};
constexpr const char* kHdrFmtEn[] = {"Auto", "HDR10", "scRGB"};

constexpr const char* kLatencyZh[] = {"关闭", "自动", "开启", "增强 (Boost)"};
constexpr const char* kLatencyEn[] = {"Off", "Auto", "On", "Boost"};

// The upscaler's mode (kRenderQuality in play_types.h, same order): the share of the output the 3D scene renders at, named the way the
// chosen upscaler names it - DLSS's top step is DLAA, FSR's and TAAU's is native AA, and without an upscaler the steps are plain shares.
constexpr const char* kModeDlssZh[] = {"DLAA (100%)", "质量 (67%)", "平衡 (58%)", "性能 (50%)", "超级性能 (33%)", "主机原版 (动态 720p)"};
constexpr const char* kModeDlssEn[] = {"DLAA (100%)", "Quality (67%)", "Balanced (58%)", "Performance (50%)", "Ultra Performance (33%)",
                                       "Console (dynamic 720p)"};
constexpr const char* kModeTemporalZh[] = {"原生抗锯齿 (100%)", "质量 (67%)", "平衡 (58%)", "性能 (50%)", "超级性能 (33%)", "主机原版 (动态 720p)"};
constexpr const char* kModeTemporalEn[] = {"Native AA (100%)", "Quality (67%)", "Balanced (58%)", "Performance (50%)", "Ultra Performance (33%)",
                                           "Console (dynamic 720p)"};
constexpr const char* kModeOffZh[] = {"原生 (100%)", "67%", "58%", "50%", "33%", "主机原版 (动态 720p)"};
constexpr const char* kModeOffEn[] = {"Native (100%)", "67%", "58%", "50%", "33%", "Console (dynamic 720p)"};
constexpr int kGameResCount = static_cast<int>(sizeof kModeDlssZh / sizeof kModeDlssZh[0]);
static_assert(kGameResCount == kRenderQualityCount, "one label per render quality");

constexpr const char* kGame3dUpZh[] = {
    "DLSS (NVIDIA)",
    "FSR 3.1.6 (推荐 60fps)",
    "FSR 4.1.2 (ML 高画质)",
    "FSR 2.3.4 (经典版)",
    "TAAU (内置时序)",
    "关闭 (不使用 DLSS / FSR)",
};
constexpr const char* kGame3dUpEn[] = {
    "DLSS (NVIDIA)",
    "FSR 3.1.6 (Rec. 60fps)",
    "FSR 4.1.2 (ML High)",
    "FSR 2.3.4 (Classic)",
    "TAAU (Built-in)",
    "Off (no DLSS / FSR)",
};
constexpr int kGame3dUpCount = static_cast<int>(sizeof kGame3dUpZh / sizeof kGame3dUpZh[0]);

// DLSS models offered in F1. L / M stay ini-only (Default picks them where they apply; on DLAA they drew black lines).
constexpr const char* kDlssPresetKeys[] = {"default", "K", "J"};
constexpr const char* kDlssPresetZh[] = {"默认 (由驱动按模式选择)", "模型 K (Transformer，推荐)", "模型 J (Transformer，拖影更少)"};
constexpr const char* kDlssPresetEn[] = {"Default (driver picks per mode)", "Model K (transformer, recommended)", "Model J (transformer, less ghosting)"};
constexpr int kDlssPresetCount = static_cast<int>(sizeof kDlssPresetKeys / sizeof kDlssPresetKeys[0]);

int dlss_preset_index(const std::string& k) {
    for (int i = 0; i < kDlssPresetCount; ++i)
        if (k == kDlssPresetKeys[i]) return i;
    return 0;
}

constexpr const char* kSpatialUpZh[] = {"关闭", "FSR 1 (空间锐化)", "NIS (空间锐化)"};
constexpr const char* kSpatialUpEn[] = {"Off", "FSR 1 (spatial)", "NIS (spatial)"};
constexpr extras::UpscaleMode kSpatialUpModes[] = {
    extras::UpscaleMode::Off,
    extras::UpscaleMode::Fsr1,
    extras::UpscaleMode::Nis,
};
constexpr int kSpatialUpCount = static_cast<int>(sizeof kSpatialUpModes / sizeof kSpatialUpModes[0]);

int game3d_up_index(const Game3dSettings& g) {
    if (g.upscaler == "dlss") return 0;
    if (g.upscaler == "taau") return 4;
    if (g.upscaler == "bilinear") return 5;
    if (!g.fsr_version.empty() && g.fsr_version[0] == '4') return 2;
    if (!g.fsr_version.empty() && g.fsr_version[0] == '2') return 3;
    return 1;
}

void set_game3d_up_index(Game3dSettings& g, int idx) {
    switch (idx) {
        case 0: g.upscaler = "dlss"; break;
        case 1: g.upscaler = "fsr3"; g.fsr_version = "3.1"; break;
        case 2: g.upscaler = "fsr3"; g.fsr_version = "4.1"; break;
        case 3: g.upscaler = "fsr3"; g.fsr_version = "2.3"; break;
        case 4: g.upscaler = "taau"; break;
        default: g.upscaler = "bilinear"; break;
    }
}

struct SwitchButton {
    const char* name;
    hid::NpadButtonBit bit;
};
constexpr SwitchButton kSwitchButtons[] = {
    {"A", hid::kBtnA},         {"B", hid::kBtnB},         {"X", hid::kBtnX},         {"Y", hid::kBtnY},
    {"L", hid::kBtnL},         {"R", hid::kBtnR},         {"ZL", hid::kBtnZL},       {"ZR", hid::kBtnZR},
    {"PLUS", hid::kBtnPlus},   {"MINUS", hid::kBtnMinus}, {"UP", hid::kBtnUp},       {"DOWN", hid::kBtnDown},
    {"LEFT", hid::kBtnLeft},   {"RIGHT", hid::kBtnRight}, {"LSTICK", hid::kBtnStickL}, {"RSTICK", hid::kBtnStickR},
};
constexpr int kSwitchButtonCount = static_cast<int>(sizeof kSwitchButtons / sizeof kSwitchButtons[0]);

// ---- Working state ------------------------------------------------------------------------------------------------------------------
struct Page {
    bool loaded = false;
    bool dirty = false;
    Settings edit;
    Ctx ctx = Ctx::Play;
    int rebind = -1;
    bool link_pitch = true;
    bool out_tab_open = false;
    char out_text[kActCount][128] = {};
    std::string out_err[kActCount];
    bool fps_capture = false;
    std::string notice;
    bool notice_warn = false;
    std::vector<std::string> monitors;
    double monitors_at = -1e9;
    std::vector<std::string> audio_devices;
    bool audio_loaded = false;
    int active_tab = 0;   // 0 Display, 1 Graphics, 2 Audio, 3 Controls, 4 Overlay, 5 Character
};

void mark(Page& p) { p.dirty = true; }
const char* cstr(const char* s) { return s ? s : ""; }
const char* act_label(Act a) { return a == Act::None ? tr("无 (禁用)", "none") : act_info(a).name; }
float px(float v) { return v * ImGui::GetFontSize() / 18.0f; }

void stop_rebind(UiHost& host, Page& p) {
    if (p.rebind >= 0 && host.capturing()) host.cancel_capture();
    p.rebind = -1;
}

std::vector<int> conflicts_of(const Page& p, int row) {
    std::vector<int> out;
    const Binding& a = p.edit.bindings[static_cast<std::size_t>(row)];
    if (a.in.kind == InKind::None) return out;
    for (std::size_t i = 0; i < p.edit.bindings.size(); ++i) {
        const Binding& b = p.edit.bindings[i];
        if (static_cast<int>(i) != row && b.ctx == a.ctx && b.in == a.in && b.trig == a.trig) out.push_back(static_cast<int>(i));
    }
    return out;
}

void set_notice(Page& p, const std::string& text, bool warn) {
    p.notice = text;
    p.notice_warn = warn;
}

void refresh_out_text(Page& p) {
    for (int a = 1; a < kActCount; ++a) {
        const std::string text = output_text(p.edit.out[a]);
        std::snprintf(p.out_text[a], sizeof p.out_text[a], "%s", text.c_str());
        p.out_err[a].clear();
    }
}

void sanitize(Settings& s) {
    std::vector<Binding>& v = s.bindings;
    v.erase(std::remove_if(v.begin(), v.end(), [](const Binding& b) { return b.in.kind == InKind::None; }), v.end());
    for (Binding& b : v) b.ms = std::clamp(b.ms, 0, 5000);
    s.display.width = s.display.width <= 0 ? 0 : std::clamp(s.display.width, 320, 16384);
    s.display.height = s.display.height <= 0 ? 0 : std::clamp(s.display.height, 320, 16384);
    s.display.render_width = s.display.render_width <= 0 ? 0 : std::clamp(s.display.render_width, 320, 16384);
    s.display.render_height = s.display.render_height <= 0 ? 0 : std::clamp(s.display.render_height, 320, 16384);
    extras::HdrSettings& h = s.extras.hdr;
    h.peak_nits = h.peak_nits <= 0 ? 0 : std::clamp(h.peak_nits, 200.0, 10000.0);
    h.paper_white_nits = h.paper_white_nits <= 0 ? 0 : std::clamp(h.paper_white_nits, 80.0, 500.0);
    h.highlight_boost = std::clamp(h.highlight_boost, 0.0, 2.0);
    h.ui_white_nits = h.ui_white_nits <= 0 ? 0 : std::clamp(h.ui_white_nits, 80.0, 500.0);
    s.extras.upscale.sharpness = std::clamp(s.extras.upscale.sharpness, 0.0, 1.0);
    s.extras.picture = extras::picture_clamped(s.extras.picture);
    s.audio.volume = std::clamp(s.audio.volume, 0.0, 1.0);
    s.display.monitor = std::clamp(s.display.monitor, 0, 32);
    s.game3d.res_preset = std::clamp(s.game3d.res_preset, 0, kGameResCount - 1);
    s.game3d.sharpness = std::clamp(s.game3d.sharpness, 0.0, 1.0);
    if (s.audio.device.empty()) s.audio.device = "default";
}

void apply_now(UiHost& host, Page& p) {
    stop_rebind(host, p);
    p.edit.fps = host.settings().fps;
    sanitize(p.edit);
    host.apply(p.edit);
    p.dirty = false;
    set_notice(p, tr("设置已应用并保存", "Settings applied and saved"), false);
}

void sync_character_live(const FastbootSettings& fb) {
    set_avatar_bust_pct(std::clamp(fb.avatar_bust, 70, 140));
    set_party_bust_pct(std::clamp(fb.party_bust, 70, 140));
    set_avatar_glutes_pct(std::clamp(fb.avatar_glutes, 85, 135));
    set_party_glutes_pct(std::clamp(fb.party_glutes, 85, 135));
}

void revert_to_saved(UiHost& host, Page& p) {
    stop_rebind(host, p);
    p.edit = host.settings();
    p.edit.fps = host.settings().fps;
    extras::set_picture_live(p.edit.extras.picture);
    sync_character_live(p.edit.fastboot);
    refresh_out_text(p);
    p.dirty = false;
    set_notice(p, tr("已放弃未保存的修改", "Changes discarded"), false);
}

void load_factory(UiHost& host, Page& p) {
    stop_rebind(host, p);
    p.edit = host.factory();
    p.edit.fps = host.settings().fps;
    extras::set_picture_live(p.edit.extras.picture);
    sync_character_live(p.edit.fastboot);
    refresh_out_text(p);
    mark(p);
    set_notice(p, tr("已载入默认配置，点击「应用并保存」生效", "Factory defaults loaded; click Apply & Save"), false);
}

void set_fps_live(UiHost& host, const FpsSettings& f) {
    Settings cur = host.settings();
    cur.fps = f;
    host.apply(cur);
}

void poll_capture(UiHost& host, Page& p) {
    InputId id;
    if (host.capture_result(&id)) {
        const std::string name = input_name(id);
        const bool reserved = host.reserved_key(id);
        if (p.fps_capture) {
            if (reserved) {
                set_notice(p, name + tr(" 是菜单快捷键，无法绑定为帧率键（按 Esc 取消）", " opens the menu; press another key or Esc"), true);
                host.begin_capture();
                return;
            }
            p.fps_capture = false;
            if (id.kind == InKind::Key) {
                Settings cur = host.settings();
                cur.fps.key = id;
                host.apply(cur);
                set_notice(p, std::string(tr("帧率快捷键已改为 ", "FPS hotkey set to ")) + name, false);
            }
        } else if (p.rebind >= 0 && p.rebind < static_cast<int>(p.edit.bindings.size())) {
            const Settings cur = host.settings();
            if (reserved || (id.kind == InKind::Key && id == cur.fps.key)) {
                set_notice(p, name + tr(" 为系统保留键，请按其他键（Esc 取消）", " is reserved; press another key or Esc"), true);
                host.begin_capture();
                return;
            }
            p.edit.bindings[static_cast<std::size_t>(p.rebind)].in = id;
            mark(p);
            const std::vector<int> other = conflicts_of(p, p.rebind);
            if (other.empty()) {
                set_notice(p, std::string(tr("已绑定 ", "Bound ")) + name, false);
            } else {
                const Binding& o = p.edit.bindings[static_cast<std::size_t>(other[0])];
                set_notice(p, name + tr(" 与以下操作冲突：", " conflicts with: ") + act_label(o.act), true);
            }
        }
        p.rebind = -1;
    } else if ((p.rebind >= 0 || p.fps_capture) && !host.capturing()) {
        p.rebind = -1;
        p.fps_capture = false;
        set_notice(p, tr("已取消按键捕获", "Capture cancelled"), false);
    }
}

void refresh_monitors(Page& p) {
    const double now = ImGui::GetTime();
    if (p.monitors_at >= 0.0 && now - p.monitors_at < 2.0) return;
    p.monitors_at = now;
    p.monitors.clear();
    const int n = platform::display_count();
    for (int i = 1; i <= n; ++i) {
        char buf[192];
        if (platform::display_name(i, buf, sizeof buf)) p.monitors.emplace_back(buf);
    }
}

void load_audio_devices(Page& p) {
    p.audio_devices.clear();
    for (const audio::OutputDevice& d : audio::list_output_devices())
        if (!d.name.empty()) p.audio_devices.push_back(d.name);
    p.audio_loaded = true;
}

int window_mode_index(const std::string& mode) {
    for (int i = 0; i < kWindowModeCount; ++i)
        if (mode == kWindowModeKeys[i]) return i;
    return 0;
}

void fps_label_text(int fps, char* buf, std::size_t n) {
    if (fps < 0) std::snprintf(buf, n, "%s", tr("跟随显示器刷新率", "Refresh rate"));
    else if (fps == 0) std::snprintf(buf, n, "%s", tr("无限制", "Unlimited"));
    else std::snprintf(buf, n, "%d fps", fps);
}

// ---- Two-pane card-row engine (adapted from totk-pc-recomp option_rows.cpp, MIT) ----------------------------------------------------
struct DescInfo {
    std::string title;
    std::string body;
    bool restart = false;
    bool live = false;
    bool valid = false;
};

struct PaneState {
    DescInfo hover;
    DescInfo focus;
    DescInfo first;
    DescInfo shown;
    float bottom_reserve = 0.0f;
    bool held = false;
    bool focus_first = false;
    bool focus_last = false;
    bool focus_header = false;
    bool focus_footer = false;
    bool rows_focused = false;
    bool header_focused = false;
    bool footer_focused = false;
    ImGuiID rows_step_owner = 0;
    ImGuiID first_card_id = 0;
    ImGuiID last_card_id = 0;
    ImGuiID prev_first_card_id = 0;
    ImGuiID prev_last_card_id = 0;
    ImGuiID header_focus_id = 0;
    ImGuiID footer_focus_id = 0;
    void* logo_tex = nullptr;
};

PaneState g_pane;

// ---- Crisp minimalist vector icons (drawn directly on ImDrawList, zero font glyph dependencies) --------------------------------------
enum class UiIcon { None, Monitor, Picture, Audio, Gamepad, Layers, Power, Globe, Close, Check, Revert, Pulse, Bolt, Person };

void draw_ui_icon(ImDrawList* dl, UiIcon icon, ImVec2 c, float s, ImU32 col) {
    const float r = s * 0.5f;
    const float t = std::max(1.25f, s * 0.11f);
    switch (icon) {
        case UiIcon::Monitor:
            dl->AddRect(ImVec2(c.x - r * 0.92f, c.y - r * 0.72f), ImVec2(c.x + r * 0.92f, c.y + r * 0.36f), col, s * 0.12f, 0, t);
            dl->AddLine(ImVec2(c.x, c.y + r * 0.36f), ImVec2(c.x, c.y + r * 0.74f), col, t);
            dl->AddLine(ImVec2(c.x - r * 0.45f, c.y + r * 0.74f), ImVec2(c.x + r * 0.45f, c.y + r * 0.74f), col, t);
            break;
        case UiIcon::Picture:
            dl->AddRect(ImVec2(c.x - r * 0.88f, c.y - r * 0.70f), ImVec2(c.x + r * 0.88f, c.y + r * 0.70f), col, s * 0.14f, 0, t);
            dl->AddCircleFilled(ImVec2(c.x - r * 0.35f, c.y - r * 0.25f), s * 0.11f, col);
            dl->AddLine(ImVec2(c.x - r * 0.72f, c.y + r * 0.50f), ImVec2(c.x - r * 0.12f, c.y - r * 0.05f), col, t);
            dl->AddLine(ImVec2(c.x - r * 0.12f, c.y - r * 0.05f), ImVec2(c.x + r * 0.25f, c.y + r * 0.30f), col, t);
            dl->AddLine(ImVec2(c.x + r * 0.12f, c.y + r * 0.18f), ImVec2(c.x + r * 0.44f, c.y - r * 0.12f), col, t);
            dl->AddLine(ImVec2(c.x + r * 0.44f, c.y - r * 0.12f), ImVec2(c.x + r * 0.76f, c.y + r * 0.50f), col, t);
            break;
        case UiIcon::Audio: {
            ImVec2 pts[4] = {
                ImVec2(c.x - r * 0.78f, c.y - r * 0.28f),
                ImVec2(c.x - r * 0.32f, c.y - r * 0.28f),
                ImVec2(c.x + r * 0.16f, c.y - r * 0.68f),
                ImVec2(c.x + r * 0.16f, c.y + r * 0.68f),
            };
            dl->AddLine(pts[0], pts[1], col, t);
            dl->AddLine(pts[1], pts[2], col, t);
            dl->AddLine(pts[2], pts[3], col, t);
            dl->AddLine(pts[3], ImVec2(c.x - r * 0.32f, c.y + r * 0.28f), col, t);
            dl->AddLine(ImVec2(c.x - r * 0.32f, c.y + r * 0.28f), ImVec2(c.x - r * 0.78f, c.y + r * 0.28f), col, t);
            dl->AddLine(ImVec2(c.x - r * 0.78f, c.y + r * 0.28f), pts[0], col, t);
            dl->PathArcTo(ImVec2(c.x + r * 0.22f, c.y), r * 0.42f, -0.75f, 0.75f, 8);
            dl->PathStroke(col, 0, t);
            dl->PathArcTo(ImVec2(c.x + r * 0.22f, c.y), r * 0.72f, -0.82f, 0.82f, 10);
            dl->PathStroke(col, 0, t);
            break;
        }
        case UiIcon::Gamepad:
            dl->AddRect(ImVec2(c.x - r * 0.92f, c.y - r * 0.52f), ImVec2(c.x + r * 0.92f, c.y + r * 0.52f), col, r * 0.48f, 0, t);
            dl->AddLine(ImVec2(c.x - r * 0.58f, c.y), ImVec2(c.x - r * 0.22f, c.y), col, t);
            dl->AddLine(ImVec2(c.x - r * 0.40f, c.y - r * 0.18f), ImVec2(c.x - r * 0.40f, c.y + r * 0.18f), col, t);
            dl->AddCircleFilled(ImVec2(c.x + r * 0.30f, c.y + r * 0.10f), s * 0.08f, col);
            dl->AddCircleFilled(ImVec2(c.x + r * 0.56f, c.y - r * 0.10f), s * 0.08f, col);
            break;
        case UiIcon::Layers:
            dl->AddQuad(ImVec2(c.x, c.y - r * 0.75f), ImVec2(c.x + r * 0.82f, c.y - r * 0.22f),
                        ImVec2(c.x, c.y + r * 0.28f), ImVec2(c.x - r * 0.82f, c.y - r * 0.22f), col, t);
            dl->AddLine(ImVec2(c.x - r * 0.80f, c.y + r * 0.22f), ImVec2(c.x, c.y + r * 0.72f), col, t);
            dl->AddLine(ImVec2(c.x, c.y + r * 0.72f), ImVec2(c.x + r * 0.80f, c.y + r * 0.22f), col, t);
            break;
        case UiIcon::Power:
            dl->PathArcTo(c, r * 0.72f, -0.95f, 4.09f, 16);
            dl->PathStroke(col, 0, t);
            dl->AddLine(ImVec2(c.x, c.y - r * 0.86f), ImVec2(c.x, c.y - r * 0.05f), col, t);
            break;
        case UiIcon::Globe:
            dl->AddCircle(c, r * 0.78f, col, 16, t);
            dl->AddLine(ImVec2(c.x - r * 0.76f, c.y), ImVec2(c.x + r * 0.76f, c.y), col, t * 0.85f);
            dl->AddLine(ImVec2(c.x, c.y - r * 0.76f), ImVec2(c.x, c.y + r * 0.76f), col, t * 0.85f);
            break;
        case UiIcon::Close:
            dl->AddLine(ImVec2(c.x - r * 0.55f, c.y - r * 0.55f), ImVec2(c.x + r * 0.55f, c.y + r * 0.55f), col, t);
            dl->AddLine(ImVec2(c.x + r * 0.55f, c.y - r * 0.55f), ImVec2(c.x - r * 0.55f, c.y + r * 0.55f), col, t);
            break;
        case UiIcon::Check:
            dl->AddLine(ImVec2(c.x - r * 0.62f, c.y + r * 0.04f), ImVec2(c.x - r * 0.14f, c.y + r * 0.52f), col, t * 1.15f);
            dl->AddLine(ImVec2(c.x - r * 0.14f, c.y + r * 0.52f), ImVec2(c.x + r * 0.68f, c.y - r * 0.46f), col, t * 1.15f);
            break;
        case UiIcon::Revert:
            dl->PathArcTo(c, r * 0.68f, -1.35f, 3.65f, 16);
            dl->PathStroke(col, 0, t);
            dl->AddTriangleFilled(ImVec2(c.x - r * 0.18f, c.y - r * 0.92f),
                                  ImVec2(c.x - r * 0.18f, c.y - r * 0.36f),
                                  ImVec2(c.x + r * 0.30f, c.y - r * 0.64f), col);
            break;
        case UiIcon::Pulse: {
            ImVec2 pts[6] = {
                ImVec2(c.x - r * 0.90f, c.y + r * 0.08f),
                ImVec2(c.x - r * 0.42f, c.y + r * 0.08f),
                ImVec2(c.x - r * 0.16f, c.y - r * 0.68f),
                ImVec2(c.x + r * 0.16f, c.y + r * 0.68f),
                ImVec2(c.x + r * 0.42f, c.y + r * 0.08f),
                ImVec2(c.x + r * 0.90f, c.y + r * 0.08f),
            };
            dl->AddPolyline(pts, 6, col, 0, t);
            break;
        }
        case UiIcon::Bolt:
            dl->AddTriangleFilled(ImVec2(c.x + r * 0.15f, c.y - r * 0.85f),
                                  ImVec2(c.x - r * 0.55f, c.y + r * 0.08f),
                                  ImVec2(c.x + r * 0.08f, c.y + r * 0.08f), col);
            dl->AddTriangleFilled(ImVec2(c.x - r * 0.08f, c.y - r * 0.08f),
                                  ImVec2(c.x + r * 0.55f, c.y - r * 0.08f),
                                  ImVec2(c.x - r * 0.15f, c.y + r * 0.85f), col);
            break;
        case UiIcon::Person:
            dl->AddCircle(ImVec2(c.x, c.y - r * 0.34f), r * 0.34f, col, 14, t);
            dl->PathArcTo(ImVec2(c.x, c.y + r * 0.86f), r * 0.70f, 3.55f, 5.87f, 12);
            dl->PathStroke(col, 0, t);
            break;
        default: break;
    }
}

bool draw_pill_button(const char* id, const char* label, UiIcon icon, ImVec2 sz,
                      bool primary, bool danger, ImGuiID* out_id = nullptr, bool* out_foc = nullptr) {
    const ImVec2 pos = ImGui::GetCursorScreenPos();
    const bool clicked = ImGui::InvisibleButton(id, sz, ImGuiButtonFlags_EnableNav);
    const bool hov = ImGui::IsItemHovered();
    const bool act = ImGui::IsItemActive();
    const bool foc = ImGui::IsItemFocused();
    if (out_id) *out_id = ImGui::GetItemID();
    if (out_foc) *out_foc = foc;

    ImDrawList* dl = ImGui::GetWindowDrawList();
    const float rad = sz.y * 0.5f;
    ImU32 bg = IM_COL32(48, 53, 52, 210);
    ImU32 brd = IM_COL32(255, 255, 255, 36);
    ImU32 txt = kColWhite;
    if (primary) {
        bg = act ? IM_COL32(16, 178, 142, 255)
                 : (hov || foc) ? IM_COL32(34, 224, 178, 255) : IM_COL32(22, 206, 164, 248);
        brd = IM_COL32(95, 252, 214, 220);
        txt = IM_COL32(10, 30, 25, 255);
        dl->AddRectFilled(ImVec2(pos.x - 2.0f, pos.y - 2.0f), ImVec2(pos.x + sz.x + 2.0f, pos.y + sz.y + 2.0f),
                          IM_COL32(20, 212, 168, (hov || foc) ? 65 : 35), rad + 2.0f);
    } else if (danger && (hov || foc)) {
        bg = IM_COL32(120, 38, 42, 230);
        brd = IM_COL32(235, 110, 110, 160);
    } else if (hov || foc) {
        bg = IM_COL32(64, 72, 70, 228);
        brd = IM_COL32(28, 232, 181, 165);
    }
    dl->AddRectFilled(pos, ImVec2(pos.x + sz.x, pos.y + sz.y), bg, rad);
    dl->AddRect(pos, ImVec2(pos.x + sz.x, pos.y + sz.y), brd, rad, 0, (foc || primary) ? 1.4f : 1.0f);

    const float icon_sz = (icon != UiIcon::None) ? ImGui::GetFontSize() * 0.86f : 0.0f;
    const float icon_gap = (icon != UiIcon::None) ? px(7.0f) : 0.0f;
    const ImVec2 ts = ImGui::CalcTextSize(label);
    const float content_w = icon_sz + icon_gap + ts.x;
    const float start_x = pos.x + (sz.x - content_w) * 0.5f;
    if (icon != UiIcon::None) {
        draw_ui_icon(dl, icon, ImVec2(start_x + icon_sz * 0.5f, pos.y + sz.y * 0.5f), icon_sz, txt);
    }
    dl->AddText(ImVec2(start_x + icon_sz + icon_gap, pos.y + (sz.y - ts.y) * 0.5f), txt, label);
    return clicked;
}

constexpr ImGuiKey kCardStepKeys[] = {
    ImGuiKey_LeftArrow, ImGuiKey_RightArrow,
    ImGuiKey_GamepadDpadLeft, ImGuiKey_GamepadDpadRight,
    ImGuiKey_GamepadLStickLeft, ImGuiKey_GamepadLStickRight,
};

bool any_dir_pressed(bool up) {
    return up ? (ImGui::IsKeyPressed(ImGuiKey_UpArrow, false) ||
                 ImGui::IsKeyPressed(ImGuiKey_GamepadDpadUp, false) ||
                 ImGui::IsKeyPressed(ImGuiKey_GamepadLStickUp, false))
              : (ImGui::IsKeyPressed(ImGuiKey_DownArrow, false) ||
                 ImGui::IsKeyPressed(ImGuiKey_GamepadDpadDown, false) ||
                 ImGui::IsKeyPressed(ImGuiKey_GamepadLStickDown, false));
}

void focus_widget(ImGuiID id, ImGuiWindow* win) {
    if (!id || !win) return;
    ImGui::FocusWindow(win);
    ImGui::SetFocusID(id, win);
    if (ImGuiContext* ctx = ImGui::GetCurrentContext()) {
        ctx->NavCursorVisible = true;
        ctx->NavInitRequest = false;
        ctx->NavInitResult.ID = 0;
    }
}

void lock_rows_step_keys(ImGuiID owner_id) {
    if (owner_id == 0) return;
    for (ImGuiKey k : kCardStepKeys) {
        ImGui::SetKeyOwner(k, owner_id, ImGuiInputFlags_LockThisFrame);
    }
}

void record_desc(const char* title, const char* body, bool restart, bool live, bool hov, bool foc) {
    DescInfo d;
    d.title = title ? title : "";
    d.body = body ? body : "";
    d.restart = restart;
    d.live = live;
    d.valid = true;
    if (hov) g_pane.hover = d;
    if (foc) g_pane.focus = d;
    if (!g_pane.first.valid) g_pane.first = d;
}

void pane_begin(const char* id, float bottom_reserve) {
    g_pane.bottom_reserve = bottom_reserve;
    g_pane.hover.valid = false;
    g_pane.focus.valid = false;
    g_pane.first.valid = false;
    g_pane.rows_focused = false;
    g_pane.prev_first_card_id = g_pane.first_card_id;
    g_pane.prev_last_card_id = g_pane.last_card_id;
    g_pane.first_card_id = 0;
    g_pane.last_card_id = 0;
    ImVec2 avail = ImGui::GetContentRegionAvail();
    avail.y = std::max(px(120.0f), avail.y - bottom_reserve);
    ImGui::PushID(id);
    g_pane.rows_step_owner = ImGui::GetID("##rows_step_owner");
    const float left_w = avail.x * 0.61f;
    // Draw glassmorphic outer card behind the scrollable left options pane (matches mockup).
    {
        const ImVec2 lp = ImGui::GetCursorScreenPos();
        ImDrawList* dl = ImGui::GetWindowDrawList();
        dl->AddRectFilled(lp, ImVec2(lp.x + left_w, lp.y + avail.y), IM_COL32(22, 26, 25, 195), px(16.0f));
        dl->AddRect(lp, ImVec2(lp.x + left_w, lp.y + avail.y), IM_COL32(255, 255, 255, 26), px(16.0f), 0, 1.0f);
    }
    // Isolate ##rows_pane as its own nav child window with a fixed scrollbar width so D-pad Up/Down/Left/Right
    // stays inside the option cards and frame-0 scrollbar spawn never invalidates NavRectRel (#50).
    ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(px(16.0f), px(14.0f)));
    ImGui::BeginChild("##rows_pane", ImVec2(left_w, avail.y), ImGuiChildFlags_AlwaysUseWindowPadding, 0);
    ImGui::PopStyleVar();
    ImGui::PushStyleVar(ImGuiStyleVar_ItemSpacing, ImVec2(ImGui::GetStyle().ItemSpacing.x, px(7.0f)));
}

void pane_end(const LiveStatus& live) {
    if (g_pane.focus_last && g_pane.last_card_id) {
        focus_widget(g_pane.last_card_id, ImGui::GetCurrentWindow());
        ImGui::SetScrollHereY(1.0f);
        g_pane.focus_last = false;
        g_pane.rows_focused = true;
    } else if (g_pane.focus_last) {
        g_pane.focus_last = false;
    }
    ImGui::PopStyleVar();
    ImGui::EndChild();

    if (g_pane.hover.valid) g_pane.shown = g_pane.hover;
    else if (g_pane.focus.valid) g_pane.shown = g_pane.focus;
    else if (!g_pane.shown.valid && g_pane.first.valid) g_pane.shown = g_pane.first;

    ImGui::SameLine(0.0f, 0.0f);
    const ImVec2 p = ImGui::GetCursorScreenPos();
    ImVec2 avail = ImGui::GetContentRegionAvail();
    avail.y = std::max(px(120.0f), avail.y - g_pane.bottom_reserve);
    const float gap = px(18.0f);

    ImGui::SetCursorScreenPos(ImVec2(p.x + gap, p.y));
    ImGui::BeginChild("##desc_pane", ImVec2(0.0f, avail.y), 0,
                      ImGuiWindowFlags_NoNav | ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoScrollWithMouse);

    // Top: Option explanation + centered circular emblem logo card (uniform 4-sided padding)
    const float status_h = px(176.0f);
    const float desc_h = std::max(px(120.0f), avail.y - status_h - px(16.0f));
    const float card_pad = px(20.0f);
    {
        const ImVec2 cp = ImGui::GetCursorScreenPos();
        const float cw = ImGui::GetContentRegionAvail().x;
        ImDrawList* dl = ImGui::GetWindowDrawList();
        dl->AddRectFilled(cp, ImVec2(cp.x + cw, cp.y + desc_h), IM_COL32(22, 26, 25, 195), px(16.0f));
        dl->AddRect(cp, ImVec2(cp.x + cw, cp.y + desc_h), IM_COL32(255, 255, 255, 26), px(16.0f), 0, 1.0f);
        ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(card_pad, card_pad));
        ImGui::BeginChild("##desc_inner", ImVec2(cw, desc_h), ImGuiChildFlags_AlwaysUseWindowPadding,
                          ImGuiWindowFlags_NoNav | ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoScrollWithMouse);
        ImGui::PopStyleVar();

        const float inner_w = ImGui::GetContentRegionAvail().x;
        const float inner_h = ImGui::GetContentRegionAvail().y;

        // Fixed-size, fixed-position circular brand emblem at top of description card (never shifts between options/tabs)
        if (g_pane.logo_tex && inner_h > px(220.0f)) {
            const float logo_d = std::clamp(std::min(inner_w * 0.90f, inner_h * 0.56f), px(120.0f), px(420.0f));
            const float ox = (inner_w - logo_d) * 0.5f;
            if (ox > 0.5f) ImGui::SetCursorPosX(ImGui::GetCursorPosX() + ox);
            ImGui::Image(reinterpret_cast<ImTextureID>(g_pane.logo_tex), ImVec2(logo_d, logo_d));
            ImGui::Dummy(ImVec2(0.0f, px(16.0f)));
        }

        if (g_pane.shown.valid) {
            ImGui::PushStyleColor(ImGuiCol_Text, kGold);
            ImGui::TextWrapped("%s", g_pane.shown.title.c_str());
            ImGui::PopStyleColor();
            if (g_pane.shown.restart || g_pane.shown.live) {
                const ImVec2 bp = ImGui::GetCursorScreenPos();
                const float fs = ImGui::GetFontSize();
                const float r = fs * 0.24f;
                const ImVec2 bc(bp.x + r + px(1.0f), bp.y + fs * 0.52f);
                ImDrawList* idl = ImGui::GetWindowDrawList();
                if (g_pane.shown.restart) {
                    ImVec2 d[4] = {{bc.x, bc.y - r}, {bc.x + r, bc.y}, {bc.x, bc.y + r}, {bc.x - r, bc.y}};
                    idl->AddConvexPolyFilled(d, 4, kColOrange);
                    ImGui::SetCursorPosX(ImGui::GetCursorPosX() + r * 2.0f + px(8.0f));
                    ImGui::PushStyleColor(ImGuiCol_Text, kOrange);
                    ImGui::TextUnformatted(tr("需重启游戏后生效", "Applies after restart"));
                    ImGui::PopStyleColor();
                } else {
                    idl->AddCircleFilled(bc, r * 0.85f, kColEmerald);
                    ImGui::SetCursorPosX(ImGui::GetCursorPosX() + r * 2.0f + px(8.0f));
                    ImGui::PushStyleColor(ImGuiCol_Text, kEmerald);
                    ImGui::TextUnformatted(tr("修改后实时生效", "Applies immediately"));
                    ImGui::PopStyleColor();
                }
            }
            ImGui::Dummy(ImVec2(0.0f, px(4.0f)));
            ImGui::PushTextWrapPos(0.0f);
            ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(0.84f, 0.86f, 0.85f, 1.0f));
            ImGui::TextUnformatted(g_pane.shown.body.c_str());
            ImGui::PopStyleColor();
            ImGui::PopTextWrapPos();
        }
        ImGui::EndChild();
    }

    ImGui::Dummy(ImVec2(0.0f, px(10.0f)));

    // Bottom: Live status glass card with emerald pulse icon (coherent padding)
    {
        const ImVec2 cp = ImGui::GetCursorScreenPos();
        const float cw = ImGui::GetContentRegionAvail().x;
        const float ch = std::max(px(110.0f), ImGui::GetContentRegionAvail().y);
        ImDrawList* dl = ImGui::GetWindowDrawList();
        dl->AddRectFilled(cp, ImVec2(cp.x + cw, cp.y + ch), IM_COL32(22, 26, 25, 195), px(16.0f));
        dl->AddRect(cp, ImVec2(cp.x + cw, cp.y + ch), IM_COL32(255, 255, 255, 26), px(16.0f), 0, 1.0f);
        ImGui::PushStyleVar(ImGuiStyleVar_WindowPadding, ImVec2(card_pad, px(14.0f)));
        ImGui::BeginChild("##status_inner", ImVec2(cw, ch), ImGuiChildFlags_AlwaysUseWindowPadding,
                          ImGuiWindowFlags_NoNav | ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoScrollWithMouse);
        ImGui::PopStyleVar();

        {
            const ImVec2 hp = ImGui::GetCursorScreenPos();
            const float isz = ImGui::GetFontSize() * 0.95f;
            draw_ui_icon(ImGui::GetWindowDrawList(), UiIcon::Pulse, ImVec2(hp.x + isz * 0.5f, hp.y + ImGui::GetFontSize() * 0.52f), isz, kColGold);
            ImGui::SetCursorPosX(ImGui::GetCursorPosX() + isz + px(8.0f));
            ImGui::PushStyleColor(ImGuiCol_Text, kGold);
            ImGui::TextUnformatted(tr("实时运行状态", "Live Status"));
            ImGui::PopStyleColor();
        }
        ImGui::Separator();
        ImGui::Dummy(ImVec2(0.0f, px(2.0f)));
        ImGui::Text("%s: %d x %d  (%.1f fps)", tr("画面", "Output"), live.width, live.height, live.fps);
        ImGui::Text("%s: %.1f Hz  |  %s", tr("显示器", "Display"), live.refresh_hz, cstr(live.present_mode));
        const extras::HdrState hs = extras::hdr_state();
        ImGui::Text("HDR: %s  (%s)", hs.scene_hdr ? tr("开", "On") : tr("关", "Off"), extras::output_kind_name(hs.output));
        const nvn::DlssLiveInfo dli = nvn::dlss_live_info();
        const char* up_txt = !dli.active_name.empty() ? dli.active_name.c_str()
                           : (!dli.upscaler.empty() ? dli.upscaler.c_str() : "-");
        ImGui::Text("%s: %s", tr("3D 超分", "3D Upscaler"), up_txt);
        const nvn::VramLiveInfo vli = nvn::vram_live_info();
        if (vli.vram_total_mb > 0) {
            if (vli.budget_live) {
                ImGui::Text("VRAM: %llu / %llu MiB  (%s %llu / %llu MiB%s)",
                            static_cast<unsigned long long>(vli.vram_used_mb),
                            static_cast<unsigned long long>(vli.vram_total_mb),
                            tr("拷贝池", "Copies"),
                            static_cast<unsigned long long>(vli.pool_copy_mb),
                            static_cast<unsigned long long>(vli.pool_cap_mb),
                            vli.capture_on ? ", capture" : "");
            } else {
                ImGui::Text("VRAM: %llu MiB  (%s %llu / %llu MiB%s)",
                            static_cast<unsigned long long>(vli.vram_total_mb),
                            tr("拷贝池", "Copies"),
                            static_cast<unsigned long long>(vli.pool_copy_mb),
                            static_cast<unsigned long long>(vli.pool_cap_mb),
                            vli.capture_on ? ", capture" : "");
            }
        }
        const int backlog = gfx::shader_backlog();
        if (backlog > 0) ImGui::TextColored(kOrange, "%s: %d", tr("后台着色器编译剩余", "Shaders left"), backlog);
        if (live.pads > 0) ImGui::TextColored(kDimText, "%s: %s", tr("手柄", "Pad"), live.pad_name.c_str());

        ImGui::EndChild();
    }

    ImGui::EndChild();
    ImGui::PopID();
}

void card_group(const char* zh, const char* en) {
    ImGui::Dummy(ImVec2(0.0f, px(4.0f)));
    const char* title = tr(zh, en);
    const ImVec2 hp = ImGui::GetCursorScreenPos();
    const float isz = ImGui::GetFontSize() * 0.90f;
    UiIcon ic = UiIcon::Monitor;
    if (en && (std::strstr(en, "Latency") || std::strstr(en, "Performance") || std::strstr(en, "Sync"))) ic = UiIcon::Bolt;
    else if (en && (std::strstr(en, "Audio") || std::strstr(en, "Sound"))) ic = UiIcon::Audio;
    else if (en && (std::strstr(en, "Pad") || std::strstr(en, "Gamepad") || std::strstr(en, "Mouse") || std::strstr(en, "Key"))) ic = UiIcon::Gamepad;
    else if (en && (std::strstr(en, "Picture") || std::strstr(en, "Upscal") || std::strstr(en, "HDR") || std::strstr(en, "Quality"))) ic = UiIcon::Picture;
    else if (en && (std::strstr(en, "Overlay") || std::strstr(en, "FPS") || std::strstr(en, "HUD"))) ic = UiIcon::Layers;
    else if (en && (std::strstr(en, "Avatar") || std::strstr(en, "Character") || std::strstr(en, "Female"))) ic = UiIcon::Person;
    draw_ui_icon(ImGui::GetWindowDrawList(), ic, ImVec2(hp.x + isz * 0.5f, hp.y + ImGui::GetFontSize() * 0.52f), isz, kColGold);
    ImGui::SetCursorPosX(ImGui::GetCursorPosX() + isz + px(8.0f));
    ImGui::PushStyleColor(ImGuiCol_Text, kGold);
    ImGui::TextUnformatted(title);
    ImGui::PopStyleColor();
    ImGui::Dummy(ImVec2(0.0f, px(2.0f)));
}

// Core interactive option card. Returns: -1 step down, +1 step up, 2 clicked/A, 0 none.
// toggle_state: -1 = text/arrows/slider value, 0 = pill switch OFF, 1 = pill switch ON.
int draw_card_raw(const char* id, const char* label, const char* value, const char* desc,
                  bool arrows, bool restart, bool live, bool accent_val, bool disabled, float progress = -1.0f,
                  int toggle_state = -1) {
    const float fs = ImGui::GetFontSize();
    const float w = ImGui::GetContentRegionAvail().x;
    const float h = (progress >= 0.0f) ? fs * 2.55f : fs * 2.20f;
    const ImVec2 p = ImGui::GetCursorScreenPos();

    ImGui::PushID(id);
    const bool clicked = ImGui::InvisibleButton("##card", ImVec2(w, h), ImGuiButtonFlags_EnableNav);
    const ImGuiID item_id = ImGui::GetItemID();
    const bool hov = ImGui::IsItemHovered();
    bool foc = ImGui::IsItemFocused();
    ImGui::PopID();

    if (!disabled) {
        if (!g_pane.first_card_id) g_pane.first_card_id = item_id;
        g_pane.last_card_id = item_id;
    }

    if (g_pane.focus_first && !disabled) {
        focus_widget(item_id, ImGui::GetCurrentWindow());
        ImGui::SetScrollHereY(0.0f);
        g_pane.focus_first = false;
        foc = true;
    } else if (clicked && !disabled) {
        ImGui::SetFocusID(item_id, ImGui::GetCurrentWindow());
        foc = true;
    }

    int step = (clicked && !disabled) ? 2 : 0;
    g_pane.held = false;
    if (foc) {
        g_pane.rows_focused = true;
        const ImGuiID owner_id = g_pane.rows_step_owner ? g_pane.rows_step_owner : item_id;
        lock_rows_step_keys(owner_id);
        if (!disabled) {
            for (ImGuiKey k : kCardStepKeys) {
                if (ImGui::GetKeyData(k)->DownDuration > 0.7f) g_pane.held = true;
            }
            if (ImGui::IsKeyPressed(ImGuiKey_LeftArrow, ImGuiInputFlags_Repeat, owner_id) ||
                ImGui::IsKeyPressed(ImGuiKey_GamepadDpadLeft, ImGuiInputFlags_Repeat, owner_id) ||
                ImGui::IsKeyPressed(ImGuiKey_GamepadLStickLeft, ImGuiInputFlags_Repeat, owner_id))
                step = -1;
            if (ImGui::IsKeyPressed(ImGuiKey_RightArrow, ImGuiInputFlags_Repeat, owner_id) ||
                ImGui::IsKeyPressed(ImGuiKey_GamepadDpadRight, ImGuiInputFlags_Repeat, owner_id) ||
                ImGui::IsKeyPressed(ImGuiKey_GamepadLStickRight, ImGuiInputFlags_Repeat, owner_id))
                step = 1;
            if (step == -1 || step == 1) ImGui::NavMoveRequestCancel();
        }
        if (step == 0 && !ImGui::IsPopupOpen("", ImGuiPopupFlags_AnyPopup)) {
            if (item_id == g_pane.prev_first_card_id && any_dir_pressed(true)) {
                g_pane.focus_header = true;
                ImGui::NavMoveRequestCancel();
            } else if (item_id == g_pane.prev_last_card_id && any_dir_pressed(false)) {
                g_pane.focus_footer = true;
                ImGui::NavMoveRequestCancel();
            }
        }
    }

    record_desc(label, desc, restart, live, hov, foc);

    ImDrawList* dl = ImGui::GetWindowDrawList();
    const float r = px(10.0f);
    const float pad = px(16.0f);
    const bool hi = hov || foc;

    const ImU32 bg = disabled ? IM_COL32(32, 35, 34, 150)
                              : hi ? IM_COL32(19, 64, 57, 235) : IM_COL32(42, 46, 45, 215);
    const ImU32 brd = disabled ? IM_COL32(120, 126, 124, 35)
                               : hi ? IM_COL32(28, 232, 181, 225) : IM_COL32(255, 255, 255, 20);
    if (hi && !disabled) {
        dl->AddRect(ImVec2(p.x - 1.5f, p.y - 1.5f), ImVec2(p.x + w + 1.5f, p.y + h + 1.5f),
                    IM_COL32(20, 212, 168, 55), r + 1.5f, 0, 2.5f);
    }
    dl->AddRectFilled(p, ImVec2(p.x + w, p.y + h), bg, r);
    dl->AddRect(p, ImVec2(p.x + w, p.y + h), brd, r, 0, hi ? 1.5f : 1.0f);

    // Optional progress bar along bottom inside card (for sliders)
    if (progress >= 0.0f) {
        const float t = std::clamp(progress, 0.0f, 1.0f);
        const float by = p.y + h - px(7.0f);
        const float bx0 = p.x + pad;
        const float bx1 = p.x + w - pad;
        dl->AddRectFilled(ImVec2(bx0, by), ImVec2(bx1, by + px(3.5f)), IM_COL32(255, 255, 255, 30), px(2.0f));
        if (t > 0.001f)
            dl->AddRectFilled(ImVec2(bx0, by), ImVec2(bx0 + (bx1 - bx0) * t, by + px(3.5f)),
                              kColGold, px(2.0f));
    }

    const float ty = p.y + ((progress >= 0.0f) ? (h - fs) * 0.36f : (h - fs) * 0.5f);
    float right = p.x + w - pad;

    if (toggle_state >= 0) {
        // Real pill toggle switch (matches mockup)
        const bool on = (toggle_state != 0);
        const float sw_w = px(40.0f);
        const float sw_h = px(20.0f);
        const float sx0 = right - sw_w;
        const float sy0 = p.y + (h - sw_h) * 0.5f;
        const float srad = sw_h * 0.5f;
        const ImU32 track = disabled ? IM_COL32(55, 60, 59, 140)
                                     : on ? IM_COL32(22, 214, 170, 255) : IM_COL32(62, 68, 67, 235);
        dl->AddRectFilled(ImVec2(sx0, sy0), ImVec2(sx0 + sw_w, sy0 + sw_h), track, srad);
        dl->AddRect(ImVec2(sx0, sy0), ImVec2(sx0 + sw_w, sy0 + sw_h),
                    on ? IM_COL32(110, 252, 218, 160) : IM_COL32(255, 255, 255, 35), srad, 0, 1.0f);
        const float kr = sw_h * 0.38f;
        const float kx = on ? (sx0 + sw_w - srad) : (sx0 + srad);
        dl->AddCircleFilled(ImVec2(kx, sy0 + srad), kr, on ? IM_COL32(246, 252, 250, 255) : IM_COL32(180, 186, 184, 240));
    } else {
        if (arrows && value && value[0]) {
            const float aw = fs * 0.34f;
            const float agap = fs * 0.48f;
            const float cy = ty + fs * 0.50f;
            const float val_w = ImGui::CalcTextSize(value).x;
            const float rx = right - aw;
            const float lx = rx - agap - val_w - agap - aw;
            const ImU32 ac = disabled ? kColGrey : hi ? kColGold : IM_COL32(170, 176, 174, 215);
            dl->AddTriangleFilled(ImVec2(lx, cy), ImVec2(lx + aw, cy - aw * 0.78f), ImVec2(lx + aw, cy + aw * 0.78f), ac);
            dl->AddTriangleFilled(ImVec2(rx + aw, cy), ImVec2(rx, cy - aw * 0.78f), ImVec2(rx, cy + aw * 0.78f), ac);
            if (clicked && !disabled) {
                const float mx = ImGui::GetIO().MousePos.x;
                if (mx >= lx - agap * 1.5f && mx <= lx + aw + agap) step = -1;
                else if (mx >= rx - agap && mx <= rx + aw + agap * 1.5f) step = 1;
            }
            right = rx - agap;
        }
        if (value && value[0]) {
            const float vw = ImGui::CalcTextSize(value).x;
            const ImU32 vc = disabled ? kColGrey : accent_val ? kColGold : kColWhite;
            dl->AddText(ImVec2(right - vw, ty), vc, value);
        }
    }

    // Label on the left
    const ImU32 lc = disabled ? kColGrey : kColWhite;
    dl->AddText(ImVec2(p.x + pad, ty), lc, label);
    return step;
}

bool card_toggle(const char* id, const char* lzh, const char* len, const char* dzh, const char* den,
                 bool* val, bool restart = false, bool live = false) {
    const int s = draw_card_raw(id, tr(lzh, len), "", tr(dzh, den), false, restart, live, *val, false, -1.0f, *val ? 1 : 0);
    if (s != 0) {
        *val = !(*val);
        return true;
    }
    return false;
}

bool card_choice(const char* id, const char* lzh, const char* len, const char* dzh, const char* den,
                 int* idx, const char* const* zh_names, const char* const* en_names, int count,
                 bool restart = false, bool live = false) {
    if (count <= 0) return false;
    *idx = std::clamp(*idx, 0, count - 1);
    const char* cur = g_zh ? zh_names[*idx] : en_names[*idx];
    const int s = draw_card_raw(id, tr(lzh, len), cur, tr(dzh, den), true, restart, live, false, false);
    if (s == -1) {
        *idx = (*idx + count - 1) % count;
        return true;
    }
    if (s == 1 || s == 2) {
        *idx = (*idx + 1) % count;
        return true;
    }
    return false;
}

bool card_choice_vec(const char* id, const char* lzh, const char* len, const char* dzh, const char* den,
                     int* idx, const std::vector<std::string>& items, bool restart = false) {
    const int count = static_cast<int>(items.size());
    if (count <= 0) return false;
    *idx = std::clamp(*idx, 0, count - 1);
    std::string disp = items[static_cast<std::size_t>(*idx)];
    if (disp.size() > 26) disp = disp.substr(0, 23) + "...";
    const int s = draw_card_raw(id, tr(lzh, len), disp.c_str(), tr(dzh, den), count > 1, restart, false, false, false);
    if (count > 1 && s == -1) {
        *idx = (*idx + count - 1) % count;
        return true;
    }
    if (count > 1 && (s == 1 || s == 2)) {
        *idx = (*idx + 1) % count;
        return true;
    }
    return false;
}

bool card_slider_f(const char* id, const char* lzh, const char* len, const char* dzh, const char* den,
                   double* val, double lo, double hi, double step, const char* fmt,
                   bool restart = false, bool live = false, const char* tag = nullptr) {
    char buf[128];
    std::snprintf(buf, sizeof buf, fmt, *val);
    if (tag && *tag) std::snprintf(buf + std::strlen(buf), sizeof buf - std::strlen(buf), "  (%s)", tag);
    const float prog = (hi > lo) ? static_cast<float>((*val - lo) / (hi - lo)) : 0.0f;
    const int s = draw_card_raw(id, tr(lzh, len), buf, tr(dzh, den), true, restart, live, false, false, prog);
    if (s == -1 || s == 1 || s == 2) {
        const double mult = g_pane.held ? 5.0 : 1.0;
        const double delta = (s == -1 ? -1.0 : 1.0) * step * mult;
        double nv = *val + delta;
        if (s == 2 && nv > hi + 1e-6) nv = lo;
        nv = std::clamp(nv, lo, hi);
        if (std::fabs(nv - *val) > 1e-7) {
            *val = nv;
            return true;
        }
    }
    return false;
}

bool card_slider_i(const char* id, const char* lzh, const char* len, const char* dzh, const char* den,
                   int* val, int lo, int hi, int step, const char* fmt,
                   bool restart = false, bool live = false, const char* special_zero = nullptr, int min_nonzero = 0,
                   const char* tag = nullptr) {
    char buf[128];
    if (special_zero && *val <= 0) std::snprintf(buf, sizeof buf, "%s", special_zero);
    else std::snprintf(buf, sizeof buf, fmt, *val);
    if (tag && *tag) std::snprintf(buf + std::strlen(buf), sizeof buf - std::strlen(buf), "  (%s)", tag);
    const float prog = (hi > lo) ? static_cast<float>(std::max(0, *val - lo)) / static_cast<float>(hi - lo) : 0.0f;
    const int s = draw_card_raw(id, tr(lzh, len), buf, tr(dzh, den), true, restart, live, false, false, prog);
    if (s == -1 || s == 1 || s == 2) {
        const int mult = g_pane.held ? 5 : 1;
        int nv = *val + (s == -1 ? -1 : 1) * step * mult;
        if (special_zero && min_nonzero > 0) {
            if (*val <= 0 && (s == 1 || s == 2)) nv = min_nonzero;
            else if (*val > 0 && nv < min_nonzero) nv = 0;
        }
        if (s == 2 && nv > hi) nv = lo;
        nv = std::clamp(nv, lo, hi);
        if (nv != *val) {
            *val = nv;
            return true;
        }
    }
    return false;
}

const char* hint_tag(const SliderHint& h) { return tr(h.tag_zh, h.tag_en); }

int g_hdr_pattern = 0;   // the HDR test pattern chosen on the Graphics page, an index into kHdrPatternKinds (not saved)
extras::HdrPattern chosen_pattern() { return kHdrPatternKinds[std::clamp(g_hdr_pattern, 0, 3)]; }

bool card_button(const char* id, const char* lzh, const char* len, const char* dzh, const char* den,
                 const char* right_text = "", bool disabled = false) {
    const int s = draw_card_raw(id, tr(lzh, len), right_text, tr(dzh, den), false, false, true, true, disabled);
    return s == 2 && !disabled;
}

// ---- Tab 0: Display -----------------------------------------------------------------------------------------------------------------
void tab_display(const LiveStatus& live, Page& p, float bottom_h) {
    DisplaySettings& d = p.edit.display;
    extras::LatencySettings& l = p.edit.extras.latency;

    pane_begin("tab_display", bottom_h);

    card_group("窗口与输出", "Window & Output");
    {   // the output resolution: what the game renders its final picture at (and is told its TV is, [am] resolution); the upscaler
        // modes on the Graphics page are shares of it. Not the window: a 4K output in a smaller window is scaled down to it.
        static constexpr int kOutH[] = {1080, 1440, 2160};
        static constexpr const char* kOutZh[] = {"1920x1080 (1080p)", "2560x1440 (1440p)", "3840x2160 (4K)"};
        static constexpr const char* kOutEn[] = {"1920x1080 (1080p)", "2560x1440 (1440p)", "3840x2160 (4K)"};
        int oi = 0;
        for (int i = 0; i < 3; ++i)
            if (std::abs(kOutH[i] - p.edit.game3d.out_height) < std::abs(kOutH[oi] - p.edit.game3d.out_height)) oi = i;
        if (card_choice("out_res", "输出分辨率", "Output resolution",
                        "游戏最终画面的分辨率（相当于主机所接电视的分辨率）。「画质」页的超分模式按它的百分比渲染 3D 场景。通常设为显示器的分辨率；它与窗口大小无关，窗口更小时画面会缩小显示。重启后生效。",
                        "The resolution the game renders its final picture at (the TV resolution the console would be connected to). The "
                        "upscaler modes on the Graphics page render the 3D scene at a share of it. Usually your monitor's resolution; it is "
                        "not the window size - a smaller window shows it scaled down. Takes effect after a restart.",
                        &oi, kOutZh, kOutEn, 3, true)) {
            p.edit.game3d.out_height = kOutH[oi];
            mark(p);
        }
    }

    int wmode = window_mode_index(d.window_mode);
    if (card_choice("wmode", "显示模式", "Window mode",
                    "无边框全屏可瞬间切换且支持 F11 / Alt+Enter 快捷切换；独占全屏会直接接管显示器。",
                    "Borderless fullscreen switches instantly (F11 / Alt+Enter). Exclusive takes over the display.",
                    &wmode, kWindowModeZh, kWindowModeEn, kWindowModeCount)) {
        d.window_mode = kWindowModeKeys[wmode];
        mark(p);
    }

    refresh_monitors(p);
    {
        std::vector<std::string> mons;
        mons.emplace_back(tr("自动 (当前窗口所在显示器)", "Auto (current display)"));
        for (const std::string& m : p.monitors) mons.push_back(m);
        int mon = std::clamp(d.monitor, 0, static_cast<int>(mons.size()) - 1);
        if (card_choice_vec("mon", "目标显示器", "Monitor",
                            "选择窗口和全屏模式显示的物理显示器。",
                            "Choose which physical monitor to display the game on.",
                            &mon, mons)) {
            d.monitor = mon;
            mark(p);
        }
    }

    int preset = 0;   // default: Auto (Display / max 1440p)
    for (int i = 0; i < kSizePresetCount; ++i)
        if (kSizePresets[i][0] == d.width && kSizePresets[i][1] == d.height) preset = i;
    if (card_choice("wsize", "窗口大小 (仅窗口模式)", "Window size (windowed mode only)",
                    "窗口模式下窗口在桌面上的大小（重启后会记住）；自动模式跟随显示器分辨率（上限 1440p）。全屏时不起作用；不改变游戏的输出分辨率，只改变画面显示的大小。",
                    "How large the window is on the desktop in windowed mode (remembered on restart); Auto follows display (capped at 1440p). No effect in fullscreen; it does not change the game's output resolution, only how large the picture is shown.",
                    &preset, kSizeLabelsZh, kSizeLabelsEn, kSizePresetCount)) {
        d.width = kSizePresets[preset][0];
        d.height = kSizePresets[preset][1];
        mark(p);
    }

    if (live.width > 0 && (live.width != d.width || live.height != d.height)) {
        char cur_sz[48];
        std::snprintf(cur_sz, sizeof cur_sz, "%d x %d", live.width, live.height);
        if (card_button("use_cur_sz", "使用当前窗口尺寸", "Use current window size",
                        "把当前实际窗口宽高直接填入上面的窗口尺寸设置。",
                        "Copy the current window dimensions into the setting above.", cur_sz)) {
            d.width = live.width;
            d.height = live.height;
            mark(p);
        }
    }

    if (card_toggle("keep_ar", "保持 16:9 画面比例", "Keep 16:9 aspect ratio",
                    "在非 16:9 屏幕上两侧/上下留黑边，避免画面拉伸变形。点击应用后实时生效。",
                    "Letterbox / pillarbox on non-16:9 displays instead of stretching. Applies live.", &d.keep_aspect)) {
        mark(p);
    }

    card_group("帧率与同步", "Frame Rate & Sync");
    if (card_toggle("vsync", "垂直同步 (VSync)", "VSync",
                    "开启（推荐）：使用 FIFO 呈现模式，消除画面撕裂并防止 AMD 显卡交换链竞态。关闭：使用 Immediate 模式以获得最低延迟。",
                    "On (recommended on AMD): FIFO presentation prevents tearing and swapchain races. Off: lowest latency.",
                    &d.vsync)) {
        mark(p);
    }

    {
        int fidx = 0;
        for (int i = 0; i < kFpsChoiceCount; ++i)
            if (kFpsChoices[i] == d.fps_cap) fidx = i;
        std::vector<std::string> flabels;
        flabels.reserve(kFpsChoiceCount);
        for (int i = 0; i < kFpsChoiceCount; ++i) {
            char b[48];
            fps_label_text(kFpsChoices[i], b, sizeof b);
            flabels.emplace_back(b);
        }
        if (card_choice_vec("fps_cap", "帧率上限", "Frame limit",
                            "限制游戏运行帧率。注：在 60Hz 启动下最高封顶 60 fps（保证游戏速度正常），向下限帧（如 30 fps）实时生效。",
                            "Caps frame rate. Note: capped at launch rate (60 fps) to preserve real-time game speed; lower caps apply live.",
                            &fidx, flabels)) {
            d.fps_cap = kFpsChoices[fidx];
            mark(p);
        }
    }

    if (live.refresh_hz > 0.0f) {
        char vrr[48];
        const int cap = static_cast<int>(std::floor(nxrt::suggest_vrr_cap(live.refresh_hz)));
        std::snprintf(vrr, sizeof vrr, "%d fps", cap);
        if (card_button("vrr_cap", "一键设为 VRR 最佳上限", "Set VRR-friendly cap",
                        "根据当前显示器刷新率自动设为略低于刷新率的帧数上限，配合 FreeSync / G-Sync 减少输入延迟。",
                        "Automatically sets the cap slightly below display refresh rate for FreeSync / G-Sync.", vrr)) {
            d.fps_cap = cap;
            mark(p);
        }
    }

    card_group("低延迟", "Low Latency");
    int lmode = static_cast<int>(l.mode);
    if (card_choice("lat_mode", "低延迟模式 (Anti-Lag 2 / Reflex)", "Low latency mode",
                    "启用 AMD Anti-Lag 2 或 NVIDIA Reflex 降低从手柄/键鼠输入到屏幕显示的延迟。",
                    "Reduces input-to-display latency via AMD Anti-Lag 2 or NVIDIA Reflex.",
                    &lmode, kLatencyZh, kLatencyEn, 4, true)) {
        l.mode = static_cast<extras::LatencyMode>(lmode);
        mark(p);
    }
    if (card_slider_i("lat_ahead", "预渲染帧数上限", "Frames ahead",
                      "低延迟开启时允许提前排队的帧数。-1 为不限制，1 兼顾流畅与延迟，0 延迟最低但可能略降帧率。",
                      "Maximum frames queued ahead when low latency is active (-1 = unlimited).",
                      &l.frames_ahead, -1, 3, 1, "%d", true, false, tr("不限制", "No limit"))) {
        mark(p);
    }

    pane_end(live);
}

// ---- Tab 1: Graphics ----------------------------------------------------------------------------------------------------------------
void tab_graphics(const LiveStatus& live, Page& p, float bottom_h) {
    DisplaySettings& d = p.edit.display;
    Game3dSettings& g3d = p.edit.game3d;
    extras::PictureSettings& pic = p.edit.extras.picture;
    extras::HdrSettings& hdr = p.edit.extras.hdr;
    extras::UpscaleSettings& up = p.edit.extras.upscale;

    pane_begin("tab_graphics", bottom_h);

    card_group("超分与抗锯齿", "Upscaling & Anti-Aliasing");
    {
        int gidx = game3d_up_index(g3d);
        if (card_choice("dlss_up", "超分器", "Upscaler",
                        "3D 画面使用的超分 / 抗锯齿技术，点「应用并保存」后实时切换并写入 nxrt.ini。「关闭」不使用 DLSS 或 FSR。",
                        "The upscaling / anti-aliasing the 3D picture uses. Switches live when applied and is saved to nxrt.ini. Off uses "
                        "neither DLSS nor FSR.",
                        &gidx, kGame3dUpZh, kGame3dUpEn, kGame3dUpCount, false, true)) {
            set_game3d_up_index(g3d, gidx);
            mark(p);
        }
        // The mode: the share of the output the 3D scene renders at, named after the upscaler (DLSS / FSR modes, plain shares when off)
        const bool is_dlss = g3d.upscaler == "dlss", is_off = g3d.upscaler == "bilinear";
        const char* const* mzh = is_dlss ? kModeDlssZh : is_off ? kModeOffZh : kModeTemporalZh;
        const char* const* men = is_dlss ? kModeDlssEn : is_off ? kModeOffEn : kModeTemporalEn;
        if (card_choice("game_res", is_dlss ? "DLSS 模式" : is_off ? "渲染分辨率" : "超分模式",
                        is_dlss ? "DLSS mode" : is_off ? "Render resolution" : "Upscaler mode",
                        "3D 场景按输出分辨率的百分比渲染，再放大到输出；百分比越低越快、越模糊。分辨率固定，不会动态下降。「主机原版」= 游戏自己的动态 720p。重启后生效。",
                        "The 3D scene renders at this share of the output and is brought up to it: lower is faster and softer. The resolution "
                        "stays fixed (no dynamic drops). Console = the game's own dynamic 720p. Takes effect after a restart.",
                        &g3d.res_preset, mzh, men, kGameResCount, true)) {
            mark(p);
        }
        {   // the size this mode renders at, so the percentages mean something
            const int out_h = render_output_height(), out_w = out_h * 16 / 9;
            const double share = kRenderQuality[std::clamp(g3d.res_preset, 0, kRenderQualityCount - 1)].share;
            char line[160];
            if (share > 0.0) {
                const int in_h = static_cast<int>(std::lround(out_h * share)), in_w = static_cast<int>(std::lround(out_w * share));
                std::snprintf(line, sizeof line, tr("渲染 %dx%d -> 输出 %dx%d（输出分辨率见「显示」页）", "Renders %dx%d -> output %dx%d (output resolution: Display page)"), in_w, in_h, out_w, out_h);
            } else {
                std::snprintf(line, sizeof line, "%s", tr("渲染 最高 1280x720（游戏动态分辨率）-> 1920x1080 -> 窗口",
                                                         "Renders up to 1280x720 (the game's dynamic resolution) -> 1920x1080 -> the window"));
            }
            ImGui::TextDisabled("%s", line);
        }
        // A hint, not a gate: native 4K plus the capture's copies is what runs out of video memory first on small cards.
        if (g3d.res_preset == 0 && render_output_height() >= 2160 && nvn::mirror_device_vram() < (10ull << 30)) {
            ImGui::PushStyleColor(ImGuiCol_Text, kGold);
            ImGui::TextWrapped("%s", tr("注意：这台显卡的显存不到 10 GB，4K 会与 mirror capture 的拷贝（约 2–3.5 GiB）叠加，"
                                        "附加内容场景最容易撑不住；较低的档位更稳。",
                                        "This card has under 10 GB of video memory: a 4K scene stacks with the mirror capture's copies "
                                        "(~2-3.5 GiB), and the add-on scenes are where it runs out first; a lower step is safer."));
            ImGui::PopStyleColor();
        }
        if (g3d.upscaler == "dlss") {
            // DLSS runs through Streamline, which has to be loaded before the Vulkan device: switching to it live works only when the
            // game started with it (or with auto and the DLLs there); otherwise the choice is saved and applies at the next start.
            if (!extras::temporal_dlss_started()) {
                ImGui::PushStyleColor(ImGuiCol_Text, kGold);
                ImGui::TextWrapped("%s", extras::temporal_dlss_available()
                                             ? tr("DLSS 需要在启动时加载：已保存，重启游戏后生效。", "DLSS loads at start-up: saved, it applies after a restart.")
                                             : tr("找不到 DLSS 文件：可在启动器的「设置 → 超分」中从 NVIDIA 下载。", "The DLSS files are missing: the launcher downloads them from NVIDIA (Settings, under Upscaler)."));
                ImGui::PopStyleColor();
            }
            int pidx = dlss_preset_index(g3d.dlss_preset);
            if (card_choice("dlss_preset", "DLSS 模型", "DLSS model",
                            "DLSS 使用的 AI 模型（实时切换）。默认 = 驱动按模式自动选择；K 是 Transformer 模型，画质最好；J 拖影更少但更闪。",
                            "Which AI model DLSS uses (applies live). Default lets the driver choose per mode; K is the transformer model and "
                            "looks best; J ghosts less but flickers more.",
                            &pidx, kDlssPresetZh, kDlssPresetEn, kDlssPresetCount, false, true)) {
                g3d.dlss_preset = kDlssPresetKeys[pidx];
                mark(p);
            }
        }
        if (g3d.upscaler != "dlss" && card_slider_f("dlss_sharp", "3D 超分锐度 (FSR RCAS)", "3D Upscaler sharpness",
                          "控制 FSR 3.1.6 / 4.1.2 / 2.3.4 内置锐化强度（0.00 关闭，1.00 最强，推荐 0.40 ~ 0.60），点应用后实时生效且不卡顿。",
                          "FSR RCAS sharpening strength (0.00 off, 1.00 max, 0.40-0.60 recommended). Applies live.",
                          &g3d.sharpness, 0.0, 1.0, 0.05, "%.2f", false, true)) {
            mark(p);
        }
    }

    card_group("画面色调 (拖动实时生效)", "Colour Grading (Live)");
    if (card_button("pic_neutral", "恢复原版色调", "Preset: Neutral",
                    "将对比度、饱和度、黑位、伽马恢复为游戏原始输出，实时生效。",
                    "Resets contrast, saturation, black level and gamma to untouched game output.",
                    pic.neutral() ? tr("当前", "Active") : "")) {
        if (extras::picture_preset("neutral", &pic)) {
            extras::set_picture_live(pic);
            mark(p);
        }
    }
    if (card_button("pic_vivid", "鲜艳通透预设", "Preset: Vivid",
                    "适度提升通透度：对比度 1.10、饱和度 1.15、黑位 -0.03，可有效消除画面灰蒙感，实时生效。",
                    "Modest boost: contrast 1.10, saturation 1.15, black level -0.03. Live preview.")) {
        if (extras::picture_preset("vivid", &pic)) {
            extras::set_picture_live(pic);
            mark(p);
        }
    }
    const SliderHint h_pic_con = hint_contrast(pic.contrast);
    if (card_slider_f("pic_con", "对比度", "Contrast",
                      "拉大明暗反差。1.00 为游戏原版默认值，修改时画面实时变化。\n\n调高直到画面不再发平；如果阴影变成死黑，就调低。",
                      "Spreads tones from mid-grey; 1.00 is untouched. Applies live.\n\n"
                      "Raise it until the picture stops looking flat. Lower it if shadows turn solid black.",
                      &pic.contrast, 0.50, 1.50, 0.02, "%.2f", false, true, hint_tag(h_pic_con))) {
        extras::set_picture_live(pic);
        mark(p);
    }
    const SliderHint h_pic_sat = hint_saturation(pic.saturation);
    if (card_slider_f("pic_sat", "饱和度", "Saturation",
                      "调整画面色彩鲜艳程度。0.00 为黑白，1.00 为原版，推荐 1.00~1.20。\n\n调高直到颜色显得鲜活；如果皮肤或草地开始不自然，就调低。",
                      "Colour intensity; 1.00 is untouched. Applies live.\n\n"
                      "Raise it until colours look lively. Lower it if skin or grass starts to look unnatural.",
                      &pic.saturation, 0.00, 2.00, 0.05, "%.2f", false, true, hint_tag(h_pic_sat))) {
        extras::set_picture_live(pic);
        mark(p);
    }
    const SliderHint h_pic_blk = hint_black(pic.black);
    if (card_slider_f("pic_blk", "黑位调整", "Black level",
                      "设为负值（如 -0.03）可压暗发灰的暗部，让夜景和阴影更通透；0.00 为原版。\n\n把 HDR 测试图设为「黑位」，然后调整此项，直到最暗的方块刚好勉强可见。",
                      "Negative pulls hazy shadows toward pure black; 0.00 is untouched.\n\n"
                      "Set HDR test pattern to Black level, then adjust this until the darkest squares are only just visible.",
                      &pic.black, -0.25, 0.25, 0.01, "%+.2f", false, true, hint_tag(h_pic_blk))) {
        extras::set_picture_live(pic);
        mark(p);
    }
    const SliderHint h_pic_gam = hint_gamma(pic.gamma);
    if (card_slider_f("pic_gam", "伽马亮度", "Gamma",
                      "调整中间调亮度：大于 1.00 画面更亮，小于 1.00 更暗，不影响纯黑和纯白。\n\n如果人脸和场景太暗就调高，显得发白就调低。",
                      "Mid-tone brightness; 1.00 is untouched.\n\n"
                      "Raise it if faces and scenery look too dark. Lower it if they look washed out.",
                      &pic.gamma, 0.50, 2.00, 0.05, "%.2f", false, true, hint_tag(h_pic_gam))) {
        extras::set_picture_live(pic);
        mark(p);
    }

    card_group("贴图与渲染优化", "Textures & Rendering");
    int aniso = 0;
    for (int i = 0; i < kAnisoCount; ++i)
        if (kAnisoValues[i] == d.anisotropy) aniso = i;
    if (card_choice("aniso", "各向异性过滤", "Anisotropic filtering",
                    "大幅提升地面、石板和远景斜向贴图的清晰度，几乎无性能损耗（推荐 8x 或 16x）。",
                    "Sharpens angled ground and distant textures at almost zero GPU cost (8x/16x recommended).",
                    &aniso, kAnisoZh, kAnisoEn, kAnisoCount)) {
        d.anisotropy = kAnisoValues[aniso];
        mark(p);
    }
    if (card_slider_f("lod_bias", "贴图 LOD 偏移", "Texture LOD bias",
                      "负值（如 -0.50）会优先选用更清晰的贴图细节，正值更柔和。原生 1440p / 4K 下 0.00 ~ -0.50 最佳。",
                      "Negative values select sharper mip levels; 0.00 to -0.50 is ideal at 1440p / 4K.",
                      &d.lod_bias, -2.0, 2.0, 0.25, "%+.2f")) {
        mark(p);
    }
    int astc = 1;
    for (int i = 0; i < kAstcCount; ++i)
        if (d.astc_quality == kAstcValues[i]) astc = i;
    if (card_choice("astc", "ASTC 贴图转码质量", "ASTC texture quality",
                    "PC 显卡不支持主机 ASTC 压缩，需转码为 BC7。「高质量」会在后台精编并缓存到磁盘，画质与显存最均衡。",
                    "Converts Switch ASTC textures to BC7. High re-encodes cleanly in background and caches to disk.",
                    &astc, kAstcZh, kAstcEn, kAstcCount, true)) {
        d.astc_quality = kAstcValues[astc];
        mark(p);
    }
    if (card_toggle("prewarm", "后台着色器预热", "Shader pipeline prewarm",
                    "启动时在后台提前编译历史记录的渲染管线，大幅减少跑图进新区域时的首次编译卡顿。",
                    "Precompiles previously seen pipelines on background threads to reduce area-load stutter.",
                    &d.shader_prewarm, true)) {
        mark(p);
    }
    if (card_toggle("fast_vram", "显存镜像加速", "Faster GPU memory",
                    "在独立显存保留常用缓冲副本（需额外最多 2 GiB 显存）。nxrt.ini 中的 [nvn] 设置优先于此项。",
                    "Keeps device-local copies of frequently read buffers. [nvn] in nxrt.ini takes priority.",
                    &d.fast_gpu_memory, true)) {
        mark(p);
    }
    if (card_toggle("barriers", "精简管线屏障", "Fewer GPU waits",
                    "减少冗余渲染屏障以略微提升性能；如遇老驱动花屏可关闭（使用完整屏障）。",
                    "Reduces redundant barriers for slightly higher speed; turn off if driver artifacts appear.",
                    &d.fewer_gpu_waits, true)) {
        mark(p);
    }

    card_group("后处理窗口缩放锐化 (可选)", "Post-Present Spatial Upscale (Optional)");
    {
        int sidx = 0;
        for (int i = 0; i < kSpatialUpCount; ++i)
            if (kSpatialUpModes[i] == up.mode) sidx = i;
        if (card_choice("up_mode", "窗口空间锐化器", "Spatial window sharpener",
                        "仅当游戏输出分辨率低于屏幕/窗口尺寸时触发（例如 1080p/1440p 游戏拉伸到 4K 全屏）；1:1 真原生输出时保持关闭即可。",
                        "Applies FSR 1 or NIS when upscaling a smaller game output to a larger window (no-op at 1:1 native).",
                        &sidx, kSpatialUpZh, kSpatialUpEn, kSpatialUpCount)) {
            up.mode = kSpatialUpModes[sidx];
            mark(p);
        }
    }
    if (up.mode == extras::UpscaleMode::Fsr1 || up.mode == extras::UpscaleMode::Nis) {
        if (card_slider_f("up_sharp", "空间锐化强度", "Spatial sharpness",
                          "调整 FSR 1 / NIS 窗口后处理锐化强度（0.00 关闭，1.00 最强）。",
                          "Sharpening strength for post-present FSR 1 / NIS.",
                          &up.sharpness, 0.0, 1.0, 0.05, "%.2f")) {
            mark(p);
        }
    }

    card_group("HDR 高动态范围输出", "HDR Output");
    int hmode = static_cast<int>(hdr.mode);
    if (card_choice("hdr_mode", "HDR 模式", "HDR mode",
                    "开启需显示器及 Windows 系统均开启 HDR。「Switch 2 原生 HDR」使用游戏原版 HDR 色调映射参数。\n\n选「自动」，Windows 开启 HDR 时就会使用 HDR。修改后需重启游戏。",
                    "Requires an HDR display with Windows HDR enabled.\n\n"
                    "Choose Auto to use HDR whenever Windows has HDR on. Restart the game after changing it.",
                    &hmode, kHdrModeZh, kHdrModeEn, 4, true)) {
        hdr.mode = static_cast<extras::HdrMode>(hmode);
        mark(p);
    }
    int hfmt = static_cast<int>(hdr.format);
    if (card_choice("hdr_fmt", "HDR 信号格式", "HDR format",
                    "发送给显示器的信号格式：HDR10 或 scRGB，自动会优先选用显示器原生支持的 HDR10。\n\n保持「自动」。只有显示器或录制软件需要 scRGB 时才修改。修改后需重启游戏。",
                    "Signal format sent to display (HDR10 or scRGB).\n\n"
                    "Leave this on Auto. Only change it if your display or recording software needs scRGB. Restart the game after changing it.",
                    &hfmt, kHdrFmtZh, kHdrFmtEn, 3, true)) {
        hdr.format = static_cast<extras::HdrFormat>(hfmt);
        mark(p);
    }
    int peak = static_cast<int>(std::lround(hdr.peak_nits));
    const SliderHint h_peak = hint_peak(peak);
    if (card_slider_i("hdr_peak", "HDR 峰值亮度", "HDR peak brightness",
                      "高光能达到的最大亮度（尼特），设为自动则直接读取显示器上报的峰值亮度。\n\n把 HDR 测试图设为「峰值亮度」，然后调高此项，直到小方块消失。拿不准时，使用显示器规格中的最高亮度。",
                      "Maximum highlight brightness in nits (Auto reads display capability).\n\n"
                      "Set HDR test pattern to Peak brightness, then raise this until the small squares disappear. If you can't tell, use the maximum brightness from your display's specs.",
                      &peak, 0, 2000, 50, "%d nits", false, false, tr("自动", "Auto"), 200, hint_tag(h_peak))) {
        hdr.peak_nits = peak;
        mark(p);
    }
    int paper = static_cast<int>(std::lround(hdr.paper_white_nits));
    const SliderHint h_paper = hint_paper_white(paper);
    if (card_slider_i("hdr_paper", "HDR 纸白亮度", "HDR paper white",
                      "普通白色的亮度（尼特），自动会跟随 Windows SDR 内容亮度设置。「HDR 界面亮度」为自动时，界面也使用此亮度。\n\n调整此项，直到云和雪等白色的东西明亮干净，看起来又不累眼。",
                      "Standard white luminance in nits. The UI uses it too while HDR UI brightness is on Auto.\n\n"
                      "Adjust this until white things like clouds and snow look bright and clean, but comfortable to look at.",
                      &paper, 0, 500, 10, "%d nits", false, false, tr("自动", "Auto"), 80, hint_tag(h_paper))) {
        hdr.paper_white_nits = paper;
        mark(p);
    }
    const SliderHint h_boost = hint_boost(hdr.highlight_boost);
    if (card_slider_f("hdr_boost", "HDR 高光增强", "HDR highlight boost",
                      "控制高光向峰值亮度扩展的幅度，0.00 接近 SDR，1.00 标准 HDR。\n\n调高直到太阳和反光闪耀；如果明亮的天空变成一片白，就调低。",
                      "Expands highlights toward peak brightness.\n\n"
                      "Raise it until the sun and reflections sparkle. Lower it if bright skies turn into plain white.",
                      &hdr.highlight_boost, 0.0, 2.0, 0.10, "%.2f", false, true, hint_tag(h_boost))) {
        mark(p);
    }
    int ui_white = static_cast<int>(std::lround(hdr.ui_white_nits));
    const SliderHint h_ui = hint_ui_white(ui_white, hdr.paper_white_nits);
    if (card_slider_i("hdr_ui", "HDR 界面亮度", "HDR UI brightness",
                      "游戏菜单、HUD 与字幕的亮度（尼特），与画面其余部分分开调整。「自动」与纸白相同。\n\n调整此项，直到菜单和字幕清晰易读又不刺眼。",
                      "Brightness of the game's menus, HUD and subtitles in nits, separate from the rest of the picture. Auto matches paper white.\n\n"
                      "Adjust this until menus and subtitles are easy to read without glaring.",
                      &ui_white, 0, 500, 10, "%d nits", false, false, tr("自动", "Auto"), 80, hint_tag(h_ui))) {
        hdr.ui_white_nits = ui_white;
        mark(p);
    }
    if (card_toggle("hdr_deband", "HDR 去色带", "HDR debanding",
                    "用细微的噪点消除 HDR 拉伸后天空、雾气和光晕中出现的色带。\n\n保持开启。只有在画面中看到颗粒感时才关闭。",
                    "Hides the colour banding HDR can show in skies, fog and glows, using a very fine noise.\n\n"
                    "Leave this on. Turn it off only if you notice grain in the picture.", &hdr.deband, false, true)) {
        mark(p);
    }
    card_choice("hdr_pattern", "HDR 测试图", "HDR test pattern",
                "选择一张测试图，然后：\n- 峰值亮度：调高「HDR 峰值亮度」，直到小方块消失。\n- 亮度阶梯：把「HDR 峰值亮度」设为最后一格仍比左边更亮的那一格的亮度（从左到右 300 至 1000 尼特）。\n- 黑位：调整「黑位」，直到最暗的方块刚好勉强可见。",
                "Pick a test pattern, then:\n- Peak brightness: raise HDR peak brightness until the small squares disappear.\n- Brightness staircase: set HDR peak brightness to the last bar that is still brighter than the one to its left (bars go 300 to 1000 nits, left to right).\n- Black level: adjust Black level until the darkest squares are only just visible.",
                &g_hdr_pattern, kHdrPatternZh, kHdrPatternEn, 4, false, true);
    if (chosen_pattern() != extras::HdrPattern::None) extras::set_hdr_pattern(chosen_pattern(), static_cast<float>(hdr.peak_nits));

    // ---- Experimental: options of this PC version, not of the game, each with what it costs ----
    card_group("实验性功能", "Experimental");
    ImGui::PushStyleColor(ImGuiCol_Text, ImGui::GetStyleColorVec4(ImGuiCol_TextDisabled));   // a plain note, not a warning
    ImGui::TextWrapped("%s", tr("实验性功能：并非在所有系统上效果都一样。",
                                "Experimental features: they may not work the same way on every system."));
    ImGui::PopStyleColor();
    {   // [nvn] mirror_capture: auto / on / off, with what it does and what it costs
        static constexpr const char* kCapKeys[] = {"auto", "on", "off"};
        static constexpr const char* kCapZh[] = {"自动 (显存足够时开启)", "开启", "关闭 (节省显存)"};
        static constexpr const char* kCapEn[] = {"Automatic (on when the card has room)", "On", "Off (saves video memory)"};
        int ci = 0;
        for (int i = 0; i < 3; ++i)
            if (g3d.capture == kCapKeys[i]) ci = i;
        if (card_choice("mirror_cap", "帧流水线 (Mirror Capture)", "Frame pipelining (mirror capture)",
                        "让游戏在当前画面还在绘制时就准备好下一帧，画面更流畅，也能消除部分显卡上的闪烁。代价：多占用约 2–3.5 GB 显存。重启后生效。",
                        "Lets the game get the next frame ready while the current one is still being drawn, for smoother play. It also "
                        "removes flicker on some graphics cards. The cost: about 2-3.5 GB of extra video memory. Takes effect after a restart.",
                        &ci, kCapZh, kCapEn, 3, true)) {
            g3d.capture = kCapKeys[ci];
            mark(p);
        }
    }

    pane_end(live);
}

// ---- Tab 2: Audio -------------------------------------------------------------------------------------------------------------------
void tab_audio(const LiveStatus& live, Page& p, float bottom_h) {
    AudioSettings& a = p.edit.audio;
    if (!p.audio_loaded) load_audio_devices(p);

    pane_begin("tab_audio", bottom_h);

    card_group("音量控制", "Volume");
    int vol_pct = static_cast<int>(std::lround(a.volume * 100.0));
    if (card_slider_i("vol", "主音量", "Master volume",
                      "控制游戏整体输出音量（0% 静音 ~ 100% 满音量）。",
                      "Master audio output gain (0% to 100%).",
                      &vol_pct, 0, 100, 5, "%d%%")) {
        a.volume = std::clamp(vol_pct, 0, 100) / 100.0;
        mark(p);
    }
    if (card_toggle("mute_bg", "切出窗口时自动静音", "Mute when unfocused",
                    "当你 Alt+Tab 切换到桌面或其他软件时自动静音，切回游戏自动恢复。",
                    "Automatically mutes game audio when the window loses focus.", &a.mute_unfocused)) {
        mark(p);
    }

    card_group("输出设备", "Output Device");
    {
        std::vector<std::string> devs;
        devs.emplace_back(tr("系统默认设备", "System default"));
        int cur = 0;
        for (std::size_t i = 0; i < p.audio_devices.size(); ++i) {
            devs.push_back(p.audio_devices[i]);
            if (a.device == p.audio_devices[i]) cur = static_cast<int>(i) + 1;
        }
        if (card_choice_vec("adev", "音频输出设备", "Output device",
                            "选择播放游戏声音的扬声器或耳机设备。更改输出设备需重启游戏生效。",
                            "Selects the audio output device (takes effect on next launch).",
                            &cur, devs, true)) {
            a.device = cur == 0 ? "default" : p.audio_devices[static_cast<std::size_t>(cur - 1)];
            mark(p);
        }
    }
    {
        char cnt[48];
        std::snprintf(cnt, sizeof cnt, tr("共 %d 个设备", "%d devices"), static_cast<int>(p.audio_devices.size()));
        if (card_button("refresh_audio", "刷新音频设备列表", "Refresh audio devices",
                        "如果刚插入耳机或切换了声卡，点击此项重新扫描可用输出设备。",
                        "Rescans available Windows audio output devices.", cnt)) {
            load_audio_devices(p);
            set_notice(p, tr("音频设备列表已刷新", "Audio device list refreshed"), false);
        }
    }

    pane_end(live);
}

// ---- Tab 3: Controls ----------------------------------------------------------------------------------------------------------------
void tab_controls(UiHost& host, const LiveStatus& live, Page& p, float bottom_h) {
    (void)host;
    PadSettings& pad = p.edit.pad;

    pane_begin("tab_controls", bottom_h);

    card_group("手柄参数设置 (应用后实时生效)", "Gamepad Tuning (Live)");
    if (card_toggle("abxy_lbl", "按键按标识映射 (Xbox A = Switch A)", "Buttons by label (A=A)",
                    "开启：Xbox 手柄下键 A 对应 Switch A（确认）、右键 B 对应取消。关闭：按任天堂物理位置，右键对应 A（确认）、下键对应 B（取消）。",
                    "On: Xbox bottom A acts as Switch A. Off: Nintendo positional layout (east button = Switch A).",
                    &pad.label_abxy, false, true)) {
        mark(p);
    }
    if (card_slider_f("ls_dz", "左摇杆死区", "Left stick dead zone",
                      "过滤左摇杆（移动）中心轻微漂移，数值越大需要推得越远才开始响应。",
                      "Filters minor left-stick drift near centre.", &pad.stick_deadzone, 0.0, 0.50, 0.02, "%.2f", false, true)) {
        mark(p);
    }
    if (card_slider_f("rs_dz", "右摇杆死区", "Right stick dead zone",
                      "过滤右摇杆（旋转视角）中心轻微漂移。",
                      "Filters minor right-stick drift near centre.", &pad.right_deadzone, 0.0, 0.50, 0.02, "%.2f", false, true)) {
        mark(p);
    }
    if (card_slider_f("look_s", "右摇杆视角灵敏度", "Right-stick look sensitivity",
                      "控制手柄右摇杆旋转镜头的速度倍率（0.25x ~ 3.00x，实时生效）。",
                      "Multiplier for right-stick camera rotation speed (0.25x - 3.00x).", &pad.look_sens, 0.25, 3.00, 0.05, "%.2fx", false, true)) {
        mark(p);
    }
    if (card_toggle("pad_invy", "反转手柄垂直视角", "Invert right-stick Y",
                    "开启后右摇杆向上推会向下看（实时生效）。",
                    "Pushing right stick up looks down (applies live).", &pad.invert_y, false, true)) {
        mark(p);
    }
    if (card_toggle("rumble", "手柄震动反馈", "Controller rumble",
                    "开启或关闭游戏内对手柄发送的震动反馈（实时生效）。",
                    "Enables or disables gamepad vibration (applies live).", &pad.rumble, false, true)) {
        mark(p);
    }
    if (card_slider_f("rumble_s", "震动强度", "Rumble strength",
                      "调整手柄震动的强弱（0.00x 静音 ~ 1.00x 标准强度，实时生效）。",
                      "Scales gamepad vibration intensity (0.00x - 1.00x).", &pad.rumble_scale, 0.0, 1.0, 0.10, "%.2fx", false, true)) {
        mark(p);
    }

    ImGui::Spacing();
    ImGui::PushItemFlag(ImGuiItemFlags_NoNav, true);
    if (ImGui::CollapsingHeader(tr("实时手柄 / 键盘输入状态测试", "Live Switch Pad Monitor"), ImGuiTreeNodeFlags_DefaultOpen)) {
        for (int i = 0; i < kSwitchButtonCount; ++i) {
            const bool on = (live.out.buttons & hid::btn(kSwitchButtons[i].bit)) != 0;
            ImGui::PushID(i);
            ImGui::PushStyleColor(ImGuiCol_Button, on ? kPressed : kReleased);
            ImGui::Button(kSwitchButtons[i].name, ImVec2(px(58.0f), 0.0f));
            ImGui::PopStyleColor();
            ImGui::PopID();
            if (i % 8 != 7) ImGui::SameLine();
        }
        ImGui::Text("LS (%.2f, %.2f)   RS (%.2f, %.2f)", live.out.lx, live.out.ly, live.out.rx, live.out.ry);
    }
    ImGui::PopItemFlag();

    card_group("当前键位速查表 (实时映射)", "Active Controls Reference");
    card_button("kb_move", "角色移动 (左摇杆)", "Move (Left Stick)",
                "键盘 WASD 或方向键控制左摇杆移动；连接手柄后直接用左摇杆。",
                "Keyboard WASD or Arrow keys control Left Stick.", "WASD / 方向键");
    card_button("kb_cam", "旋转视角 (右摇杆)", "Camera (Right Stick)",
                "键盘 I / J / K / L 控制视角转动；连接手柄后直接用右摇杆。",
                "Keyboard I / J / K / L control Right Stick camera.", "I / J / K / L");
    card_button("kb_abxy", "确认 / 取消 / 功用键 (A B X Y)", "Face Buttons (A B X Y)",
                "空格或回车 = A（确认），退格或 Esc = B（取消），U = X（快传/菜单），O = Y。",
                "Space/Enter = A, Backspace/Esc = B, U = X, O = Y.", "Space / Back / U / O");
    card_button("kb_shld", "肩键与扳机 (L / R / ZL / ZR)", "Shoulders & Triggers",
                "Q = L，E = R，数字键 1 = ZL，数字键 2 = ZR。",
                "Q = L, E = R, 1 = ZL, 2 = ZR.", "Q / E / 1 / 2");
    card_button("kb_sys", "菜单 / 地图 / 摇杆下压", "PLUS / MINUS / L3 / R3",
                "Tab 或 + = PLUS（主菜单），- = MINUS，Shift = 左摇杆按下，Ctrl = 右摇杆按下；手柄同时按 - 与 + 可呼出本 F1 菜单。",
                "Tab/+ = PLUS, - = MINUS, Shift/Ctrl = L3/R3. Gamepad MINUS + PLUS toggles F1 menu.", "Tab / - / Shift / Ctrl");

    pane_end(live);
}

// ---- Tab 4: Overlay, Hotkeys & Language ---------------------------------------------------------------------------------------------
void tab_overlay(UiHost& host, const LiveStatus& live, Page& p, float bottom_h) {
    const FpsSettings fps = host.settings().fps;

    pane_begin("tab_overlay", bottom_h);

    card_group("帧率与性能监控 (实时生效)", "Performance Overlay (Live)");
    bool show = fps.show;
    if (card_toggle("fps_show", "显示帧率监控", "Show FPS counter",
                    "在屏幕角落实时显示当前帧率，也可随时按 F10 开关。",
                    "Shows a live frame rate counter in the corner (hotkey F10).", &show, false, true)) {
        FpsSettings f = fps;
        f.show = show;
        set_fps_live(host, f);
    }

    int corner = static_cast<int>(fps.corner);
    if (card_choice("fps_corner", "监控显示位置", "Overlay corner",
                    "选择帧率监控卡片停靠在屏幕的哪一个角落。",
                    "Selects which corner displays the FPS counter.",
                    &corner, kCornerZh, kCornerEn, kCornerCount, false, true)) {
        FpsSettings f = fps;
        f.corner = static_cast<Corner>(corner);
        set_fps_live(host, f);
    }

    int detail = std::clamp(fps.detail, 0, kFpsDetailCount - 1);
    if (card_choice("fps_detail", "监控信息详细度", "Counter detail",
                    "可选仅显示 FPS、简洁统计，或开启「详细性能监控面板」实时查看 GPU/显存/CPU/内存、帧时间曲线、渲染管线耗时与当前分辨率/超分状态。",
                    "Choose compact FPS-only counter or the full Detailed Performance HUD (GPU/VRAM/CPU/RAM, frame-time graph, pipeline timings, resolution & scaling).",
                    &detail, kFpsDetailZh, kFpsDetailEn, kFpsDetailCount, false, true)) {
        FpsSettings f = fps;
        f.detail = detail;
        set_fps_live(host, f);
    }

    bool in_shots = fps.in_screenshots;
    if (card_toggle("fps_shots", "截图时包含帧率监控", "Include counter in screenshots",
                    "关闭（推荐）：按 F12 截图时会保存纯净无遮挡的游戏画面。",
                    "Off (recommended) keeps F12 screenshots clean without the FPS counter.", &in_shots, false, true)) {
        FpsSettings f = fps;
        f.in_screenshots = in_shots;
        set_fps_live(host, f);
    }

    {
        const std::string key = input_name(fps.key);
        const char* right = p.fps_capture ? tr("请按键盘按键...", "Press a key...") : (key.empty() ? "F10" : key.c_str());
        if (card_button("fps_key", "更改帧率监控快捷键", "Change FPS hotkey",
                        "点击后按任意键盘按键即可替换默认的 F10 帧率开关快捷键，按 Esc 取消。",
                        "Click and press any keyboard key to rebind the FPS overlay toggle.", right)) {
            stop_rebind(host, p);
            p.fps_capture = true;
            host.begin_capture();
        }
    }

    card_group("菜单外观与语言", "Menu & Language");
    {
        static const char* const kLangs[] = {"简体中文", "English"};
        int lang = g_zh ? 0 : 1;
        if (card_choice("menu_lang", "菜单界面语言", "Menu language",
                        "在简体中文与英文之间实时切换当前 F1 设置菜单的显示语言，并自动保存到 controls.ini。",
                        "Switches the F1 settings menu between Simplified Chinese and English (saved automatically).",
                        &lang, kLangs, kLangs, 2, false, true)) {
            g_zh = (lang == 0);
            FpsSettings f = fps;
            f.menu_lang = g_zh ? "zh" : "en";
            set_fps_live(host, f);
        }
    }

    card_group("常用快捷键速查", "Hotkeys Reference");
    card_button("hk_f1", "打开 / 关闭系统设置菜单", "Toggle settings menu",
                "随时唤出或隐藏本设置菜单；菜单打开期间自动屏蔽游戏内按键输入，防止误操作。手柄按 - + + 也可呼出。",
                "Opens or closes this menu while blocking game input. Gamepad: Minus + Plus.", "F1 / Esc");
    card_button("hk_f10", "开关帧率性能监控", "Toggle FPS counter",
                "随时在右上角显示或隐藏实时帧率与帧时间监控。",
                "Toggles the live corner FPS overlay.", "F10");
    card_button("hk_f11", "切换全屏 / 窗口模式", "Toggle fullscreen",
                "在无边框全屏与窗口模式之间瞬间切换。",
                "Instantly toggles borderless fullscreen and windowed mode.", "F11 / Alt+Enter");
    card_button("hk_f12", "保存无损 PNG 截图", "Save PNG screenshot",
                "将当前原生高清画面保存为无损 PNG 到 xc2/build/boot/shots_manual/ 目录。",
                "Saves a lossless PNG screenshot into shots_manual/.", "F12");

    pane_end(live);
}

// ---- Tab 5: Character (Avatar vs. Party Female Bust & Glutes) ------------------------------------------------------------------------
void draw_body_scale_card(Page& p, const char* id, const char* lzh, const char* len, const char* dzh, const char* den,
                          int min_v, int max_v, bool disabled, int* field, void (*apply_fn)(int)) {
    const int cur = std::clamp(*field, min_v, max_v);
    char vbuf[64];
    if (disabled) {
        std::snprintf(vbuf, sizeof vbuf, "%s", tr("不可用 (男性主角)", "Disabled (Male)"));
    } else if (cur == 100) {
        std::snprintf(vbuf, sizeof vbuf, "%d%% (%s)", cur, tr("默认", "Default"));
    } else {
        std::snprintf(vbuf, sizeof vbuf, "%d%%", cur);
    }
    const float span = static_cast<float>(std::max(1, max_v - min_v));
    const float prog = disabled ? -1.0f : static_cast<float>(cur - min_v) / span;
    if (!disabled) {
        const ImVec2 fp = ImGui::GetCursorScreenPos();
        const float fw = ImGui::GetContentRegionAvail().x;
        const float fh = ImGui::GetFontSize() * 2.55f;
        ImDrawList* dl = ImGui::GetWindowDrawList();
        dl->AddRectFilled(ImVec2(fp.x - 2.0f, fp.y - 2.0f), ImVec2(fp.x + fw + 2.0f, fp.y + fh + 2.0f),
                          IM_COL32(20, 212, 168, 32), px(12.0f));
        dl->AddRect(ImVec2(fp.x - 1.0f, fp.y - 1.0f), ImVec2(fp.x + fw + 1.0f, fp.y + fh + 1.0f),
                    IM_COL32(28, 232, 181, 130), px(11.0f), 0, 1.2f);
    }
    const int s = draw_card_raw(id, tr(lzh, len), vbuf, tr(dzh, den), !disabled, false, true, !disabled, disabled, prog);
    if (!disabled && (s == -1 || s == 1 || s == 2)) {
        const int step = g_pane.held ? 10 : 5;
        int nv = cur + (s == -1 ? -step : step);
        if (s == 2 && nv > max_v) nv = min_v;
        nv = std::clamp(nv, min_v, max_v);
        if (nv != cur) {
            *field = nv;
            apply_fn(nv);
            mark(p);
        }
    }
}

void tab_character(const LiveStatus& live, Page& p, float bottom_h) {
    pane_begin("tab_character", bottom_h);
    const bool is_male = (avatar_gender() == 0);

    card_group("女性主角 (Avatar)", "Female Avatar (Cross)");
    draw_body_scale_card(
        p, "avatar_bust",
        "女性主角胸部尺寸", "Avatar Bust Size",
        "单独调节女性主角 (Cross) 的胸部比例（70% ~ 140%，默认 100%）。实时生效；若当前为男性主角则自动禁用。",
        "Adjusts bust scale exclusively for your female Avatar (Cross) from 70% to 140% (100% default). Applies live; auto-disabled for male avatars.",
        70, 140, is_male, &p.edit.fastboot.avatar_bust, set_avatar_bust_pct);
    draw_body_scale_card(
        p, "avatar_glutes",
        "女性主角臀部尺寸", "Avatar Glutes Size",
        "单独调节女性主角 (Cross) 的臀部饱满度（85% ~ 135%，默认 100%，不拉伸腿部比例）。实时生效；若当前为男性主角则自动禁用。",
        "Adjusts glutes & hip fullness exclusively for your female Avatar (Cross) from 85% to 135% (100% default) without distorting legs. Applies live.",
        85, 135, is_male, &p.edit.fastboot.avatar_glutes, set_avatar_glutes_pct);

    card_group("其他女性角色 (队伍/NPC)", "Other Female Characters (Party)");
    draw_body_scale_card(
        p, "party_bust",
        "队伍女性胸部尺寸", "Party Female Bust Size",
        "独立调节艾尔玛、琳等其余女性队友与女性角色的胸部比例（70% ~ 140%，默认 100%），不影响主角设置。",
        "Adjusts bust scale independently for other female characters & party members (Elma, Lin, etc.) from 70% to 140% (100% default).",
        70, 140, false, &p.edit.fastboot.party_bust, set_party_bust_pct);
    draw_body_scale_card(
        p, "party_glutes",
        "队伍女性臀部尺寸", "Party Female Glutes Size",
        "独立调节其余女性队友与女性角色的臀部饱满度（85% ~ 135%，默认 100%，不影响腿部比例），与主角设置完全分离。",
        "Adjusts glutes & hip fullness independently for other female characters & party members from 85% to 135% (100% default).",
        85, 135, false, &p.edit.fastboot.party_glutes, set_party_glutes_pct);

    pane_end(live);
}

// ---- Pill Category Tab Bar (matches mockup: full-width glass pill track + glowing emerald active pill + vector icons) --------------
void draw_category_tabs(Page& p) {
    struct TabDef {
        const char* zh;
        const char* en;
        UiIcon icon;
    };
    static const TabDef kTabs[] = {
        {"显示", "Display", UiIcon::Monitor},
        {"画质", "Graphics", UiIcon::Picture},
        {"音频", "Audio", UiIcon::Audio},
        {"控制", "Controls", UiIcon::Gamepad},
        {"界面", "Overlay", UiIcon::Layers},
        {"角色", "Character", UiIcon::Person},
    };
    constexpr int kTabCount = static_cast<int>(sizeof kTabs / sizeof kTabs[0]);

    const float total_w = ImGui::GetContentRegionAvail().x;
    const float btn_w = total_w / static_cast<float>(kTabCount);
    const float btn_h = px(42.0f);
    const float rad = btn_h * 0.5f;
    const ImVec2 bar_pos = ImGui::GetCursorScreenPos();
    ImDrawList* dl = ImGui::GetWindowDrawList();

    // Outer translucent pill track
    dl->AddRectFilled(bar_pos, ImVec2(bar_pos.x + total_w, bar_pos.y + btn_h), IM_COL32(36, 40, 39, 195), rad);
    dl->AddRect(bar_pos, ImVec2(bar_pos.x + total_w, bar_pos.y + btn_h), IM_COL32(255, 255, 255, 28), rad, 0, 1.0f);

    const float icon_sz = ImGui::GetFontSize() * 0.92f;
    const float icon_gap = px(8.0f);

    for (int i = 0; i < kTabCount; ++i) {
        if (i > 0) ImGui::SameLine(0.0f, 0.0f);
        const bool sel = (p.active_tab == i);
        const ImVec2 pos = ImGui::GetCursorScreenPos();
        ImGui::PushID(i);
        const bool clicked = ImGui::InvisibleButton("##cat_tab", ImVec2(btn_w, btn_h));
        const bool hov = ImGui::IsItemHovered();
        const bool foc = ImGui::IsItemFocused();
        ImGui::PopID();
        if (clicked) {
            p.active_tab = i;
            g_pane.shown.valid = false;
            g_pane.focus_first = true;
        }
        if (sel) {
            // Soft outer emerald glow + rich glowing emerald pill
            dl->AddRectFilled(ImVec2(pos.x - 2.0f, pos.y - 2.0f), ImVec2(pos.x + btn_w + 2.0f, pos.y + btn_h + 2.0f),
                              IM_COL32(16, 210, 165, 55), rad + 2.0f);
            dl->AddRectFilled(pos, ImVec2(pos.x + btn_w, pos.y + btn_h), IM_COL32(16, 148, 122, 245), rad);
            dl->AddRectFilled(ImVec2(pos.x + px(10.0f), pos.y + btn_h * 0.55f),
                              ImVec2(pos.x + btn_w - px(10.0f), pos.y + btn_h - px(2.0f)),
                              IM_COL32(42, 238, 192, 65), rad * 0.6f);
            dl->AddRect(pos, ImVec2(pos.x + btn_w, pos.y + btn_h), IM_COL32(62, 248, 204, 215), rad, 0, 1.5f);
        } else if (hov || foc) {
            dl->AddRectFilled(ImVec2(pos.x + 2.0f, pos.y + 2.0f), ImVec2(pos.x + btn_w - 2.0f, pos.y + btn_h - 2.0f),
                              IM_COL32(255, 255, 255, 22), rad - 2.0f);
        }
        const char* lbl = tr(kTabs[i].zh, kTabs[i].en);
        const ImVec2 ts = ImGui::CalcTextSize(lbl);
        const float cw = icon_sz + icon_gap + ts.x;
        const float sx = pos.x + (btn_w - cw) * 0.5f;
        const ImU32 fg = sel ? kColWhite : (hov || foc) ? kColWhite : IM_COL32(204, 210, 208, 230);
        draw_ui_icon(dl, kTabs[i].icon, ImVec2(sx + icon_sz * 0.5f, pos.y + btn_h * 0.5f), icon_sz, fg);
        dl->AddText(ImVec2(sx + icon_sz + icon_gap, pos.y + (btn_h - ts.y) * 0.5f), fg, lbl);
    }

    // L1 / R1 gamepad shoulder buttons switch tabs cleanly
    if (ImGui::IsKeyPressed(ImGuiKey_GamepadL1, false)) {
        p.active_tab = (p.active_tab + kTabCount - 1) % kTabCount;
        g_pane.shown.valid = false;
        g_pane.focus_first = true;
    }
    if (ImGui::IsKeyPressed(ImGuiKey_GamepadR1, false)) {
        p.active_tab = (p.active_tab + 1) % kTabCount;
        g_pane.shown.valid = false;
        g_pane.focus_first = true;
    }
}

}  // namespace

void draw_settings_page(UiHost& host) {
    static Page page;
    Page& p = page;
    static int last_frame = -2;
    const int frame = ImGui::GetFrameCount();
    if (frame != last_frame + 1) g_pane.focus_first = true;
    last_frame = frame;
    if (!p.loaded) {
        p.edit = host.settings();
        p.edit.fps = host.settings().fps;
        g_zh = (p.edit.fps.menu_lang != "en");
        refresh_out_text(p);
        p.loaded = true;
    }
    poll_capture(host, p);
    const LiveStatus live = host.status();

    draw_category_tabs(p);
    ImGui::Dummy(ImVec2(0.0f, px(6.0f)));

    const float bottom_h = px(56.0f);
    switch (p.active_tab) {
        case 0: tab_display(live, p, bottom_h); break;
        case 1: tab_graphics(live, p, bottom_h); break;
        case 2: tab_audio(live, p, bottom_h); break;
        case 3: tab_controls(host, live, p, bottom_h); break;
        case 4: tab_overlay(host, live, p, bottom_h); break;
        default: tab_character(live, p, bottom_h); break;
    }

    // Pinned bottom action bar (pill buttons matching mockup)
    ImGui::Dummy(ImVec2(0.0f, px(8.0f)));

    ImGuiID apply_id = 0;
    bool apply_foc = false, revert_foc = false, defaults_foc = false;
    const float foot_h = px(36.0f);
    if (draw_pill_button("##apply_btn", tr("应用并保存", "Apply & Save"), UiIcon::Check, ImVec2(px(148.0f), foot_h),
                         true, false, &apply_id, &apply_foc) ||
        (!host.capturing() && !ImGui::IsPopupOpen("", ImGuiPopupFlags_AnyPopup) && ImGui::IsKeyPressed(ImGuiKey_GamepadR2, false)))
        apply_now(host, p);

    ImGui::SameLine(0.0f, px(12.0f));
    if (draw_pill_button("##revert_btn", tr("放弃修改", "Revert"), UiIcon::Revert, ImVec2(px(114.0f), foot_h),
                         false, false, nullptr, &revert_foc))
        revert_to_saved(host, p);
    ImGui::SameLine(0.0f, px(12.0f));
    if (draw_pill_button("##defaults_btn", tr("恢复默认", "Defaults"), UiIcon::Revert, ImVec2(px(118.0f), foot_h),
                         false, false, nullptr, &defaults_foc))
        load_factory(host, p);
    bool ftr_foc = apply_foc || revert_foc || defaults_foc;
    if (g_pane.focus_footer && !ImGui::IsPopupOpen("", ImGuiPopupFlags_AnyPopup)) {
        focus_widget(apply_id, ImGui::GetCurrentWindow());
        g_pane.focus_footer = false;
        g_pane.rows_focused = false;
        ftr_foc = true;
    }
    g_pane.footer_focused = ftr_foc;
    if (ftr_foc && !host.capturing() && !ImGui::IsPopupOpen("", ImGuiPopupFlags_AnyPopup) && any_dir_pressed(true)) {
        g_pane.focus_last = true;
        ImGui::NavMoveRequestCancel();
    }

    ImGui::SameLine(0.0f, px(18.0f));
    ImGui::SetCursorPosY(ImGui::GetCursorPosY() + (foot_h - ImGui::GetFontSize()) * 0.5f);
    if (host.capturing()) {
        ImGui::TextColored(kGold, "%s", tr("请按下要绑定的按键，按 Esc 取消...", "Press a key to bind, Esc to cancel..."));
    } else if (p.dirty) {
        ImGui::TextColored(kOrange, "%s", tr("● 有未保存的修改 (按 ZR 应用并保存)", "● Unsaved changes (ZR to apply)"));
    } else if (!p.notice.empty()) {
        ImGui::TextColored(p.notice_warn ? kOrange : kEmerald, "%s", p.notice.c_str());
    } else {
        ImGui::TextColored(kDimText, "%s", tr("提示：方向键选条，左右调节，L/R 换页，ZR 应用保存", "Tip: D-pad select, Left/Right adjust, L/R tabs, ZR apply"));
    }
}

void draw_settings_menu(UiHost& host, gfx::Overlay& ov) {
    static bool lang_init = false;
    if (!lang_init) {
        lang_init = true;
        g_zh = (host.settings().fps.menu_lang != "en");
    }
    static int last_frame = -2;
    const int frame = ImGui::GetFrameCount();
    const bool opened = frame != last_frame + 1;
    last_frame = frame;
    if (opened) {
        g_pane.rows_focused = false;
        g_pane.focus_header = false;
        g_pane.focus_footer = false;
        g_pane.header_focused = false;
        g_pane.footer_focused = false;
        g_pane.prev_first_card_id = 0;
        g_pane.prev_last_card_id = 0;
    } else if (g_pane.rows_focused && !g_pane.focus_header && !g_pane.header_focused && !g_pane.footer_focused &&
               !ImGui::IsPopupOpen("", ImGuiPopupFlags_AnyPopup)) {
        // Keep Left/Right/Stick-X adjusting left-pane option cards instead of triggering horizontal ImGui nav moves.
        lock_rows_step_keys(g_pane.rows_step_owner);
        if (ImGuiContext* ctx = ImGui::GetCurrentContext()) {
            if (ctx->NavMoveDir == ImGuiDir_Left || ctx->NavMoveDir == ImGuiDir_Right) ImGui::NavMoveRequestCancel();
        }
    }
    if (!opened && !host.capturing() && !ImGui::IsAnyItemActive() && !ImGui::IsPopupOpen("", ImGuiPopupFlags_AnyPopup) &&
        (ImGui::IsKeyPressed(ImGuiKey_Escape, false) || ImGui::IsKeyPressed(ImGuiKey_GamepadFaceRight, false))) {
        ov.request_hide();
    }

    const ImVec2 disp = ImGui::GetIO().DisplaySize;
    if (extras::hdr_pattern().kind == extras::HdrPattern::None)   // a test pattern is shown undimmed
        ImGui::GetBackgroundDrawList()->AddRectFilled(ImVec2(0.0f, 0.0f), disp, IM_COL32(12, 11, 10, 175));

    const float em = ImGui::GetFontSize();
    const float w = std::min(disp.x - 2.5f * em, std::max(54.0f * em, disp.x * 0.74f));
    const float h = std::min(disp.y - 2.5f * em, std::max(34.0f * em, disp.y * 0.82f));
    ImGui::SetNextWindowPos(ImVec2(disp.x * 0.5f, disp.y * 0.5f), ImGuiCond_Always, ImVec2(0.5f, 0.5f));
    ImGui::SetNextWindowSize(ImVec2(w, h), ImGuiCond_Always);
    if (opened) ImGui::SetNextWindowFocus();

    constexpr ImGuiWindowFlags kFlags = ImGuiWindowFlags_NoTitleBar | ImGuiWindowFlags_NoCollapse |
                                        ImGuiWindowFlags_NoResize | ImGuiWindowFlags_NoMove |
                                        ImGuiWindowFlags_NoScrollbar | ImGuiWindowFlags_NoScrollWithMouse;
    if (ImGui::Begin("##xc2_settings_modal", nullptr, kFlags)) {
        ImDrawList* dl = ImGui::GetWindowDrawList();
        const ImVec2 win_pos = ImGui::GetWindowPos();
        const ImVec2 win_sz = ImGui::GetWindowSize();
        const float win_rad = ImGui::GetStyle().WindowRounding;

        // Custom dark taupe + glowing emerald streak background image (assets/menu_bg.png)
        if (void* bg_tex = ov.bg_texture_id()) {
            dl->AddImageRounded(reinterpret_cast<ImTextureID>(bg_tex), win_pos,
                                ImVec2(win_pos.x + win_sz.x, win_pos.y + win_sz.y),
                                ImVec2(0.0f, 0.0f), ImVec2(1.0f, 1.0f), IM_COL32(255, 255, 255, 245), win_rad);
            dl->AddRectFilled(win_pos, ImVec2(win_pos.x + win_sz.x, win_pos.y + win_sz.y),
                              IM_COL32(14, 18, 17, 72), win_rad);
        }

        g_pane.logo_tex = ov.logo_texture_id();

        // Header bar: clean two-line title on left (no small logo), pill action buttons on right.
        const float hdr_h = px(48.0f);
        const ImVec2 hdr_start = ImGui::GetCursorScreenPos();
        const float right_x = ImGui::GetWindowContentRegionMax().x;
        const float title_x = hdr_start.x;

        // Title + glowing emerald subtitle vertically centered in header bar
        const char* main_title = tr("异度神剑 X", "Xenoblade Chronicles X");
        const char* sub_title = tr("Switch 2 Edition", "Switch 2 Edition");
        ImFont* font = ImGui::GetFont();
        const float title_fs = em * 1.28f;
        const float sub_fs = em * 0.88f;
        const float block_h = title_fs + px(3.0f) + sub_fs;
        const float ty0 = hdr_start.y + (hdr_h - block_h) * 0.5f;
        dl->AddText(font, title_fs, ImVec2(title_x, ty0), kColWhite, main_title);
        dl->AddText(font, sub_fs, ImVec2(title_x, ty0 + title_fs + px(3.0f)), kColGold, sub_title);

        const float btn_h = px(34.0f);
        const float btn_y = hdr_start.y + (hdr_h - btn_h) * 0.5f;
        const float quit_w = px(118.0f);
        const float lang_w = px(74.0f);
        const float close_w = px(124.0f);
        const float btns_x = std::max(title_x + px(240.0f), win_pos.x + right_x - close_w - lang_w - quit_w - px(20.0f));
        ImGui::SetCursorScreenPos(ImVec2(btns_x, btn_y));

        ImGuiID quit_id = 0;
        bool quit_foc = false, lang_foc = false, close_foc = false;
        if (draw_pill_button("##quit_btn", tr("退出游戏", "Quit Game"), UiIcon::Power, ImVec2(quit_w, btn_h),
                             false, true, &quit_id, &quit_foc))
            ImGui::OpenPopup("##quit_confirm");
        if (ImGui::BeginPopupModal("##quit_confirm", nullptr, ImGuiWindowFlags_AlwaysAutoResize | ImGuiWindowFlags_NoTitleBar)) {
            ImGui::TextUnformatted(tr("退出游戏？上次存档之后的进度将会丢失。", "Quit the game? Progress since your last save is lost."));
            ImGui::Dummy(ImVec2(0.0f, px(8.0f)));
            ImGui::PushStyleColor(ImGuiCol_Button, ImVec4(0.52f, 0.16f, 0.18f, 1.0f));
            ImGui::PushStyleColor(ImGuiCol_ButtonHovered, ImVec4(0.66f, 0.22f, 0.24f, 1.0f));
            if (ImGui::Button(tr("退出", "Quit"), ImVec2(px(108.0f), px(34.0f)))) {
                ImGui::CloseCurrentPopup();
                host.request_exit();
            }
            ImGui::PopStyleColor(2);
            ImGui::SameLine();
            const ImVec2 wp = ImGui::GetWindowPos(), ws = ImGui::GetWindowSize(), cp = ImGui::GetIO().MouseClickedPos[ImGuiMouseButton_Left];
            const bool outside = !ImGui::IsWindowAppearing() && ImGui::IsMouseClicked(ImGuiMouseButton_Left) &&
                                 (cp.x < wp.x || cp.y < wp.y || cp.x >= wp.x + ws.x || cp.y >= wp.y + ws.y);
            if (ImGui::Button(tr("取消", "Cancel"), ImVec2(px(108.0f), px(34.0f))) || ImGui::IsKeyPressed(ImGuiKey_Escape) || outside)
                ImGui::CloseCurrentPopup();
            ImGui::EndPopup();
        }
        ImGui::SameLine(0.0f, px(10.0f));
        if (draw_pill_button("##lang_btn", g_zh ? "中文" : "EN", UiIcon::Globe, ImVec2(lang_w, btn_h),
                             false, false, nullptr, &lang_foc)) {
            g_zh = !g_zh;
            FpsSettings f = host.settings().fps;
            f.menu_lang = g_zh ? "zh" : "en";
            set_fps_live(host, f);
        }
        ImGui::SameLine(0.0f, px(10.0f));
        if (draw_pill_button("##close_btn", tr("关闭 (ESC)", "Close (ESC)"), UiIcon::Close, ImVec2(close_w, btn_h),
                             false, false, nullptr, &close_foc))
            ov.request_hide();

        // Advance cursor cleanly below header directly into pill category tabs
        ImGui::SetCursorScreenPos(ImVec2(hdr_start.x, hdr_start.y + hdr_h + px(14.0f)));
        bool hdr_foc = quit_foc || lang_foc || close_foc;
        if (g_pane.focus_header && !ImGui::IsPopupOpen("", ImGuiPopupFlags_AnyPopup)) {
            focus_widget(quit_id, ImGui::GetCurrentWindow());
            g_pane.focus_header = false;
            g_pane.rows_focused = false;
            hdr_foc = true;
        }
        g_pane.header_focused = hdr_foc;
        if (hdr_foc && !host.capturing() && !ImGui::IsPopupOpen("", ImGuiPopupFlags_AnyPopup) && any_dir_pressed(false)) {
            g_pane.focus_first = true;
            ImGui::NavMoveRequestCancel();
        }

        draw_settings_page(host);
    }
    ImGui::End();
}

}  // namespace nxrt::play
