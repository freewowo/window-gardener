#include "image.h"

#define STB_IMAGE_IMPLEMENTATION
#include "../../src/stb_image.h"

namespace yd {

Bitmap LoadPNG(const std::string& path) {
    Bitmap out;
    int w = 0;
    int h = 0;
    int n = 4;
    stbi_uc* data = stbi_load(path.c_str(), &w, &h, &n, 4);
    if (!data || w <= 0 || h <= 0) {
        if (data) stbi_image_free(data);
        return out;
    }
    out.w = w;
    out.h = h;
    out.px.assign(static_cast<size_t>(w) * h * 4, 0);
    for (int i = 0; i < w * h; ++i) {
        const unsigned char a = data[i * 4 + 3];
        out.px[i * 4 + 0] = static_cast<unsigned char>(data[i * 4 + 2] * a / 255);  // B
        out.px[i * 4 + 1] = static_cast<unsigned char>(data[i * 4 + 1] * a / 255);  // G
        out.px[i * 4 + 2] = static_cast<unsigned char>(data[i * 4 + 0] * a / 255);  // R
        out.px[i * 4 + 3] = a;
    }
    stbi_image_free(data);
    return out;
}

}  // namespace yd
