#include <vulkan/vulkan.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void require_vk(VkResult result, const char *operation)
{
    if (result != VK_SUCCESS) {
        fprintf(stderr, "%s: VkResult=%d\n", operation, result);
        exit(EXIT_FAILURE);
    }
}

int main(void)
{
    VkApplicationInfo app = {.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO,
                             .pApplicationName = "lumen-base-audit",
                             .apiVersion = VK_API_VERSION_1_2};
    VkInstanceCreateInfo create = {.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,
                                   .pApplicationInfo = &app};
    VkInstance instance;
    require_vk(vkCreateInstance(&create, NULL, &instance), "vkCreateInstance");
    uint32_t count = 0;
    require_vk(vkEnumeratePhysicalDevices(instance, &count, NULL), "count physical devices");
    if (count == 0) {
        fprintf(stderr, "selected ICD exposes no physical device\n");
        vkDestroyInstance(instance, NULL);
        return EXIT_FAILURE;
    }
    VkPhysicalDevice *devices = calloc(count, sizeof(*devices));
    if (!devices) { perror("physical devices allocation"); return EXIT_FAILURE; }
    require_vk(vkEnumeratePhysicalDevices(instance, &count, devices), "enumerate physical devices");
    for (uint32_t d = 0; d < count; ++d) {
        VkPhysicalDeviceDriverProperties driver = {.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_DRIVER_PROPERTIES};
        VkPhysicalDeviceProperties2 properties = {.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PROPERTIES_2,
                                                  .pNext = &driver};
        vkGetPhysicalDeviceProperties2(devices[d], &properties);
        printf("device=%s driver=%s info=%s\n", properties.properties.deviceName,
               driver.driverName, driver.driverInfo);
        uint32_t extension_count = 0;
        require_vk(vkEnumerateDeviceExtensionProperties(devices[d], NULL, &extension_count, NULL), "count extensions");
        VkExtensionProperties *extensions = calloc(extension_count, sizeof(*extensions));
        if (!extensions) { perror("extensions allocation"); return EXIT_FAILURE; }
        require_vk(vkEnumerateDeviceExtensionProperties(devices[d], NULL, &extension_count, extensions), "enumerate extensions");
        const char *required[] = {"VK_EXT_external_memory_dma_buf", "VK_EXT_image_drm_format_modifier",
                                  "VK_KHR_sampler_ycbcr_conversion", "VK_EXT_queue_family_foreign"};
        for (uint32_t e = 0; e < sizeof(required) / sizeof(required[0]); ++e) {
            int found = 0;
            for (uint32_t i = 0; i < extension_count; ++i)
                if (strcmp(required[e], extensions[i].extensionName) == 0) found = 1;
            printf("extension=%s present=%d\n", required[e], found);
            if (!found) { fprintf(stderr, "required extension absent: %s\n", required[e]); return EXIT_FAILURE; }
        }
        free(extensions);
        const VkFormat formats[] = {VK_FORMAT_R8G8B8A8_UNORM, VK_FORMAT_B8G8R8A8_UNORM,
                                     VK_FORMAT_G8_B8R8_2PLANE_420_UNORM};
        const char *names[] = {"RGBA8", "BGRA8", "NV12"};
        for (uint32_t f = 0; f < sizeof(formats) / sizeof(formats[0]); ++f) {
            VkDrmFormatModifierPropertiesListEXT modifiers = {.sType = VK_STRUCTURE_TYPE_DRM_FORMAT_MODIFIER_PROPERTIES_LIST_EXT};
            VkFormatProperties2 format = {.sType = VK_STRUCTURE_TYPE_FORMAT_PROPERTIES_2, .pNext = &modifiers};
            vkGetPhysicalDeviceFormatProperties2(devices[d], formats[f], &format);
            printf("format=%s modifier_count=%u\n", names[f], modifiers.drmFormatModifierCount);
            if (!modifiers.drmFormatModifierCount) continue;
            modifiers.pDrmFormatModifierProperties = calloc(modifiers.drmFormatModifierCount,
                                                            sizeof(*modifiers.pDrmFormatModifierProperties));
            if (!modifiers.pDrmFormatModifierProperties) { perror("modifier allocation"); return EXIT_FAILURE; }
            vkGetPhysicalDeviceFormatProperties2(devices[d], formats[f], &format);
            for (uint32_t m = 0; m < modifiers.drmFormatModifierCount; ++m) {
                VkDrmFormatModifierPropertiesEXT mod = modifiers.pDrmFormatModifierProperties[m];
                VkPhysicalDeviceExternalImageFormatInfo external = {
                    .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_EXTERNAL_IMAGE_FORMAT_INFO,
                    .handleType = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT};
                VkPhysicalDeviceImageDrmFormatModifierInfoEXT modifier = {
                    .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_IMAGE_DRM_FORMAT_MODIFIER_INFO_EXT,
                    .pNext = &external, .drmFormatModifier = mod.drmFormatModifier,
                    .sharingMode = VK_SHARING_MODE_EXCLUSIVE};
                VkPhysicalDeviceImageFormatInfo2 image = {
                    .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_IMAGE_FORMAT_INFO_2, .pNext = &modifier,
                    .format = formats[f], .type = VK_IMAGE_TYPE_2D,
                    .tiling = VK_IMAGE_TILING_DRM_FORMAT_MODIFIER_EXT, .usage = VK_IMAGE_USAGE_SAMPLED_BIT};
                VkExternalImageFormatProperties ext = {.sType = VK_STRUCTURE_TYPE_EXTERNAL_IMAGE_FORMAT_PROPERTIES};
                VkImageFormatProperties2 image_properties = {.sType = VK_STRUCTURE_TYPE_IMAGE_FORMAT_PROPERTIES_2,
                                                             .pNext = &ext};
                VkResult result = vkGetPhysicalDeviceImageFormatProperties2(devices[d], &image, &image_properties);
                if (result != VK_SUCCESS && result != VK_ERROR_FORMAT_NOT_SUPPORTED)
                    require_vk(result, "query modifier DMA-BUF sampled-image properties");
                VkExternalMemoryFeatureFlags features = ext.externalMemoryProperties.externalMemoryFeatures;
                printf("format=%s modifier=0x%016" PRIx64 " planes=%u tiling_features=0x%x result=%d import=%d export=%d dedicated=%d\n",
                       names[f], mod.drmFormatModifier, mod.drmFormatModifierPlaneCount,
                       mod.drmFormatModifierTilingFeatures, result,
                       result == VK_SUCCESS && !!(features & VK_EXTERNAL_MEMORY_FEATURE_IMPORTABLE_BIT),
                       result == VK_SUCCESS && !!(features & VK_EXTERNAL_MEMORY_FEATURE_EXPORTABLE_BIT),
                       result == VK_SUCCESS && !!(features & VK_EXTERNAL_MEMORY_FEATURE_DEDICATED_ONLY_BIT));
            }
            free(modifiers.pDrmFormatModifierProperties);
        }
    }
    free(devices);
    vkDestroyInstance(instance, NULL);
    return EXIT_SUCCESS;
}
