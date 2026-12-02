/* Optional diagnostics for a single-device Direct acceptance run. Match sampled
 * command order to Turnip draw intervals. Scissors bound submitted pixels and
 * do not measure surviving fragments. No queries are inserted in the pass. */
#include <inttypes.h>
#include <stdlib.h>

static PFN_vkCreateShaderModule draw_create_shader;
static PFN_vkCreateGraphicsPipelines draw_create_pipelines;
static PFN_vkCmdBeginRenderPass draw_begin_pass;
static PFN_vkCmdBindPipeline draw_bind;
static PFN_vkCmdSetScissor draw_scissor;
static PFN_vkCmdDrawIndexed draw_indexed;
static atomic_uint draw_serial;
static _Thread_local struct {
    VkCommandBuffer cmd;
    VkRect2D rect;
    VkPipeline pipeline;
    unsigned serial;
    unsigned index;
} sample;

static VKAPI_ATTR VkResult VKAPI_CALL
inspect_shader(VkDevice dev, const VkShaderModuleCreateInfo *info, const VkAllocationCallbacks *alloc,
               VkShaderModule *out)
{
    VkResult rc = draw_create_shader(dev, info, alloc, out);
    if (rc == VK_SUCCESS) {
        uint64_t h = UINT64_C(14695981039346656037);
        const unsigned char *bytes = (const unsigned char *)info->pCode;
        for (size_t i = 0; i < info->codeSize; i++)
            h = (h ^ bytes[i]) * UINT64_C(1099511628211);
        fprintf(stderr, "DRAW_AUDIT shader module=%" PRIx64 " spirv=%016" PRIx64 "\n", (uint64_t)*out, h);
    }
    return rc;
}

static VKAPI_ATTR VkResult VKAPI_CALL
inspect_pipelines(VkDevice dev, VkPipelineCache cache, uint32_t count,
                  const VkGraphicsPipelineCreateInfo *infos, const VkAllocationCallbacks *alloc, VkPipeline *out)
{
    VkResult rc = draw_create_pipelines(dev, cache, count, infos, alloc, out);
    if (rc == VK_SUCCESS)
        for (uint32_t i = 0; i < count; i++)
            for (uint32_t s = 0; s < infos[i].stageCount; s++)
                if (infos[i].pStages[s].stage == VK_SHADER_STAGE_FRAGMENT_BIT)
                    fprintf(stderr, "DRAW_AUDIT pipeline handle=%" PRIx64 " fs=%" PRIx64 "\n",
                            (uint64_t)out[i], (uint64_t)infos[i].pStages[s].module);
    return rc;
}

static VKAPI_ATTR void VKAPI_CALL
inspect_pass(VkCommandBuffer cmd, const VkRenderPassBeginInfo *info, VkSubpassContents contents)
{
    sample.serial = atomic_fetch_add(&draw_serial, 1) + 1;
    sample.cmd = sample.serial % 8 == 0 ? cmd : VK_NULL_HANDLE;
    sample.pipeline = VK_NULL_HANDLE;
    sample.rect = (VkRect2D){0};
    sample.index = 0;
    draw_begin_pass(cmd, info, contents);
}

static VKAPI_ATTR void VKAPI_CALL
inspect_bind(VkCommandBuffer cmd, VkPipelineBindPoint point, VkPipeline pipeline)
{
    if (cmd == sample.cmd && point == VK_PIPELINE_BIND_POINT_GRAPHICS)
        sample.pipeline = pipeline;
    draw_bind(cmd, point, pipeline);
}

static VKAPI_ATTR void VKAPI_CALL
inspect_scissor(VkCommandBuffer cmd, uint32_t first, uint32_t n, const VkRect2D *rect)
{
    if (cmd == sample.cmd && first == 0 && n)
        sample.rect = rect[0];
    draw_scissor(cmd, first, n, rect);
}

static VKAPI_ATTR void VKAPI_CALL
inspect_draw(VkCommandBuffer cmd, uint32_t count, uint32_t instances, uint32_t first, int32_t base, uint32_t first_instance)
{
    if (cmd == sample.cmd) {
        fprintf(stderr, "DRAW_AUDIT draw pass=%u draw=%u pipeline=%" PRIx64 " count=%u x=%d y=%d w=%u h=%u\n",
                sample.serial, sample.index++, (uint64_t)sample.pipeline, count, sample.rect.offset.x,
                sample.rect.offset.y, sample.rect.extent.width, sample.rect.extent.height);
    }
    draw_indexed(cmd, count, instances, first, base, first_instance);
}

static void
prepare_draw_audit(VkDevice dev)
{
    if (!getenv("XROS_DRAW_AUDIT"))
        return;
#define LOAD(proc, name) proc = (PFN_##name)next_device(dev, #name)
    LOAD(draw_create_shader, vkCreateShaderModule);
    LOAD(draw_create_pipelines, vkCreateGraphicsPipelines);
    LOAD(draw_begin_pass, vkCmdBeginRenderPass);
    LOAD(draw_bind, vkCmdBindPipeline);
    LOAD(draw_scissor, vkCmdSetScissor);
    LOAD(draw_indexed, vkCmdDrawIndexed);
#undef LOAD
}

static PFN_vkVoidFunction
draw_proc(const char *name)
{
    if (!draw_indexed)
        return NULL;
#define PROC(function, implementation) if (!strcmp(name, #function)) return (PFN_vkVoidFunction)implementation
    PROC(vkCreateShaderModule, inspect_shader);
    PROC(vkCreateGraphicsPipelines, inspect_pipelines);
    PROC(vkCmdBeginRenderPass, inspect_pass);
    PROC(vkCmdBindPipeline, inspect_bind);
    PROC(vkCmdSetScissor, inspect_scissor);
    PROC(vkCmdDrawIndexed, inspect_draw);
#undef PROC
    return NULL;
}
