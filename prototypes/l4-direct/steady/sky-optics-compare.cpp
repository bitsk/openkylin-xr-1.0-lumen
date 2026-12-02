// SPDX-License-Identifier: GPL-3.0-or-later
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>

int main(int argc, char** argv) try {
    if (argc != 2) throw std::runtime_error("expected readback directory");
    using Pixel = std::array<uint8_t, 4>;
    constexpr unsigned width = 1920, height = 1832;
    const auto path = std::filesystem::path(argv[1]);
    const char* names[] = {"full-sky.rgba","cut-sky.rgba","full-sky-alone.rgba","cut-sky-alone.rgba"};
    std::array<std::ifstream,4> inputs;
    for (unsigned j=0;j<4;++j) {
        auto file = path / names[j];
        if (std::filesystem::file_size(file) != 2u*height*width*4u) throw std::runtime_error("wrong panel extent");
        inputs[j].exceptions(std::ios::failbit | std::ios::badbit);
        inputs[j].open(file, std::ios::binary);
    }
    bool pass = true;
    std::cout << "{\"eyes\":[";
    for (unsigned eye=0;eye<2;++eye) {
        unsigned poisoned=0, residual=0, changed=0, over=0, max_rgb=0, outside=0;
        for (unsigned y=0;y<height;++y) {
            std::array<std::array<Pixel,width>,4> rows;
            for (unsigned j=0;j<4;++j)
                inputs[j].read(reinterpret_cast<char*>(rows[j].data()),sizeof(rows[j]));
            for (unsigned x=0;x<width;++x) {
                bool hole=rows[3][x][0]>=250 && rows[3][x][1]==0 && rows[3][x][2]>=249;
                unsigned delta=0, sky_delta=0;
                for (unsigned c=0;c<3;++c) {
                    delta=std::max(delta,unsigned(std::abs(int(rows[0][x][c])-int(rows[1][x][c]))));
                    sky_delta=std::max(sky_delta,unsigned(std::abs(int(rows[2][x][c])-int(rows[3][x][c]))));
                }
                poisoned+=hole;
                outside+=!hole && sky_delta>1;
                residual+=hole && rows[1][x]==rows[3][x];
                changed+=delta!=0;
                over+=delta>1;
                max_rgb=std::max(max_rgb,delta);
            }
        }
        pass &= poisoned>100000 && residual==0 && over==0 && outside==0;
        if (eye) std::cout << ',';
        std::cout << "{\"eye\":" << eye << ",\"poisoned_sky_pixels\":" << poisoned
                  << ",\"sky_outside_mask_over_one\":" << outside << ",\"residual_poison_pixels\":" << residual
                  << ",\"scene_changed_rgb_pixels\":" << changed << ",\"max_rgb_delta\":" << max_rgb
                  << ",\"pixels_over_one\":" << over << '}';
    }
    std::cout << "],\"passed\":" << (pass?"true":"false") << "}\n";
    return pass?0:1;
} catch(const std::exception& error) {
    std::cerr << error.what() << '\n';
    return 2;
}
