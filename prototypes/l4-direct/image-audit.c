/* Isolated acceptance layer. Its output is an inventory of explicit application
 * images and WSI targets. Performance samples use the uninstrumented profile. */
#include <stdatomic.h>
#include <stdio.h>
#include <string.h>
#include <vulkan/vk_layer.h>

static PFN_vkGetInstanceProcAddr next_instance;
static PFN_vkGetDeviceProcAddr next_device;
static PFN_GetPhysicalDeviceProcAddr next_physical;
static PFN_vkCreateDevice create_device;
static atomic_uint instances;
static atomic_uint devices;

#include "draw-audit.h"

static VKAPI_ATTR VkResult VKAPI_CALL
audit_instance(const VkInstanceCreateInfo *info, const VkAllocationCallbacks *alloc, VkInstance *instance)
{
    VkLayerInstanceCreateInfo *link = (VkLayerInstanceCreateInfo *)info->pNext;
    while (link && (link->sType != VK_STRUCTURE_TYPE_LOADER_INSTANCE_CREATE_INFO ||
                    link->function != VK_LAYER_LINK_INFO))
        link = (VkLayerInstanceCreateInfo *)link->pNext;
    if (!link || atomic_fetch_add(&instances, 1) != 0) {
        fputs("IMAGE_AUDIT unexpected instance chain\n", stderr);
        return VK_ERROR_INITIALIZATION_FAILED;
    }
    VkLayerInstanceLink *lower = link->u.pLayerInfo;
    next_instance = lower->pfnNextGetInstanceProcAddr;
    next_physical = lower->pfnNextGetPhysicalDeviceProcAddr;
    link->u.pLayerInfo = lower->pNext;
    PFN_vkCreateInstance make = (PFN_vkCreateInstance)next_instance(VK_NULL_HANDLE, "vkCreateInstance");
    VkResult result = make(info, alloc, instance);
    if (result == VK_SUCCESS)
        create_device = (PFN_vkCreateDevice)next_instance(*instance, "vkCreateDevice");
    fprintf(stderr, "IMAGE_AUDIT instance result=%d\n", result);
    return result;
}

static VKAPI_ATTR VkResult VKAPI_CALL
audit_device(VkPhysicalDevice phys, const VkDeviceCreateInfo *info, const VkAllocationCallbacks *alloc, VkDevice *device)
{
    VkLayerDeviceCreateInfo *link = (VkLayerDeviceCreateInfo *)info->pNext;
    while (link && (link->sType != VK_STRUCTURE_TYPE_LOADER_DEVICE_CREATE_INFO ||
                    link->function != VK_LAYER_LINK_INFO))
        link = (VkLayerDeviceCreateInfo *)link->pNext;
    if (!link || !create_device || atomic_fetch_add(&devices, 1) != 0) {
        fputs("IMAGE_AUDIT unexpected device chain\n", stderr);
        return VK_ERROR_INITIALIZATION_FAILED;
    }
    VkLayerDeviceLink *lower = link->u.pLayerInfo;
    next_device = lower->pfnNextGetDeviceProcAddr;
    link->u.pLayerInfo = lower->pNext;
    VkResult result = create_device(phys, info, alloc, device);
    if (result == VK_SUCCESS)
        prepare_draw_audit(*device);
    fprintf(stderr, "IMAGE_AUDIT device result=%d\n", result);
    return result;
}

static VKAPI_ATTR VkResult VKAPI_CALL
audit_image(VkDevice device, const VkImageCreateInfo *info, const VkAllocationCallbacks *alloc, VkImage *image)
{
    PFN_vkCreateImage make = (PFN_vkCreateImage)next_device(device, "vkCreateImage");
    VkResult result = make(device, info, alloc, image);
    fprintf(stderr, "IMAGE_AUDIT image result=%d width=%u height=%u depth=%u layers=%u mips=%u usage=%u format=%d\n",
            result, info->extent.width, info->extent.height, info->extent.depth, info->arrayLayers,
            info->mipLevels, info->usage, info->format);
    return result;
}

static VKAPI_ATTR VkResult VKAPI_CALL
audit_swapchain(VkDevice device, const VkSwapchainCreateInfoKHR *info, const VkAllocationCallbacks *alloc,
                VkSwapchainKHR *swapchain)
{
    PFN_vkCreateSwapchainKHR make = (PFN_vkCreateSwapchainKHR)next_device(device, "vkCreateSwapchainKHR");
    VkResult result = make(device, info, alloc, swapchain);
    fprintf(stderr, "IMAGE_AUDIT swapchain result=%d width=%u height=%u layers=%u min_images=%u usage=%u format=%d\n",
            result, info->imageExtent.width, info->imageExtent.height, info->imageArrayLayers,
            info->minImageCount, info->imageUsage, info->imageFormat);
    return result;
}

static VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL
audit_gdpa(VkDevice device, const char *name)
{
    PFN_vkVoidFunction draw = draw_proc(name);
    if (draw) return draw;
    if (!strcmp(name, "vkGetDeviceProcAddr")) return (PFN_vkVoidFunction)audit_gdpa;
    if (!strcmp(name, "vkCreateImage")) return (PFN_vkVoidFunction)audit_image;
    if (!strcmp(name, "vkCreateSwapchainKHR") && next_device(device, name)) return (PFN_vkVoidFunction)audit_swapchain;
    return next_device(device, name);
}

static VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL
audit_gipa(VkInstance instance, const char *name)
{
    if (!strcmp(name, "vkGetInstanceProcAddr")) return (PFN_vkVoidFunction)audit_gipa;
    PFN_vkVoidFunction draw = draw_proc(name);
    if (draw) return draw;
    if (!strcmp(name, "vkGetDeviceProcAddr")) return (PFN_vkVoidFunction)audit_gdpa;
    if (!strcmp(name, "vkCreateInstance")) return (PFN_vkVoidFunction)audit_instance;
    if (!strcmp(name, "vkCreateDevice")) return (PFN_vkVoidFunction)audit_device;
    if (!strcmp(name, "vkCreateImage")) return (PFN_vkVoidFunction)audit_image;
    if (!strcmp(name, "vkCreateSwapchainKHR") && next_instance(instance, name)) return (PFN_vkVoidFunction)audit_swapchain;
    return next_instance ? next_instance(instance, name) : NULL;
}

static VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL
audit_physical(VkInstance instance, const char *name)
{
    return next_physical ? next_physical(instance, name) : NULL;
}

VKAPI_ATTR VkResult VKAPI_CALL vkNegotiateLoaderLayerInterfaceVersion(VkNegotiateLayerInterface *version)
{
    if (version->loaderLayerInterfaceVersion < 2)
        return VK_ERROR_INCOMPATIBLE_DRIVER;
    version->loaderLayerInterfaceVersion = 2;
    version->pfnGetInstanceProcAddr = audit_gipa;
    version->pfnGetDeviceProcAddr = audit_gdpa;
    version->pfnGetPhysicalDeviceProcAddr = audit_physical;
    return VK_SUCCESS;
}
