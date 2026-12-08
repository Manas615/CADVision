#pragma once

#include "spline.h"
#include <glm/glm.hpp>
#include <vector>

namespace gfx {

struct ExtrudedVertex {
    glm::vec3 position{0.0f};
    glm::vec3 normal{0.0f, 0.0f, 1.0f};
    glm::vec2 texCoord{0.0f};
};

struct ExtrudedMesh {
    std::vector<ExtrudedVertex> vertices;
    std::vector<unsigned int> indices;
    float totalArcLength = 0.0f;
};

// Generates a continuous triangle-strip mesh extruded along the spline samples.
// Uses parallel-transported perpendicular vectors with miter clamping to prevent
// self-overlap at sharp corners and generates smooth normals + UV coordinates.
ExtrudedMesh extrudeSplineRibbon(
    const std::vector<SplineSample>& samples,
    float width,
    bool closed = false,
    bool tileTextureByWidth = true);

} // namespace gfx
