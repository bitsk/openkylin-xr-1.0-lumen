"""Inspect real V4L2 decoder GstMemory FDs without mapping pixel data."""
import ctypes as c
import os
import sys


def library(name, signatures):
    lib = c.CDLL(name)
    for symbol, result, arguments in signatures:
        fn = getattr(lib, symbol)
        fn.restype, fn.argtypes = result, arguments
    return lib


P, U, I, S = c.c_void_p, c.c_uint, c.c_int, c.c_char_p
gst = library('libgstreamer-1.0.so.0', [
    ('gst_init', None, [P, P]),
    ('gst_parse_launch', P, [S, P]),
    ('gst_bin_get_by_name', P, [P, S]),
    ('gst_element_set_state', I, [P, I]),
    ('gst_element_get_state', I, [P, P, P, c.c_uint64]),
    ('gst_sample_get_buffer', P, [P]),
    ('gst_sample_get_caps', P, [P]),
    ('gst_caps_to_string', P, [P]),
    ('gst_buffer_n_memory', U, [P]),
    ('gst_query_add_allocation_meta', None, [P, c.c_size_t, P]),
    ('gst_buffer_peek_memory', P, [P, U]),
    ('gst_mini_object_unref', None, [P]),
    ('gst_object_unref', None, [P]),
])
app = library('libgstapp-1.0.so.0', [('gst_app_sink_try_pull_sample', P, [P, c.c_uint64])])
alloc = library('libgstallocators-1.0.so.0', [
    ('gst_is_dmabuf_memory', I, [P]), ('gst_dmabuf_memory_get_fd', I, [P]),
])
video = library('libgstvideo-1.0.so.0', [('gst_video_meta_api_get_type', c.c_size_t, [])])
gobject = library('libgobject-2.0.so.0', [('g_signal_connect_data', c.c_ulong, [P, S, P, P, P, I])])
glib = library('libglib-2.0.so.0', [('g_free', None, [P]), ('g_error_free', None, [P])])


class GError(c.Structure):
    _fields_ = [('domain', U), ('code', I), ('message', S)]


gst.gst_init(None, None)
source = os.path.abspath(sys.argv[1])
if '"' in source or '\\' in source:
    raise ValueError('media path contains unsupported pipeline quoting characters')
error = P()
pipeline = gst.gst_parse_launch(
    (f'filesrc location="{source}" ! qtdemux ! h264parse ! '
     'v4l2h264dec capture-io-mode=dmabuf ! '
     'video/x-raw(memory:DMABuf),format=DMA_DRM,drm-format=NV12 ! '
     'appsink name=output max-buffers=1 sync=false emit-signals=true').encode(), c.byref(error))
if error.value:
    detail = c.cast(error, c.POINTER(GError)).contents.message.decode()
    glib.g_error_free(error)
    if pipeline:
        gst.gst_object_unref(pipeline)
    raise RuntimeError(f'GStreamer pipeline parse: {detail}')
if not pipeline:
    raise RuntimeError('GStreamer returned no pipeline')
sink = gst.gst_bin_get_by_name(pipeline, b'output')
if not sink:
    gst.gst_object_unref(pipeline)
    raise RuntimeError('pipeline has no output appsink')
# Declare support for the decoder's padded plane layout before allocation.
@c.CFUNCTYPE(I, P, P, P)
def propose_allocation(_sink, query, _data):
    gst.gst_query_add_allocation_meta(query, video.gst_video_meta_api_get_type(), None)
    return 1

if not gobject.g_signal_connect_data(sink, b'propose-allocation',
                                     c.cast(propose_allocation, P), None, None, 0):
    gst.gst_object_unref(sink)
    gst.gst_object_unref(pipeline)
    raise RuntimeError('cannot connect appsink allocation negotiation')
try:
    if gst.gst_element_set_state(pipeline, 4) == 0:
        raise RuntimeError('V4L2 NV12 DMA-BUF pipeline failed to enter PLAYING')
    for frame in range(16):
        sample = app.gst_app_sink_try_pull_sample(sink, 5_000_000_000)
        if not sample:
            raise RuntimeError(f'no decoded DMA-BUF sample at frame {frame}')
        try:
            if frame == 0:
                caps = gst.gst_caps_to_string(gst.gst_sample_get_caps(sample))
                print('caps=' + c.string_at(caps).decode())
                glib.g_free(caps)
            buffer = gst.gst_sample_get_buffer(sample)
            count = gst.gst_buffer_n_memory(buffer)
            if count == 0:
                raise RuntimeError(f'frame {frame}: empty GstBuffer')
            for index in range(count):
                memory = gst.gst_buffer_peek_memory(buffer, index)
                if not alloc.gst_is_dmabuf_memory(memory):
                    raise RuntimeError(f'frame {frame} memory {index}: not DMA-BUF')
                fd = alloc.gst_dmabuf_memory_get_fd(memory)
                if fd < 0:
                    raise RuntimeError(f'frame {frame} memory {index}: invalid FD {fd}')
                print(f'frame={frame} memory={index} dmabuf=true size={os.fstat(fd).st_size}')
        finally:
            gst.gst_mini_object_unref(sample)
finally:
    result = gst.gst_element_set_state(pipeline, 1)
    gst.gst_object_unref(sink)
    gst.gst_object_unref(pipeline)
    if result == 0:
        raise RuntimeError('V4L2 pipeline failed to return to NULL')
print('frames=16 cpu_pixel_maps=0')
