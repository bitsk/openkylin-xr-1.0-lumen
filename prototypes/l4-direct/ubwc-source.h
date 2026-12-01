// SPDX-License-Identifier: BSL-1.0
// Input allocation for the Turnip optical readback. The consumer samples a new
// VkImage bound to an FD exported from the producer image.
#pragma once
#include <unistd.h>

struct UbwcInput {
    ImageRes producer;
    ImageRes consumer;
};

static UbwcInput make_ubwc(vk::Device device, vk::PhysicalDevice physical, uint32_t width, uint32_t height,
                           vk::Format color = vk::Format::eR8G8B8A8Srgb) {
    constexpr uint64_t qcom_compressed = (uint64_t(5) << 56) | 1;
    constexpr auto handle_type = vk::ExternalMemoryHandleTypeFlagBits::eDmaBufEXT;
    const auto usage = vk::ImageUsageFlagBits::eSampled | vk::ImageUsageFlagBits::eTransferDst;
    vk::ImageCreateInfo image_spec({}, vk::ImageType::e2D, color, vk::Extent3D(width, height, 1), 1, 1,
                                   vk::SampleCountFlagBits::e1, vk::ImageTiling::eDrmFormatModifierEXT, usage);
    vk::DrmFormatModifierPropertiesListEXT modifiers;
    vk::FormatProperties2 props;
    props.pNext = &modifiers;
    physical.getFormatProperties2(color, &props);
    std::vector<vk::DrmFormatModifierPropertiesEXT> values(modifiers.drmFormatModifierCount);
    modifiers.pDrmFormatModifierProperties = values.data();
    physical.getFormatProperties2(color, &props);
    auto found = std::find_if(values.begin(), values.end(),
                              [&](const auto &info) { return info.drmFormatModifier == qcom_compressed; });
    if (found == values.end())
        throw std::runtime_error("QCOM_COMPRESSED unavailable for the fixture image format");
    vk::ExternalMemoryImageCreateInfo ext(handle_type);
    vk::ImageDrmFormatModifierListCreateInfoEXT select(1, &qcom_compressed);
    image_spec.pNext = &ext;
    ext.pNext = &select;
    UbwcInput result{};
    auto &prod = result.producer;
    auto &cons = result.consumer;
    prod.image = device.createImageUnique(image_spec);
    auto req = device.getImageMemoryRequirements(*prod.image);
    vk::ExportMemoryAllocateInfo export_dma(handle_type);
    vk::MemoryDedicatedAllocateInfo dedicated(*prod.image);
    export_dma.pNext = &dedicated;
    vk::MemoryAllocateInfo alloc(req.size, __builtin_ctz(req.memoryTypeBits));
    alloc.pNext = &export_dma;
    prod.memory = device.allocateMemoryUnique(alloc);
    device.bindImageMemory(*prod.image, *prod.memory, 0);

    auto get_modifier = reinterpret_cast<PFN_vkGetImageDrmFormatModifierPropertiesEXT>(
        vkGetDeviceProcAddr(device, "vkGetImageDrmFormatModifierPropertiesEXT"));
    auto get_fd = reinterpret_cast<PFN_vkGetMemoryFdKHR>(vkGetDeviceProcAddr(device, "vkGetMemoryFdKHR"));
    auto fd_properties = reinterpret_cast<PFN_vkGetMemoryFdPropertiesKHR>(
        vkGetDeviceProcAddr(device, "vkGetMemoryFdPropertiesKHR"));
    if (!get_fd || !fd_properties || !get_modifier)
        throw std::runtime_error("missing external memory entry points");
    VkImageDrmFormatModifierPropertiesEXT chosen{};
    chosen.sType = VK_STRUCTURE_TYPE_IMAGE_DRM_FORMAT_MODIFIER_PROPERTIES_EXT;
    if (get_modifier(device, *prod.image, &chosen) != VK_SUCCESS || chosen.drmFormatModifier != qcom_compressed)
        throw std::runtime_error("driver did not allocate the requested UBWC image");

    std::vector<vk::SubresourceLayout> layouts;
    for (unsigned plane = 0; plane < found->drmFormatModifierPlaneCount; ++plane) {
        auto aspect = static_cast<vk::ImageAspectFlagBits>(VK_IMAGE_ASPECT_MEMORY_PLANE_0_BIT_EXT << plane);
        auto actual = device.getImageSubresourceLayout(*prod.image, vk::ImageSubresource(aspect, 0, 0));
        // Explicit DRM modifier layouts use only offset/rowPitch for a single-layer 2D image.
        layouts.emplace_back(actual.offset, 0, actual.rowPitch, 0, 0);
    }
    vk::ImageDrmFormatModifierExplicitCreateInfoEXT incoming(qcom_compressed, layouts);
    ext.pNext = &incoming;
    cons.image = device.createImageUnique(image_spec);
    auto imported = device.getImageMemoryRequirements(*cons.image);
    VkMemoryGetFdInfoKHR info{};
    info.sType = VK_STRUCTURE_TYPE_MEMORY_GET_FD_INFO_KHR;
    info.memory = *prod.memory;
    info.handleType = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT;
    struct Fd {
        int value = -1;
        ~Fd() {
            if (value >= 0)
                ::close(value);
        }
    } fd;
    if (get_fd(device, &info, &fd.value) != VK_SUCCESS)
        throw std::runtime_error("export of UBWC allocation failed");
    VkMemoryFdPropertiesKHR types{};
    types.sType = VK_STRUCTURE_TYPE_MEMORY_FD_PROPERTIES_KHR;
    if (fd_properties(device, info.handleType, fd.value, &types) != VK_SUCCESS)
        throw std::runtime_error("query of exported FD failed");
    const auto allowed = imported.memoryTypeBits & types.memoryTypeBits;
    if (!allowed)
        throw std::runtime_error("no importable memory type");
    vk::ImportMemoryFdInfoKHR import_dma(handle_type, fd.value);
    dedicated.image = *cons.image;
    import_dma.pNext = &dedicated;
    alloc = vk::MemoryAllocateInfo(imported.size, __builtin_ctz(allowed));
    alloc.pNext = &import_dma;
    cons.memory = device.allocateMemoryUnique(alloc);
    fd.value = -1; // Vulkan owns the fd on successful import.
    device.bindImageMemory(*cons.image, *cons.memory, 0);
    cons.view = device.createImageViewUnique(
        vk::ImageViewCreateInfo({}, *cons.image, vk::ImageViewType::e2D, color, {},
                                vk::ImageSubresourceRange(vk::ImageAspectFlagBits::eColor, 0, 1, 0, 1)));
    std::cout << "source=imported-dmabuf modifier=QCOM_COMPRESSED memory_planes=" << layouts.size() << '\n';
    return result;
}
