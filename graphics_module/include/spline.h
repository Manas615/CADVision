#pragma once

#include <glm/glm.hpp>
#include <string>
#include <vector>

namespace gfx {

enum class SplineParameterization {
    Centripetal, // alpha = 0.5 (prevents cusps and self-intersections)
    Uniform      // standard uniform Catmull-Rom polynomial (alpha = 0.0)
};

struct SplineSample {
    glm::vec3 position{0.0f};
    glm::vec3 tangent{1.0f, 0.0f, 0.0f};
    float arcLength = 0.0f;
};

// Reads 2D ("x,y") or 3D ("x,y,z") comma- or whitespace-separated control points.
std::vector<glm::vec3> loadPointsFromFile(const std::string& filePath);

// Evaluates one Catmull-Rom segment between p1 and p2 for t in [0, 1].
glm::vec3 evaluateCatmullRom(
    const glm::vec3& p0,
    const glm::vec3& p1,
    const glm::vec3& p2,
    const glm::vec3& p3,
    float t,
    SplineParameterization mode = SplineParameterization::Centripetal);

// Computes the unit tangent at t in [0, 1] along the segment (p0, p1, p2, p3).
glm::vec3 evaluateCatmullRomTangent(
    const glm::vec3& p0,
    const glm::vec3& p1,
    const glm::vec3& p2,
    const glm::vec3& p3,
    float t,
    SplineParameterization mode = SplineParameterization::Centripetal);

// Samples an open or closed Catmull-Rom spline passing through all control points.
std::vector<SplineSample> sampleCatmullRomSpline(
    const std::vector<glm::vec3>& controlPoints,
    int samplesPerSegment = 24,
    bool closed = false,
    SplineParameterization mode = SplineParameterization::Centripetal);

} // namespace gfx
