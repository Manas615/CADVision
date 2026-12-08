#pragma once

#include <glad/glad.h>
#include <glm/glm.hpp>
#include <string>

namespace gfx {

class ShaderProgram {
public:
    ShaderProgram() = default;
    ~ShaderProgram();

    ShaderProgram(const ShaderProgram&) = delete;
    ShaderProgram& operator=(const ShaderProgram&) = delete;
    ShaderProgram(ShaderProgram&& other) noexcept;
    ShaderProgram& operator=(ShaderProgram&& other) noexcept;

    void compileFromSource(const std::string& vertexSrc, const std::string& fragmentSrc);
    void compileFromFiles(const std::string& vertexPath, const std::string& fragmentPath);

    void use() const;
    void setMat4(const char* name, const glm::mat4& value) const;
    void setVec3(const char* name, const glm::vec3& value) const;
    void setVec4(const char* name, const glm::vec4& value) const;
    void setInt(const char* name, int value) const;

    GLuint id() const { return programId_; }

private:
    GLuint programId_ = 0;
};

} // namespace gfx
