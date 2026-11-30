#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <poll.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <xf86drm.h>
#include <xf86drmMode.h>

static void fail(const char *where) {
    perror(where);
    exit(EXIT_FAILURE);
}

static int64_t monotonic_ns(void) {
    struct timespec t;
    if (clock_gettime(CLOCK_MONOTONIC, &t) < 0)
        fail("clock_gettime");
    return (int64_t)t.tv_sec * 1000000000 + t.tv_nsec;
}

int main(int argc, char **argv) {
    if (argc != 3) {
        fputs("usage: crtc-events DRM_CARD SECONDS\n", stderr);
        return 2;
    }
    char *end;
    long seconds = strtol(argv[2], &end, 10);
    if (*argv[2] == '\0' || *end != '\0' || seconds < 1 || seconds > 3600)
        return 2;
    int fd = open(argv[1], O_RDWR | O_CLOEXEC);
    if (fd < 0)
        fail("open display node");
    drmModeRes *res = drmModeGetResources(fd);
    if (!res)
        fail("drmModeGetResources");
    uint32_t crtc_id = 0, connector_id = 0;
    for (int i = 0; i < res->count_connectors; ++i) {
        drmModeConnector *connector = drmModeGetConnector(fd, res->connectors[i]);
        if (!connector)
            fail("drmModeGetConnector");
        if (connector->connection == DRM_MODE_CONNECTED &&
            connector->connector_type == DRM_MODE_CONNECTOR_DSI && connector->encoder_id) {
            drmModeEncoder *encoder = drmModeGetEncoder(fd, connector->encoder_id);
            if (!encoder)
                fail("drmModeGetEncoder");
            if (encoder->crtc_id) {
                if (crtc_id) {
                    fputs("multiple active DSI outputs\n", stderr);
                    return 1;
                }
                crtc_id = encoder->crtc_id;
                connector_id = connector->connector_id;
            }
            drmModeFreeEncoder(encoder);
        }
        drmModeFreeConnector(connector);
    }
    drmModeFreeResources(res);
    if (!crtc_id) {
        fputs("no active DSI CRTC\n", stderr);
        return 1;
    }
    drmModeCrtc *crtc = drmModeGetCrtc(fd, crtc_id);
    if (!crtc)
        fail("drmModeGetCrtc");
    if (!crtc->mode_valid) {
        fputs("DSI CRTC has no active mode\n", stderr);
        return 1;
    }
    uint64_t monotonic;
    if (drmGetCap(fd, DRM_CAP_TIMESTAMP_MONOTONIC, &monotonic) < 0)
        fail("drmGetCap TIMESTAMP_MONOTONIC");
    const drmModeModeInfo *m = &crtc->mode;
    printf("{\"kind\":\"mode\",\"connector_id\":%u,\"crtc_id\":%u,\"width\":%u,\"height\":%u,\"clock_"
           "khz\":%u,\"htotal\":%u,\"vtotal\":%u,\"timestamp_monotonic\":%" PRIu64 "}\n",
           connector_id, crtc_id, m->hdisplay, m->vdisplay, m->clock, m->htotal, m->vtotal, monotonic);
    drmModeFreeCrtc(crtc);
    uint64_t sequence, ns;
    if (drmCrtcGetSequence(fd, crtc_id, &sequence, &ns) < 0)
        fail("DRM_IOCTL_CRTC_GET_SEQUENCE");
    printf("{\"kind\":\"initial\",\"sequence\":%" PRIu64 ",\"event_ns\":%" PRIu64 "}\n", sequence, ns);
    int64_t until = monotonic_ns() + 1000000000LL * seconds;
    struct pollfd watch = {.fd = fd, .events = POLLIN};
    while (monotonic_ns() < until) {
        uint64_t requested = sequence + 1, queued;
        if (drmCrtcQueueSequence(fd, crtc_id, DRM_CRTC_SEQUENCE_NEXT_ON_MISS, requested, &queued,
                                 requested) < 0)
            fail("DRM_IOCTL_CRTC_QUEUE_SEQUENCE");
        int ret;
        do {
            ret = poll(&watch, 1, 2000);
        } while (ret < 0 && errno == EINTR);
        if (ret < 0)
            fail("poll vblank");
        if (!ret || !(watch.revents & POLLIN)) {
            fprintf(stderr, "missing CRTC event poll=%d revents=%d\n", ret, watch.revents);
            return 1;
        }
        struct drm_event_crtc_sequence ev;
        ssize_t read_size = read(fd, &ev, sizeof(ev));
        if (read_size < 0)
            fail("read DRM event");
        if (read_size != sizeof(ev) || ev.base.type != DRM_EVENT_CRTC_SEQUENCE ||
            ev.base.length != sizeof(ev) || ev.user_data != requested) {
            fputs("unexpected DRM event\n", stderr);
            return 1;
        }
        sequence = ev.sequence;
        printf("{\"kind\":\"crtc_event\",\"requested\":%" PRIu64 ",\"queued\":%" PRIu64
               ",\"sequence\":%" PRIu64 ",\"event_ns\":%" PRId64 ",\"read_mono_ns\":%" PRId64 "}\n",
               requested, queued, sequence, (int64_t)ev.time_ns, monotonic_ns());
    }
    if (close(fd) < 0)
        fail("close display node");
    return 0;
}
