#include <glad/glad.h>
#include <GLFW/glfw3.h>
#include <glm/glm.hpp>
#include <glm/gtc/matrix_transform.hpp>

#include "mesh_extruder.h"
#include "shader.h"
#include "spline.h"
#include "texture_loader.h"

#include <algorithm>
#include <cmath>
#include <filesystem>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace fs = std::filesystem;

namespace {

enum class RenderPreset {
    ControlPointsOnly = 1,
    SplineAndPoints = 2,
    WireframeExtrusion = 3,
    TexturedExtrusion = 4
};

struct AppConfig {
    std::string pointsPath;
    std::string texturePath;
    std::string captureDir;
    float width = 0.45f;
    int resolution = 24;
    bool closed = false;
    gfx::SplineParameterization paramMode = gfx::SplineParameterization::Centripetal;
};

struct ViewerState {
    std::vector<glm::vec3> controlPoints;
    std::vector<gfx::SplineSample> samples;
    gfx::ExtrudedMesh mesh;

    float width = 0.45f;
    int resolution = 24;
    bool closed = false;
    gfx::SplineParameterization paramMode = gfx::SplineParameterization::Centripetal;
    bool tileTextureByWidth = true;

    bool showMesh = true;
    bool wireframe = false;
    bool useTexture = true;
    bool showCurve = true;
    bool showControlPoints = true;

    float yaw = 0.0f;
    float pitch = 0.0f;
    float zoom = 1.0f;
    glm::vec3 panOffset{0.0f};
    glm::vec3 boundsCenter{0.0f};
    float boundsRadius = 5.0f;

    bool leftDragging = false;
    bool rightDragging = false;
    double lastMouseX = 0.0;
    double lastMouseY = 0.0;

    gfx::ShaderProgram shader;
    gfx::LoadedTexture texture;
    GLuint meshVao = 0, meshVbo = 0, meshEbo = 0;
    GLuint curveVao = 0, curveVbo = 0;
    GLuint pointVao = 0, pointVbo = 0;
};

const char* kFallbackVertexShader = R"(#version 330 core
layout(location = 0) in vec3 aPos;
layout(location = 1) in vec3 aNormal;
layout(location = 2) in vec2 aTexCoord;
uniform mat4 uMvp;
uniform mat4 uModel;
out vec3 vNormal;
out vec2 vTexCoord;
void main() {
    gl_Position = uMvp * vec4(aPos, 1.0);
    vNormal = mat3(uModel) * aNormal;
    vTexCoord = aTexCoord;
})";

const char* kFallbackFragmentShader = R"(#version 330 core
in vec3 vNormal;
in vec2 vTexCoord;
out vec4 FragColor;
uniform sampler2D uTexture;
uniform int uUseTexture;
uniform int uUseLighting;
uniform vec4 uSolidColor;
uniform vec3 uLightDir;
void main() {
    vec4 baseColor = (uUseTexture == 1) ? texture(uTexture, vTexCoord) : uSolidColor;
    if (uUseLighting == 1) {
        vec3 n = normalize(vNormal);
        float diff = abs(dot(n, normalize(uLightDir)));
        float shade = 0.45 + 0.55 * diff;
        FragColor = vec4(baseColor.rgb * shade, baseColor.a);
    } else {
        FragColor = baseColor;
    }
})";

std::string resolveDefaultPath(const std::vector<std::string>& candidates) {
    for (const auto& candidate : candidates) {
        if (fs::exists(candidate)) {
            return candidate;
        }
    }
    return candidates.front();
}

AppConfig parseArgs(int argc, char** argv) {
    AppConfig cfg;
    std::vector<std::string> positional;
    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--points" && i + 1 < argc) {
            cfg.pointsPath = argv[++i];
        } else if (arg == "--texture" && i + 1 < argc) {
            cfg.texturePath = argv[++i];
        } else if (arg == "--width" && i + 1 < argc) {
            cfg.width = std::max(0.01f, std::stof(argv[++i]));
        } else if (arg == "--res" && i + 1 < argc) {
            cfg.resolution = std::clamp(std::stoi(argv[++i]), 2, 200);
        } else if (arg == "--closed") {
            cfg.closed = true;
        } else if (arg == "--uniform") {
            cfg.paramMode = gfx::SplineParameterization::Uniform;
        } else if (arg == "--capture" && i + 1 < argc) {
            cfg.captureDir = argv[++i];
        } else if (arg == "--help" || arg == "-h") {
            std::cout << "Usage: spline_extrusion [--points file] [--texture img] [--width w] [--res n] [--closed] [--uniform] [--capture dir]\n";
            std::exit(0);
        } else {
            positional.push_back(arg);
        }
    }

    if (cfg.pointsPath.empty() && !positional.empty()) {
        cfg.pointsPath = positional[0];
    }
    if (cfg.texturePath.empty() && positional.size() > 1) {
        cfg.texturePath = positional[1];
    }
    if (cfg.pointsPath.empty()) {
        cfg.pointsPath = resolveDefaultPath({
            "graphics_module/inputs/Assignment Points.txt",
            "../inputs/Assignment Points.txt",
            "inputs/Assignment Points.txt",
            "Assignment Points.txt"
        });
    }
    if (cfg.texturePath.empty()) {
        std::string defaultTex = resolveDefaultPath({
            "graphics_module/textures/road_surface.png",
            "../textures/road_surface.png",
            "textures/road_surface.png"
        });
        if (fs::exists(defaultTex)) {
            cfg.texturePath = defaultTex;
        }
    }
    return cfg;
}

void computeBounds(ViewerState& state) {
    glm::vec3 minPt = state.controlPoints.front();
    glm::vec3 maxPt = state.controlPoints.front();
    for (const auto& p : state.controlPoints) {
        minPt = glm::min(minPt, p);
        maxPt = glm::max(maxPt, p);
    }
    state.boundsCenter = 0.5f * (minPt + maxPt);
    state.boundsRadius = std::max(1.5f, 0.5f * glm::length(maxPt - minPt));
}

void rebuildGeometry(ViewerState& state) {
    state.samples = gfx::sampleCatmullRomSpline(
        state.controlPoints,
        state.resolution,
        state.closed,
        state.paramMode);
    state.mesh = gfx::extrudeSplineRibbon(
        state.samples,
        state.width,
        state.closed,
        state.tileTextureByWidth);

    glBindVertexArray(state.meshVao);
    glBindBuffer(GL_ARRAY_BUFFER, state.meshVbo);
    glBufferData(
        GL_ARRAY_BUFFER,
        static_cast<GLsizeiptr>(state.mesh.vertices.size() * sizeof(gfx::ExtrudedVertex)),
        state.mesh.vertices.data(),
        GL_DYNAMIC_DRAW);
    glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, state.meshEbo);
    glBufferData(
        GL_ELEMENT_ARRAY_BUFFER,
        static_cast<GLsizeiptr>(state.mesh.indices.size() * sizeof(unsigned int)),
        state.mesh.indices.data(),
        GL_DYNAMIC_DRAW);

    std::vector<glm::vec3> curvePoints;
    curvePoints.reserve(state.samples.size());
    for (const auto& s : state.samples) {
        curvePoints.push_back(s.position + glm::vec3(0.0f, 0.0f, 0.01f));
    }
    glBindVertexArray(state.curveVao);
    glBindBuffer(GL_ARRAY_BUFFER, state.curveVbo);
    glBufferData(
        GL_ARRAY_BUFFER,
        static_cast<GLsizeiptr>(curvePoints.size() * sizeof(glm::vec3)),
        curvePoints.data(),
        GL_DYNAMIC_DRAW);

    std::vector<glm::vec3> ctrlPoints;
    ctrlPoints.reserve(state.controlPoints.size());
    for (const auto& p : state.controlPoints) {
        ctrlPoints.push_back(p + glm::vec3(0.0f, 0.0f, 0.02f));
    }
    glBindVertexArray(state.pointVao);
    glBindBuffer(GL_ARRAY_BUFFER, state.pointVbo);
    glBufferData(
        GL_ARRAY_BUFFER,
        static_cast<GLsizeiptr>(ctrlPoints.size() * sizeof(glm::vec3)),
        ctrlPoints.data(),
        GL_STATIC_DRAW);

    glBindVertexArray(0);
}

void applyPreset(ViewerState& state, RenderPreset preset) {
    switch (preset) {
    case RenderPreset::ControlPointsOnly:
        state.showMesh = false;
        state.showCurve = false;
        state.showControlPoints = true;
        break;
    case RenderPreset::SplineAndPoints:
        state.showMesh = false;
        state.showCurve = true;
        state.showControlPoints = true;
        break;
    case RenderPreset::WireframeExtrusion:
        state.showMesh = true;
        state.wireframe = true;
        state.useTexture = false;
        state.showCurve = true;
        state.showControlPoints = true;
        break;
    case RenderPreset::TexturedExtrusion:
        state.showMesh = true;
        state.wireframe = false;
        state.useTexture = (state.texture.id != 0);
        state.showCurve = false;
        state.showControlPoints = true;
        break;
    }
}

void updateWindowTitle(GLFWwindow* window, const ViewerState& state) {
    std::ostringstream title;
    title << "Catmull-Rom Extrusion | Width=" << state.width
          << " | Res=" << state.resolution
          << " | " << (state.closed ? "Closed" : "Open")
          << " | " << (state.paramMode == gfx::SplineParameterization::Centripetal ? "Centripetal" : "Uniform")
          << " | Mode=" << (!state.showMesh ? "Curve/Points" : (state.wireframe ? "Wireframe" : (state.useTexture && state.texture.id ? "Textured" : "Shaded")))
          << " | Tris=" << (state.mesh.indices.size() / 3);
    glfwSetWindowTitle(window, title.str().c_str());
}

void renderFrame(ViewerState& state, int widthPx, int heightPx) {
    glViewport(0, 0, widthPx, heightPx);
    glClearColor(0.20f, 0.21f, 0.23f, 1.0f);
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);

    float aspect = static_cast<float>(widthPx) / static_cast<float>(std::max(1, heightPx));
    float dist = (state.boundsRadius * 2.35f) / state.zoom;

    glm::mat4 proj = glm::perspective(glm::radians(42.0f), aspect, 0.05f, 500.0f);
    glm::mat4 view(1.0f);
    view = glm::translate(view, glm::vec3(state.panOffset.x, state.panOffset.y, -dist));
    view = glm::rotate(view, state.pitch, glm::vec3(1.0f, 0.0f, 0.0f));
    view = glm::rotate(view, state.yaw, glm::vec3(0.0f, 1.0f, 0.0f));
    view = glm::translate(view, -state.boundsCenter);

    glm::mat4 model(1.0f);
    glm::mat4 mvp = proj * view * model;

    state.shader.use();
    state.shader.setMat4("uMvp", mvp);
    state.shader.setMat4("uModel", model);
    state.shader.setVec3("uLightDir", glm::normalize(glm::vec3(0.35f, 0.45f, 0.85f)));

    if (state.showMesh) {
        bool texActive = state.useTexture && !state.wireframe && state.texture.id != 0;
        state.shader.setInt("uUseTexture", texActive ? 1 : 0);
        state.shader.setInt("uUseLighting", state.wireframe ? 0 : 1);
        if (state.wireframe) {
            state.shader.setVec4("uSolidColor", glm::vec4(0.55f, 0.60f, 0.95f, 1.0f));
        } else {
            state.shader.setVec4("uSolidColor", glm::vec4(0.22f, 0.62f, 0.88f, 1.0f));
        }

        if (texActive) {
            glActiveTexture(GL_TEXTURE0);
            glBindTexture(GL_TEXTURE_2D, state.texture.id);
            state.shader.setInt("uTexture", 0);
        }

        glPolygonMode(GL_FRONT_AND_BACK, state.wireframe ? GL_LINE : GL_FILL);
        glLineWidth(1.4f);
        glBindVertexArray(state.meshVao);
        glDrawElements(GL_TRIANGLES, static_cast<GLsizei>(state.mesh.indices.size()), GL_UNSIGNED_INT, nullptr);
        glPolygonMode(GL_FRONT_AND_BACK, GL_FILL);
    }

    state.shader.setInt("uUseTexture", 0);
    state.shader.setInt("uUseLighting", 0);

    if (state.showCurve) {
        state.shader.setVec4("uSolidColor", glm::vec4(0.95f, 0.96f, 0.98f, 1.0f));
        glLineWidth(2.0f);
        glBindVertexArray(state.curveVao);
        glDrawArrays(GL_LINE_STRIP, 0, static_cast<GLsizei>(state.samples.size()));
    }

    if (state.showControlPoints && !state.controlPoints.empty()) {
        glBindVertexArray(state.pointVao);
        glPointSize(11.0f);
        // Highlight first control point in yellow, matching reference styling.
        state.shader.setVec4("uSolidColor", glm::vec4(1.0f, 0.88f, 0.15f, 1.0f));
        glDrawArrays(GL_POINTS, 0, 1);
        if (state.controlPoints.size() > 1) {
            state.shader.setVec4("uSolidColor", glm::vec4(1.0f, 1.0f, 1.0f, 1.0f));
            glDrawArrays(GL_POINTS, 1, static_cast<GLsizei>(state.controlPoints.size() - 1));
        }
    }

    glBindVertexArray(0);
}

void cursorCallback(GLFWwindow* window, double x, double y) {
    auto* state = static_cast<ViewerState*>(glfwGetWindowUserPointer(window));
    double dx = x - state->lastMouseX;
    double dy = y - state->lastMouseY;
    if (state->leftDragging) {
        state->yaw += static_cast<float>(dx) * 0.006f;
        state->pitch = std::clamp(state->pitch + static_cast<float>(dy) * 0.006f, -1.45f, 1.45f);
    } else if (state->rightDragging) {
        float panScale = 0.004f * state->boundsRadius / state->zoom;
        state->panOffset.x += static_cast<float>(dx) * panScale;
        state->panOffset.y -= static_cast<float>(dy) * panScale;
    }
    state->lastMouseX = x;
    state->lastMouseY = y;
}

void mouseButtonCallback(GLFWwindow* window, int button, int action, int mods) {
    auto* state = static_cast<ViewerState*>(glfwGetWindowUserPointer(window));
    bool pressed = (action == GLFW_PRESS);
    if (button == GLFW_MOUSE_BUTTON_LEFT && (mods & GLFW_MOD_SHIFT)) {
        state->rightDragging = pressed;
    } else if (button == GLFW_MOUSE_BUTTON_LEFT) {
        state->leftDragging = pressed;
    } else if (button == GLFW_MOUSE_BUTTON_RIGHT) {
        state->rightDragging = pressed;
    }
}

void scrollCallback(GLFWwindow* window, double /*xoffset*/, double yoffset) {
    auto* state = static_cast<ViewerState*>(glfwGetWindowUserPointer(window));
    state->zoom = std::clamp(state->zoom * static_cast<float>(std::pow(1.12, yoffset)), 0.15f, 12.0f);
}

void keyCallback(GLFWwindow* window, int key, int /*scancode*/, int action, int /*mods*/) {
    if (action != GLFW_PRESS && action != GLFW_REPEAT) {
        return;
    }
    auto* state = static_cast<ViewerState*>(glfwGetWindowUserPointer(window));
    bool dirty = false;

    if (key == GLFW_KEY_ESCAPE) {
        glfwSetWindowShouldClose(window, GLFW_TRUE);
    } else if (key == GLFW_KEY_W || key == GLFW_KEY_UP) {
        state->width = std::min(10.0f, state->width * 1.12f);
        dirty = true;
    } else if (key == GLFW_KEY_S || key == GLFW_KEY_DOWN) {
        state->width = std::max(0.02f, state->width / 1.12f);
        dirty = true;
    } else if (key == GLFW_KEY_EQUAL || key == GLFW_KEY_KP_ADD) {
        state->resolution = std::min(120, state->resolution + 2);
        dirty = true;
    } else if (key == GLFW_KEY_MINUS || key == GLFW_KEY_KP_SUBTRACT) {
        state->resolution = std::max(2, state->resolution - 2);
        dirty = true;
    } else if (key == GLFW_KEY_1) {
        applyPreset(*state, RenderPreset::ControlPointsOnly);
    } else if (key == GLFW_KEY_2) {
        applyPreset(*state, RenderPreset::SplineAndPoints);
    } else if (key == GLFW_KEY_3) {
        applyPreset(*state, RenderPreset::WireframeExtrusion);
    } else if (key == GLFW_KEY_4) {
        applyPreset(*state, RenderPreset::TexturedExtrusion);
    } else if (key == GLFW_KEY_F) {
        state->showMesh = true;
        state->wireframe = !state->wireframe;
    } else if (key == GLFW_KEY_T) {
        state->showMesh = true;
        state->wireframe = false;
        state->useTexture = !state->useTexture;
    } else if (key == GLFW_KEY_C) {
        state->showControlPoints = !state->showControlPoints;
    } else if (key == GLFW_KEY_P) {
        state->showCurve = !state->showCurve;
    } else if (key == GLFW_KEY_L) {
        state->closed = !state->closed;
        dirty = true;
    } else if (key == GLFW_KEY_M) {
        state->paramMode = (state->paramMode == gfx::SplineParameterization::Centripetal)
            ? gfx::SplineParameterization::Uniform
            : gfx::SplineParameterization::Centripetal;
        dirty = true;
    } else if (key == GLFW_KEY_U) {
        state->tileTextureByWidth = !state->tileTextureByWidth;
        dirty = true;
    } else if (key == GLFW_KEY_R) {
        state->yaw = 0.0f;
        state->pitch = 0.0f;
        state->zoom = 1.0f;
        state->panOffset = glm::vec3(0.0f);
    } else if (key == GLFW_KEY_F12) {
        int ww = 0, hh = 0;
        glfwGetFramebufferSize(window, &ww, &hh);
        gfx::saveFramebufferPng("spline_screenshot.png", ww, hh);
        std::cout << "Saved spline_screenshot.png\n";
    }

    if (dirty) {
        rebuildGeometry(*state);
    }
    updateWindowTitle(window, *state);
}

void initShaders(ViewerState& state) {
    std::string vertPath = resolveDefaultPath({
        "graphics_module/shaders/ribbon.vert",
        "../shaders/ribbon.vert",
        "shaders/ribbon.vert"
    });
    std::string fragPath = resolveDefaultPath({
        "graphics_module/shaders/ribbon.frag",
        "../shaders/ribbon.frag",
        "shaders/ribbon.frag"
    });
    if (fs::exists(vertPath) && fs::exists(fragPath)) {
        state.shader.compileFromFiles(vertPath, fragPath);
    } else {
        state.shader.compileFromSource(kFallbackVertexShader, kFallbackFragmentShader);
    }
}

void captureValidationViews(GLFWwindow* window, ViewerState& state, const std::string& captureDir) {
    fs::create_directories(captureDir);
    int ww = 0, hh = 0;
    glfwGetFramebufferSize(window, &ww, &hh);

    struct CaptureJob {
        std::string filename;
        RenderPreset preset;
        float pitch;
        float yaw;
    };
    std::vector<CaptureJob> jobs = {
        {"01_control_points.png", RenderPreset::ControlPointsOnly, 0.0f, 0.0f},
        {"02_catmull_rom_spline.png", RenderPreset::SplineAndPoints, 0.0f, 0.0f},
        {"03_extruded_wireframe.png", RenderPreset::WireframeExtrusion, 0.0f, 0.0f},
        {"04_textured_geometry.png", RenderPreset::TexturedExtrusion, -0.35f, 0.25f}
    };

    for (const auto& job : jobs) {
        applyPreset(state, job.preset);
        state.pitch = job.pitch;
        state.yaw = job.yaw;
        renderFrame(state, ww, hh);
        glFinish();
        glReadBuffer(GL_BACK);
        std::string outPath = (fs::path(captureDir) / job.filename).string();
        if (!gfx::saveFramebufferPng(outPath, ww, hh)) {
            throw std::runtime_error("Failed to save screenshot: " + outPath);
        }
        glfwSwapBuffers(window);
        glfwPollEvents();
        std::cout << "Captured " << outPath << "\n";
    }
}

} // namespace

int main(int argc, char** argv) {
    try {
        AppConfig cfg = parseArgs(argc, argv);

        ViewerState state;
        state.controlPoints = gfx::loadPointsFromFile(cfg.pointsPath);
        state.width = cfg.width;
        state.resolution = cfg.resolution;
        state.closed = cfg.closed;
        state.paramMode = cfg.paramMode;
        computeBounds(state);

        if (!glfwInit()) {
            throw std::runtime_error("GLFW initialization failed");
        }
        glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR, 3);
        glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR, 3);
        glfwWindowHint(GLFW_OPENGL_PROFILE, GLFW_OPENGL_CORE_PROFILE);
        glfwWindowHint(GLFW_SAMPLES, 4);
        if (!cfg.captureDir.empty()) {
            glfwWindowHint(GLFW_VISIBLE, GLFW_FALSE);
        }

        GLFWwindow* window = glfwCreateWindow(1280, 760, "Catmull-Rom Spline Extrusion", nullptr, nullptr);
        if (!window) {
            glfwTerminate();
            throw std::runtime_error("OpenGL 3.3 window creation failed");
        }
        glfwMakeContextCurrent(window);
        glfwSwapInterval(1);

        if (!gladLoadGLLoader(reinterpret_cast<GLADloadproc>(glfwGetProcAddress))) {
            glfwDestroyWindow(window);
            glfwTerminate();
            throw std::runtime_error("GLAD initialization failed");
        }

        glfwSetWindowUserPointer(window, &state);
        glfwSetCursorPosCallback(window, cursorCallback);
        glfwSetMouseButtonCallback(window, mouseButtonCallback);
        glfwSetScrollCallback(window, scrollCallback);
        glfwSetKeyCallback(window, keyCallback);

        initShaders(state);
        if (!cfg.texturePath.empty()) {
            state.texture = gfx::loadTexture2D(cfg.texturePath);
        }

        glGenVertexArrays(1, &state.meshVao);
        glGenBuffers(1, &state.meshVbo);
        glGenBuffers(1, &state.meshEbo);
        glBindVertexArray(state.meshVao);
        glBindBuffer(GL_ARRAY_BUFFER, state.meshVbo);
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, state.meshEbo);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, sizeof(gfx::ExtrudedVertex), reinterpret_cast<void*>(offsetof(gfx::ExtrudedVertex, position)));
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(1, 3, GL_FLOAT, GL_FALSE, sizeof(gfx::ExtrudedVertex), reinterpret_cast<void*>(offsetof(gfx::ExtrudedVertex, normal)));
        glEnableVertexAttribArray(2);
        glVertexAttribPointer(2, 2, GL_FLOAT, GL_FALSE, sizeof(gfx::ExtrudedVertex), reinterpret_cast<void*>(offsetof(gfx::ExtrudedVertex, texCoord)));

        glGenVertexArrays(1, &state.curveVao);
        glGenBuffers(1, &state.curveVbo);
        glBindVertexArray(state.curveVao);
        glBindBuffer(GL_ARRAY_BUFFER, state.curveVbo);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, sizeof(glm::vec3), nullptr);

        glGenVertexArrays(1, &state.pointVao);
        glGenBuffers(1, &state.pointVbo);
        glBindVertexArray(state.pointVao);
        glBindBuffer(GL_ARRAY_BUFFER, state.pointVbo);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, sizeof(glm::vec3), nullptr);
        glBindVertexArray(0);

        rebuildGeometry(state);
        glEnable(GL_DEPTH_TEST);
        glEnable(GL_MULTISAMPLE);

        if (!cfg.captureDir.empty()) {
            captureValidationViews(window, state, cfg.captureDir);
        } else {
            applyPreset(state, state.texture.id != 0 ? RenderPreset::TexturedExtrusion : RenderPreset::WireframeExtrusion);
            updateWindowTitle(window, state);
            std::cout << "Controls: [1-4] Presets | [W/S] Width | [+/-] Resolution | [F] Wireframe | [T] Texture | [L] Open/Closed | [M] Centripetal/Uniform | [R] Reset | [F12] Screenshot\n";
            while (!glfwWindowShouldClose(window)) {
                int ww = 0, hh = 0;
                glfwGetFramebufferSize(window, &ww, &hh);
                renderFrame(state, ww, hh);
                glfwSwapBuffers(window);
                glfwPollEvents();
            }
        }

        if (state.texture.id != 0) {
            glDeleteTextures(1, &state.texture.id);
        }
        glDeleteBuffers(1, &state.meshVbo);
        glDeleteBuffers(1, &state.meshEbo);
        glDeleteVertexArrays(1, &state.meshVao);
        glDeleteBuffers(1, &state.curveVbo);
        glDeleteVertexArrays(1, &state.curveVao);
        glDeleteBuffers(1, &state.pointVbo);
        glDeleteVertexArrays(1, &state.pointVao);

        glfwDestroyWindow(window);
        glfwTerminate();
        return 0;
    } catch (const std::exception& exc) {
        std::cerr << "Error: " << exc.what() << "\n";
        return 1;
    }
}
