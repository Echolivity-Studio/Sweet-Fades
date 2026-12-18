#define NOMINMAX
#include <windows.h>

#include <SDK/foobar2000.h>

#include <condition_variable>
#include <cstdint>
#include <mutex>
#include <queue>
#include <string>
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

class event_worker {
public:
    void start() {
        std::lock_guard<std::mutex> lock(mutex_);
        if (running_) return;
        stopping_ = false;
        running_ = true;
        thread_ = std::thread([this] { run(); });
        log("Sweet Fades: background observer started");
    }

    void stop() noexcept {
        {
            std::lock_guard<std::mutex> lock(mutex_);
            if (!running_) return;
            stopping_ = true;
        }
        condition_.notify_one();
        if (thread_.joinable()) thread_.join();
        {
            std::lock_guard<std::mutex> lock(mutex_);
            running_ = false;
            queue_ = {};
        }
        log("Sweet Fades: background observer stopped");
    }

    void enqueue(playback_event event) noexcept {
        try {
            {
                std::lock_guard<std::mutex> lock(mutex_);
                if (!running_ || stopping_) return;
                constexpr std::size_t max_pending_events = 64;
                if (queue_.size() == max_pending_events) queue_.pop();
                queue_.push(event);
            }
            condition_.notify_one();
        } catch (...) {
            // Playback notifications must never propagate exceptions into foobar2000.
        }
    }

private:
    static void log(const char* message) noexcept {
        OutputDebugStringA(message);
        OutputDebugStringA("\n");
    }

    void run() noexcept {
        for (;;) {
            playback_event event{};
            {
                std::unique_lock<std::mutex> lock(mutex_);
                condition_.wait(lock, [this] { return stopping_ || !queue_.empty(); });
                if (stopping_ && queue_.empty()) break;
                event = queue_.front();
                queue_.pop();
            }

            switch (event.kind) {
            case event_kind::playback_starting: log("Sweet Fades: playback starting"); break;
            case event_kind::track_changed: log("Sweet Fades: track changed"); break;
            case event_kind::playback_stopped: log("Sweet Fades: playback stopped"); break;
            case event_kind::seek: log("Sweet Fades: seek"); break;
            case event_kind::pause_changed: log("Sweet Fades: pause state changed"); break;
            }
        }
    }

    std::mutex mutex_;
    std::condition_variable condition_;
    std::queue<playback_event> queue_;
    std::thread thread_;
    bool running_ = false;
    bool stopping_ = false;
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
