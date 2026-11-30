#include <vulkan/vulkan.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void check(VkResult result, const char *operation) {
    if (result != VK_SUCCESS) {
        fprintf(stderr, "%s returned %d\n", operation, (int)result);
        exit(EXIT_FAILURE);
    }
}

static int present(const VkExtensionProperties *list, uint32_t count, const char *name) {
    for (uint32_t i = 0; i < count; ++i)
        if (strcmp(list[i].extensionName, name) == 0)
            return 1;
    return 0;
}

int main(void) {
    uint32_t count = 0;
    check(vkEnumerateInstanceExtensionProperties(NULL, &count, NULL), "instance extension count");
    VkExtensionProperties *list = calloc(count, sizeof(*list));
    if (!list)
        return 1;
    check(vkEnumerateInstanceExtensionProperties(NULL, &count, list), "instance extensions");
    const char *names[] = {VK_KHR_SURFACE_EXTENSION_NAME, VK_KHR_DISPLAY_EXTENSION_NAME,
                           VK_EXT_DISPLAY_SURFACE_COUNTER_EXTENSION_NAME};
    int counter = present(list, count, names[2]);
    printf("instance display=%d display_surface_counter=%d\n", present(list, count, names[1]), counter);
    free(list);
    VkApplicationInfo app = {.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO,
                             .apiVersion = VK_API_VERSION_1_2};
    VkInstanceCreateInfo ci = {.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,
                               .pApplicationInfo = &app,
                               .enabledExtensionCount = counter ? 3 : 2,
                               .ppEnabledExtensionNames = names};
    VkInstance instance;
    check(vkCreateInstance(&ci, NULL, &instance), "vkCreateInstance");
    uint32_t gpu_count = 0;
    check(vkEnumeratePhysicalDevices(instance, &gpu_count, NULL), "device count");
    if (gpu_count != 1) {
        fprintf(stderr, "expected one target-ICD GPU, found %u\n", gpu_count);
        return 1;
    }
    VkPhysicalDevice gpu;
    check(vkEnumeratePhysicalDevices(instance, &gpu_count, &gpu), "device");
    VkPhysicalDeviceProperties properties;
    vkGetPhysicalDeviceProperties(gpu, &properties);
    printf("device=%s vendor=0x%x device_id=0x%x driver_version=%u\n", properties.deviceName,
           properties.vendorID, properties.deviceID, properties.driverVersion);
    check(vkEnumerateDeviceExtensionProperties(gpu, NULL, &count, NULL), "device extension count");
    list = calloc(count, sizeof(*list));
    if (!list)
        return 1;
    check(vkEnumerateDeviceExtensionProperties(gpu, NULL, &count, list), "device extensions");
    const char *device_ext[] = {VK_EXT_DISPLAY_CONTROL_EXTENSION_NAME,
                                VK_GOOGLE_DISPLAY_TIMING_EXTENSION_NAME,
                                VK_KHR_PRESENT_ID_EXTENSION_NAME, VK_KHR_PRESENT_WAIT_EXTENSION_NAME,
                                VK_EXT_SWAPCHAIN_MAINTENANCE_1_EXTENSION_NAME};
    for (unsigned i = 0; i < sizeof(device_ext) / sizeof(*device_ext); ++i)
        printf("%s=%d\n", device_ext[i], present(list, count, device_ext[i]));
    free(list);
    VkPhysicalDevicePresentWaitFeaturesKHR wait = {
        .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PRESENT_WAIT_FEATURES_KHR};
    VkPhysicalDevicePresentIdFeaturesKHR id = {
        .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_PRESENT_ID_FEATURES_KHR, .pNext = &wait};
    VkPhysicalDeviceSwapchainMaintenance1FeaturesEXT maint = {
        .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_SWAPCHAIN_MAINTENANCE_1_FEATURES_EXT, .pNext = &id};
    VkPhysicalDeviceFeatures2 features = {.sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2,
                                          .pNext = &maint};
    vkGetPhysicalDeviceFeatures2(gpu, &features);
    printf("presentId=%u presentWait=%u swapchainMaintenance1=%u\n", id.presentId, wait.presentWait,
           maint.swapchainMaintenance1);
    check(vkGetPhysicalDeviceDisplayPropertiesKHR(gpu, &count, NULL), "display count");
    if (count != 1) {
        fprintf(stderr, "expected one target DSI display, found %u\n", count);
        return 1;
    }
    VkDisplayPropertiesKHR display;
    check(vkGetPhysicalDeviceDisplayPropertiesKHR(gpu, &count, &display), "display properties");
    check(vkGetDisplayModePropertiesKHR(gpu, display.display, &count, NULL), "mode count");
    if (!count) {
        fputs("no display modes\n", stderr);
        return 1;
    }
    VkDisplayModePropertiesKHR *modes = calloc(count, sizeof(*modes));
    if (!modes)
        return 1;
    check(vkGetDisplayModePropertiesKHR(gpu, display.display, &count, modes), "mode properties");
    for (uint32_t i = 0; i < count; ++i)
        printf("mode[%u]=%ux%u@%u_mHz\n", i, modes[i].parameters.visibleRegion.width,
               modes[i].parameters.visibleRegion.height, modes[i].parameters.refreshRate);
    for (uint32_t mode_index = 0; counter && mode_index < count; ++mode_index) {
        VkExtent2D extent = modes[mode_index].parameters.visibleRegion;
        uint32_t plane = UINT32_MAX, plane_count = 0;
        check(vkGetPhysicalDeviceDisplayPlanePropertiesKHR(gpu, &plane_count, NULL),
              "physical display plane count");
        VkDisplayPlanePropertiesKHR *planes = calloc(plane_count, sizeof(*planes));
        if (!planes)
            return 1;
        check(vkGetPhysicalDeviceDisplayPlanePropertiesKHR(gpu, &plane_count, planes),
              "display planes");
        for (uint32_t p = 0; p < plane_count && plane == UINT32_MAX; ++p) {
            uint32_t supported_count = 0;
            check(vkGetDisplayPlaneSupportedDisplaysKHR(gpu, p, &supported_count, NULL),
                  "plane supported display count");
            if (!supported_count)
                continue;
            VkDisplayKHR *supported = calloc(supported_count, sizeof(*supported));
            if (!supported)
                return 1;
            check(vkGetDisplayPlaneSupportedDisplaysKHR(gpu, p, &supported_count, supported),
                  "plane displays");
            for (uint32_t j = 0; j < supported_count; ++j)
                if (supported[j] == display.display)
                    plane = p;
            free(supported);
        }
        if (plane == UINT32_MAX) {
            fputs("no plane supports target display\n", stderr);
            return 1;
        }
        VkDisplaySurfaceCreateInfoKHR surface_info = {
            .sType = VK_STRUCTURE_TYPE_DISPLAY_SURFACE_CREATE_INFO_KHR,
            .displayMode = modes[mode_index].displayMode,
            .planeStackIndex = planes[plane].currentStackIndex,
            .planeIndex = plane,
            .transform = VK_SURFACE_TRANSFORM_IDENTITY_BIT_KHR,
            .alphaMode = VK_DISPLAY_PLANE_ALPHA_OPAQUE_BIT_KHR,
            .imageExtent = extent};
        free(planes);
        VkSurfaceKHR surface;
        check(vkCreateDisplayPlaneSurfaceKHR(instance, &surface_info, NULL, &surface),
              "create query-only display surface");
        PFN_vkGetPhysicalDeviceSurfaceCapabilities2EXT surface_caps =
            (PFN_vkGetPhysicalDeviceSurfaceCapabilities2EXT)vkGetInstanceProcAddr(
                instance, "vkGetPhysicalDeviceSurfaceCapabilities2EXT");
        VkSurfaceCapabilities2EXT caps = {.sType = VK_STRUCTURE_TYPE_SURFACE_CAPABILITIES_2_EXT};
        check(surface_caps(gpu, surface, &caps), "query surface counters");
        printf("surface_mode=%u plane=%u supportedSurfaceCounters=0x%x vblank_counter=%d\n", mode_index,
               plane, caps.supportedSurfaceCounters,
               !!(caps.supportedSurfaceCounters & VK_SURFACE_COUNTER_VBLANK_BIT_EXT));
        vkDestroySurfaceKHR(instance, surface, NULL);
    }
    free(modes);
    vkDestroyInstance(instance, NULL);
    return 0;
}
