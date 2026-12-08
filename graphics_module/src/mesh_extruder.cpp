#include "mesh_extruder.h"

#include <algorithm>
#include <cmath>
#include <stdexcept>

namespace gfx {

namespace {

glm::vec3 safeNormalize(const glm::vec3& v, const glm::vec3& fallback) {
    float len = glm::length(v);
    if (len < 1e-6f) {
        return fallback;
    }
    return v / len;
}

// Computes an initial reference up-vector not collinear with the starting tangent.
glm::vec3 initialUpVector(const glm::vec3& tangent) {
    glm::vec3 up(0.0f, 0.0f, 1.0f);
    if (std::abs(glm::dot(tangent, up)) > 0.96f) {
        up = glm::vec3(0.0f, 1.0f, 0.0f);
    }
    return up;
}

} // namespace

ExtrudedMesh extrudeSplineRibbon(
    const std::vector<SplineSample>& samples,
    float width,
    bool closed,
    bool tileTextureByWidth) {
    if (samples.size() < 2) {
        throw std::runtime_error("At least two spline samples are required for extrusion");
    }

    float clampedWidth = std::max(width, 1e-4f);
    float halfWidth = 0.5f * clampedWidth;

    const size_t n = samples.size();
    std::vector<glm::vec3> tangents(n);
    std::vector<glm::vec3> sides(n);
    std::vector<glm::vec3> normals(n);

    // Build smooth Bishop / parallel-transported frames along the spline.
    glm::vec3 up = initialUpVector(samples[0].tangent);
    for (size_t i = 0; i < n; ++i) {
        glm::vec3 t = safeNormalize(samples[i].tangent, glm::vec3(1.0f, 0.0f, 0.0f));
        tangents[i] = t;

        // If the spline lies mostly in XY, prefer +Z up for planar consistency.
        if (std::abs(t.z) < 0.25f) {
            up = glm::vec3(0.0f, 0.0f, 1.0f);
        } else if (i > 0) {
            // Parallel-transport previous surface normal onto plane perpendicular to t.
            up = normals[i - 1] - glm::dot(normals[i - 1], t) * t;
            if (glm::length(up) < 1e-5f) {
                up = initialUpVector(t);
            } else {
                up = glm::normalize(up);
            }
        }

        glm::vec3 side = safeNormalize(glm::cross(t, up), glm::vec3(0.0f, -1.0f, 0.0f));
        glm::vec3 surfNormal = safeNormalize(glm::cross(side, t), up);
        sides[i] = side;
        normals[i] = surfNormal;
    }

    float totalLength = std::max(samples.back().arcLength, 1e-5f);
    float vScale = tileTextureByWidth ? (1.0f / std::max(clampedWidth, 0.05f)) : (1.0f / totalLength);

    ExtrudedMesh mesh;
    mesh.totalArcLength = totalLength;
    mesh.vertices.reserve(n * 2);
    mesh.indices.reserve((n - 1) * 6);

    for (size_t i = 0; i < n; ++i) {
        size_t prevIdx = (i > 0) ? (i - 1) : (closed && n > 2 ? n - 2 : 0);
        size_t nextIdx = (i + 1 < n) ? (i + 1) : (closed && n > 2 ? 1 : n - 1);

        glm::vec3 miterDir = sides[i];
        if ((i > 0 && i + 1 < n) || closed) {
            glm::vec3 avg = sides[prevIdx] + sides[nextIdx];
            if (glm::length(avg) > 1e-5f) {
                miterDir = glm::normalize(avg);
            }
        }

        // Clamp miter factor to [0.5, 1.8] so tight corners neither pinch nor spike.
        float cosHalfAngle = glm::dot(miterDir, sides[i]);
        float miterLen = halfWidth / std::clamp(cosHalfAngle, 0.55f, 1.0f);

        // If sharp reversal occurs, project offset onto current side vector to avoid bowties.
        if (cosHalfAngle < 0.35f) {
            miterDir = sides[i];
            miterLen = halfWidth;
        }

        glm::vec3 offset = miterDir * miterLen;
        float v = samples[i].arcLength * vScale;

        mesh.vertices.push_back({samples[i].position - offset, normals[i], glm::vec2(0.0f, v)});
        mesh.vertices.push_back({samples[i].position + offset, normals[i], glm::vec2(1.0f, v)});

        if (i > 0) {
            unsigned int k = static_cast<unsigned int>(i * 2);
            // Consistent CCW triangles matching surface normal cross(side, tangent).
            mesh.indices.insert(mesh.indices.end(), {k - 2, k - 1, k, k, k - 1, k + 1});
        }
    }

    return mesh;
}

} // namespace gfx
