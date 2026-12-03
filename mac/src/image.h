#pragma once

#include <string>
#include <vector>

namespace yd {

// 与 Windows 版 Bitmap 完全同构：预乘 alpha 的 BGRA 像素，行序从上到下。
struct Bitmap {
    int w = 0;
    int h = 0;
    std::vector<unsigned char> px;

    bool empty() const { return w <= 0 || h <= 0 || px.size() < static_cast<size_t>(w) * h * 4; }
};

Bitmap LoadPNG(const std::string& path);

}  // namespace yd
