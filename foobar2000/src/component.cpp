#define NOMINMAX
#include <windows.h>

#include <SDK/foobar2000.h>

#include <array>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <thread>

namespace sweet_fades {

enum class event_kind : std::uint8_t {
    playback_starting,
    track_changed,
    playback_stopped,
    seek,
    pause_changed,
};

struct playback_event {
    event_kind kind;
    double position_seconds = 0.0;
};

// Single-producer/single-consumer ring. foobar2000 playback notifications are
// delivered serially; the worker is the sole consumer. No allocation, mutex,
// filesystem access, or waiting occurs in the callback path.
class event_worker {
public:
    void start() noexcept {
        if (running_.exchange(true, std::memory_order_acq_rel)) return;
        stopping_.store(false, std::memory_order_release);
        try {
            thread_ = std::thread([this] { run(); });
            log("Sweet Fades: background observer started");
        } catch (...) {
            running_.store(false, std::memory_order_release);
            log("Sweet Fades: could not start background observer");
        }
    }

    void stop() noexcept {
        if (!running_.exchange(false, std::memory_order_acq_rel)) return;
        stopping_.store(true, std::memory_order_release);
        head_.notify_all();
        if (thread_.joinable()) thread_.join();
        tail_.store(head_.load(std::memory_order_acquire), std::memory_order_release);
        log("Sweet Fades: background observer stopped");
    }

    void enqueue(playback_event event) noexcept {
        if (!running_.load(std::memory_order_acquire) ||
            stopping_.load(std::memory_order_acquire)) return;

        const auto head = head_.load(std::memory_order_relaxed);
        const auto next = increment(head);
        if (next == tail_.load(std::memory_order_acquire)) {
            // Queue full: drop the newest diagnostic event; never block playback.
            return;
        }

        events_[head] = event;
        head_.store(next, std::memory_order_release);
        head_.notify_one();
    }

private:
    static constexpr std::size_t capacity = 64;

    static std::size_t increment(std::size_t value) noexcept {
        return (value + 1) % capacity;
    }

    static void log(const char* message) noexcept {
        OutputDebugStringA(message);
        OutputDebugStringA("\n");
    }

    void run() noexcept {
        for (;;) {
            const auto tail = tail_.load(std::memory_order_relaxed);
            const auto head = head_.load(std::memory_order_acquire);

            if (tail == head) {
                if (stopping_.load(std::memory_order_acquire)) break;
                head_.wait(head, std::memory_order_acquire);
                continue;
            }

            const auto event = events_[tail];
            tail_.store(increment(tail), std::memory_order_release);

            switch (event.kind) {
            case event_kind::playback_starting: log("Sweet Fades: playback starting"); break;
            case event_kind::track_changed: log("Sweet Fades: track changed"); break;
            case event_kind::playback_stopped: log("Sweet Fades: playback stopped"); break;
            case event_kind::seek: log("Sweet Fades: seek"); break;
            case event_kind::pause_changed: log("Sweet Fades: pause state changed"); break;
            }
        }
    }

    std::array<playback_event, capacity> events_{};
    std::atomic<std::size_t> head_{0};
    std::atomic<std::size_t> tail_{0};
    std::atomic<bool> running_{false};
    std::atomic<bool> stopping_{false};
    std::thread thread_;
};

event_worker g_worker;

class lifecycle final : public service_impl_t<initquit> {
public:
    void on_init() override { g_worker.start(); }
    void on_quit() override { g_worker.stop(); }
};

class playback_observer final : public service_impl_t<play_callback_static> {
public:
    void on_playback_starting(playback_control::t_track_command, bool) override {
        g_worker.enqueue({event_kind::playback_starting});
    }
    void on_playback_new_track(metadb_handle_ptr) override {
        g_worker.enqueue({event_kind::track_changed});
    }
    void on_playback_stop(playback_control::t_stop_reason) override {
        g_worker.enqueue({event_kind::playback_stopped});
    }
    void on_playback_seek(double seconds) override {
        g_worker.enqueue({event_kind::seek, seconds});
    }
    void on_playback_pause(bool) override {
        g_worker.enqueue({event_kind::pause_changed});
    }
    void on_playback_edited(metadb_handle_ptr) override {}
    void on_playback_dynamic_info(const file_info&) override {}
    void on_playback_dynamic_info_track(const file_info&) override {}
    void on_playback_time(double) override {}
    void on_volume_change(float) override {}

    unsigned get_flags() override {
        return flag_on_playback_starting
            | flag_on_playback_new_track
            | flag_on_playback_stop
            | flag_on_playback_seek
            | flag_on_playback_pause;
    }
};

} // namespace sweet_fades

DECLARE_COMPONENT_VERSION(
    "Sweet Fades",
    "0.1.0-dev",
    "Adaptive, music-aware transitions for foobar2000. Native playback observer prototype."
);
VALIDATE_COMPONENT_FILENAME("foo_sweetfades.dll");

static initquit_factory_t<sweet_fades::lifecycle> g_lifecycle_factory;
static play_callback_static_factory_t<sweet_fades::playback_observer> g_playback_observer_factory;
