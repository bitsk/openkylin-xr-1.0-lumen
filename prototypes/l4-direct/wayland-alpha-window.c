/* SPDX-License-Identifier: MIT
 * One Wayland toplevel and one Vulkan WSI image per process. The color arguments
 * are premultiplied sRGB bytes written into an UNORM attachment as supplied. */
#define VK_USE_PLATFORM_WAYLAND_KHR
#include "xdg-shell-client.h"
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <vulkan/vulkan.h>
#include <wayland-client.h>

static struct wl_display *display;
static struct wl_compositor *compositor;
static struct xdg_wm_base *wm;
static bool dmabuf_feedback, explicit_sync, configured, closed;
static const uint32_t width = 320, height = 240;
static atomic_uint validation_errors, validation_warnings;
static VKAPI_ATTR VkBool32 VKAPI_CALL validation(VkDebugUtilsMessageSeverityFlagBitsEXT severity,
                                                 VkDebugUtilsMessageTypeFlagsEXT type,
                                                 const VkDebugUtilsMessengerCallbackDataEXT *msg,
                                                 void *user) {
    (void)type;
    (void)user;
    if (severity & VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT)
        atomic_fetch_add(&validation_errors, 1);
    else if (severity & VK_DEBUG_UTILS_MESSAGE_SEVERITY_WARNING_BIT_EXT)
        atomic_fetch_add(&validation_warnings, 1);
    fprintf(stderr, "producer validation: %s\n", msg->pMessage);
    return VK_FALSE;
}
static void fail(const char *text) {
    fprintf(stderr, "%s\n", text);
    exit(1);
}
static void vkcheck(VkResult r, const char *op) {
    if (r != VK_SUCCESS) {
        fprintf(stderr, "%s failed (%d)\n", op, r);
        exit(1);
    }
}
#define VK(call) vkcheck((call), #call)

static void global(void *u, struct wl_registry *r, uint32_t id, const char *type, uint32_t ver) {
    (void)u;
    if (!strcmp(type, "wl_compositor"))
        compositor = wl_registry_bind(r, id, &wl_compositor_interface, ver < 4 ? ver : 4);
    if (!strcmp(type, "xdg_wm_base"))
        wm = wl_registry_bind(r, id, &xdg_wm_base_interface, 1);
    if (!strcmp(type, "zwp_linux_dmabuf_v1"))
        dmabuf_feedback = ver >= 4;
    if (!strcmp(type, "wp_linux_drm_syncobj_manager_v1"))
        explicit_sync = ver >= 1;
}
static void removed(void *u, struct wl_registry *r, uint32_t id) {
    (void)u;
    (void)r;
    (void)id;
}
static const struct wl_registry_listener globals = {global, removed};
static void ping(void *u, struct xdg_wm_base *x, uint32_t s) {
    (void)u;
    xdg_wm_base_pong(x, s);
}
static const struct xdg_wm_base_listener ping_cb = {ping};
static void config(void *u, struct xdg_surface *s, uint32_t serial) {
    (void)u;
    xdg_surface_ack_configure(s, serial);
    configured = true;
}
static const struct xdg_surface_listener surf_cb = {config};
static void size(void *u, struct xdg_toplevel *x, int32_t w, int32_t h, struct wl_array *a) {
    (void)u;
    (void)x;
    (void)w;
    (void)h;
    (void)a;
}
static void close_window(void *u, struct xdg_toplevel *x) {
    (void)u;
    (void)x;
    closed = true;
}
static const struct xdg_toplevel_listener top_cb = {.configure = size, .close = close_window};
static void dispatch(void) {
    if (wl_display_dispatch(display) < 0)
        fail("Wayland dispatch failed");
}

int main(int argc, char **argv) {
    if (argc != 4)
        fail("usage: color-client TITLE RRGGBBAA (flat|stripes|grid)");
    if (strlen(argv[2]) != 8 || strspn(argv[2], "0123456789abcdefABCDEF") != 8)
        fail("invalid RRGGBBAA");
    bool stripes = !strcmp(argv[3], "stripes");
    bool grid = !strcmp(argv[3], "grid");
    if (!stripes && !grid && strcmp(argv[3], "flat"))
        fail("invalid pattern");
    unsigned long value = strtoul(argv[2], NULL, 16);
    unsigned bytes[4];
    for (int i = 0; i < 4; i++)
        bytes[i] = (value >> (8 * (3 - i))) & 255;
    if (bytes[0] > bytes[3] || bytes[1] > bytes[3] || bytes[2] > bytes[3])
        fail("input is not premultiplied");
    display = wl_display_connect(NULL);
    if (!display)
        fail("Wayland connection failed");
    struct wl_registry *reg = wl_display_get_registry(display);
    wl_registry_add_listener(reg, &globals, NULL);
    if (wl_display_roundtrip(display) < 0 || !wm || !compositor || !dmabuf_feedback || !explicit_sync)
        fail("need xdg-shell, DMA-BUF v4 and DRM syncobj");
    xdg_wm_base_add_listener(wm, &ping_cb, NULL);
    struct wl_surface *wl = wl_compositor_create_surface(compositor);
    struct xdg_surface *xs = xdg_wm_base_get_xdg_surface(wm, wl);
    xdg_surface_add_listener(xs, &surf_cb, NULL);
    struct xdg_toplevel *xt = xdg_surface_get_toplevel(xs);
    xdg_toplevel_add_listener(xt, &top_cb, NULL);
    if (bytes[3] == 255 && !stripes) {
        struct wl_region *opaque = wl_compositor_create_region(compositor);
        wl_region_add(opaque, 0, 0, (int32_t)width, (int32_t)height);
        wl_surface_set_opaque_region(wl, opaque);
        wl_region_destroy(opaque);
    }
    xdg_toplevel_set_title(xt, argv[1]);
    xdg_toplevel_set_app_id(xt, "org.openkylin.lumen.color-producer");
    wl_surface_commit(wl);
    while (!configured)
        dispatch();
    const char *exts[] = {VK_KHR_SURFACE_EXTENSION_NAME, VK_KHR_WAYLAND_SURFACE_EXTENSION_NAME,
                          VK_EXT_DEBUG_UTILS_EXTENSION_NAME};
    VkInstance instance;
    VkApplicationInfo ai = {.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO,
                            .pApplicationName = "lumen-color-producer",
                            .apiVersion = VK_API_VERSION_1_1};
    const char *layer = "VK_LAYER_KHRONOS_validation";
    VkDebugUtilsMessengerCreateInfoEXT messenger = {
        .sType = VK_STRUCTURE_TYPE_DEBUG_UTILS_MESSENGER_CREATE_INFO_EXT,
        .messageSeverity = VK_DEBUG_UTILS_MESSAGE_SEVERITY_WARNING_BIT_EXT |
                           VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT,
        .messageType = VK_DEBUG_UTILS_MESSAGE_TYPE_VALIDATION_BIT_EXT |
                       VK_DEBUG_UTILS_MESSAGE_TYPE_PERFORMANCE_BIT_EXT,
        .pfnUserCallback = validation};
    VkInstanceCreateInfo ci = {.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,
                               .pNext = &messenger,
                               .pApplicationInfo = &ai,
                               .enabledExtensionCount = 3,
                               .ppEnabledExtensionNames = exts,
                               .enabledLayerCount = 1,
                               .ppEnabledLayerNames = &layer};
    VK(vkCreateInstance(&ci, NULL, &instance));
    PFN_vkCreateDebugUtilsMessengerEXT create_debug =
        (PFN_vkCreateDebugUtilsMessengerEXT)vkGetInstanceProcAddr(instance,
                                                                  "vkCreateDebugUtilsMessengerEXT");
    PFN_vkDestroyDebugUtilsMessengerEXT destroy_debug =
        (PFN_vkDestroyDebugUtilsMessengerEXT)vkGetInstanceProcAddr(instance,
                                                                   "vkDestroyDebugUtilsMessengerEXT");
    if (!create_debug || !destroy_debug)
        fail("debug utils unavailable");
    VkDebugUtilsMessengerEXT debug;
    VK(create_debug(instance, &messenger, NULL, &debug));
    VkWaylandSurfaceCreateInfoKHR wc = {
        .sType = VK_STRUCTURE_TYPE_WAYLAND_SURFACE_CREATE_INFO_KHR, .display = display, .surface = wl};
    VkSurfaceKHR surface;
    VK(vkCreateWaylandSurfaceKHR(instance, &wc, NULL, &surface));
    uint32_t count;
    VK(vkEnumeratePhysicalDevices(instance, &count, NULL));
    VkPhysicalDevice *list = calloc(count, sizeof(*list));
    VK(vkEnumeratePhysicalDevices(instance, &count, list));
    uint32_t family = 0;
    VkPhysicalDevice pd = VK_NULL_HANDLE;
    for (uint32_t d = 0; d < count; d++) {
        VkPhysicalDeviceProperties p;
        vkGetPhysicalDeviceProperties(list[d], &p);
        if (p.deviceType == VK_PHYSICAL_DEVICE_TYPE_CPU)
            continue;
        uint32_t nq = 0;
        vkGetPhysicalDeviceQueueFamilyProperties(list[d], &nq, NULL);
        VkQueueFamilyProperties *qs = calloc(nq, sizeof(*qs));
        vkGetPhysicalDeviceQueueFamilyProperties(list[d], &nq, qs);
        for (uint32_t q = 0; q < nq; q++) {
            VkBool32 support;
            VK(vkGetPhysicalDeviceSurfaceSupportKHR(list[d], q, surface, &support));
            if (support && (qs[q].queueFlags & VK_QUEUE_GRAPHICS_BIT)) {
                if (pd != VK_NULL_HANDLE)
                    fail("ambiguous presenting GPU");
                pd = list[d];
                family = q;
                break;
            }
        }
        free(qs);
    }
    free(list);
    if (pd == VK_NULL_HANDLE)
        fail("No hardware Vulkan Wayland queue");
    const float priority = 1;
    VkDeviceQueueCreateInfo dq = {.sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,
                                  .queueFamilyIndex = family,
                                  .queueCount = 1,
                                  .pQueuePriorities = &priority};
    const char *de = VK_KHR_SWAPCHAIN_EXTENSION_NAME;
    VkDeviceCreateInfo dc = {.sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,
                             .queueCreateInfoCount = 1,
                             .pQueueCreateInfos = &dq,
                             .enabledExtensionCount = 1,
                             .ppEnabledExtensionNames = &de};
    VkDevice dev;
    VK(vkCreateDevice(pd, &dc, NULL, &dev));
    VkQueue queue;
    vkGetDeviceQueue(dev, family, 0, &queue);
    VkSurfaceCapabilitiesKHR caps;
    VK(vkGetPhysicalDeviceSurfaceCapabilitiesKHR(pd, surface, &caps));
    VkCompositeAlphaFlagBitsKHR alpha = (bytes[3] == 255 && !stripes)
                                            ? VK_COMPOSITE_ALPHA_OPAQUE_BIT_KHR
                                            : VK_COMPOSITE_ALPHA_PRE_MULTIPLIED_BIT_KHR;
    if (!(caps.supportedCompositeAlpha & alpha))
        fail("requested alpha mode unsupported");
    VK(vkGetPhysicalDeviceSurfaceFormatsKHR(pd, surface, &count, NULL));
    VkSurfaceFormatKHR *formats = calloc(count, sizeof(*formats));
    VK(vkGetPhysicalDeviceSurfaceFormatsKHR(pd, surface, &count, formats));
    VkSurfaceFormatKHR *fmt = NULL;
    for (uint32_t i = 0; i < count; i++)
        if (formats[i].format == VK_FORMAT_B8G8R8A8_UNORM &&
            formats[i].colorSpace == VK_COLOR_SPACE_SRGB_NONLINEAR_KHR)
            fmt = &formats[i];
    if (!fmt)
        fail("BGRA8 UNORM nonlinear-sRGB unavailable");
    VkSwapchainCreateInfoKHR sc = {.sType = VK_STRUCTURE_TYPE_SWAPCHAIN_CREATE_INFO_KHR,
                                   .surface = surface,
                                   .minImageCount = caps.minImageCount,
                                   .imageFormat = fmt->format,
                                   .imageColorSpace = fmt->colorSpace,
                                   .imageExtent = {width, height},
                                   .imageArrayLayers = 1,
                                   .imageUsage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT,
                                   .imageSharingMode = VK_SHARING_MODE_EXCLUSIVE,
                                   .preTransform = caps.currentTransform,
                                   .compositeAlpha = alpha,
                                   .presentMode = VK_PRESENT_MODE_FIFO_KHR,
                                   .clipped = VK_TRUE};
    VkSwapchainKHR swap;
    VK(vkCreateSwapchainKHR(dev, &sc, NULL, &swap));
    free(formats);
    VK(vkGetSwapchainImagesKHR(dev, swap, &count, NULL));
    VkImage *images = calloc(count, sizeof(*images));
    VK(vkGetSwapchainImagesKHR(dev, swap, &count, images));
    VkFenceCreateInfo fc = {.sType = VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    VkFence acquire, complete;
    VK(vkCreateFence(dev, &fc, NULL, &acquire));
    VK(vkCreateFence(dev, &fc, NULL, &complete));
    uint32_t index;
    VK(vkAcquireNextImageKHR(dev, swap, 5000000000ULL, VK_NULL_HANDLE, acquire, &index));
    VK(vkWaitForFences(dev, 1, &acquire, VK_TRUE, 5000000000ULL));
    VkImageViewCreateInfo vc = {.sType = VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO,
                                .image = images[index],
                                .viewType = VK_IMAGE_VIEW_TYPE_2D,
                                .format = sc.imageFormat,
                                .subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1}};
    VkImageView view;
    VK(vkCreateImageView(dev, &vc, NULL, &view));
    VkAttachmentDescription att = {.format = sc.imageFormat,
                                   .samples = VK_SAMPLE_COUNT_1_BIT,
                                   .loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR,
                                   .storeOp = VK_ATTACHMENT_STORE_OP_STORE,
                                   .stencilLoadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE,
                                   .stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE,
                                   .initialLayout = VK_IMAGE_LAYOUT_UNDEFINED,
                                   .finalLayout = VK_IMAGE_LAYOUT_PRESENT_SRC_KHR};
    VkAttachmentReference ref = {0, VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL};
    VkSubpassDescription sub = {.pipelineBindPoint = VK_PIPELINE_BIND_POINT_GRAPHICS,
                                .colorAttachmentCount = 1,
                                .pColorAttachments = &ref};
    VkRenderPassCreateInfo rp = {.sType = VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO,
                                 .attachmentCount = 1,
                                 .pAttachments = &att,
                                 .subpassCount = 1,
                                 .pSubpasses = &sub};
    VkRenderPass pass;
    VK(vkCreateRenderPass(dev, &rp, NULL, &pass));
    VkFramebufferCreateInfo fb = {.sType = VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO,
                                  .renderPass = pass,
                                  .attachmentCount = 1,
                                  .pAttachments = &view,
                                  .width = width,
                                  .height = height,
                                  .layers = 1};
    VkFramebuffer frame;
    VK(vkCreateFramebuffer(dev, &fb, NULL, &frame));
    VkCommandPoolCreateInfo pc = {.sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,
                                  .queueFamilyIndex = family};
    VkCommandPool pool;
    VK(vkCreateCommandPool(dev, &pc, NULL, &pool));
    VkCommandBufferAllocateInfo ca = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,
                                      .commandPool = pool,
                                      .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY,
                                      .commandBufferCount = 1};
    VkCommandBuffer cmd;
    VK(vkAllocateCommandBuffers(dev, &ca, &cmd));
    VkCommandBufferBeginInfo cb = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO,
                                   .flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT};
    VK(vkBeginCommandBuffer(cmd, &cb));
    VkClearValue color = {0};
    for (size_t i = 0; i < 4; i++)
        color.color.float32[i] = bytes[i] / 255.f;
    VkRenderPassBeginInfo rb = {.sType = VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO,
                                .renderPass = pass,
                                .framebuffer = frame,
                                .renderArea = {{0, 0}, {width, height}},
                                .clearValueCount = 1,
                                .pClearValues = &color};
    vkCmdBeginRenderPass(cmd, &rb, VK_SUBPASS_CONTENTS_INLINE);
    if (stripes) {
        VkClearAttachment pattern = {.aspectMask = VK_IMAGE_ASPECT_COLOR_BIT, .colorAttachment = 0};
        VkClearRect rect = {.rect = {{40, 0}, {20, height}}, .baseArrayLayer = 0, .layerCount = 1};
        vkCmdClearAttachments(cmd, 1, &pattern, 1, &rect);
        pattern.clearValue.color.float32[0] = pattern.clearValue.color.float32[1] =
            pattern.clearValue.color.float32[2] = pattern.clearValue.color.float32[3] = 1.f;
        rect.rect.offset.x = 80;
        rect.rect.extent.width = 2;
        vkCmdClearAttachments(cmd, 1, &pattern, 1, &rect);
    }
    if (grid) {
        VkClearAttachment line = {.aspectMask = VK_IMAGE_ASPECT_COLOR_BIT,
                                  .colorAttachment = 0,
                                  .clearValue.color.float32 = {1, 1, 1, 1}};
        const VkClearRect marker = {.rect = {{0, 0}, {32, height}}, .layerCount = 1};
        vkCmdClearAttachments(cmd, 1, &line, 1, &marker);
        for (uint32_t x = 64; x < width - 8; x += 2) {
            VkClearRect strip = {.rect = {{(int32_t)x, 16}, {1, height / 2 - 24}}, .layerCount = 1};
            vkCmdClearAttachments(cmd, 1, &line, 1, &strip);
        }
        for (uint32_t y = height / 2 + 8; y < height - 8; y += 2) {
            VkClearRect strip = {.rect = {{64, (int32_t)y}, {width - 72, 1}}, .layerCount = 1};
            vkCmdClearAttachments(cmd, 1, &line, 1, &strip);
        }
        VkClearRect edge = {.rect = {{(int32_t)width / 2, 0}, {width / 3, 12}}, .layerCount = 1};
        vkCmdClearAttachments(cmd, 1, &line, 1, &edge);
    }
    vkCmdEndRenderPass(cmd);
    VK(vkEndCommandBuffer(cmd));
    VkSemaphoreCreateInfo sem = {.sType = VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO};
    VkSemaphore done;
    VK(vkCreateSemaphore(dev, &sem, NULL, &done));
    VkSubmitInfo subm = {.sType = VK_STRUCTURE_TYPE_SUBMIT_INFO,
                         .commandBufferCount = 1,
                         .pCommandBuffers = &cmd,
                         .signalSemaphoreCount = 1,
                         .pSignalSemaphores = &done};
    VK(vkQueueSubmit(queue, 1, &subm, complete));
    VkPresentInfoKHR pi = {.sType = VK_STRUCTURE_TYPE_PRESENT_INFO_KHR,
                           .waitSemaphoreCount = 1,
                           .pWaitSemaphores = &done,
                           .swapchainCount = 1,
                           .pSwapchains = &swap,
                           .pImageIndices = &index};
    VK(vkQueuePresentKHR(queue, &pi));
    VK(vkWaitForFences(dev, 1, &complete, VK_TRUE, 5000000000ULL));
    fprintf(stderr,
            "CALIBRATION_WSI title=%s premul_rgba=%s pattern=%s composite_mode=%u format=%d feedback=1 "
            "explicit_sync=1\n",
            argv[1], argv[2], argv[3], alpha, sc.imageFormat);
    while (!closed)
        dispatch();
    VK(vkDeviceWaitIdle(dev));
    vkDestroySemaphore(dev, done, NULL);
    vkDestroyFence(dev, complete, NULL);
    vkDestroyFence(dev, acquire, NULL);
    vkDestroyCommandPool(dev, pool, NULL);
    vkDestroyFramebuffer(dev, frame, NULL);
    vkDestroyRenderPass(dev, pass, NULL);
    vkDestroyImageView(dev, view, NULL);
    vkDestroySwapchainKHR(dev, swap, NULL);
    free(images);
    vkDestroyDevice(dev, NULL);
    vkDestroySurfaceKHR(instance, surface, NULL);
    destroy_debug(instance, debug, NULL);
    vkDestroyInstance(instance, NULL);
    xdg_toplevel_destroy(xt);
    xdg_surface_destroy(xs);
    wl_surface_destroy(wl);
    xdg_wm_base_destroy(wm);
    wl_compositor_destroy(compositor);
    wl_registry_destroy(reg);
    wl_display_disconnect(display);
    fprintf(stderr, "CALIBRATION_VALIDATION errors=%u warnings=%u\n", atomic_load(&validation_errors),
            atomic_load(&validation_warnings));
    return atomic_load(&validation_errors) || atomic_load(&validation_warnings);
}
