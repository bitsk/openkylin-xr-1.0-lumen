// Linux DMA heap producer and Vulkan consumer, in a single isolated process.
#include <errno.h>
#include <fcntl.h>
#include <inttypes.h>
#include <linux/dma-buf.h>
#include <linux/dma-heap.h>
#include <libdrm/drm.h>
#include <time.h>
#include <stdatomic.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <unistd.h>
#include <vulkan/vulkan.h>
#include "dmabuf-sample-spv.h"

enum { WIDTH = 16, HEIGHT = 8, STRIDE = 256 };
static void vk_check(VkResult result, const char *operation)
{
    if (result != VK_SUCCESS) {
        fprintf(stderr, "%s: VkResult=%d\n", operation, result);
        exit(EXIT_FAILURE);
    }
}
#define VK(call) vk_check((call), #call)

static void fail(const char *operation)
{
    perror(operation);
    exit(EXIT_FAILURE);
}

// The two DRM file descriptions model independent client and consumer handles.
// Each shares opaque timeline object FDs. Only sync_file FDs enter Vulkan.

static uint32_t new_syncobj(int drm)
{
    struct drm_syncobj_create create = {0};
    if (ioctl(drm, DRM_IOCTL_SYNCOBJ_CREATE, &create) < 0) fail("create DRM syncobj");
    return create.handle;
}

static void destroy_syncobj(int drm, uint32_t handle)
{
    struct drm_syncobj_destroy destroy = { .handle = handle };
    if (ioctl(drm, DRM_IOCTL_SYNCOBJ_DESTROY, &destroy) < 0) fail("destroy DRM syncobj");
}

static int export_fd(int drm, uint32_t handle, uint32_t flags)
{
    struct drm_syncobj_handle object = { .handle = handle, .flags = flags };
    if (ioctl(drm, DRM_IOCTL_SYNCOBJ_HANDLE_TO_FD, &object) < 0) fail("export DRM syncobj FD");
    return object.fd;
}

static uint32_t share_timeline(int client, int consumer, uint32_t handle)
{
    int fd = export_fd(client, handle, 0);
    struct drm_syncobj_handle object = { .fd = fd };
    if (ioctl(consumer, DRM_IOCTL_SYNCOBJ_FD_TO_HANDLE, &object) < 0) fail("import opaque timeline FD");
    if (close(fd) < 0) fail("close shared timeline FD");
    return object.handle;
}

static void transfer(int drm, uint32_t src, uint64_t src_point, uint32_t dst, uint64_t dst_point)
{
    struct drm_syncobj_transfer op = { .src_handle = src, .src_point = src_point,
        .dst_handle = dst, .dst_point = dst_point };
    if (ioctl(drm, DRM_IOCTL_SYNCOBJ_TRANSFER, &op) < 0) fail("transfer syncobj point");
}

static void wait_point(int drm, uint32_t handle, uint64_t point)
{
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) < 0) fail("read monotonic clock");
    struct drm_syncobj_timeline_wait wait = { .handles = (uintptr_t)&handle, .points = (uintptr_t)&point,
        .count_handles = 1, .timeout_nsec = (now.tv_sec + 10) * INT64_C(1000000000) + now.tv_nsec };
    if (ioctl(drm, DRM_IOCTL_SYNCOBJ_TIMELINE_WAIT, &wait) < 0) fail("client wait for release point");
}

static uint32_t pattern(unsigned x, unsigned y)
{
    return (17u * x) | ((29u * y) << 8) | ((x + 3u * y) << 16) | (255u << 24);
}

static int create_pixels(const char *heap_path, VkDeviceSize size)
{
    int heap = open(heap_path, O_RDONLY | O_CLOEXEC);
    if (heap < 0) fail("open selected DMA heap");
    struct dma_heap_allocation_data allocation = { .len = size, .fd_flags = O_RDWR | O_CLOEXEC };
    if (ioctl(heap, DMA_HEAP_IOCTL_ALLOC, &allocation) < 0) fail("allocate DMA-BUF");
    if (close(heap) < 0) fail("close DMA heap");
    int fd = (int)allocation.fd;
    unsigned char *bytes = mmap(NULL, size, PROT_WRITE | PROT_READ, MAP_SHARED, fd, 0);
    if (bytes == MAP_FAILED) fail("map DMA-BUF for the producer");
    struct dma_buf_sync sync = { .flags = DMA_BUF_SYNC_START | DMA_BUF_SYNC_WRITE };
    if (ioctl(fd, DMA_BUF_IOCTL_SYNC, &sync) < 0) fail("begin CPU producer access");
    memset(bytes, 0x55, size);
    for (unsigned y = 0; y < HEIGHT; ++y) {
        for (unsigned x = 0; x < WIDTH; ++x) {
            uint32_t pixel = pattern(x, y);
            memcpy(bytes + STRIDE * y + x * 4, &pixel, sizeof(pixel));
        }
    }
    sync.flags = DMA_BUF_SYNC_END | DMA_BUF_SYNC_WRITE;
    if (ioctl(fd, DMA_BUF_IOCTL_SYNC, &sync) < 0) fail("finish CPU producer access");
    if (munmap(bytes, size) < 0) fail("unmap producer DMA-BUF");
    return fd;
}

static uint32_t memory_type(VkPhysicalDevice gpu, uint32_t bits, VkMemoryPropertyFlags flags)
{
    VkPhysicalDeviceMemoryProperties properties;
    vkGetPhysicalDeviceMemoryProperties(gpu, &properties);
    for (uint32_t i = 0; i < properties.memoryTypeCount; ++i)
        if ((bits & (1u << i)) && (properties.memoryTypes[i].propertyFlags & flags) == flags)
            return i;
    fprintf(stderr, "no compatible Vulkan memory type for mask 0x%x and flags 0x%x\n", bits, flags);
    exit(EXIT_FAILURE);
}

static atomic_uint warnings, errors;

static VKAPI_ATTR VkBool32 VKAPI_CALL validate(VkDebugUtilsMessageSeverityFlagBitsEXT severity,
    VkDebugUtilsMessageTypeFlagsEXT type, const VkDebugUtilsMessengerCallbackDataEXT *data, void *user)
{
    (void)type;
    (void)user;
    if (severity & VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT) ++errors;
    else ++warnings;
    fprintf(stderr, "validation: %s\n", data->pMessage);
    return VK_FALSE;
}

int main(int argc, char **argv)
{
    if (argc != 3) { fprintf(stderr, "usage: dmabuf-sample DMA_HEAP DRM_RENDER_NODE\n"); return EXIT_FAILURE; }
    VkApplicationInfo app = { .sType = VK_STRUCTURE_TYPE_APPLICATION_INFO,
        .pApplicationName = "lumen-dmabuf-sample", .apiVersion = VK_API_VERSION_1_2 };
    const char *layer = "VK_LAYER_KHRONOS_validation";
    const char *debug = VK_EXT_DEBUG_UTILS_EXTENSION_NAME;
    VkDebugUtilsMessengerCreateInfoEXT callback = { .sType = VK_STRUCTURE_TYPE_DEBUG_UTILS_MESSENGER_CREATE_INFO_EXT,
        .messageSeverity = VK_DEBUG_UTILS_MESSAGE_SEVERITY_WARNING_BIT_EXT | VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT,
        .messageType = VK_DEBUG_UTILS_MESSAGE_TYPE_GENERAL_BIT_EXT | VK_DEBUG_UTILS_MESSAGE_TYPE_VALIDATION_BIT_EXT |
                       VK_DEBUG_UTILS_MESSAGE_TYPE_PERFORMANCE_BIT_EXT, .pfnUserCallback = validate };
    VkInstanceCreateInfo instance_info = { .sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, .pApplicationInfo = &app,
        .pNext = &callback, .enabledLayerCount = 1, .ppEnabledLayerNames = &layer,
        .enabledExtensionCount = 1, .ppEnabledExtensionNames = &debug };
    VkInstance instance;
    VK(vkCreateInstance(&instance_info, NULL, &instance));
    PFN_vkCreateDebugUtilsMessengerEXT create_messenger =
        (PFN_vkCreateDebugUtilsMessengerEXT)vkGetInstanceProcAddr(instance, "vkCreateDebugUtilsMessengerEXT");
    PFN_vkDestroyDebugUtilsMessengerEXT destroy_messenger =
        (PFN_vkDestroyDebugUtilsMessengerEXT)vkGetInstanceProcAddr(instance, "vkDestroyDebugUtilsMessengerEXT");
    if (!create_messenger || !destroy_messenger) { fprintf(stderr, "debug utils unavailable\n"); return EXIT_FAILURE; }
    VkDebugUtilsMessengerEXT messenger;
    VK(create_messenger(instance, &callback, NULL, &messenger));
    uint32_t count = 0;
    VK(vkEnumeratePhysicalDevices(instance, &count, NULL));
    if (count != 1) { fprintf(stderr, "select one Vulkan device using its ICD manifest\n"); return EXIT_FAILURE; }
    VkPhysicalDevice gpu;
    VK(vkEnumeratePhysicalDevices(instance, &count, &gpu));
    vkGetPhysicalDeviceQueueFamilyProperties(gpu, &count, NULL);
    VkQueueFamilyProperties *families = calloc(count, sizeof(*families));
    if (!families) fail("allocate queue families");
    vkGetPhysicalDeviceQueueFamilyProperties(gpu, &count, families);
    uint32_t family = 0;
    while (family < count && !(families[family].queueFlags & VK_QUEUE_COMPUTE_BIT)) ++family;
    free(families);
    if (family == count) { fprintf(stderr, "no compute queue\n"); return EXIT_FAILURE; }
    const float priority = 1.0f;
    VkDeviceQueueCreateInfo queue_info = { .sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,
        .queueFamilyIndex = family, .queueCount = 1, .pQueuePriorities = &priority };
    const char *extensions[] = { VK_KHR_EXTERNAL_MEMORY_FD_EXTENSION_NAME,
        VK_EXT_EXTERNAL_MEMORY_DMA_BUF_EXTENSION_NAME, VK_EXT_IMAGE_DRM_FORMAT_MODIFIER_EXTENSION_NAME,
        VK_EXT_QUEUE_FAMILY_FOREIGN_EXTENSION_NAME, VK_KHR_EXTERNAL_SEMAPHORE_FD_EXTENSION_NAME };
    VkDeviceCreateInfo device_info = { .sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,
        .queueCreateInfoCount = 1, .pQueueCreateInfos = &queue_info,
        .enabledExtensionCount = sizeof(extensions)/sizeof(extensions[0]), .ppEnabledExtensionNames = extensions };
    VkDevice device;
    VK(vkCreateDevice(gpu, &device_info, NULL, &device));
    VkQueue queue;
    vkGetDeviceQueue(device, family, 0, &queue);

    VkSubresourceLayout plane = { .offset = 0, .rowPitch = STRIDE };
    VkImageDrmFormatModifierExplicitCreateInfoEXT linear = {
        .sType = VK_STRUCTURE_TYPE_IMAGE_DRM_FORMAT_MODIFIER_EXPLICIT_CREATE_INFO_EXT,
        .drmFormatModifier = 0, .drmFormatModifierPlaneCount = 1, .pPlaneLayouts = &plane };
    VkExternalMemoryImageCreateInfo external = { .sType = VK_STRUCTURE_TYPE_EXTERNAL_MEMORY_IMAGE_CREATE_INFO,
        .pNext = &linear, .handleTypes = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT };
    VkImageCreateInfo image_info = { .sType = VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO, .pNext = &external,
        .imageType = VK_IMAGE_TYPE_2D, .format = VK_FORMAT_R8G8B8A8_UNORM,
        .extent = {WIDTH, HEIGHT, 1}, .mipLevels = 1, .arrayLayers = 1, .samples = VK_SAMPLE_COUNT_1_BIT,
        .tiling = VK_IMAGE_TILING_DRM_FORMAT_MODIFIER_EXT, .usage = VK_IMAGE_USAGE_SAMPLED_BIT };
    VkImage image;
    VK(vkCreateImage(device, &image_info, NULL, &image));
    VkMemoryRequirements req;
    vkGetImageMemoryRequirements(device, image, &req);
    VkDeviceSize length = req.size > STRIDE * HEIGHT ? req.size : STRIDE * HEIGHT;
    int fd = create_pixels(argv[1], length);
    int client = open(argv[2], O_RDWR | O_CLOEXEC);
    if (client < 0) fail("client open DRM render node");
    int consumer = open(argv[2], O_RDWR | O_CLOEXEC);
    if (consumer < 0) fail("consumer open DRM render node");
    const uint32_t ready = new_syncobj(client), released = new_syncobj(client);
    const uint32_t acquire_timeline = share_timeline(client, consumer, ready);
    const uint32_t release = share_timeline(client, consumer, released);
    uint64_t acquire_point = 7;
    struct drm_syncobj_timeline_array signal = { .handles = (uintptr_t)&ready,
        .points = (uintptr_t)&acquire_point, .count_handles = 1 };
    if (ioctl(client, DRM_IOCTL_SYNCOBJ_TIMELINE_SIGNAL, &signal) < 0) fail("signal completed producer writes");
    uint32_t binary = new_syncobj(consumer);
    transfer(consumer, acquire_timeline, acquire_point, binary, 0);
    int acquire_file = export_fd(consumer, binary, DRM_SYNCOBJ_HANDLE_TO_FD_FLAGS_EXPORT_SYNC_FILE);
    destroy_syncobj(consumer, binary);
    VkSemaphoreCreateInfo sem_info = { .sType = VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO };
    VkSemaphore wait_sem, done_sem;
    VK(vkCreateSemaphore(device, &sem_info, NULL, &wait_sem));
    VkExportSemaphoreCreateInfo export_sem = { .sType = VK_STRUCTURE_TYPE_EXPORT_SEMAPHORE_CREATE_INFO,
        .handleTypes = VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_SYNC_FD_BIT };
    sem_info.pNext = &export_sem;
    VK(vkCreateSemaphore(device, &sem_info, NULL, &done_sem));
    VkImportSemaphoreFdInfoKHR import_sem = { .sType = VK_STRUCTURE_TYPE_IMPORT_SEMAPHORE_FD_INFO_KHR,
        .semaphore = wait_sem, .flags = VK_SEMAPHORE_IMPORT_TEMPORARY_BIT,
        .handleType = VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_SYNC_FD_BIT, .fd = acquire_file };
    PFN_vkImportSemaphoreFdKHR import_semaphore =
        (PFN_vkImportSemaphoreFdKHR)vkGetDeviceProcAddr(device, "vkImportSemaphoreFdKHR");
    PFN_vkGetSemaphoreFdKHR get_semaphore =
        (PFN_vkGetSemaphoreFdKHR)vkGetDeviceProcAddr(device, "vkGetSemaphoreFdKHR");
    if (!import_semaphore || !get_semaphore) { fprintf(stderr, "external semaphore FD functions unavailable\n"); return EXIT_FAILURE; }
    VK(import_semaphore(device, &import_sem));
    VkMemoryFdPropertiesKHR fd_props = { .sType = VK_STRUCTURE_TYPE_MEMORY_FD_PROPERTIES_KHR };
    PFN_vkGetMemoryFdPropertiesKHR fd_props_fn =
        (PFN_vkGetMemoryFdPropertiesKHR)vkGetDeviceProcAddr(device, "vkGetMemoryFdPropertiesKHR");
    if (!fd_props_fn) { fprintf(stderr, "vkGetMemoryFdPropertiesKHR unavailable\n"); return EXIT_FAILURE; }
    VK(fd_props_fn(device, VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT, fd, &fd_props));
    VkMemoryDedicatedAllocateInfo dedicated = { .sType = VK_STRUCTURE_TYPE_MEMORY_DEDICATED_ALLOCATE_INFO, .image = image };
    VkImportMemoryFdInfoKHR import = { .sType = VK_STRUCTURE_TYPE_IMPORT_MEMORY_FD_INFO_KHR, .pNext = &dedicated,
        .handleType = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT, .fd = fd };
    VkMemoryAllocateInfo allocate = { .sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO, .pNext = &import, .allocationSize = length,
        .memoryTypeIndex = memory_type(gpu, req.memoryTypeBits & fd_props.memoryTypeBits, 0) };
    VkDeviceMemory imported;
    VK(vkAllocateMemory(device, &allocate, NULL, &imported)); // The Vulkan device now owns fd.
    VK(vkBindImageMemory(device, image, imported, 0));
    VkImageSubresourceRange range = { .aspectMask = VK_IMAGE_ASPECT_COLOR_BIT, .levelCount = 1, .layerCount = 1 };
    VkImageViewCreateInfo view_info = { .sType = VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO, .image = image,
        .viewType = VK_IMAGE_VIEW_TYPE_2D, .format = image_info.format, .subresourceRange = range };
    VkImageView view;
    VK(vkCreateImageView(device, &view_info, NULL, &view));
    VkSamplerCreateInfo sampler_info = { .sType = VK_STRUCTURE_TYPE_SAMPLER_CREATE_INFO,
        .addressModeU = VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE, .addressModeV = VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE,
        .addressModeW = VK_SAMPLER_ADDRESS_MODE_CLAMP_TO_EDGE };
    VkSampler sampler;
    VK(vkCreateSampler(device, &sampler_info, NULL, &sampler));

    VkBufferCreateInfo buffer_info = { .sType = VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,
        .size = WIDTH * HEIGHT * 4, .usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT };
    VkBuffer output;
    VK(vkCreateBuffer(device, &buffer_info, NULL, &output));
    vkGetBufferMemoryRequirements(device, output, &req);
    allocate.pNext = NULL;
    allocate.allocationSize = req.size;
    allocate.memoryTypeIndex = memory_type(gpu, req.memoryTypeBits,
        VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
    VkDeviceMemory output_memory;
    VK(vkAllocateMemory(device, &allocate, NULL, &output_memory));
    VK(vkBindBufferMemory(device, output, output_memory, 0));
    VkDescriptorSetLayoutBinding bindings[] = {
        { .binding = 0, .descriptorType = VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER, .descriptorCount = 1, .stageFlags = VK_SHADER_STAGE_COMPUTE_BIT },
        { .binding = 1, .descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, .descriptorCount = 1, .stageFlags = VK_SHADER_STAGE_COMPUTE_BIT }
    };
    VkDescriptorSetLayoutCreateInfo set_info = { .sType = VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,
        .bindingCount = 2, .pBindings = bindings };
    VkDescriptorSetLayout layout;
    VK(vkCreateDescriptorSetLayout(device, &set_info, NULL, &layout));
    VkPipelineLayoutCreateInfo pl_info = { .sType = VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,
        .setLayoutCount = 1, .pSetLayouts = &layout };
    VkPipelineLayout pl;
    VK(vkCreatePipelineLayout(device, &pl_info, NULL, &pl));
    VkShaderModuleCreateInfo shader_info = { .sType = VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,
        .codeSize = sizeof(sample_spv), .pCode = sample_spv };
    VkShaderModule shader;
    VK(vkCreateShaderModule(device, &shader_info, NULL, &shader));
    VkComputePipelineCreateInfo pipe_info = { .sType = VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO,
        .stage = { .sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,
            .stage = VK_SHADER_STAGE_COMPUTE_BIT, .module = shader, .pName = "main" }, .layout = pl };
    VkPipeline pipeline;
    VK(vkCreateComputePipelines(device, VK_NULL_HANDLE, 1, &pipe_info, NULL, &pipeline));
    VkDescriptorPoolSize sizes[] = {{VK_DESCRIPTOR_TYPE_COMBINED_IMAGE_SAMPLER, 1}, {VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1}};
    VkDescriptorPoolCreateInfo pool_info = { .sType = VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,
        .maxSets = 1, .poolSizeCount = 2, .pPoolSizes = sizes };
    VkDescriptorPool pool;
    VK(vkCreateDescriptorPool(device, &pool_info, NULL, &pool));
    VkDescriptorSetAllocateInfo set_alloc = { .sType = VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,
        .descriptorPool = pool, .descriptorSetCount = 1, .pSetLayouts = &layout };
    VkDescriptorSet set;
    VK(vkAllocateDescriptorSets(device, &set_alloc, &set));
    VkDescriptorImageInfo image_desc = { .sampler = sampler, .imageView = view, .imageLayout = VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL };
    VkDescriptorBufferInfo buf_desc = { .buffer = output, .range = buffer_info.size };
    VkWriteDescriptorSet writes[] = {
        { .sType = VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, .dstSet = set, .dstBinding = 0,
          .descriptorCount = 1, .descriptorType = bindings[0].descriptorType, .pImageInfo = &image_desc },
        { .sType = VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET, .dstSet = set, .dstBinding = 1,
          .descriptorCount = 1, .descriptorType = bindings[1].descriptorType, .pBufferInfo = &buf_desc }
    };
    vkUpdateDescriptorSets(device, 2, writes, 0, NULL);
    VkCommandPoolCreateInfo cmd_pool_info = { .sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, .queueFamilyIndex = family };
    VkCommandPool cmd_pool;
    VK(vkCreateCommandPool(device, &cmd_pool_info, NULL, &cmd_pool));
    VkCommandBufferAllocateInfo cmd_alloc = { .sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,
        .commandPool = cmd_pool, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY, .commandBufferCount = 1 };
    VkCommandBuffer cmd;
    VK(vkAllocateCommandBuffers(device, &cmd_alloc, &cmd));
    VkCommandBufferBeginInfo begin = { .sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO };
    VK(vkBeginCommandBuffer(cmd, &begin));
    VkImageMemoryBarrier acquire = { .sType = VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER,
        .dstAccessMask = VK_ACCESS_SHADER_READ_BIT, .oldLayout = VK_IMAGE_LAYOUT_GENERAL,
        .newLayout = VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL, .srcQueueFamilyIndex = VK_QUEUE_FAMILY_FOREIGN_EXT,
        .dstQueueFamilyIndex = family, .image = image, .subresourceRange = range };
    vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,
        0, 0, NULL, 0, NULL, 1, &acquire);
    vkCmdBindPipeline(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pipeline);
    vkCmdBindDescriptorSets(cmd, VK_PIPELINE_BIND_POINT_COMPUTE, pl, 0, 1, &set, 0, NULL);
    vkCmdDispatch(cmd, WIDTH, HEIGHT, 1);
    VkMemoryBarrier readback = { .sType = VK_STRUCTURE_TYPE_MEMORY_BARRIER,
        .srcAccessMask = VK_ACCESS_SHADER_WRITE_BIT, .dstAccessMask = VK_ACCESS_HOST_READ_BIT };
    vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, VK_PIPELINE_STAGE_HOST_BIT,
        0, 1, &readback, 0, NULL, 0, NULL);
    VkImageMemoryBarrier give_back = { .sType = VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER,
        .srcAccessMask = VK_ACCESS_SHADER_READ_BIT, .oldLayout = VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL,
        .newLayout = VK_IMAGE_LAYOUT_GENERAL, .srcQueueFamilyIndex = family,
        .dstQueueFamilyIndex = VK_QUEUE_FAMILY_FOREIGN_EXT, .image = image, .subresourceRange = range };
    vkCmdPipelineBarrier(cmd, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,
        0, 0, NULL, 0, NULL, 1, &give_back);
    VK(vkEndCommandBuffer(cmd));
    VkFenceCreateInfo fence_info = { .sType = VK_STRUCTURE_TYPE_FENCE_CREATE_INFO };
    VkFence fence;
    VK(vkCreateFence(device, &fence_info, NULL, &fence));
    VkPipelineStageFlags stage = VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT;
    VkSubmitInfo submit = { .sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &cmd,
        .waitSemaphoreCount = 1, .pWaitSemaphores = &wait_sem, .pWaitDstStageMask = &stage,
        .signalSemaphoreCount = 1, .pSignalSemaphores = &done_sem };
    VK(vkQueueSubmit(queue, 1, &submit, fence));
    VkSemaphoreGetFdInfoKHR get = { .sType = VK_STRUCTURE_TYPE_SEMAPHORE_GET_FD_INFO_KHR,
        .semaphore = done_sem, .handleType = VK_EXTERNAL_SEMAPHORE_HANDLE_TYPE_SYNC_FD_BIT };
    int completion_fd;
    VK(get_semaphore(device, &get, &completion_fd));
    if (completion_fd == -1) {
        // VK_KHR_external_semaphore_fd represents an already signalled payload with -1.
        uint64_t point = 11;
        struct drm_syncobj_timeline_array done = { .handles = (uintptr_t)&release,
            .points = (uintptr_t)&point, .count_handles = 1 };
        if (ioctl(consumer, DRM_IOCTL_SYNCOBJ_TIMELINE_SIGNAL, &done) < 0) fail("signal completed GPU release");
    } else {
        binary = new_syncobj(consumer);
        struct drm_syncobj_handle completion = { .handle = binary, .fd = completion_fd,
            .flags = DRM_SYNCOBJ_FD_TO_HANDLE_FLAGS_IMPORT_SYNC_FILE };
        if (ioctl(consumer, DRM_IOCTL_SYNCOBJ_FD_TO_HANDLE, &completion) < 0) fail("import GPU completion sync_file");
        if (close(completion_fd) < 0) fail("close completion sync_file");
        transfer(consumer, binary, 0, release, 11);
        destroy_syncobj(consumer, binary);
    }
    wait_point(client, released, 11);
    printf("acquire_point=7 sampled_release_point=11 client_wait=complete\n");
    VK(vkWaitForFences(device, 1, &fence, VK_TRUE, UINT64_C(10000000000)));
    void *mapped;
    VK(vkMapMemory(device, output_memory, 0, buffer_info.size, 0, &mapped));
    const uint32_t *pixels = mapped;
    for (unsigned y = 0; y < HEIGHT; ++y) {
        for (unsigned x = 0; x < WIDTH; ++x) {
            if (pixels[y * WIDTH + x] != pattern(x, y)) {
                fprintf(stderr, "sample (%u,%u): got %08" PRIx32 ", expected %08" PRIx32 "\n",
                    x, y, pixels[y * WIDTH + x], pattern(x, y));
                return EXIT_FAILURE;
            }
        }
    }
    vkUnmapMemory(device, output_memory);
    destroy_syncobj(consumer, release);
    destroy_syncobj(consumer, acquire_timeline);
    destroy_syncobj(client, released);
    destroy_syncobj(client, ready);
    if (close(consumer) < 0 || close(client) < 0) fail("close DRM render node");
    vkDestroySemaphore(device, done_sem, NULL);
    vkDestroySemaphore(device, wait_sem, NULL);
    vkDestroyFence(device, fence, NULL);
    vkDestroyCommandPool(device, cmd_pool, NULL);
    vkDestroyDescriptorPool(device, pool, NULL);
    vkDestroyPipeline(device, pipeline, NULL);
    vkDestroyShaderModule(device, shader, NULL);
    vkDestroyPipelineLayout(device, pl, NULL);
    vkDestroyDescriptorSetLayout(device, layout, NULL);
    vkDestroyBuffer(device, output, NULL);
    vkFreeMemory(device, output_memory, NULL);
    vkDestroySampler(device, sampler, NULL);
    vkDestroyImageView(device, view, NULL);
    vkDestroyImage(device, image, NULL);
    vkFreeMemory(device, imported, NULL);
    vkDestroyDevice(device, NULL);
    destroy_messenger(instance, messenger, NULL);
    vkDestroyInstance(instance, NULL);
    printf("validation_errors=%u validation_warnings=%u\n", atomic_load(&errors), atomic_load(&warnings));
    if (errors || warnings) return EXIT_FAILURE;
    printf("fourcc=AB24 modifier=LINEAR planes=1 stride=%d sampled=%d matches=%d\n", STRIDE, WIDTH * HEIGHT, WIDTH * HEIGHT);
    return EXIT_SUCCESS;
}
