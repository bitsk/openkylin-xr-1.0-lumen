#!/usr/bin/env python3
"""Verify the public L4 desktop shader recipe against the ARM64 ELF and its SPIR-V."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

REVISION = '7bfb614baf7a3f24676ab3c6e50ca427d74066dd'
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

    if name=='mesh':
        for attr, lanes, ray in [('position_red','2 3','red_ray'),('green_blue','0 1','green_ray'),('green_blue','2 3','blue_ray')]:
            vertex_ray(main,attr,lanes,ray)
    if name=='plane-vertex':
        require(re.search(r'(%\w+) = OpLoad %v4float %green_blue\s+(%\w+) = OpVectorShuffle %v2float \1 \1 0 1\s+OpStore %optical_uv \2',main),
                'plane lost the shared green optical coordinate')
        require('OpStore %homogeneous_uv' in main and 'OpDot' in main,'plane projection varying changed')
    if name=='plane-fragment':
        require('OpDPdx' in main and 'OpDPdy' in main and 'OpFDiv' in main,'plane UV/gradient computation changed')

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
        sky=next(code for key,code in funcs.items() if key.startswith('%sky_color_'))
        require(sky.count('OpFunctionCall %v4float %sample_source_')==1 and 'OpLoopMerge' not in sky and
                '%scene %int_5 %uint_1' in sky and 'OpFOrdGreaterThan' in sky,'panorama guard changed')
        for op in ['OpDPdx','OpDPdy']:
            require(re.search(r'(%\w+) = OpLoad %v3float %green_ray\s+%\w+ = '+op+r' %v3float \1',main),
                    f'{name} derivative must use the green calibrated ray')
        hits=re.findall(r'OpFunctionCall %bool %intersect_shape_\w+ %\w+ %\w+ (%\w+) %\w+',main)
        require(len(hits)==1 and re.search(r'(%\w+) = OpLoad %v3float %green_ray\s+OpStore '+hits[0]+r' \1',main),
                'window intersection does not use the green ray')
        require(main.count('OpFunctionCall %v3float %sky_color_')==1,'unexpected background call sites')
    if name in ('surfaces','ordered'):
        body=blocks(main)
        windows=[b for b in body.values() if 'OpFunctionCall %v4float %sample_source_' in b]
        require(len(windows)==1 and 'OpStore %sampled_window %true' in windows[0] and
                re.findall(r'OpStore %sampled_window (%\w+)',main)==['%false','%true'],
                'sampled-window flag must become true within the physical colour-read block')
        cont=set(re.findall(r'OpLoopMerge %\w+ (%\w+) ',main))
        guard=next(b for b in body.values() if 'OpLoad %bool %sampled_window' in b)
        flag,material,merge=re.search(r'OpBranchConditional (%\w+) (%\w+) (%\w+)',guard).groups()
        require(f'{flag} = OpLoad %bool %sampled_window' in guard,'flag does not guard material check')
        require('%int_4 %uint_0' in body[material] and 'OpFOrdGreaterThanEqual' in body[material],
                'repeated colour source needs the material-index check')
        decision,skip,_=re.search(r'OpBranchConditional (%\w+) (%\w+) (%\w+)',body[merge]).groups()
        require(f'{decision} = OpPhi %bool' in body[merge] and
                any(re.search(rf'OpBranch {label}\s*$',body[skip]) for label in cont),
                'sampled texture candidate must continue without another colour read')
    return {'sample_instructions_in_module':len(grad),'sampled_image_bindings':resources}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('shader_outputs',type=Path)
    parser.add_argument('arm64_elf',type=Path)
    parser.add_argument('--compiler',default='glslangValidator')
    args=parser.parse_args()
    sha=subprocess.check_output(['git','-C',args.source,'rev-parse','HEAD'],text=True).strip()
    require(sha==REVISION,'select the documented xr-shell commit')
    flags=['-V','--target-env','vulkan1.1']
    exe=args.arm64_elf.read_bytes()
    require(exe[:7]==b'\x7fELF\x02\x01\x01' and int.from_bytes(exe[18:20],'little')==183,'expected AArch64 ELF')
    headers=subprocess.check_output(['readelf','-SW',args.arm64_elf],text=True)
    offset,size=map(lambda n:int(n,16),re.search(r'\] \.rodata\s+PROGBITS\s+\w+\s+(\w+)\s+(\w+)',headers).groups())
    rodata=exe[offset:offset+size]
    report={}
    with tempfile.TemporaryDirectory(dir=args.shader_outputs) as scratch:
        for name,(input_name,defines) in MODULES.items():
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
