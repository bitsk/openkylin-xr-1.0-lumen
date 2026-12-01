#!/usr/bin/env python3
"""Verify the public L4 desktop shader recipe against the ARM64 ELF and its SPIR-V."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

MODULES = {
    'mesh': ('mesh.vert', []),
    'plane-vertex': ('plane.vert', []),
    'plane-fragment': ('plane.frag', []),
    'surfaces': ('raycast.frag', ['HAS_TEXTURES']),
    'window': ('raycast.frag', ['HAS_TEXTURES','SINGLE_WINDOW']),
    'procedural': ('raycast.frag', []),
    'ordered': ('raycast.frag', ['HAS_TEXTURES','ORDERED_DEPTH']),
    'ordered-glass': ('raycast.frag', ['ORDERED_DEPTH']),
}

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def vertex_ray(main, attribute, lanes, output):
    # Follow the calibration attribute, its two swizzled lanes, the lens-to-world
    # conversion and the final varying store through their actual SPIR-V IDs.
    pattern = (rf'(%\w+) = OpLoad %v4float %{attribute}\s+'
               rf'(%\w+) = OpVectorShuffle %v2float \1 \1 {lanes}\s+'
               rf'OpStore (%\w+) \2\s+(%\w+) = OpFunctionCall %v3float %world_ray_\w+ \3\s+'
               rf'OpStore %{output} \4')
    require(re.search(pattern, main), f'{output} lacks calibrated ray chain')

def blocks(function):
    items = re.split(r'(?m)^\s*(%\w+) = OpLabel\s*$', function)[1:]
    return dict(zip(items[::2],items[1::2]))

def audit(name, assembly):
    funcs = dict(re.findall(r'(?ms)^\s*(%\w+) = OpFunction .+?\n(.*?)^\s*OpFunctionEnd\s*$',assembly))
    main = funcs['%main']
    binding = re.findall(r'OpDecorate (%\w+) Binding (\d+)',assembly)
    resources = re.findall(r'(?m)^\s*(%\w+) = OpVariable %\w+ UniformConstant\s*$',assembly)
    image_ops = re.findall(r'\b(OpImage(?:Sample|Gather|Dref|Sparse|Fetch|Read|Write)\w*)\b[^\n]*',assembly)
    grad = re.findall(r'\bOpImageSampleExplicitLod\b[^\n]+\bGrad\b',assembly)
    expected = {'plane-fragment':1,'surfaces':13,'ordered':13,'window':14}.get(name,0)
    require(len(image_ops)==len(grad)==expected, f'{name} image instruction inventory changed')
    expected_resources = []
    if expected:
        expected_resources = ['%window_source'] if name=='plane-fragment' else ['%sources']
    require(resources==expected_resources, f'{name} sampled image interface changed')
    require(all(f'OpDecorate {resource} DescriptorSet 0' in assembly for resource in resources),
            f'{name} sampled image descriptor set changed')
    require(all((k=='%scene' and v=='0') or (k in resources and v=='1') for k,v in binding),
            f'{name} has an unexpected descriptor binding')

    colours=('red','green','blue')
    if name in ('mesh','plane-vertex'):
        for i,(attr,lanes) in enumerate([('position_red','2 3'),('green_blue','0 1'),('green_blue','2 3')]):
            vertex_ray(main,attr,lanes,colours[i]+'_ray' if name=='mesh' else 'rgb'[i])
        if name=='plane-vertex':
            for colour in colours:
                require(re.search(r'(%\w+) = OpFunctionCall %v3float %plane_hit_[^\n]+\n\s+OpStore %'+colour+r'_hit \1',main),
                        'missing per-colour projective hit')
    if name=='sky':
        require(main.count('OpFunctionCall %bool %inside_lens_')==3 and
                'OpLoopMerge' not in main and 'OpImage' not in main and not binding,
                'empty sky must only use each channel optical mask and interpolated radiance')
        return {'sample_instructions_in_module':len(grad),'sampled_image_bindings':resources}
    if name.endswith('vertex') or name=='mesh':
        return {'sample_instructions_in_module':len(grad),'sampled_image_bindings':resources}
    planar = name=='plane-fragment'
    trace_name = 'channel' if planar else 'trace_channel'
    trace = next(code for key,code in funcs.items() if key.startswith('%'+trace_name+'_'))
    calls=re.findall(r'OpFunctionCall %float %'+trace_name+r'_\w+ ([^\n]+)',main)
    require(len(calls)==3, 'each calibrated ray must trace its own channel')
    for i,arguments in enumerate(calls):
        arg=arguments.split()
        source=colours[i]+('_hit' if planar else '_ray')
        require('OpStore '+arg[0]+' %int_'+str(i)+'\n' in main, 'channel index changed')
        ray_arg=arg[2] if planar else arg[1]
        require(re.search(r'(%\w+) = OpLoad %v3float %'+source+r'\s+OpStore '+ray_arg+r' \1\n',main),
                'channel does not receive its own ray or projective hit')
        for op in ('OpDPdx','OpDPdy'):
            require(re.search(r'(%\w+) = OpLoad %v3float %'+source+r'\s+%\w+ = '+op+r' %v3float \1',main),
                    'gradient does not differentiate this calibrated ray')
    if planar:
        require('OpFDiv' in trace and 'OpLoopMerge' not in trace,'projective colour/UV calculation changed')
    if name in ('window','surfaces','ordered'):
        select = next(code for key,code in funcs.items() if key.startswith('%sample_source_'))
        switch = re.findall(r'(?m)\bOpSwitch %\w+ ([^\n]+)',select)
        require(len(switch)==1,'descriptor selector must have one switch')
        entries=switch[0].split()
        destinations={int(i):j for i,j in zip(entries[1::2],entries[2::2])}
        require(sorted(destinations)==list(range(12)),'descriptor cases changed')
        destinations[12]=entries[0]
        labels=blocks(select)
        require(len(set(destinations.values()))==13,'descriptor cases must be disjoint')
        for i,label in destinations.items():
            body=labels[label]
            require(f'%sources %int_{i}\n' in body and body.count('OpImageSampleExplicitLod')==1 and
                    re.search(r'(%\w+) = OpImageSampleExplicitLod[^\n]+\n\s*OpReturnValue \1\s*$',body),
                    f'descriptor arm {i} must return immediately after its single sample')
        sky=next(code for key,code in funcs.items() if key.startswith('%sky_channel_'))
        layer=next(code for key,code in funcs.items() if key.startswith('%layer_channel_'))
        require(sky.count('OpFunctionCall %v4float %sample_source_')==1 and 'OpLoopMerge' not in sky and
                '%scene %int_5 %uint_1' in sky and 'OpFOrdGreaterThan' in sky,'panorama guard changed')
        require(trace.count('OpFunctionCall %float %sky_channel_')==1 and
                re.search(r'OpFOrdLessThan %bool %\w+ %float_0_995',trace),'background cutoff changed')
        require(trace.count('OpFunctionCall %v2float %layer_channel_')==1,'unexpected colour layer call sites')
        read_op = 'OpImageSampleExplicitLod' if name=='window' else 'OpFunctionCall %v4float %sample_source_'
        load_blocks = [b for b in blocks(layer).values() if read_op in b]
        require(len(load_blocks)==1 and layer.count(read_op)==1,'one source operation per selected layer')
        require(re.search(r'(%\w+) = OpLoad %int %samples\s+(%\w+) = OpIAdd %int \1 %int_1\s+OpStore %samples \2',
                          load_blocks[0]),'actual colour read and increment must share one basic block')
        require(layer.count('OpStore %samples ')==1 and 'OpLoopMerge' not in layer,
                'source count or inner colour loop changed')
        if name=='window':
            require('OpLoopMerge' not in trace,'single window must have no traversal loop')
        else:
            pattern=(r'(%\w+) = OpFOrdGreaterThanEqual %bool %\w+ %float_0_995\w*\s+'
                     r'(%\w+) = OpLoad %int %samples_\d+\s+(%\w+) = OpIEqual %bool \2 %int_3\s+'
                     r'(%\w+) = OpLogicalOr %bool \1 \3\s+OpSelectionMerge %\w+ None\s+'
                     r'OpBranchConditional \4 (%\w+) %\w+')
            stop=re.search(pattern,trace)
            require(stop,'missing opacity-or-third-read exit')
            dest=blocks(trace)[stop[5]]
            merge=re.search(r'OpBranch (%\w+)\s*$',dest)
            require(merge and f'OpLoopMerge {merge[1]} ' in trace,'cutoff must break out of the layer loop')
    return {'sample_instructions_in_module':len(grad),'sampled_image_bindings':resources}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('shader_outputs',type=Path)
    parser.add_argument('arm64_elf',type=Path)
    parser.add_argument('--revision',required=True,help='exact audited xr-shell commit')
    parser.add_argument('--compiler',default='glslangValidator')
    args=parser.parse_args()
    sha=subprocess.check_output(['git','-C',args.source,'rev-parse','HEAD'],text=True).strip()
    require(sha==args.revision,'select the documented xr-shell commit')
    subprocess.run(['git','-C',args.source,'diff','--exit-code','HEAD','--','vultra-backend-direct/shaders','vultra-backend-direct/build.rs'],check=True,stdout=subprocess.DEVNULL)
    flags=['-V','--target-env','vulkan1.1']
    exe=args.arm64_elf.read_bytes()
    require(exe[:7]==b'\x7fELF\x02\x01\x01' and int.from_bytes(exe[18:20],'little')==183,'expected AArch64 ELF')
    headers=subprocess.check_output(['readelf','-SW',args.arm64_elf],text=True)
    offset,size=map(lambda n:int(n,16),re.search(r'\] \.rodata\s+PROGBITS\s+\w+\s+(\w+)\s+(\w+)',headers).groups())
    rodata=exe[offset:offset+size]
    report={}
    with tempfile.TemporaryDirectory(dir=args.shader_outputs) as scratch:
        modules = dict(MODULES)
        recipe = (args.source/'vultra-backend-direct/build.rs').read_text()
        if '"sky.spv"' in recipe:
            modules['sky'] = ('sky.frag', [])
        require(set(re.findall(r'"([\w-]+)\.spv"',recipe)) == set(modules),'unrecognized release shader outputs')
        for name,(input_name,defines) in modules.items():
            binary=args.shader_outputs/(name+'.spv')
            code=binary.read_bytes()
            output=Path(scratch)/(name+'.spv')
            subprocess.run([args.compiler,*flags,*['-D'+d+'=1' for d in defines],'-o', output,
                            args.source/'vultra-backend-direct/shaders'/input_name],check=True,stdout=subprocess.DEVNULL)
            require(code==output.read_bytes() and rodata.count(code)==1,f'{name}: source, release output or ELF mismatch')
            subprocess.run(['spirv-val','--target-env','vulkan1.1',binary],check=True)
            asm=subprocess.check_output(['spirv-dis','--no-header',binary],text=True)
            report[name]={**audit(name,asm),'sha256':hashlib.sha256(code).hexdigest(),
                          'ELF_file_offset':offset+rodata.index(code),'source':input_name,'defines':defines}
    print(json.dumps({'xr_shell':sha,'elf_sha256':hashlib.sha256(exe).hexdigest(),
                      'compiler':subprocess.check_output([args.compiler,'--version'],text=True).splitlines()[0],
                      'validation_target':'vulkan1.1','modules':report},indent=2))

if __name__=='__main__':
    main()
