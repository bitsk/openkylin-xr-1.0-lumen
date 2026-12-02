// SPDX-License-Identifier: GPL-3.0-or-later
#include <algorithm>
#include <array>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>

int main(int argc, char** argv) try {
    if (argc!=3) throw std::runtime_error("expected full and certified panel buffers");
    constexpr int width=1920, height=1832;
    std::array<std::ifstream,2> input;
    for (int j=0;j<2;++j) {
        if(std::filesystem::file_size(argv[j+1])!=width*height*8u) throw std::runtime_error("wrong panel extent");
        input[j].exceptions(std::ios::failbit | std::ios::badbit);
        input[j].open(argv[j+1],std::ios::binary);
    }
    bool pass=true;
    std::cout<<"{\"eyes\":[";
    for(int eye=0;eye<2;++eye) {
        unsigned changed=0,over=0;
        std::array<unsigned,3> maximum{};
        for(int y=0;y<height;++y) {
            std::array<std::array<unsigned char,4*width>,2> row;
            for(int j=0;j<2;++j) input[j].read(reinterpret_cast<char*>(row[j].data()),row[j].size());
            for(int x=0;x<width;++x) {
                unsigned delta=0;
                for(int c=0;c<3;++c) {
                    unsigned d=std::abs(int(row[0][4*x+c])-int(row[1][4*x+c]));
                    maximum[c]=std::max(maximum[c],d);delta=std::max(delta,d);
                }
                changed+=delta!=0; over+=delta>1;
            }
        }
        if(eye)std::cout<<',';
        std::cout<<"{\"eye\":"<<eye<<",\"changed_pixels\":"<<changed<<",\"max_rgb_delta\":["
                 <<maximum[0]<<','<<maximum[1]<<','<<maximum[2]<<"],\"pixels_over_one\":"<<over<<'}';
        pass &= over==0;
    }
    std::cout<<"],\"passed\":"<<(pass?"true":"false")<<"}\n";
    return pass?0:1;
} catch(const std::exception& e) {std::cerr<<e.what()<<'\n';return 2;}
