#define _GNU_SOURCE
#define XR_USE_GRAPHICS_API_VULKAN
#include <vulkan/vulkan.h>

#include <openxr/openxr.h>
#include <openxr/openxr_platform.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#define XR(f)                                                                                          \
    do {                                                                                               \
        XrResult res = (f);                                                                            \
        if (XR_FAILED(res)) {                                                                          \
            fprintf(stderr, "%s = %d\n", #f, res);                                                     \
            return 1;                                                                                  \
        }                                                                                              \
    } while (0)
#define VK(f)                                                                                          \
    do {                                                                                               \
        VkResult res = (f);                                                                            \
        if (res != VK_SUCCESS) {                                                                       \
            fprintf(stderr, "%s = %d\n", #f, res);                                                     \
            return 1;                                                                                  \
        }                                                                                              \
    } while (0)
#define GET(F)                                                                                         \
    PFN_##F F = NULL;                                                                                  \
    XR(xrGetInstanceProcAddr(x, #F, (PFN_xrVoidFunction *)&F))
static _Atomic(const char *) phase = "create Vulkan device";
static atomic_uint errors, warnings;
static VkBool32 VKAPI_CALL debug(VkDebugUtilsMessageSeverityFlagBitsEXT severity,
                                 VkDebugUtilsMessageTypeFlagsEXT type,
                                 const VkDebugUtilsMessengerCallbackDataEXT *d, void *u) {
    (void)type;
    (void)u;
    if (severity & VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT)
        errors++;
    else
        warnings++;
    fprintf(stderr, "phase=%s validation=%s\n", atomic_load(&phase), d->pMessage);
    return VK_FALSE;
}
// Each layer samples its own rectangle. The magenta gutter exposes accidental sampling
// outside the submitted subimage on either the direct or the composited path.
static const XrRect2Di atlas_rects[] = {
    {{8, 8}, {120, 280}}, {{140, 8}, {120, 280}}, {{272, 60}, {120, 180}},
};

struct atlas_target {
    VkImageView view;
    VkRenderPass pass;
    VkFramebuffer framebuffer;
};

static int record_atlas(VkDevice device, VkImage image, VkFormat format, uint32_t width, uint32_t height,
                        VkCommandBuffer cmd, struct atlas_target *target, int translucent) {
    VkImageViewCreateInfo view = {.sType = VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO,
                                  .image = image, .viewType = VK_IMAGE_VIEW_TYPE_2D, .format = format,
                                  .subresourceRange = {.aspectMask = VK_IMAGE_ASPECT_COLOR_BIT,
                                                       .levelCount = 1, .layerCount = 1}};
    VK(vkCreateImageView(device, &view, NULL, &target->view));
    VkAttachmentDescription attachment = {.format = format, .samples = VK_SAMPLE_COUNT_1_BIT,
                                           .loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR,
                                           .storeOp = VK_ATTACHMENT_STORE_OP_STORE,
                                           .stencilLoadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE,
                                           .stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE,
                                           .initialLayout = VK_IMAGE_LAYOUT_UNDEFINED,
                                           .finalLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL};
    VkAttachmentReference color = {.attachment = 0, .layout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL};
    VkSubpassDescription subpass = {.pipelineBindPoint = VK_PIPELINE_BIND_POINT_GRAPHICS,
                                    .colorAttachmentCount = 1, .pColorAttachments = &color};
    VkRenderPassCreateInfo pass = {.sType = VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO,
                                   .attachmentCount = 1, .pAttachments = &attachment,
                                   .subpassCount = 1, .pSubpasses = &subpass};
    VK(vkCreateRenderPass(device, &pass, NULL, &target->pass));
    VkFramebufferCreateInfo fb = {.sType = VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO,
                                  .renderPass = target->pass, .attachmentCount = 1,
                                  .pAttachments = &target->view, .width = width, .height = height, .layers = 1};
    VK(vkCreateFramebuffer(device, &fb, NULL, &target->framebuffer));
    const VkClearValue gutter = {.color.float32 = {1, 0, 1, translucent ? 0.0f : 1.0f}};
    VkRenderPassBeginInfo begin = {.sType = VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO,
                                   .renderPass = target->pass, .framebuffer = target->framebuffer,
                                   .renderArea.extent = {width, height}, .clearValueCount = 1, .pClearValues = &gutter};
    vkCmdBeginRenderPass(cmd, &begin, VK_SUBPASS_CONTENTS_INLINE);
    for (unsigned i = 0; i < 3; ++i) {
        const XrRect2Di r = atlas_rects[i];
        VkClearRect rect = {.rect = {{r.offset.x, r.offset.y}, {r.extent.width, r.extent.height}}, .layerCount = 1};
        VkClearAttachment fill = {.aspectMask = VK_IMAGE_ASPECT_COLOR_BIT, .clearValue.color.float32 = {0, 0, 0, 1}};
        fill.clearValue.color.float32[i] = 1;
        if (translucent) {
            fill.clearValue.color.float32[3] = .65f;
            rect.rect.offset.x += 6;
            rect.rect.extent.width -= 12;
            rect.rect.extent.height -= 20;
        }
        vkCmdClearAttachments(cmd, 1, &fill, 1, &rect);
    }
    vkCmdEndRenderPass(cmd);
    return 0;
}

// The upper/lower halves are actual depth attachments at different metric
// distances. The same source layer crosses the virtual window in depth.
static int record_depth_atlas(VkDevice device, VkImage image, const XrSwapchainCreateInfo *sc,
                              VkCommandBuffer cmd, struct atlas_target *target) {
    VkImageViewCreateInfo view = {
        .sType = VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO,
        .image = image, .viewType = VK_IMAGE_VIEW_TYPE_2D, .format = (VkFormat)sc->format,
        .subresourceRange = {.aspectMask = VK_IMAGE_ASPECT_DEPTH_BIT, .levelCount = 1, .layerCount = 1},
    };
    VK(vkCreateImageView(device, &view, NULL, &target->view));
    VkAttachmentDescription attachment = {
        .format = view.format, .samples = VK_SAMPLE_COUNT_1_BIT, .loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR,
        .storeOp = VK_ATTACHMENT_STORE_OP_STORE, .stencilLoadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE,
        .stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE, .initialLayout = VK_IMAGE_LAYOUT_UNDEFINED,
        .finalLayout = VK_IMAGE_LAYOUT_DEPTH_STENCIL_ATTACHMENT_OPTIMAL,
    };
    VkAttachmentReference depth = {.attachment = 0, .layout = attachment.finalLayout};
    VkSubpassDescription subpass = {.pipelineBindPoint = VK_PIPELINE_BIND_POINT_GRAPHICS,
                                    .pDepthStencilAttachment = &depth};
    VkRenderPassCreateInfo pass = {.sType = VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO,
                                    .attachmentCount = 1, .pAttachments = &attachment,
                                    .subpassCount = 1, .pSubpasses = &subpass};
    VK(vkCreateRenderPass(device, &pass, NULL, &target->pass));
    VkFramebufferCreateInfo fb = {
        .sType = VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO, .renderPass = target->pass,
        .attachmentCount = 1, .pAttachments = &target->view, .width = sc->width, .height = sc->height,
        .layers = 1,
    };
    VK(vkCreateFramebuffer(device, &fb, NULL, &target->framebuffer));
    const VkClearValue far = {.depthStencil = {1.0f, 0}};
    VkRenderPassBeginInfo begin = {
        .sType = VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO,
        .renderPass = target->pass, .framebuffer = target->framebuffer,
        .renderArea.extent = {sc->width, sc->height}, .clearValueCount = 1, .pClearValues = &far,
    };
    vkCmdBeginRenderPass(cmd, &begin, VK_SUBPASS_CONTENTS_INLINE);
    for (unsigned eye = 0; eye < 2; ++eye) {
        const XrRect2Di r = atlas_rects[eye];
        VkClearRect part = {.rect = {{r.offset.x, r.offset.y}, {r.extent.width, r.extent.height / 2}},
                            .layerCount = 1};
        VkClearAttachment fill = {.aspectMask = VK_IMAGE_ASPECT_DEPTH_BIT,
                                  .clearValue.depthStencil = {.80f, 0}};
        vkCmdClearAttachments(cmd, 1, &fill, 1, &part);
        part.rect.offset.y += (int32_t)part.rect.extent.height;
        fill.clearValue.depthStencil.depth = .965f;
        vkCmdClearAttachments(cmd, 1, &fill, 1, &part);
    }
    vkCmdEndRenderPass(cmd);
    return 0;
}

int main(int argc, char **argv) {
    const int layers_test = argc == 2 && strcmp(argv[1], "--layer-sequence") == 0;
    const int sustained = argc == 2 && strcmp(argv[1], "--depth-alpha-sustained") == 0;
    const int depth_test = sustained || (argc == 2 && strcmp(argv[1], "--depth-alpha") == 0);
    if (argc != 1 && !layers_test && !depth_test) {
        fprintf(stderr, "Usage: %s [--layer-sequence|--depth-alpha|--depth-alpha-sustained]\n", argv[0]);
        return 1;
    }
    const char *ext[] = {"XR_KHR_vulkan_enable2", XR_KHR_COMPOSITION_LAYER_DEPTH_EXTENSION_NAME};
    XrInstanceCreateInfo info = {.type = XR_TYPE_INSTANCE_CREATE_INFO,
                                 .applicationInfo = {.applicationName = "OpenXR session validation",
                                                     .apiVersion = XR_MAKE_VERSION(1, 0, 0)},
                                 .enabledExtensionCount = depth_test ? 2 : 1,
                                 .enabledExtensionNames = ext};
    XrInstance x;
    XR(xrCreateInstance(&info, &x));
    XrSystemGetInfo sys = {.type = XR_TYPE_SYSTEM_GET_INFO,
                           .formFactor = XR_FORM_FACTOR_HEAD_MOUNTED_DISPLAY};
    XrSystemId id;
    XR(xrGetSystem(x, &sys, &id));
    GET(xrGetVulkanGraphicsRequirements2KHR);
    GET(xrCreateVulkanInstanceKHR);
    GET(xrGetVulkanGraphicsDevice2KHR);
    GET(xrCreateVulkanDeviceKHR);
    XrGraphicsRequirementsVulkan2KHR req = {.type = XR_TYPE_GRAPHICS_REQUIREMENTS_VULKAN2_KHR};
    XR(xrGetVulkanGraphicsRequirements2KHR(x, id, &req));
    const char *layer = "VK_LAYER_KHRONOS_validation", *dbg = VK_EXT_DEBUG_UTILS_EXTENSION_NAME;
    VkApplicationInfo ap = {.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO,
                            .apiVersion = VK_API_VERSION_1_1,
                            .pApplicationName = "session lifecycle"};
    VkInstanceCreateInfo ic = {.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,
                               .pApplicationInfo = &ap,
                               .enabledLayerCount = 1,
                               .ppEnabledLayerNames = &layer,
                               .enabledExtensionCount = 1,
                               .ppEnabledExtensionNames = &dbg};
    XrVulkanInstanceCreateInfoKHR xc = {.type = XR_TYPE_VULKAN_INSTANCE_CREATE_INFO_KHR,
                                        .systemId = id,
                                        .pfnGetInstanceProcAddr = vkGetInstanceProcAddr,
                                        .vulkanCreateInfo = &ic};
    VkInstance vi;
    VkResult vr;
    XR(xrCreateVulkanInstanceKHR(x, &xc, &vi, &vr));
    VK(vr);
    PFN_vkCreateDebugUtilsMessengerEXT add =
        (PFN_vkCreateDebugUtilsMessengerEXT)vkGetInstanceProcAddr(vi, "vkCreateDebugUtilsMessengerEXT");
    PFN_vkDestroyDebugUtilsMessengerEXT del =
        (PFN_vkDestroyDebugUtilsMessengerEXT)vkGetInstanceProcAddr(vi,
                                                                   "vkDestroyDebugUtilsMessengerEXT");
    VkDebugUtilsMessengerEXT messenger;
    VkDebugUtilsMessengerCreateInfoEXT dc = {
        .sType = VK_STRUCTURE_TYPE_DEBUG_UTILS_MESSENGER_CREATE_INFO_EXT,
        .messageSeverity = VK_DEBUG_UTILS_MESSAGE_SEVERITY_WARNING_BIT_EXT |
                           VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT,
        .messageType = 7,
        .pfnUserCallback = debug};
    VK(add(vi, &dc, NULL, &messenger));
    XrVulkanGraphicsDeviceGetInfoKHR gi = {
        .type = XR_TYPE_VULKAN_GRAPHICS_DEVICE_GET_INFO_KHR, .systemId = id, .vulkanInstance = vi};
    VkPhysicalDevice pd;
    XR(xrGetVulkanGraphicsDevice2KHR(x, &gi, &pd));
    uint32_t n = 0, family = 0;
    vkGetPhysicalDeviceQueueFamilyProperties(pd, &n, NULL);
    VkQueueFamilyProperties *props = calloc(n, sizeof(*props));
    if (!props)
        return 1;
    vkGetPhysicalDeviceQueueFamilyProperties(pd, &n, props);
    while (family < n && !(props[family].queueFlags & VK_QUEUE_GRAPHICS_BIT)) {
        family++;
    }
    free(props);
    if (family == n)
        return 1;
    float priority = 1;
    VkDeviceQueueCreateInfo q = {.sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,
                                 .queueFamilyIndex = family,
                                 .queueCount = 1,
                                 .pQueuePriorities = &priority};
    VkDeviceCreateInfo dev = {.sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,
                              .queueCreateInfoCount = 1,
                              .pQueueCreateInfos = &q};
    XrVulkanDeviceCreateInfoKHR xd = {.type = XR_TYPE_VULKAN_DEVICE_CREATE_INFO_KHR,
                                      .systemId = id,
                                      .pfnGetInstanceProcAddr = vkGetInstanceProcAddr,
                                      .vulkanPhysicalDevice = pd,
                                      .vulkanCreateInfo = &dev};
    VkDevice vd;
    XR(xrCreateVulkanDeviceKHR(x, &xd, &vd, &vr));
    VK(vr);
    XrGraphicsBindingVulkan2KHR binding = {.type = XR_TYPE_GRAPHICS_BINDING_VULKAN2_KHR,
                                           .instance = vi,
                                           .physicalDevice = pd,
                                           .device = vd,
                                           .queueFamilyIndex = family};
    XrSessionCreateInfo si = {.type = XR_TYPE_SESSION_CREATE_INFO, .next = &binding, .systemId = id};
    XrSession session;
    phase = "xrCreateSession";
    XR(xrCreateSession(x, &si, &session));
    XrSpace view;
    XrReferenceSpaceCreateInfo vi2 = {.type = XR_TYPE_REFERENCE_SPACE_CREATE_INFO,
                                      .referenceSpaceType = XR_REFERENCE_SPACE_TYPE_LOCAL,
                                      .poseInReferenceSpace.orientation.w = 1};
    XR(xrCreateReferenceSpace(session, &vi2, &view));
    XrSessionBeginInfo sb = {.type = XR_TYPE_SESSION_BEGIN_INFO,
                             .primaryViewConfigurationType = XR_VIEW_CONFIGURATION_TYPE_PRIMARY_STEREO};
    for (;;) {
        XrEventDataBuffer ev = {.type = XR_TYPE_EVENT_DATA_BUFFER};
        XrResult event = xrPollEvent(x, &ev);
        if (event == XR_EVENT_UNAVAILABLE) {
            usleep(10000);
            continue;
        }
        XR(event);
        if (ev.type == XR_TYPE_EVENT_DATA_SESSION_STATE_CHANGED &&
            ((XrEventDataSessionStateChanged *)&ev)->state == XR_SESSION_STATE_READY)
            break;
    }
    XR(xrBeginSession(session, &sb));
    uint32_t nformat = 0;
    XR(xrEnumerateSwapchainFormats(session, 0, &nformat, NULL));
    int64_t *formats = calloc(nformat, sizeof(*formats));
    if (!formats) {
        perror("calloc swapchain formats");
        return 1;
    }
    XR(xrEnumerateSwapchainFormats(session, nformat, &nformat, formats));
    uint32_t color_index = 0;
    while (color_index < nformat && formats[color_index] != VK_FORMAT_R8G8B8A8_SRGB &&
           formats[color_index] != VK_FORMAT_B8G8R8A8_SRGB)
        ++color_index;
    if (color_index == nformat) {
        fputs("No 8-bit sRGB projection swapchain format\n", stderr);
        return 1;
    }
    XrSwapchainCreateInfo sc = {.type = XR_TYPE_SWAPCHAIN_CREATE_INFO,
                                .createFlags = XR_SWAPCHAIN_CREATE_STATIC_IMAGE_BIT,
                                .usageFlags = XR_SWAPCHAIN_USAGE_COLOR_ATTACHMENT_BIT |
                                              XR_SWAPCHAIN_USAGE_TRANSFER_DST_BIT,
                                .format = formats[color_index],
                                .sampleCount = 1,
                                .width = 400,
                                .height = 300,
                                .faceCount = 1,
                                .arraySize = 1,
                                .mipCount = 1};
    if (depth_test) {
        uint32_t i = 0;
        while (i < nformat && formats[i] != VK_FORMAT_D32_SFLOAT)
            ++i;
        if (i == nformat) {
            fputs("No D32_SFLOAT projection depth swapchain format\n", stderr);
            return 1;
        }
    }
    free(formats);
    XrSwapchain chain;
    phase = "xrCreateSwapchain static color";
    XR(xrCreateSwapchain(session, &sc, &chain));
    uint32_t image_index, count = 0;
    XR(xrEnumerateSwapchainImages(chain, 0, &count, NULL));
    XrSwapchainImageVulkanKHR *images = calloc(count, sizeof(*images));
    if (!images) {
        perror("calloc swapchain image descriptors");
        return 1;
    }
    for (unsigned idx = 0; idx < count; idx++)
        images[idx].type = XR_TYPE_SWAPCHAIN_IMAGE_VULKAN_KHR;
    XR(xrEnumerateSwapchainImages(chain, count, &count, (XrSwapchainImageBaseHeader *)images));
    XrSwapchainImageAcquireInfo acquire = {.type = XR_TYPE_SWAPCHAIN_IMAGE_ACQUIRE_INFO};
    XR(xrAcquireSwapchainImage(chain, &acquire, &image_index));
    XrSwapchainImageWaitInfo wi = {.type = XR_TYPE_SWAPCHAIN_IMAGE_WAIT_INFO,
                                   .timeout = XR_INFINITE_DURATION};
    XR(xrWaitSwapchainImage(chain, &wi));
    XrSwapchain depth_chain = XR_NULL_HANDLE;
    XrSwapchainCreateInfo depth_sc = sc;
    VkImage depth_image = VK_NULL_HANDLE;
    if (depth_test) {
        depth_sc.format = VK_FORMAT_D32_SFLOAT;
        depth_sc.usageFlags = XR_SWAPCHAIN_USAGE_DEPTH_STENCIL_ATTACHMENT_BIT | XR_SWAPCHAIN_USAGE_SAMPLED_BIT;
        XR(xrCreateSwapchain(session, &depth_sc, &depth_chain));
        uint32_t depth_count, depth_index;
        XR(xrEnumerateSwapchainImages(depth_chain, 0, &depth_count, NULL));
        XrSwapchainImageVulkanKHR *desc = calloc(depth_count, sizeof(*desc));
        if (!desc)
            return 1;
        for (unsigned i = 0; i < depth_count; ++i)
            desc[i].type = XR_TYPE_SWAPCHAIN_IMAGE_VULKAN_KHR;
        XR(xrEnumerateSwapchainImages(depth_chain, depth_count, &depth_count,
                                    (XrSwapchainImageBaseHeader *)desc));
        XR(xrAcquireSwapchainImage(depth_chain, &acquire, &depth_index));
        XR(xrWaitSwapchainImage(depth_chain, &wi));
        depth_image = desc[depth_index].image;
        free(desc);
    }
    VkCommandPoolCreateInfo pci = {.sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,
                                   .queueFamilyIndex = family};
    VkCommandPool pool;
    VK(vkCreateCommandPool(vd, &pci, NULL, &pool));
    VkCommandBufferAllocateInfo ai = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,
                                      .commandPool = pool,
                                      .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY,
                                      .commandBufferCount = 1};
    VkCommandBuffer cmd;
    VK(vkAllocateCommandBuffers(vd, &ai, &cmd));
    VkCommandBufferBeginInfo bi = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    VK(vkBeginCommandBuffer(cmd, &bi));
    struct atlas_target atlas = {0};
    struct atlas_target depth_target = {0};
    if (layers_test || depth_test) {
        if (record_atlas(vd, images[image_index].image, (VkFormat)sc.format,
                         sc.width, sc.height, cmd, &atlas, depth_test))
            return 1;
    } else {
        VkImageMemoryBarrier bar = {.sType = VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER,
                                    .oldLayout = VK_IMAGE_LAYOUT_UNDEFINED,
                                    .newLayout = VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL,
                                    .dstAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT,
                                    .srcQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED,
                                    .dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED,
                                    .image = images[image_index].image,
                                    .subresourceRange = {.aspectMask = VK_IMAGE_ASPECT_COLOR_BIT,
                                                         .levelCount = 1,
                                                         .layerCount = 1}};
        phase = "initialize static projection color";
        vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, VK_PIPELINE_STAGE_TRANSFER_BIT, 0, 0,
                             NULL, 0, NULL, 1, &bar);
        const VkClearColorValue color = {.float32 = {0.03f, 0.18f, 0.34f, 1.0f}};
        vkCmdClearColorImage(cmd, bar.image, VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL, &color, 1,
                             &bar.subresourceRange);
        bar.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
        bar.dstAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT;
        bar.oldLayout = VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;
        bar.newLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL;
        vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TRANSFER_BIT,
                             VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT, 0, 0, NULL, 0, NULL, 1, &bar);
    }
    if (depth_test && record_depth_atlas(vd, depth_image, &depth_sc, cmd, &depth_target))
        return 1;
    VK(vkEndCommandBuffer(cmd));
    VkQueue queue;
    vkGetDeviceQueue(vd, family, 0, &queue);
    VkFenceCreateInfo fci = {.sType = VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    VkFence fence;
    VK(vkCreateFence(vd, &fci, NULL, &fence));
    VkSubmitInfo sub = {
        .sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &cmd};
    VK(vkQueueSubmit(queue, 1, &sub, fence));
    VK(vkWaitForFences(vd, 1, &fence, VK_TRUE, UINT64_MAX));
    if (depth_test) {
        vkDestroyFramebuffer(vd, depth_target.framebuffer, NULL);
        vkDestroyRenderPass(vd, depth_target.pass, NULL);
        vkDestroyImageView(vd, depth_target.view, NULL);
    }
    if (layers_test || depth_test) {
        vkDestroyFramebuffer(vd, atlas.framebuffer, NULL);
        vkDestroyRenderPass(vd, atlas.pass, NULL);
        vkDestroyImageView(vd, atlas.view, NULL);
    }
    vkDestroyFence(vd, fence, NULL);
    vkDestroyCommandPool(vd, pool, NULL);
    free(images);
    XrSwapchainImageReleaseInfo ri = {.type = XR_TYPE_SWAPCHAIN_IMAGE_RELEASE_INFO};
    XR(xrReleaseSwapchainImage(chain, &ri));
    XrCompositionLayerProjectionView eyes[2] = {
        {.type = XR_TYPE_COMPOSITION_LAYER_PROJECTION_VIEW,
         .subImage = {.swapchain = chain, .imageRect.extent = {400, 300}}},
        {.type = XR_TYPE_COMPOSITION_LAYER_PROJECTION_VIEW,
         .subImage = {.swapchain = chain, .imageRect.extent = {400, 300}}}};
    XrCompositionLayerProjection proj = {
        .type = XR_TYPE_COMPOSITION_LAYER_PROJECTION, .space = view, .viewCount = 2, .views = eyes};
    XrCompositionLayerQuad quad = {.type = XR_TYPE_COMPOSITION_LAYER_QUAD, .space = view,
                                   .eyeVisibility = XR_EYE_VISIBILITY_BOTH,
                                   .subImage = {.swapchain = chain, .imageRect = atlas_rects[2]},
                                   .pose = {.orientation.w = 1, .position.z = -1.5f},
                                   .size = {.width = 0.60f, .height = 0.45f}};
    const XrCompositionLayerBaseHeader *layers[] = {(const XrCompositionLayerBaseHeader *)&proj,
                                                    (const XrCompositionLayerBaseHeader *)&quad};
    XrCompositionLayerDepthInfoKHR depth[2];
    if (depth_test) {
        XR(xrReleaseSwapchainImage(depth_chain, &ri));
        proj.layerFlags = XR_COMPOSITION_LAYER_BLEND_TEXTURE_SOURCE_ALPHA_BIT |
                          XR_COMPOSITION_LAYER_UNPREMULTIPLIED_ALPHA_BIT;
        for (unsigned eye = 0; eye < 2; ++eye) {
            depth[eye] = (XrCompositionLayerDepthInfoKHR){
                .type = XR_TYPE_COMPOSITION_LAYER_DEPTH_INFO_KHR,
                .subImage = {.swapchain = depth_chain, .imageRect = atlas_rects[eye]},
                .minDepth = 0.0f, .maxDepth = 1.0f, .nearZ = .2f, .farZ = 8.0f,
            };
            eyes[eye].next = &depth[eye];
        }
    }
    if (layers_test || depth_test) {
        eyes[0].subImage.imageRect = atlas_rects[0];
        eyes[1].subImage.imageRect = atlas_rects[1];
    }
    unsigned layer_frames[3] = {0};
    unsigned sent = 0;
    const unsigned attempt_limit = sustained ? 12000 : 2400;
    const int64_t min_duration_ns = sustained ? INT64_C(62000000000) : 0;
    int64_t first_frame_ns = -1;
    int64_t elapsed_ns = 0;
    for (unsigned attempts = 0;
         attempts < attempt_limit && (sent < 1200 || elapsed_ns < min_duration_ns);
         attempts++) {
        XrEventDataBuffer pump = {.type = XR_TYPE_EVENT_DATA_BUFFER};
        XrResult evr;
        while ((evr = xrPollEvent(x, &pump)) == XR_SUCCESS) {
            if (pump.type == XR_TYPE_EVENT_DATA_SESSION_STATE_CHANGED)
                fprintf(stderr, "state=%d\n", ((XrEventDataSessionStateChanged *)&pump)->state);
            pump.type = XR_TYPE_EVENT_DATA_BUFFER;
        }
        if (evr != XR_EVENT_UNAVAILABLE)
            return 1;
        XrFrameWaitInfo fw = {.type = XR_TYPE_FRAME_WAIT_INFO};
        XrFrameState fs = {.type = XR_TYPE_FRAME_STATE};
        XR(xrWaitFrame(session, &fw, &fs));
        XrFrameBeginInfo fb = {.type = XR_TYPE_FRAME_BEGIN_INFO};
        XR(xrBeginFrame(session, &fb));
        XrViewLocateInfo loc = {.type = XR_TYPE_VIEW_LOCATE_INFO,
                                .viewConfigurationType = XR_VIEW_CONFIGURATION_TYPE_PRIMARY_STEREO,
                                .displayTime = fs.predictedDisplayTime,
                                .space = view};
        XrViewState vs = {.type = XR_TYPE_VIEW_STATE};
        XrView coords[2] = {{.type = XR_TYPE_VIEW}, {.type = XR_TYPE_VIEW}};
        uint32_t eye_count;
        XR(xrLocateViews(session, &loc, &vs, 2, &eye_count, coords));
        if (eye_count != 2)
            return 1;
        for (unsigned which = 0; which < 2; which++) {
            eyes[which].pose = coords[which].pose;
            eyes[which].fov = coords[which].fov;
        }
        struct timespec now;
        if (clock_gettime(CLOCK_MONOTONIC, &now) < 0) {
            perror("clock_gettime");
            return 1;
        }
        if (fs.shouldRender) {
            const int64_t frame_ns = (int64_t)now.tv_sec * 1000000000 + now.tv_nsec;
            if (!sent)
                first_frame_ns = frame_ns;
            elapsed_ns = frame_ns - first_frame_ns;
            printf("frame_time_monotonic_ns=%lld predicted=%lld period=%lld loc_flags=%u "
                   "q=%.8g,%.8g,%.8g,%.8g\n",
                   (long long)frame_ns, (long long)fs.predictedDisplayTime,
                   (long long)fs.predictedDisplayPeriod, (unsigned)vs.viewStateFlags,
                   coords[0].pose.orientation.x, coords[0].pose.orientation.y,
                   coords[0].pose.orientation.z, coords[0].pose.orientation.w);
        }
        unsigned layer_count = 1;
        if (layers_test && sent >= 400)
            layer_count = sent < 800 ? 2 : 0;
        XrFrameEndInfo fe = {.type = XR_TYPE_FRAME_END_INFO,
                             .displayTime = fs.predictedDisplayTime,
                             .environmentBlendMode = XR_ENVIRONMENT_BLEND_MODE_OPAQUE,
                             .layerCount = fs.shouldRender ? layer_count : 0,
                             .layers = fs.shouldRender && layer_count ? layers : NULL};
        phase = "xrEndFrame projection";
        XR(xrEndFrame(session, &fe));
        if (fs.shouldRender) {
            ++layer_frames[layer_count];
            sent++;
        }
    }
    if (layers_test) {
        printf("projection=%u projection_plus_quad=%u no_layers=%u static_image_releases=1\n",
               layer_frames[1], layer_frames[2], layer_frames[0]);
    } else
        printf("submitted_projection_frames=%u swapchains=1 application_shaders=0 application_semaphores=0 "
           "application_image_allocations=0\n",
           sent);
    phase = "xrRequestExitSession";
    XR(xrRequestExitSession(session));
    int stopping = 0;
    for (unsigned attempts = 0; attempts < 1000; attempts++) {
        XrEventDataBuffer event = {.type = XR_TYPE_EVENT_DATA_BUFFER};
        XrResult result = xrPollEvent(x, &event);
        if (result == XR_EVENT_UNAVAILABLE) {
            usleep(5000);
            continue;
        }
        XR(result);
        if (event.type == XR_TYPE_EVENT_DATA_SESSION_STATE_CHANGED &&
            ((XrEventDataSessionStateChanged *)&event)->state == XR_SESSION_STATE_STOPPING) {
            stopping = 1;
            break;
        }
    }
    if (!stopping) {
        fprintf(stderr, "xrRequestExitSession did not produce STOPPING\n");
        return 1;
    }
    phase = "xrEndSession";
    XR(xrEndSession(session));
    VK(vkDeviceWaitIdle(vd));
    phase = "xrDestroySwapchain";
    if (depth_test)
        XR(xrDestroySwapchain(depth_chain));
    XR(xrDestroySwapchain(chain));
    XR(xrDestroySpace(view));

    phase = "xrDestroySession";
    XR(xrDestroySession(session));
    phase = "vkDestroyDevice";
    vkDestroyDevice(vd, NULL);
    del(vi, messenger, NULL);
    vkDestroyInstance(vi, NULL);
    XR(xrDestroyInstance(x));
    printf("validation_errors=%u validation_warnings=%u workload=%s\n", errors, warnings,
           layers_test ? "layer_sequence" : (depth_test ? "stereo_depth_alpha" : "stereo_projection"));
    if (layers_test && (layer_frames[0] != 400 || layer_frames[1] != 400 || layer_frames[2] != 400))
        return 2;
    if (sustained) {
        printf("sustained_projection_frames=%u duration_ns=%lld\n", sent, (long long)elapsed_ns);
        return (errors || warnings || sent < 1200 || elapsed_ns < min_duration_ns) ? 2 : 0;
    }
    return (errors || warnings || sent != 1200) ? 2 : 0;
}
