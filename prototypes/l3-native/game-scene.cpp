#include <vulkan/vulkan.h>
#include <openvr.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
static void check(int result, const char *where)
{
    if (result != 0) {
        std::fprintf(stderr, "%s result=%d\n", where, result);
        std::exit(1);
    }
}

static std::vector<const char *> extension_list(std::vector<char> &names)
{
    std::vector<const char *> extensions;
    for (char *name = std::strtok(names.data(), " "); name; name = std::strtok(nullptr, " ")) {
        extensions.push_back(name);
    }
    return extensions;
}

int main()
{
    setvbuf(stdout,nullptr,_IOLBF,0);
    vr::EVRInitError error;
    auto *system=vr::VR_Init(&error,vr::VRApplication_Scene);
    check(error,"VR_Init");
    auto *compositor=vr::VRCompositor();
    if(!compositor) return 1;
    std::vector<char> instance_extension_names(compositor->GetVulkanInstanceExtensionsRequired(nullptr,0));
    if(instance_extension_names.empty()) return 1;
    compositor->GetVulkanInstanceExtensionsRequired(instance_extension_names.data(),instance_extension_names.size());
    auto instance_extensions=extension_list(instance_extension_names);
    VkApplicationInfo application_info{};
    application_info.sType=VK_STRUCTURE_TYPE_APPLICATION_INFO;
    application_info.apiVersion=VK_API_VERSION_1_1;
    application_info.pApplicationName="Lumen OpenVR Scene";
    VkInstanceCreateInfo instance_info{};
    instance_info.sType=VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO;
    instance_info.pApplicationInfo=&application_info;
    instance_info.enabledExtensionCount=instance_extensions.size();
    instance_info.ppEnabledExtensionNames=instance_extensions.data();
    VkInstance instance;
    check(vkCreateInstance(&instance_info,nullptr,&instance),"vkCreateInstance");
    uint64_t output_device=0;
    system->GetOutputDevice(&output_device,vr::TextureType_Vulkan,instance);
    if(!output_device)return 1;
    auto physical=reinterpret_cast<VkPhysicalDevice>(output_device);
    std::vector<char> device_extension_names(compositor->GetVulkanDeviceExtensionsRequired(physical,nullptr,0));
    if(device_extension_names.empty())return 1;
    compositor->GetVulkanDeviceExtensionsRequired(physical,device_extension_names.data(),device_extension_names.size());
    auto device_extensions=extension_list(device_extension_names);
    uint32_t family_count=0;
    vkGetPhysicalDeviceQueueFamilyProperties(physical,&family_count,nullptr);
    std::vector<VkQueueFamilyProperties> families(family_count);
    vkGetPhysicalDeviceQueueFamilyProperties(physical,&family_count,families.data());
    uint32_t family=0;
    while(family<family_count && !(families[family].queueFlags & VK_QUEUE_GRAPHICS_BIT)) ++family;
    if(family==family_count)return 1;
    float priority=1.0f;
    VkDeviceQueueCreateInfo queue_info{};
    queue_info.sType=VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO;
    queue_info.queueFamilyIndex=family;
    queue_info.queueCount=1;
    queue_info.pQueuePriorities=&priority;
    VkDeviceCreateInfo device_info{};
    device_info.sType=VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO;
    device_info.queueCreateInfoCount=1;
    device_info.pQueueCreateInfos=&queue_info;
    device_info.enabledExtensionCount=device_extensions.size();
    device_info.ppEnabledExtensionNames=device_extensions.data();
    VkDevice device;
    check(vkCreateDevice(physical,&device_info,nullptr,&device),"vkCreateDevice");
    VkQueue queue;
    vkGetDeviceQueue(device,family,0,&queue);
    VkImageCreateInfo image_info{};
    image_info.sType=VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO;
    image_info.imageType=VK_IMAGE_TYPE_2D;
    image_info.format=VK_FORMAT_R8G8B8A8_UNORM;
    image_info.extent={128,128,1};
    image_info.mipLevels=image_info.arrayLayers=1;
    image_info.samples=VK_SAMPLE_COUNT_1_BIT;
    image_info.usage=VK_IMAGE_USAGE_TRANSFER_SRC_BIT|VK_IMAGE_USAGE_TRANSFER_DST_BIT|VK_IMAGE_USAGE_SAMPLED_BIT;
    image_info.tiling=VK_IMAGE_TILING_OPTIMAL;
    VkImage image;
    check(vkCreateImage(device,&image_info,nullptr,&image),"vkCreateImage");
    VkMemoryRequirements requirements;
    vkGetImageMemoryRequirements(device,image,&requirements);
    VkPhysicalDeviceMemoryProperties memory_properties;
    vkGetPhysicalDeviceMemoryProperties(physical,&memory_properties);
    uint32_t memory_type=0;
    while(memory_type<memory_properties.memoryTypeCount && (!(requirements.memoryTypeBits&(1u<<memory_type)) || !(memory_properties.memoryTypes[memory_type].propertyFlags&VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT)))++memory_type;
    if(memory_type==memory_properties.memoryTypeCount)return 1;
    VkMemoryAllocateInfo allocation_info{};
    allocation_info.sType=VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO;
    allocation_info.allocationSize=requirements.size;
    allocation_info.memoryTypeIndex=memory_type;
    VkDeviceMemory memory;
    check(vkAllocateMemory(device,&allocation_info,nullptr,&memory),"vkAllocateMemory");
    check(vkBindImageMemory(device,image,memory,0),"vkBindImageMemory");
    VkCommandPoolCreateInfo pool_info{};
    pool_info.sType=VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO;
    pool_info.queueFamilyIndex=family;
    VkCommandPool pool;
    check(vkCreateCommandPool(device,&pool_info,nullptr,&pool),"pool");
    VkCommandBufferAllocateInfo buffer_info{};
    buffer_info.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO;
    buffer_info.commandPool=pool;
    buffer_info.commandBufferCount=1;
    buffer_info.level=VK_COMMAND_BUFFER_LEVEL_PRIMARY;
    VkCommandBuffer command;
    check(vkAllocateCommandBuffers(device,&buffer_info,&command),"command");
    VkCommandBufferBeginInfo begin_info{};
    begin_info.sType=VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO;
    check(vkBeginCommandBuffer(command,&begin_info),"begin");
    VkImageMemoryBarrier barrier{};
    barrier.sType=VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER;
    barrier.srcQueueFamilyIndex=barrier.dstQueueFamilyIndex=VK_QUEUE_FAMILY_IGNORED;
    barrier.image=image;
    barrier.subresourceRange={VK_IMAGE_ASPECT_COLOR_BIT,0,1,0,1};
    barrier.oldLayout=VK_IMAGE_LAYOUT_UNDEFINED;
    barrier.newLayout=VK_IMAGE_LAYOUT_TRANSFER_DST_OPTIMAL;
    barrier.dstAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
    vkCmdPipelineBarrier(command,VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,0,0,nullptr,0,nullptr,1,&barrier);
    VkClearColorValue color{};
    color.float32[0]=.05f;
    color.float32[1]=.35f;
    color.float32[2]=.55f;
    color.float32[3]=1.0f;
    vkCmdClearColorImage(command,image,barrier.newLayout,&color,1,&barrier.subresourceRange);
    barrier.oldLayout=barrier.newLayout;
    barrier.newLayout=VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL;
    barrier.srcAccessMask=VK_ACCESS_TRANSFER_WRITE_BIT;
    barrier.dstAccessMask=VK_ACCESS_TRANSFER_READ_BIT;
    vkCmdPipelineBarrier(command,VK_PIPELINE_STAGE_TRANSFER_BIT,VK_PIPELINE_STAGE_TRANSFER_BIT,0,0,nullptr,0,nullptr,1,&barrier);
    check(vkEndCommandBuffer(command),"end");
    VkSubmitInfo submit{};
    submit.sType=VK_STRUCTURE_TYPE_SUBMIT_INFO;
    submit.commandBufferCount=1;
    submit.pCommandBuffers=&command;
    VkFenceCreateInfo fence_info{};
    fence_info.sType=VK_STRUCTURE_TYPE_FENCE_CREATE_INFO;
    VkFence fence;
    check(vkCreateFence(device,&fence_info,nullptr,&fence),"fence");
    check(vkQueueSubmit(queue,1,&submit,fence),"submit color");
    check(vkWaitForFences(device,1,&fence,VK_TRUE,5000000000),"wait color");
    vr::VRVulkanTextureData_t texture_data{reinterpret_cast<uint64_t>(image),device,physical,instance,queue,family,128,128,image_info.format,1};
    vr::Texture_t texture{&texture_data,vr::TextureType_Vulkan,vr::ColorSpace_Gamma};
    vr::TrackedDevicePose_t poses[vr::k_unMaxTrackedDeviceCount]{};
    uint32_t tracked=0;
    for(unsigned frame=0;frame<48;++frame){
        check(compositor->WaitGetPoses(poses,vr::k_unMaxTrackedDeviceCount,nullptr,0),"WaitGetPoses");
        check(compositor->Submit(vr::Eye_Left,&texture),"Submit left");
        check(compositor->Submit(vr::Eye_Right,&texture),"Submit right");
        compositor->PostPresentHandoff();
        tracked+=poses[vr::k_unTrackedDeviceIndex_Hmd].bPoseIsValid;
    }
    std::printf("OPENVR_SCENE frames=48 left=48 right=48 valid_head_poses=%u\n",tracked);
    check(vkDeviceWaitIdle(device),"final queue work before VR_Shutdown");
    vr::VR_Shutdown();
    vkDestroyFence(device,fence,nullptr);
    vkDestroyCommandPool(device,pool,nullptr);
    vkDestroyImage(device,image,nullptr);
    vkFreeMemory(device,memory,nullptr);
    vkDestroyDevice(device,nullptr);
    vkDestroyInstance(instance,nullptr);
    return tracked?0:1;
}
