// SPDX-License-Identifier: GPL-3.0-or-later
// Read six panel captures in scanline order. Output counts refer to physical pixels.
#include <algorithm>
#include <array>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <string>

int main(int argc, char **argv) try {
    if (argc != 2 && argc != 3) throw std::runtime_error("usage: gtk-compare capture-directory [cropped-panel.rgba]");
    constexpr unsigned width = 1920, height = 1832;
    const std::array<std::string, 3> names{"front", "rear", "overlap"};
    const std::array<std::string, 2> arms{"generic", "planar"};
    using Pixel = std::array<uint8_t, 4>;
    std::array<std::ifstream, 6> inputs;
    std::array<std::array<Pixel, width>, 6> row;
    std::array<std::array<std::array<unsigned, 3>, 3>, 2> maxima{};
    std::array<std::array<unsigned, 3>, 2> over_one{}, changed{};
    std::array<unsigned, 2> covered{}, mixed{};
    for (size_t i = 0; i < inputs.size(); ++i) {
        const auto path = i == 5 && argc == 3 ? std::filesystem::path(argv[2])
            : std::filesystem::path(argv[1]) / (names[i / 2] + "-" + arms[i % 2] + ".rgba");
        if (std::filesystem::file_size(path) != 2 * width * height * sizeof(Pixel))
            throw std::runtime_error("incomplete panel capture");
        inputs[i].exceptions(std::ios::failbit | std::ios::badbit);
        inputs[i].open(path, std::ios::binary);
    }
    for (unsigned eye = 0; eye < 2; ++eye) for (unsigned y = 0; y < height; ++y) {
        for (unsigned i = 0; i < 6; ++i)
            inputs[i].read(reinterpret_cast<char *>(row[i].data()), sizeof(row[i]));
        for (unsigned x = 0; x < width; ++x) {
            for (unsigned scene = 0; scene < 3; ++scene) {
                unsigned worst = 0;
                for (unsigned c = 0; c < 3; ++c) {
                    const unsigned delta = std::abs(int(row[scene * 2][x][c]) - row[scene * 2 + 1][x][c]);
                    maxima[eye][scene][c] = std::max(maxima[eye][scene][c], delta);
                    worst = std::max(worst, delta);
                }
                over_one[eye][scene] += worst > 1;
                changed[eye][scene] += worst > 0;
            }
            const auto rgb = [](Pixel p) { return std::array{p[0], p[1], p[2]}; };
            const auto front = rgb(row[1][x]), rear = rgb(row[3][x]), combined = rgb(row[5][x]);
            if (front != std::array<uint8_t, 3>{} && rear != std::array<uint8_t, 3>{}) {
                covered[eye] += front == combined && rear != combined;
                mixed[eye] += front != combined && rear != combined;
            }
        }
    }
    bool passed = true;
    std::cout << "{\"eyes\":[";
    for (unsigned eye = 0; eye < 2; ++eye) {
        if (eye) std::cout << ',';
        std::cout << "{\"focus_pixels_covering_rear_rgb\":" << covered[eye]
                  << ",\"overlap_pixels_distinct_from_both_controls\":" << mixed[eye] << ",\"scenes\":[";
        for (unsigned scene = 0; scene < 3; ++scene) {
            if (scene) std::cout << ',';
            const auto &m = maxima[eye][scene];
            std::cout << "{\"scene\":\"" << names[scene] << "\",\"max_rgb_delta\":["
                      << m[0] << ',' << m[1] << ',' << m[2] << "],\"changed_pixels\":" << changed[eye][scene]
                      << ",\"pixels_over_one\":" << over_one[eye][scene] << '}';
            passed &= over_one[eye][scene] == 0;
        }
        passed &= covered[eye] > 0 && mixed[eye] > 0;
        std::cout << "]}";
    }
    std::cout << "],\"passed\":" << (passed ? "true" : "false") << "}\n";
    return passed ? 0 : 1;
} catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    return 2;
}
