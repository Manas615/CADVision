#pragma once

#include <glad/glad.h>
#include <string>

namespace gfx {

struct LoadedTexture {
    GLuint id = 0;
    int width = 0;
    int height = 0;
    int channels = 0;
};

// Loads a PNG or JPEG texture into an OpenGL 2D texture using stb_image.
LoadedTexture loadTexture2D(const std::string& filePath);

// Captures the current OpenGL framebuffer and writes a PNG file using stb_image_write.
bool saveFramebufferPng(const std::string& outputPath, int width, int height);

} // namespace gfx
