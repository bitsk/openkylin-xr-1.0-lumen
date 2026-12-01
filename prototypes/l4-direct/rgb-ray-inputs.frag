// SPDX-License-Identifier: GPL-3.0-or-later
#version 450
// Record rasterized directions and derivatives independently of surface shaders.
layout(location=0) in vec3 red_ray;
layout(location=1) in vec3 green_ray;
layout(location=2) in vec3 blue_ray;
layout(location=3) in vec2 green_uv;
layout(location=4) in vec3 sky;
layout(location=5) in vec4 red_blue_uv;
layout(location=0) out vec4 output_pixel;
layout(set=0,binding=2,std430) buffer Records { float values[]; } output_data;

void main() {
    vec3 rays[3]=vec3[3](red_ray,green_ray,blue_ray);
    vec2 dx[3]=vec2[3](dFdx(red_ray.xy),dFdx(green_ray.xy),dFdx(blue_ray.xy));
    vec2 dy[3]=vec2[3](dFdy(red_ray.xy),dFdy(green_ray.xy),dFdy(blue_ray.xy));
    ivec2 p=ivec2(gl_FragCoord.xy);
    if(p.x>=128 && p.x<1792 && (p.x&3)==2 && (p.y&3)==2) {
        int start=(p.y/4*416+(p.x-128)/4)*18;
        for(int c=0;c<3;++c) {
            int i=start+6*c;
            output_data.values[i]=rays[c].x;
            output_data.values[i+1]=rays[c].y;
            output_data.values[i+2]=dx[c].x;
            output_data.values[i+3]=dx[c].y;
            output_data.values[i+4]=dy[c].x;
            output_data.values[i+5]=dy[c].y;
        }
    }
    output_pixel=vec4(green_uv,red_blue_uv.x,1)+vec4(sky,0)*1e-6;
}
