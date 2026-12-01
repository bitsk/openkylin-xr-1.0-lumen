// SPDX-License-Identifier: BSL-1.0
// Headless optical measurement. Vulkan setup adapted from xr-monado tests/a081_optics_readback.cpp.
#include <algorithm>
#include <array>
#include <bit>
#include <cmath>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <optional>
#include <stdexcept>
#include <vector>
#include <vulkan/vulkan.hpp>

using namespace vk;
using namespace std;
struct ImageRes {
    UniqueDeviceMemory memory;
    UniqueImage image;
    UniqueImageView view;
    uint32_t w, h;
};
#include "ubwc-source.h"
struct HostBuffer {
    UniqueDeviceMemory memory;
    UniqueBuffer buf;
    void *map;
};
static uint32_t warnings, errors;
static VKAPI_ATTR VkBool32 VKAPI_CALL diagnostic(VkDebugUtilsMessageSeverityFlagBitsEXT severity,
                                                 VkDebugUtilsMessageTypeFlagsEXT,
                                                 const VkDebugUtilsMessengerCallbackDataEXT *event, void *) {
    if (severity & VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT)
        ++errors;
    else
        ++warnings;
    std::cerr << event->pMessage << '\n';
    return VK_FALSE;
}
vector<uint32_t> load(const char *file) {
    ifstream in(file, ios::binary | ios::ate);
    auto n = in.tellg();
    if (n <= 0 || int64_t(n) % 4)
        throw runtime_error(string("Invalid binary input: ") + file);
    vector<uint32_t> s(static_cast<size_t>(n) / 4);
    in.seekg(0);
    if (!in.read(reinterpret_cast<char *>(s.data()), n))
        throw runtime_error("Incomplete binary input");
    return s;
}

using Vec = std::array<float, 4>;
using namespace std::filesystem;
constexpr uint32_t W = 1920, H = 1832, SW = 1600, SH = 900, EW = 1532, EH = 1604;
constexpr float TX = .0609f / .0578449f, TY = .068f / .0578449f;
enum class RenderKind { Spatial, Mesh, Direct, Sky };
struct SpatialItem {
    Vec centre, right, down, uv, logical, extra, tint, controls;
};
struct MeshBlock {
    Vec rotation, post, pre;
    float begin[16], end[16];
};
struct DirectShape {
    Vec centre, right, down, pixels, material, tint;
};
struct DirectBlock {
    Vec sky[3], glass, foreground, accent, optics, settings;
    DirectShape shapes[12];
    Vec projected_bounds[12];
};

// Independent frontal-eye reference for the calibrated readback fixture.
Vec projection_bounds(const DirectShape &shape, float eye_x) {
    Vec b = {1e30f,1e30f,-1e30f,-1e30f};
    const float r=shape.centre[3];
    const float arc=r>0 ? std::min(3.141593f,shape.right[3]/(2*r)) : 0;
    const float half_width=r>0 ? r*std::sin(std::min(arc,1.5707964f)) : shape.right[3]/2;
    const float depth=r*(1-std::cos(arc));
    bool crosses_eye=false;
    for(float x : {-half_width,half_width}) for(float y : {-.5f,.5f}) for(float z : {0.f,depth}) {
        float point[3];
        for(int i=0;i<3;++i) {
            const int j=(i+1)%3, k=(i+2)%3;
            const float normal=shape.down[j]*shape.right[k]-shape.down[k]*shape.right[j];
            point[i]=shape.centre[i]+shape.right[i]*x+shape.down[i]*(shape.down[3]*y)+normal*z;
        }
        if(point[2]>=0) { crosses_eye=true; continue; }
        const float u=((point[0]-eye_x)/-point[2]/TX+1)*.5f;
        const float v=(1-point[1]/-point[2]/TY)*.5f;
        b={std::min(b[0],u-1e-5f),std::min(b[1],v-1e-5f),std::max(b[2],u+1e-5f),std::max(b[3],v+1e-5f)};
    }
    return crosses_eye ? Vec{0,0,1,1} : b;
}

int main(int argc, char **argv) try {
    std::optional<float> anisotropy;
    if (argc >= 3 && std::string_view(argv[argc - 2]) == "--anisotropy") {
        const auto value = std::string_view(argv[argc - 1]);
        if (value != "4" && value != "8" && value != "16")
            throw runtime_error("anisotropy must be 4, 8 or 16");
        anisotropy = std::stof(argv[argc - 1]);
        argc -= 2;
    }
    if (argc < 7 || argc > 9)
        throw runtime_error(
            "usage: panel-readback two-pass|direct|direct-trim|direct-tiles|direct-scissor|window-sky|underlay|transparent-ui|depth-stack shader-dir mesh-prefix source.rgba panel.rgba local|ubwc [direct_curve_m [aether-uniform.bin]] [--anisotropy 4|8|16]");
    std::string domain = argv[6];
    if (domain != "ubwc" && domain != "local")
        throw runtime_error("unknown input memory domain");
    const bool ubwc = domain == "ubwc";
    const std::string mode = argv[1];
    const bool trimmed = mode == "direct-trim";
    const bool skytiles = mode == "window-sky";
    const unsigned draw_words = skytiles ? 8 : 7;
    const bool fixture = mode == "direct-scissor" || skytiles;
    const bool tiled = mode == "direct-tiles" || fixture;
    if (fixture && argc != 9) throw runtime_error("optical fixture requires shape and draw-list files");
    const bool overlay = mode == "transparent-ui";
    const bool underlay = mode == "underlay";
    const bool stack = mode == "depth-stack";
    const bool layers = mode == "layers";
    if (layers && argc != 9) throw runtime_error("layers requires a Scene block and sample-count output");
    const bool measure_counts = layers && std::string_view(argv[8]) != "-";
    if (mode != "two-pass" && mode != "direct" && !underlay && !overlay && !trimmed && !tiled && !stack && !layers)
        throw runtime_error("unknown mode");
    bool direct = mode != "two-pass";
    if (!direct && argc >= 8) throw runtime_error("curve applies to direct geometry only");
    const float curve = argc >= 8 && !fixture && !layers ? stof(argv[7]) : 0.f;
    const path shaders = argv[2];
    const string prefix = argv[3];
    ApplicationInfo ai("lumen-panel-readback", 1, "", 1, VK_API_VERSION_1_2);
    const char *layer = "VK_LAYER_KHRONOS_validation", *debug = VK_EXT_DEBUG_UTILS_EXTENSION_NAME;
    auto inst = createInstanceUnique(InstanceCreateInfo({}, &ai, 1, &layer, 1, &debug));
    VkDebugUtilsMessengerCreateInfoEXT di{};
    di.sType = VK_STRUCTURE_TYPE_DEBUG_UTILS_MESSENGER_CREATE_INFO_EXT;
    di.messageSeverity =
        VK_DEBUG_UTILS_MESSAGE_SEVERITY_WARNING_BIT_EXT | VK_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT;
    di.messageType = VK_DEBUG_UTILS_MESSAGE_TYPE_GENERAL_BIT_EXT |
                     VK_DEBUG_UTILS_MESSAGE_TYPE_VALIDATION_BIT_EXT |
                     VK_DEBUG_UTILS_MESSAGE_TYPE_PERFORMANCE_BIT_EXT;
    di.pfnUserCallback = diagnostic;
    struct Messenger {
        VkInstance instance;
        VkDebugUtilsMessengerEXT handle;
        ~Messenger() {
            if (handle)
                reinterpret_cast<PFN_vkDestroyDebugUtilsMessengerEXT>(vkGetInstanceProcAddr(
                    instance, "vkDestroyDebugUtilsMessengerEXT"))(instance, handle, nullptr);
        }
    } messenger{*inst, {}};
    auto create_debug = reinterpret_cast<PFN_vkCreateDebugUtilsMessengerEXT>(
        vkGetInstanceProcAddr(*inst, "vkCreateDebugUtilsMessengerEXT"));
    if (!create_debug || create_debug(*inst, &di, nullptr, &messenger.handle) != VK_SUCCESS)
        throw runtime_error("validation messenger creation failed");
    {
        auto phys = inst->enumeratePhysicalDevices().at(0);
        auto prop = phys.getProperties();
        cerr << "gpu=" << prop.deviceName << '\n';
        auto allq = phys.getQueueFamilyProperties();
        uint32_t qf = 0;
        QueueFlags required = QueueFlagBits::eGraphics;
        while (qf < allq.size() && (allq[qf].queueFlags & required) != required)
            ++qf;
        if (qf == allq.size())
            throw runtime_error("No graphics queue");
        float priority = 1;
        DeviceQueueCreateInfo qc({}, qf, 1, &priority);
        auto feat = phys.getFeatures();
        if (!feat.samplerAnisotropy)
            throw runtime_error("anisotropic filtering unavailable");
        std::vector<const char *> extensions;
        if (ubwc)
            extensions = {
                VK_KHR_EXTERNAL_MEMORY_FD_EXTENSION_NAME,        VK_EXT_EXTERNAL_MEMORY_DMA_BUF_EXTENSION_NAME,
                VK_EXT_IMAGE_DRM_FORMAT_MODIFIER_EXTENSION_NAME, VK_EXT_QUEUE_FAMILY_FOREIGN_EXTENSION_NAME,
                VK_KHR_IMAGE_FORMAT_LIST_EXTENSION_NAME,         VK_KHR_BIND_MEMORY_2_EXTENSION_NAME};
        auto dev = phys.createDeviceUnique(DeviceCreateInfo({}, qc, {}, extensions, &feat));
        auto q = dev->getQueue(qf, 0);
        auto mems = phys.getMemoryProperties();
        auto alloc = [&](MemoryRequirements req, MemoryPropertyFlags flags) {
            for (uint32_t i = 0; i < mems.memoryTypeCount; ++i)
                if ((req.memoryTypeBits & (1u << i)) && (mems.memoryTypes[i].propertyFlags & flags) == flags)
                    return dev->allocateMemoryUnique(MemoryAllocateInfo(req.size, i));
            throw runtime_error("No matching memory");
        };
        auto buffer = [&](DeviceSize size, BufferUsageFlags usage) {
            HostBuffer b;
            b.buf = dev->createBufferUnique(BufferCreateInfo({}, size, usage));
            b.memory = alloc(dev->getBufferMemoryRequirements(*b.buf),
                             MemoryPropertyFlagBits::eHostVisible | MemoryPropertyFlagBits::eHostCoherent);
            dev->bindBufferMemory(*b.buf, *b.memory, 0);
            b.map = dev->mapMemory(*b.memory, 0, size);
            return b;
        };
        auto make_image = [&](uint32_t width, uint32_t height, Format format, ImageUsageFlags usage) {
            ImageRes r;
            r.w = width;
            r.h = height;
            ImageCreateInfo ci({}, ImageType::e2D, format, Extent3D(width, height, 1), 1, 1,
                               SampleCountFlagBits::e1, ImageTiling::eOptimal, usage);
            r.image = dev->createImageUnique(ci);
            r.memory = alloc(dev->getImageMemoryRequirements(*r.image), MemoryPropertyFlagBits::eDeviceLocal);
            dev->bindImageMemory(*r.image, *r.memory, 0);
            r.view = dev->createImageViewUnique(
                ImageViewCreateInfo({}, *r.image, ImageViewType::e2D, format, {},
                                    ImageSubresourceRange(ImageAspectFlagBits::eColor, 0, 1, 0, 1)));
            return r;
        };

        const auto color = Format::eR8G8B8A8Srgb;
        const auto sampled = ImageUsageFlagBits::eSampled;
        const auto attach = ImageUsageFlagBits::eColorAttachment;
        const auto frag = ShaderStageFlagBits::eFragment, vert = ShaderStageFlagBits::eVertex;
        const ShaderStageFlags both = frag | vert;
        const uint32_t sw = layers ? 64 : SW, sh = layers ? 64 : SH;
        // Layers 0, 2 and 3 enter through independent exported allocations on Turnip.
        // Window 1 and the panorama use bytes staged from the shared memory file descriptor.
        const unsigned nimages = layers ? 5 : 1;
        struct Source { ImageRes local; UbwcInput dma; bool imported; };
        std::vector<Source> sources(nimages);
        auto image_for = [&](unsigned i, bool consumer) -> const ImageRes & {
            auto &input=sources[i];
            return input.imported ? (consumer?input.dma.consumer:input.dma.producer) : input.local;
        };
        for (unsigned i=0;i<nimages;++i) {
            auto &input=sources[i];
            input.imported=ubwc && (!layers || i==0 || i==2 || i==3);
            const auto fmt=layers && i<3 ? Format::eR8G8B8A8Unorm : color;
            if (input.imported) input.dma=make_ubwc(*dev,phys,sw,sh,fmt);
            else input.local=make_image(sw,sh,fmt,sampled | ImageUsageFlagBits::eTransferDst);
        }
        const auto &texture=image_for(0,true);
        const auto panel = make_image(W, 2 * H, color, attach | ImageUsageFlagBits::eTransferSrc);
        const auto raw = load(argv[4]);
        if (raw.size() != nimages*sw*sh) throw runtime_error("fixture input extent differs");
        const auto stagesrc = buffer(4 * raw.size(), BufferUsageFlagBits::eTransferSrc);
        std::memcpy(stagesrc.map, raw.data(), 4 * raw.size());
        const auto resultbuf = buffer(W * H * 8, BufferUsageFlagBits::eTransferDst);
        const auto vertices = load((prefix + ".vertices").c_str()),
                   indices = load((prefix + ".indices").c_str());
        constexpr uint32_t eye_count = 164 * (2 * 165 + 2);
        vector<uint32_t> ranges{0, eye_count, eye_count, eye_count};
        vector<uint32_t> draws;
        if (tiled) {
            draws = load(fixture ? argv[8] : (prefix + ".draws").c_str());
            if ((!fixture && draws.empty()) || draws.size() % draw_words)
                throw runtime_error("expected complete stereo tile commands");
            for (size_t k = 0; k < draws.size(); k += draw_words) {
                if (draws[k] > 1 || draws[k+3] == 0 || draws[k+4] == 0 ||
                    uint64_t(draws[k+1]) + draws[k+3] > W || draws[k+2] < draws[k]*H ||
                    uint64_t(draws[k+2]) + draws[k+4] > (draws[k]+1)*H ||
                    uint64_t(draws[k+5]) + draws[k+6] > indices.size())
                    throw runtime_error("invalid calibrated optical tile draw");
            }
        }
        if (trimmed)
            ranges = load((prefix + ".ranges").c_str());
        if (vertices.size() != 2 * 165 * 165 * 8 || ranges.size() != 4 ||
            ranges[0] != 0 || ranges[1] == 0 || ranges[2] != ranges[1] || ranges[3] == 0 ||
            (!tiled && uint64_t(ranges[2]) + ranges[3] != indices.size()))
            throw runtime_error("unexpected calibrated stereo mesh range");
        const auto vb = buffer(4 * vertices.size(), BufferUsageFlagBits::eVertexBuffer);
        const auto ib = buffer(4 * indices.size(), BufferUsageFlagBits::eIndexBuffer);
        std::memcpy(vb.map, vertices.data(), vertices.size() * 4);
        std::memcpy(ib.map, indices.data(), indices.size() * 4);
        auto cp = dev->createCommandPoolUnique(CommandPoolCreateInfo({}, qf));
        auto commands =
            dev->allocateCommandBuffersUnique(CommandBufferAllocateInfo(*cp, CommandBufferLevel::ePrimary, 1));
        auto c = *commands.front();
        auto transition = [&](Image im, ImageLayout oldl, ImageLayout newl, AccessFlags src, AccessFlags dst,
                              PipelineStageFlags a, PipelineStageFlags b,
                              uint32_t from = VK_QUEUE_FAMILY_IGNORED, uint32_t to = VK_QUEUE_FAMILY_IGNORED) {
            ImageMemoryBarrier m(src, dst, oldl, newl, from, to, im,
                                 ImageSubresourceRange(ImageAspectFlagBits::eColor, 0, 1, 0, 1));
            c.pipelineBarrier(a, b, {}, {}, {}, m);
        };
        auto region = [](uint32_t w, uint32_t h) {
            return BufferImageCopy(0, 0, 0, ImageSubresourceLayers(ImageAspectFlagBits::eColor, 0, 0, 1), {},
                                   Extent3D(w, h, 1));
        };
        c.begin(CommandBufferBeginInfo{});
        for(unsigned i=0;i<nimages;++i) {
            const auto &input=image_for(i,false);
            transition(*input.image,ImageLayout::eUndefined,ImageLayout::eTransferDstOptimal,{},
                       AccessFlagBits::eTransferWrite,PipelineStageFlagBits::eTopOfPipe,PipelineStageFlagBits::eTransfer);
            auto area=region(sw,sh);area.bufferOffset=DeviceSize(i)*sw*sh*4;
            c.copyBufferToImage(*stagesrc.buf,*input.image,ImageLayout::eTransferDstOptimal,area);
            if(sources[i].imported) {
                transition(*input.image, ImageLayout::eTransferDstOptimal, ImageLayout::eGeneral,
                           AccessFlagBits::eTransferWrite, {}, PipelineStageFlagBits::eTransfer,
                           PipelineStageFlagBits::eBottomOfPipe,qf,VK_QUEUE_FAMILY_FOREIGN_EXT);
            } else {
                transition(*input.image,ImageLayout::eTransferDstOptimal,ImageLayout::eShaderReadOnlyOptimal,
                           AccessFlagBits::eTransferWrite,AccessFlagBits::eShaderRead,
                           PipelineStageFlagBits::eTransfer,PipelineStageFlagBits::eFragmentShader);
            }
        }
        if (ubwc) {
            c.end();
            auto ready=dev->createFenceUnique({});
            q.submit(SubmitInfo({}, {}, c, {}),*ready);
            if (dev->waitForFences(*ready,true,UINT64_MAX)!=Result::eSuccess)
                throw runtime_error("producer write did not complete");
            dev->resetCommandPool(*cp);
            c.begin(CommandBufferBeginInfo{});
            for(unsigned i=0;i<nimages;++i) if(sources[i].imported)
                transition(*image_for(i,true).image,ImageLayout::eGeneral,ImageLayout::eShaderReadOnlyOptimal,{},
                           AccessFlagBits::eShaderRead, PipelineStageFlagBits::eTopOfPipe,
                           PipelineStageFlagBits::eFragmentShader, VK_QUEUE_FAMILY_FOREIGN_EXT,qf);
        }
        SamplerCreateInfo si({}, Filter::eLinear, Filter::eLinear, SamplerMipmapMode::eLinear,
                             SamplerAddressMode::eClampToEdge, SamplerAddressMode::eClampToEdge,
                             SamplerAddressMode::eClampToEdge);
        si.anisotropyEnable = VK_TRUE;
        if (anisotropy && *anisotropy > prop.limits.maxSamplerAnisotropy)
            throw runtime_error("sampler anisotropy exceeds the physical device limit");
        si.maxAnisotropy = anisotropy.value_or(min(2.f, prop.limits.maxSamplerAnisotropy));
        auto surfaceSampler = dev->createSamplerUnique(si);
        si.anisotropyEnable = VK_FALSE;
        si.addressModeU = si.addressModeV = si.addressModeW = SamplerAddressMode::eClampToBorder;
        si.borderColor = BorderColor::eFloatOpaqueBlack;
        auto eyeSampler = dev->createSamplerUnique(si);
        AttachmentDescription ad({}, color, SampleCountFlagBits::e1, AttachmentLoadOp::eClear,
                                 AttachmentStoreOp::eStore, AttachmentLoadOp::eDontCare,
                                 AttachmentStoreOp::eDontCare, ImageLayout::eUndefined,
                                 ImageLayout::eColorAttachmentOptimal);
        AttachmentReference ar(0, ImageLayout::eColorAttachmentOptimal);
        SubpassDescription sub({}, PipelineBindPoint::eGraphics, {}, ar);
        auto rp = dev->createRenderPassUnique(RenderPassCreateInfo({}, ad, sub));
        auto framebuffer = [&](const ImageRes &i) {
            return dev->createFramebufferUnique(FramebufferCreateInfo({}, *rp, *i.view, i.w, i.h, 1));
        };
        auto times = dev->createQueryPoolUnique(QueryPoolCreateInfo({}, QueryType::eTimestamp, 2));
        auto beginPass = [&](Framebuffer fb, uint32_t w, uint32_t h) {
            if (w == W && h == 2 * H) {
                c.resetQueryPool(*times, 0, 2);
                c.writeTimestamp(PipelineStageFlagBits::eTopOfPipe, *times, 0);
            }
            ClearValue clear(ClearColorValue(array<float, 4>{0, 0, 0, 1}));
            c.beginRenderPass(RenderPassBeginInfo(*rp, fb, Rect2D({0, 0}, {w, h}), clear),
                              SubpassContents::eInline);
        };
        auto viewport = [&](uint32_t y, uint32_t w, uint32_t h) {
            c.setViewport(
                0, Viewport(0, static_cast<float>(y), static_cast<float>(w), static_cast<float>(h), 0, 1));
            c.setScissor(0, Rect2D({0, int32_t(y)}, {w, h}));
        };
        auto createPipeline = [&](PipelineLayout layout, RenderKind kind) {
            const auto name = kind == RenderKind::Sky ? "sky" :
                kind == RenderKind::Spatial ? "spatial" : (kind == RenderKind::Mesh ? "mesh" : "raycast");
            auto codeV = load((shaders / (string(name) + ".vert.spv")).c_str()),
                 codeF = load((shaders / (string(name) + ".frag.spv")).c_str());
            auto vm = dev->createShaderModuleUnique(ShaderModuleCreateInfo({}, codeV));
            auto fm = dev->createShaderModuleUnique(ShaderModuleCreateInfo({}, codeF));
            uint32_t yes = 1;
            SpecializationMapEntry map(0, 0, 4);
            SpecializationInfo sp(1, &map, 4, &yes);
            array<PipelineShaderStageCreateInfo, 2> stage = {
                PipelineShaderStageCreateInfo({}, vert, *vm, "main", kind == RenderKind::Mesh ? &sp : nullptr),
                PipelineShaderStageCreateInfo({}, frag, *fm, "main",
                                              kind == RenderKind::Spatial ? &sp : nullptr)};
            VertexInputBindingDescription vbind(0, 32, VertexInputRate::eVertex);
            array<VertexInputAttributeDescription, 2> attrs = {
                VertexInputAttributeDescription(0, 0, Format::eR32G32B32A32Sfloat, 0),
                VertexInputAttributeDescription(1, 0, Format::eR32G32B32A32Sfloat, 16)};
            PipelineVertexInputStateCreateInfo vi;
            if (kind != RenderKind::Spatial) {
                vi.setVertexBindingDescriptions(vbind);
                vi.setVertexAttributeDescriptions(attrs);
            }
            PipelineInputAssemblyStateCreateInfo ia({}, kind == RenderKind::Spatial
                                                            ? PrimitiveTopology::eTriangleList
                                                            : PrimitiveTopology::eTriangleStrip);
            PipelineViewportStateCreateInfo vp({}, 1, nullptr, 1, nullptr);
            PipelineRasterizationStateCreateInfo rs({}, false, false, PolygonMode::eFill,
                                                    CullModeFlagBits::eNone, FrontFace::eCounterClockwise,
                                                    false, 0, 0, 0, 1);
            PipelineMultisampleStateCreateInfo ms({}, SampleCountFlagBits::e1);
            PipelineColorBlendAttachmentState ba{};
            ba.colorWriteMask = ColorComponentFlagBits::eR | ColorComponentFlagBits::eG |
                                ColorComponentFlagBits::eB | ColorComponentFlagBits::eA;
            PipelineColorBlendStateCreateInfo bs({}, false, LogicOp::eCopy, ba);
            array<DynamicState, 2> states = {DynamicState::eViewport, DynamicState::eScissor};
            PipelineDynamicStateCreateInfo dy({}, states);
            return dev
                ->createGraphicsPipelineUnique({}, GraphicsPipelineCreateInfo({}, stage, &vi, &ia, nullptr, &vp,
                                                                              &rs, &ms, nullptr, &bs, &dy,
                                                                              layout, *rp))
                .value;
        };
        auto fence = dev->createFenceUnique({});
        auto flush = [&]() {
            c.end();
            q.submit(SubmitInfo({}, {}, c, {}), *fence);
            if (dev->waitForFences(*fence, true, UINT64_MAX) != Result::eSuccess)
                throw runtime_error("readback fence failed");
        };
        auto finishPanel = [&]() {
            c.endRenderPass();
            c.writeTimestamp(PipelineStageFlagBits::eBottomOfPipe, *times, 1);
            transition(*panel.image, ImageLayout::eColorAttachmentOptimal, ImageLayout::eTransferSrcOptimal,
                       AccessFlagBits::eColorAttachmentWrite, AccessFlagBits::eTransferRead,
                       PipelineStageFlagBits::eColorAttachmentOutput, PipelineStageFlagBits::eTransfer);
            c.copyImageToBuffer(*panel.image, ImageLayout::eTransferSrcOptimal, *resultbuf.buf,
                                region(W, 2 * H));
            flush();
            uint64_t stamps[2];
            if (vkGetQueryPoolResults(*dev, *times, 0, 2, sizeof(stamps), stamps, sizeof(uint64_t),
                                      VK_QUERY_RESULT_64_BIT) != VK_SUCCESS)
                throw runtime_error("completed panel timestamps unavailable");
            const auto bits = phys.getQueueFamilyProperties().at(qf).timestampValidBits;
            if (!bits) throw runtime_error("graphics queue has no valid timestamp bits");
            const auto mask = UINT64_MAX >> (64 - bits);
            std::cout << "panel_gpu_ns=" << uint64_t(((stamps[1] - stamps[0]) & mask) *
                                      double(phys.getProperties().limits.timestampPeriod)) << '\n';
            std::ofstream out;
            out.exceptions(std::ios::failbit | std::ios::badbit);
            out.open(argv[5], std::ios::binary);
            out.write(static_cast<const char *>(resultbuf.map), W * H * 8);
        };
        auto drawEyeMesh = [&](unsigned eye, Pipeline window = {}, Pipeline sky = {}) {
            viewport(eye * H, W, H);
            c.bindVertexBuffers(0, *vb.buf, DeviceSize(0));
            c.bindIndexBuffer(*ib.buf, 0, IndexType::eUint32);
            if (tiled) {
                for (size_t k = 0; k < draws.size(); k += draw_words) {
                    if (draws[k] != eye) continue;
                    if (skytiles) c.bindPipeline(PipelineBindPoint::eGraphics, draws[k+7] ? window : sky);
                    c.setScissor(0, Rect2D({int32_t(draws[k+1]), int32_t(draws[k+2])}, {draws[k+3], draws[k+4]}));
                    c.drawIndexed(draws[k+6], 1, draws[k+5], 0, 0);
                }
            } else {
                c.drawIndexed(ranges[2 * eye + 1], 1, ranges[2 * eye], 0, 0);
            }
        };
        auto descriptor = [](Sampler sampler, ImageView view) {
            return DescriptorImageInfo(sampler, view, ImageLayout::eShaderReadOnlyOptimal);
        };
        std::array<DescriptorPoolSize, 3> sizes = {
            DescriptorPoolSize(DescriptorType::eCombinedImageSampler, 26),
            DescriptorPoolSize(DescriptorType::eStorageBuffer, 2),
            DescriptorPoolSize(DescriptorType::eUniformBuffer, 2)};
        auto pool = dev->createDescriptorPoolUnique(DescriptorPoolCreateInfo({}, 3, sizes));
        auto setFor = [&](DescriptorSetLayout layout) {
            return dev->allocateDescriptorSets(DescriptorSetAllocateInfo(*pool, layout)).front();
        };
        auto panelFb = framebuffer(panel);
        const float offsets[2] = {-.0317f, .0317f};
        if (!direct) {
            auto lEye = make_image(EW, EH, color, attach | sampled),
                 rEye = make_image(EW, EH, color, attach | sampled);
            const std::array<ImageRes *, 2> eyes = {&lEye, &rEye};
            auto leftFb = framebuffer(lEye), rightFb = framebuffer(rEye);
            const std::array<Framebuffer, 2> fbs = {*leftFb, *rightFb};
            std::array<DescriptorSetLayoutBinding, 2> sb = {
                DescriptorSetLayoutBinding(1, DescriptorType::eCombinedImageSampler, 1, frag),
                DescriptorSetLayoutBinding(2, DescriptorType::eStorageBuffer, 1, both)};
            auto sl = dev->createDescriptorSetLayoutUnique(DescriptorSetLayoutCreateInfo({}, sb));
            PushConstantRange push(both, 0, 64);
            auto spl = dev->createPipelineLayoutUnique(PipelineLayoutCreateInfo({}, *sl, push));
            auto sPipe = createPipeline(*spl, RenderKind::Spatial);
            auto sset = setFor(*sl);
            SpatialItem item{{0, 0, -1, 0},
                             {1, 0, 0, 1.8f},
                             {0, -1, 0, 1.0125f},
                             {0, 0, 1, 1},
                             {1600, 900, 0, 0},
                             {},
                             {},
                             {}};
            auto storage = buffer(sizeof(item), BufferUsageFlagBits::eStorageBuffer);
            memcpy(storage.map, &item, sizeof(item));
            DescriptorBufferInfo storageView(*storage.buf, 0, sizeof(item));
            auto src = descriptor(*surfaceSampler, *texture.view);
            std::array<WriteDescriptorSet, 2> sw = {
                WriteDescriptorSet(sset, 1, 0, 1, DescriptorType::eCombinedImageSampler, &src),
                WriteDescriptorSet(sset, 2, 0, 1, DescriptorType::eStorageBuffer, nullptr, &storageView)};
            dev->updateDescriptorSets(sw, {});
            std::array<DescriptorSetLayoutBinding, 2> mb = {
                DescriptorSetLayoutBinding(0, DescriptorType::eCombinedImageSampler, 1, frag),
                DescriptorSetLayoutBinding(1, DescriptorType::eUniformBuffer, 1, vert)};
            auto ml = dev->createDescriptorSetLayoutUnique(DescriptorSetLayoutCreateInfo({}, mb));
            auto mpl = dev->createPipelineLayoutUnique(PipelineLayoutCreateInfo({}, *ml));
            auto mpipe = createPipeline(*mpl, RenderKind::Mesh);
            MeshBlock mat{};
            mat.rotation = {0, 1, -1, 0};
            mat.post = {0, 0, 1, 1};
            mat.pre = {-1, -1, 2, 2};
            mat.begin[0] = 1;
            mat.begin[5] = -1;
            mat.begin[10] = 1;
            mat.begin[11] = -1;
            memcpy(mat.end, mat.begin, sizeof(mat.end));
            auto uniform = buffer(sizeof(mat), BufferUsageFlagBits::eUniformBuffer);
            memcpy(uniform.map, &mat, sizeof(mat));
            DescriptorBufferInfo uview(*uniform.buf, 0, sizeof(mat));
            array<DescriptorSet, 2> msets = {setFor(*ml), setFor(*ml)};
            for (unsigned eye = 0; eye < 2; ++eye) {
                beginPass(fbs[eye], EW, EH);
                viewport(0, EW, EH);
                c.bindPipeline(PipelineBindPoint::eGraphics, *sPipe);
                c.bindDescriptorSets(PipelineBindPoint::eGraphics, *spl, 0, sset, {});
                Vec view[4] = {{-TX, TX, TY, -TY}, {0, 0, 0, 1}, {}, {offsets[eye], 0, 0, 0}};
                c.pushConstants(*spl, both, 0, sizeof(view), view);
                c.draw(192, 1, 0, 0);
                c.endRenderPass();
                transition(*eyes[eye]->image, ImageLayout::eColorAttachmentOptimal,
                           ImageLayout::eShaderReadOnlyOptimal, AccessFlagBits::eColorAttachmentWrite,
                           AccessFlagBits::eShaderRead, PipelineStageFlagBits::eColorAttachmentOutput,
                           PipelineStageFlagBits::eFragmentShader);
                auto tex = descriptor(*eyeSampler, *eyes[eye]->view);
                std::array<WriteDescriptorSet, 2> wr = {
                    WriteDescriptorSet(msets[eye], 0, 0, 1, DescriptorType::eCombinedImageSampler, &tex),
                    WriteDescriptorSet(msets[eye], 1, 0, 1, DescriptorType::eUniformBuffer, nullptr, &uview)};
                dev->updateDescriptorSets(wr, {});
            }
            beginPass(*panelFb, W, 2 * H);
            c.bindPipeline(PipelineBindPoint::eGraphics, *mpipe);
            for (unsigned eye = 0; eye < 2; ++eye) {
                c.bindDescriptorSets(PipelineBindPoint::eGraphics, *mpl, 0, msets[eye], {});
                drawEyeMesh(eye);
            }
            finishPanel();
            dev->unmapMemory(*uniform.memory);
            dev->unmapMemory(*storage.memory);
        } else {
            std::array<DescriptorSetLayoutBinding,3> bindings = {
                DescriptorSetLayoutBinding(0, DescriptorType::eUniformBuffer, 1, both),
                DescriptorSetLayoutBinding(1, DescriptorType::eCombinedImageSampler, 13, frag),
                DescriptorSetLayoutBinding(2, DescriptorType::eStorageBuffer,1,frag)};
            auto dl = dev->createDescriptorSetLayoutUnique(DescriptorSetLayoutCreateInfo({}, measure_counts ? 3u : 2u, bindings.data()));
            PushConstantRange push(both, 0, 64);
            auto pl = dev->createPipelineLayoutUnique(PipelineLayoutCreateInfo({}, *dl, push));
            auto pipe = createPipeline(*pl, RenderKind::Direct);
            UniquePipeline skyPipe;
            if (skytiles) skyPipe = createPipeline(*pl, RenderKind::Sky);
            std::array<DescriptorSet,2> sets={setFor(*dl),setFor(*dl)};
            DirectBlock block{};
            if (argc == 9 && !fixture && !layers) {
                const auto bytes = load(argv[8]);
                if (bytes.size() * sizeof(uint32_t) != offsetof(DirectBlock, settings))
                    throw runtime_error("Aether uniform extent differs from shader layout");
                std::memcpy(&block, bytes.data(), offsetof(DirectBlock, settings));
            }
            block.settings = {1, 0, 0, 0};
            block.shapes[0] = {{0, 0, -1, curve},     {1, 0, 0, 1.8f}, {0, -1, 0, 1.0125f},
                               {1600, 900, 0, 0}, {0, 0, 0, 0},    {1, 1, 1, 1}};
            if (fixture) {
                auto shape = load(argv[7]);
                if (shape.size() != (skytiles ? 40 : 12)) throw runtime_error("wrong geometry or theme extent");
                if (skytiles) std::memcpy(&block, shape.data() + 12, offsetof(DirectBlock, settings));
                for (unsigned axis=0;axis<4;++axis) {
                    block.shapes[0].centre[axis]=std::bit_cast<float>(shape[axis]);
                    block.shapes[0].right[axis]=std::bit_cast<float>(shape[4+axis]);
                    block.shapes[0].down[axis]=std::bit_cast<float>(shape[8+axis]);
                }
            }
            if (stack) {
                block.settings[0] = 12;
                block.glass = {.7f, .8f, .9f, .16f};
                block.optics = {45, 23, .5f, 0};
                for (int i = 0; i < 12; ++i) {
                    float yaw = .008f*(i%5-2), pitch = .003f*(i%3-1);
                    float cy=cos(yaw), sy=sin(yaw), cp=cos(pitch), sp=sin(pitch);
                    float width = .8f + .10f*(i%4);
                    auto &shape=block.shapes[i];
                    shape.centre={.12f*(i%4-1.5f),.10f*(i/4-1),-1.f-.30f*i,i%3==0?5.f:0.f};
                    shape.right={cy,0,-sy,width};
                    shape.down={sy*sp,-cp,cy*sp,.75f*width};
                    shape.pixels={1600,900,float(i*2),1.f/900};
                    const float empty = std::bit_cast<float>(0x0f0f0f0fu);
                    shape.material={i%5==0?-1.f:0.f,1,empty,empty};
                    shape.tint={.55f+.03f*i,.72f-.04f*i,.85f-.03f*i,1};
                }
            }
            if (underlay || overlay) {
                block.shapes[0].centre = {-.8f, 0, -1, 0};
                block.shapes[0].right[3] = 2.4f;
                if (overlay) {
                    block.settings[0] = 2;
                    block.shapes[1] = block.shapes[0];
                    auto &ui = block.shapes[0];
                    ui.centre = {.4f, 0, -.5f, 0};
                    ui.right[3] = 1.4f;
                    ui.pixels[3] = 1.f / SH;
                    // Fixture contains exactly four empty columns per eight-cell row.
                    const float empty = std::bit_cast<float>(0x0f0f0f0fu);
                    ui.material = {1, 0, empty, empty};
                }
            }
            HostBuffer counters;
            if(layers) {
                auto bytes=load(argv[7]);
                if(bytes.size()*4!=sizeof(block)) throw runtime_error("fixture Scene block size differs");
                std::memcpy(&block,bytes.data(),sizeof(block));
            }
            if (measure_counts) {
                counters=buffer(W*2*H*4,BufferUsageFlagBits::eStorageBuffer);
                std::memset(counters.map,0xff,W*2*H*4);
            }
            const auto alignment=prop.limits.minUniformBufferOffsetAlignment;
            const auto stride=(sizeof(block)+alignment-1)/alignment*alignment;
            auto u = buffer(2*stride, BufferUsageFlagBits::eUniformBuffer);
            std::array<DescriptorImageInfo, 13> desc;
            desc.fill(descriptor(*surfaceSampler, *texture.view));
            if(layers) {
                for(unsigned i=0;i<4;++i) desc[i]=descriptor(*surfaceSampler,*image_for(i,true).view);
                desc[12]=descriptor(*surfaceSampler,*image_for(4,true).view);
            }
            for(unsigned eye=0;eye<2;++eye) {
                for(int i=0;i<int(block.settings[0]);++i)
                    block.projected_bounds[i]=projection_bounds(block.shapes[i],offsets[eye]);
                std::memcpy(static_cast<char*>(u.map)+eye*stride,&block,sizeof(block));
                DescriptorBufferInfo buf(*u.buf,eye*stride,sizeof(block));
                std::array<WriteDescriptorSet, 2> wr = {
                    WriteDescriptorSet(sets[eye], 0, 0, 1, DescriptorType::eUniformBuffer, nullptr, &buf),
                    WriteDescriptorSet(sets[eye], 1, 0, 13, DescriptorType::eCombinedImageSampler, desc.data())};
                dev->updateDescriptorSets(wr, {});
                if(measure_counts) {
                    DescriptorBufferInfo target(*counters.buf,0,W*2*H*4);
                    dev->updateDescriptorSets(WriteDescriptorSet(sets[eye],2,0,1,DescriptorType::eStorageBuffer,nullptr,&target),{});
                }
            }
            beginPass(*panelFb, W, 2 * H);
            c.bindPipeline(PipelineBindPoint::eGraphics, *pipe);
            for (unsigned eye = 0; eye < 2; ++eye) {
                c.bindDescriptorSets(PipelineBindPoint::eGraphics,*pl,0,sets[eye],{});
                Vec pose[4] = {{0, 0, 0, 1}, {offsets[eye], 0, 0, 0}, {-TX, TX, TY, -TY}, {0, 1, -1, 0}};
                c.pushConstants(*pl, both, 0, sizeof(pose), pose);
                drawEyeMesh(eye, *pipe, *skyPipe);
            }
            finishPanel();
            if(measure_counts) {
                ofstream counts;
                counts.exceptions(ios::failbit|ios::badbit);
                counts.open(argv[8],ios::binary);
                counts.write(static_cast<const char*>(counters.map),W*2*H*4);
                dev->unmapMemory(*counters.memory);
            }
            dev->unmapMemory(*u.memory);
        }
        for (const auto *b : {&stagesrc, &resultbuf, &vb, &ib})
            dev->unmapMemory(*b->memory);
    }
    std::cout << "validation_errors=" << errors << " validation_warnings=" << warnings << '\n';
    return errors || warnings ? 1 : 0;
} catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 1;
}
