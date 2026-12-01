// SPDX-License-Identifier: MIT
#include <openxr/openxr.h>
#include <stdio.h>

int
main(void)
{
    const XrInstanceCreateInfo create = {
        .type = XR_TYPE_INSTANCE_CREATE_INFO,
        .applicationInfo = {
            .applicationName = "Display owner reconnect",
            .apiVersion = XR_CURRENT_API_VERSION,
        },
    };
    const XrSystemGetInfo get = {
        .type = XR_TYPE_SYSTEM_GET_INFO,
        .formFactor = XR_FORM_FACTOR_HEAD_MOUNTED_DISPLAY,
    };
    for (unsigned cycle = 0; cycle < 12; cycle++) {
        XrInstance instance;
        XrSystemId system;
        XrResult result = xrCreateInstance(&create, &instance);
        if (XR_SUCCEEDED(result)) {
            result = xrGetSystem(instance, &get, &system);
            XrResult destroy = xrDestroyInstance(instance);
            if (XR_SUCCEEDED(result)) result = destroy;
        }
        if (XR_FAILED(result)) {
            fprintf(stderr, "cycle=%u result=%d\n", cycle, result);
            return 1;
        }
    }
    puts("loader_create_get_system_destroy=12");
    return 0;
}
