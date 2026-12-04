// SPDX-License-Identifier: GPL-3.0-or-later
// Native Linux SDL3 AudioSink (PipeWire / PulseAudio / ALSA) for audout & audren.
#ifndef _WIN32
#include <SDL3/SDL.h>

#include <algorithm>
#include <atomic>
#include <cstdint>
#include <memory>
#include <mutex>

#include "nxrt/audio_sink.h"
#include "nxrt/log.h"

namespace nxrt::audio {

using LinuxSinkFactory = std::shared_ptr<AudioSink> (*)();
void register_linux_audio_sink(LinuxSinkFactory fn);

namespace {

constexpr const char* kTag = "audio.sdl";

class SdlAudioSink final : public AudioSink {
public:
    ~SdlAudioSink() override { close(); }

    bool open(uint32_t sample_rate, uint32_t channels) override {
        std::lock_guard<std::mutex> lk(mu_);
        close_locked();
        if (!sample_rate || !channels) return false;
        if (!SDL_WasInit(SDL_INIT_AUDIO)) {
            SDL_SetHint(SDL_HINT_NO_SIGNAL_HANDLERS, "1");
            if (!SDL_InitSubSystem(SDL_INIT_AUDIO)) {
                NXLOG_W(kTag, "SDL_InitSubSystem(AUDIO) failed: %s", SDL_GetError());
                return false;
            }
        }
        SDL_AudioSpec spec{};
        spec.format = SDL_AUDIO_S16;
        spec.channels = static_cast<int>(channels);
        spec.freq = static_cast<int>(sample_rate);
        stream_ = SDL_OpenAudioDeviceStream(SDL_AUDIO_DEVICE_DEFAULT_PLAYBACK, &spec, nullptr, nullptr);
        if (!stream_) {
            NXLOG_W(kTag, "SDL_OpenAudioDeviceStream(%u Hz, %u ch) failed: %s", sample_rate, channels, SDL_GetError());
            return false;
        }
        rate_ = sample_rate;
        channels_ = channels;
        started_ = false;
        SDL_SetAudioStreamGain(stream_, effective_volume());
        SDL_ResumeAudioStreamDevice(stream_);
        return true;
    }

    void close() override {
        std::lock_guard<std::mutex> lk(mu_);
        close_locked();
    }

    uint32_t write(const int16_t* pcm, uint32_t frames) override {
        if (!pcm || !frames) return 0;
        std::lock_guard<std::mutex> lk(mu_);
        if (!stream_ || !channels_) return 0;
        frames_written_.fetch_add(frames, std::memory_order_relaxed);
        SDL_SetAudioStreamGain(stream_, effective_volume());
        const uint32_t q_before = queued_frames_locked();
        if (started_ && q_before == 0) underruns_.fetch_add(1, std::memory_order_relaxed);
        // Cap host queue at ~250 ms so latency never runs away if guest submits bursts.
        const uint32_t max_q = std::max<uint32_t>(rate_ / 4, 4096u);
        if (q_before >= max_q) {
            frames_dropped_.fetch_add(frames, std::memory_order_relaxed);
            return 0;
        }
        const uint32_t take = std::min(frames, max_q - q_before);
        const int bytes = static_cast<int>(take * channels_ * sizeof(int16_t));
        if (!SDL_PutAudioStreamData(stream_, pcm, bytes)) {
            frames_dropped_.fetch_add(frames, std::memory_order_relaxed);
            return 0;
        }
        started_ = true;
        frames_accepted_.fetch_add(take, std::memory_order_relaxed);
        if (take < frames) frames_dropped_.fetch_add(frames - take, std::memory_order_relaxed);
        const uint32_t q_after = q_before + take;
        update_bounds(q_after);
        return take;
    }

    uint32_t queued_frames() override {
        std::lock_guard<std::mutex> lk(mu_);
        return queued_frames_locked();
    }

    bool has_device_clock() const override { return true; }
    const char* name() const override { return "sdl3"; }

    SinkStats stats() override {
        SinkStats s;
        s.frames_written = frames_written_.load(std::memory_order_relaxed);
        s.frames_accepted = frames_accepted_.load(std::memory_order_relaxed);
        s.frames_dropped = frames_dropped_.load(std::memory_order_relaxed);
        s.underruns = underruns_.load(std::memory_order_relaxed);
        s.queued_peak_frames = queue_peak_.load(std::memory_order_relaxed);
        const uint32_t low = queue_low_.load(std::memory_order_relaxed);
        s.queued_low_frames = low == 0xffffffffu ? 0 : low;
        s.sample_rate = rate_;
        return s;
    }

private:
    void close_locked() {
        if (stream_) {
            SDL_DestroyAudioStream(stream_);
            stream_ = nullptr;
        }
        started_ = false;
    }

    uint32_t queued_frames_locked() const {
        if (!stream_ || !channels_) return 0;
        const int bytes = SDL_GetAudioStreamQueued(stream_);
        if (bytes <= 0) return 0;
        return static_cast<uint32_t>(bytes) / (channels_ * sizeof(int16_t));
    }

    void update_bounds(uint32_t q) {
        uint32_t p = queue_peak_.load(std::memory_order_relaxed);
        while (q > p && !queue_peak_.compare_exchange_weak(p, q, std::memory_order_relaxed)) {}
        uint32_t l = queue_low_.load(std::memory_order_relaxed);
        while (q < l && !queue_low_.compare_exchange_weak(l, q, std::memory_order_relaxed)) {}
    }

    std::mutex mu_;
    SDL_AudioStream* stream_ = nullptr;
    uint32_t rate_ = 0;
    uint32_t channels_ = 0;
    bool started_ = false;
    std::atomic<uint64_t> frames_written_{0};
    std::atomic<uint64_t> frames_accepted_{0};
    std::atomic<uint64_t> frames_dropped_{0};
    std::atomic<uint64_t> underruns_{0};
    std::atomic<uint32_t> queue_peak_{0};
    std::atomic<uint32_t> queue_low_{0xffffffffu};
};

std::shared_ptr<AudioSink> make_sdl_audio_sink() {
    return std::make_shared<SdlAudioSink>();
}

}  // namespace

void ensure_sdl_audio_sink_registered() {
    register_linux_audio_sink(&make_sdl_audio_sink);
}

}  // namespace nxrt::audio
#endif
