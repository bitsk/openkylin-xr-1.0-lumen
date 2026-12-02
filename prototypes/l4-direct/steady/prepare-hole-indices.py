#!/usr/bin/env python3
"""Compile the pinned compositor mesh clipping methods with a recording index buffer."""
import argparse
from pathlib import Path
import subprocess,struct,json
cli=argparse.ArgumentParser(description=__doc__)
cli.add_argument('compositor',type=Path)
cli.add_argument('kit',type=Path)
args=cli.parse_args()
p=args.kit.resolve()
repo=args.compositor.resolve()
commit='2b526aa7aaceedf3f900d8879de88f41c0c8a29c'
source=subprocess.check_output(['git','-C',repo,'show',commit+':vultra-backend-direct/src/atw.rs'],text=True)
functions=source[source.index('    fn bounds(&self, eye:'):source.index('    fn indices(&mut self, index:')]
stub='''
use std::io::Write;
type Result<T>=std::result::Result<T,Box<dyn std::error::Error>>;
mod vk{
 pub type Buffer=u32;
 #[derive(Clone,Copy)]pub struct Offset{pub x:i32,pub y:i32}
 #[derive(Clone,Copy)]pub struct Extent{pub width:u32,pub height:u32}
 #[derive(Clone,Copy)]pub struct Rect2D{pub offset:Offset,pub extent:Extent}
}
struct Eye{viewport:vk::Rect2D,panel_rotation:[f32;4]}
struct Buffer{handle:u32,data:Vec<u8>}
impl Buffer{fn write(&mut self,b:&[u8])->Result<()>{self.data=b.to_vec();Ok(())}}
unsafe fn bytes<T>(items:&[T])->&[u8]{std::slice::from_raw_parts(items.as_ptr().cast(),std::mem::size_of_val(items))}
struct FocusMesh{base:u32,x:Vec<f32>,y:Vec<f32>,backgrounds:Vec<(Buffer,Option<[usize;5]>,u32)>}
impl FocusMesh{ FN }
fn main()->Result<()>{
 let args:Vec<usize>=std::env::args().skip(1).map(|v|v.parse().unwrap()).collect();
 let verts=std::fs::read("calibration.vertices")?;
 for i in 0..2 {
 let start=args[i*3];let cols=args[i*3+1];let rows=args[i*3+2];
 let coord=|n:usize,c:usize|{let off=(start+n)*32+c*4;f32::from_le_bytes(verts[off..off+4].try_into().unwrap())};
 let mut mesh=FocusMesh{base:start as u32,x:(0..cols).map(|j|coord(j,0)).collect(),y:(0..rows).map(|j|coord(j*cols,1)).collect(),backgrounds:vec![(Buffer{handle:1,data:vec![]},None,0)]};
 let rect=|x,y,width,height|vk::Rect2D{offset:vk::Offset{x,y},extent:vk::Extent{width,height}};
 let eye=Eye{viewport:rect(0,i as i32*1832,1920,1832),panel_rotation:[0.,1.,-1.,0.]};
 let result=mesh.background(0,&eye,rect(500,490+i as i32*1832,920,830),4)?.expect("hole is empty");
 let mut out=std::fs::File::create(format!("hole{}.indices",i))?;out.write_all(&mesh.backgrounds[0].0.data)?;
 println!("eye={} indices={}",i,result.1);
 }
 Ok(())}
'''.replace(' FN ',functions)
(p/'hole.rs').write_text(stub)
subprocess.run(['rustc','--edition','2024','-Awarnings','-O',p/'hole.rs','-o',p/'hole-gen'],check=True)
indices=struct.unpack('<%dI'%((p/'calibration.indices').stat().st_size//4),(p/'calibration.indices').read_bytes());m=json.loads((p/'calibration.json').read_text());args=[]
for off,count in zip(m['index_offsets'],m['index_counts']):
 base=indices[off];cols=indices[off+2]-base;rows=1+count//(2*cols+2);args.extend((base,cols,rows))
subprocess.run([p/'hole-gen',*map(str,args)],cwd=p,check=True)
