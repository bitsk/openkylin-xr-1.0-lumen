// Read completed OpenVR frame history without opening a graphics context.
#include <openvr.h>
#include <array>
#include <cerrno>
#include <csignal>
#include <cstdio>
#include <ctime>

static volatile std::sig_atomic_t running = 1;
static void stop(int) { running = 0; }

static int observe(vr::IVRCompositor &compositor) {
    std::array<vr::Compositor_FrameTiming, 128> history{};
    history.front().m_nSize = sizeof(history.front());
    double last_seconds = -1;
    while (running) {
        timespec poll{};
        if (clock_gettime(CLOCK_MONOTONIC, &poll) != 0) {
            std::perror("CLOCK_MONOTONIC");
            return 1;
        }
        const auto count = compositor.GetFrameTimings(history.data(), history.size());
        if (count == 0 || count > history.size()) {
            std::fprintf(stderr, "OpenVR returned %u frame timings\n", count);
            return 1;
        }
        const double latest = history[count - 1].m_flSystemTimeInSeconds;
        if (latest < last_seconds) {
            std::fputs("OpenVR frame clock reset\n", stderr);
            return 1;
        }
        std::printf("{\"poll_mono_s\":%ld.%09ld,\"frames\":[", poll.tv_sec, poll.tv_nsec);
        bool first = true;
        for (unsigned i = 0; i < count; ++i) {
            const auto &f = history[i];
            if (f.m_flSystemTimeInSeconds <= last_seconds) continue;
            // Presentation counters can change for 250 ms after submission.
            if (latest - f.m_flSystemTimeInSeconds < 0.250) break;
            std::printf("%s[%u,%.17g,%.9g,%u]", first ? "" : ",", f.m_nFrameIndex,
                        f.m_flSystemTimeInSeconds, double(f.m_flClientFrameIntervalMs),
                        f.m_nNumDroppedFrames);
            first = false;
            last_seconds = f.m_flSystemTimeInSeconds;
        }
        std::puts("]}");
        if (std::fflush(stdout) != 0) {
            std::perror("frame history");
            return 1;
        }
        const timespec interval{0, 100000000};
        if (nanosleep(&interval, nullptr) != 0 && errno != EINTR) {
            std::perror("nanosleep");
            return 1;
        }
    }
    return 0;
}

int main() {
    std::signal(SIGTERM, stop);
    std::signal(SIGINT, stop);
    vr::EVRInitError error;
    vr::VR_Init(&error, vr::VRApplication_Background);
    if (error != vr::VRInitError_None) {
        std::fprintf(stderr, "OpenVR background init: %s\n", vr::VR_GetVRInitErrorAsEnglishDescription(error));
        return 1;
    }
    auto *compositor = vr::VRCompositor();
    int status = 1;
    if (compositor) status = observe(*compositor);
    else std::fputs("OpenVR compositor interface unavailable\n", stderr);
    vr::VR_Shutdown();
    return status;
}
