// SPDX-License-Identifier: GPL-3.0-or-later
#version 450
// Read the projective interpolant from the production plane vertex shader.
layout(location=0) in vec3 homogeneous_uv;
layout(location=1) in vec3 sky;
layout(location=2) in vec2 green_uv;
layout(location=3) in vec3 red_hit;
layout(location=4) in vec3 blue_hit;
layout(location=5) in vec4 red_blue_uv;
layout(location=0) out vec4 color;
void main() {
    const int channel=READBACK_CHANNEL;
    vec3 h = channel==0 ? red_hit : channel==1 ? homogeneous_uv : blue_hit;
    vec2 optical_uv = channel==0 ? red_blue_uv.xy : channel==1 ? green_uv : red_blue_uv.zw;
    if (any(isnan(sky)) || any(lessThan(optical_uv, vec2(0))) || any(greaterThan(optical_uv, vec2(1))) ||
        h.z <= 1e-6 || any(lessThan(h.xy, vec2(0))) || any(greaterThan(h.xy, vec2(h.z)))) {
        color = vec4(1);
        return;
    }
    uvec2 uv = uvec2(round((h.xy / h.z) * 65534.0));
    vec4 packed = vec4(uv.x & 255u, uv.x >> 8, uv.y & 255u, uv.y >> 8) / 255.0;
    color = vec4(mix(pow((packed.rgb + 0.055) / 1.055, vec3(2.4)), packed.rgb / 12.92,
                     lessThanEqual(packed.rgb, vec3(0.04045))), packed.a);
}
