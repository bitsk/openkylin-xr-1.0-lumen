// SPDX-License-Identifier: GPL-3.0-or-later
// Fixture adapter for the unmodified compositor's inverse-optics implementation.
use std::io::Write;
mod native {
    pub struct Optics {
        pub first_index: u32,
        pub index_count: u32,
        pub rotation: [f32; 4],
    }
}
mod atw_optics;

fn main() {
    let limits: Vec<u32> = std::env::args().skip(1).map(|s| s.parse().unwrap()).collect();
    assert_eq!(limits.len(), 4);
    let input = std::fs::read("calibration.vertices").unwrap();
    let vertices: Vec<[f32; 8]> = input.chunks_exact(32).map(|v|
        std::array::from_fn(|i| f32::from_le_bytes(v[4*i..4*i+4].try_into().unwrap()))
    ).collect();
    let input = std::fs::read("calibration.indices").unwrap();
    let indices: Vec<u32> = input.chunks_exact(4).map(|v|
        u32::from_le_bytes(v.try_into().unwrap())
    ).collect();
    let optics = std::array::from_fn(|i| native::Optics {
        first_index: limits[i], index_count: limits[i+2], rotation: [0., 1., -1., 0.],
    });
    let (lut, _) = atw_optics::inverse(&vertices, &indices, &optics).unwrap();
    let mut out = std::io::BufWriter::new(std::fs::File::create("inverse384").unwrap());
    for xy in lut {
        for component in xy { out.write_all(&component.to_le_bytes()).unwrap(); }
    }
    out.flush().unwrap();
}
