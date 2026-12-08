#include "spline.h"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <sstream>
#include <stdexcept>

namespace gfx {

namespace {

float knotInterval(const glm::vec3& a, const glm::vec3& b, float alpha) {
    float dist = glm::length(b - a);
    return std::max(1e-4f, std::pow(dist, alpha));
}

glm::vec3 safeNormalize(const glm::vec3& v, const glm::vec3& fallback) {
    float len = glm::length(v);
    if (len < 1e-6f) {
        return fallback;
    }
    return v / len;
}

glm::vec3 evaluateCentripetal(
    const glm::vec3& p0,
    const glm::vec3& p1,
    const glm::vec3& p2,
    const glm::vec3& p3,
    float t) {
    constexpr float alpha = 0.5f;
    float t0 = 0.0f;
    float t1 = t0 + knotInterval(p0, p1, alpha);
    float t2 = t1 + knotInterval(p1, p2, alpha);
    float t3 = t2 + knotInterval(p2, p3, alpha);
    float u = t1 + std::clamp(t, 0.0f, 1.0f) * (t2 - t1);

    auto lerpKnot = [](const glm::vec3& a, const glm::vec3& b, float ta, float tb, float tu) {
        float denom = std::max(1e-6f, tb - ta);
        return ((tb - tu) / denom) * a + ((tu - ta) / denom) * b;
    };

    glm::vec3 a1 = lerpKnot(p0, p1, t0, t1, u);
    glm::vec3 a2 = lerpKnot(p1, p2, t1, t2, u);
    glm::vec3 a3 = lerpKnot(p2, p3, t2, t3, u);

    glm::vec3 b1 = lerpKnot(a1, a2, t0, t2, u);
    glm::vec3 b2 = lerpKnot(a2, a3, t1, t3, u);
    return lerpKnot(b1, b2, t1, t2, u);
}

glm::vec3 evaluateUniform(
    const glm::vec3& p0,
    const glm::vec3& p1,
    const glm::vec3& p2,
    const glm::vec3& p3,
    float t) {
    float t2 = t * t;
    float t3 = t2 * t;
    return 0.5f * ((2.0f * p1) +
                   (-p0 + p2) * t +
                   (2.0f * p0 - 5.0f * p1 + 4.0f * p2 - p3) * t2 +
                   (-p0 + 3.0f * p1 - 3.0f * p2 + p3) * t3);
}

glm::vec3 evaluateUniformDerivative(
    const glm::vec3& p0,
    const glm::vec3& p1,
    const glm::vec3& p2,
    const glm::vec3& p3,
    float t) {
    float t2 = t * t;
    return 0.5f * ((-p0 + p2) +
                   2.0f * (2.0f * p0 - 5.0f * p1 + 4.0f * p2 - p3) * t +
                   3.0f * (-p0 + 3.0f * p1 - 3.0f * p2 + p3) * t2);
}

} // namespace

std::vector<glm::vec3> loadPointsFromFile(const std::string& filePath) {
    std::ifstream in(filePath);
    if (!in) {
        throw std::runtime_error("Cannot open points file: " + filePath);
    }

    std::vector<glm::vec3> out;
    std::string line;
    int lineNumber = 0;
    while (std::getline(in, line)) {
        ++lineNumber;
        auto commentPos = line.find('#');
        if (commentPos != std::string::npos) {
            line = line.substr(0, commentPos);
        }
        for (char& ch : line) {
            if (ch == ',' || ch == ';' || ch == '\t') {
                ch = ' ';
            }
        }
        std::istringstream iss(line);
        float x = 0.0f, y = 0.0f, z = 0.0f;
        if (!(iss >> x)) {
            continue; // skip blank lines
        }
        if (!(iss >> y)) {
            throw std::runtime_error("Invalid coordinate on line " + std::to_string(lineNumber));
        }
        if (!(iss >> z)) {
            z = 0.0f;
        }
        out.emplace_back(x, y, z);
    }

    if (out.size() < 2) {
        throw std::runtime_error("At least two control points are required in " + filePath);
    }
    return out;
}

glm::vec3 evaluateCatmullRom(
    const glm::vec3& p0,
    const glm::vec3& p1,
    const glm::vec3& p2,
    const glm::vec3& p3,
    float t,
    SplineParameterization mode) {
    t = std::clamp(t, 0.0f, 1.0f);
    if (mode == SplineParameterization::Uniform) {
        return evaluateUniform(p0, p1, p2, p3, t);
    }
    return evaluateCentripetal(p0, p1, p2, p3, t);
}

glm::vec3 evaluateCatmullRomTangent(
    const glm::vec3& p0,
    const glm::vec3& p1,
    const glm::vec3& p2,
    const glm::vec3& p3,
    float t,
    SplineParameterization mode) {
    t = std::clamp(t, 0.0f, 1.0f);
    glm::vec3 fallback = safeNormalize(p2 - p1, glm::vec3(1.0f, 0.0f, 0.0f));
    if (mode == SplineParameterization::Uniform) {
        return safeNormalize(evaluateUniformDerivative(p0, p1, p2, p3, t), fallback);
    }
    constexpr float eps = 1e-3f;
    float ta = std::max(0.0f, t - eps);
    float tb = std::min(1.0f, t + eps);
    glm::vec3 pa = evaluateCentripetal(p0, p1, p2, p3, ta);
    glm::vec3 pb = evaluateCentripetal(p0, p1, p2, p3, tb);
    return safeNormalize(pb - pa, fallback);
}

std::vector<SplineSample> sampleCatmullRomSpline(
    const std::vector<glm::vec3>& controlPoints,
    int samplesPerSegment,
    bool closed,
    SplineParameterization mode) {
    if (controlPoints.size() < 2) {
        throw std::runtime_error("At least two control points are required to sample a spline");
    }
    samplesPerSegment = std::max(1, samplesPerSegment);
    const int n = static_cast<int>(controlPoints.size());
    const int numSegments = closed ? n : (n - 1);

    auto getPoint = [&](int idx) -> glm::vec3 {
        if (closed) {
            int wrapped = ((idx % n) + n) % n;
            return controlPoints[wrapped];
        }
        if (idx < 0) {
            // Linear reflection yields natural C1 endpoint tangent without abrupt kinks.
            return 2.0f * controlPoints[0] - controlPoints[1];
        }
        if (idx >= n) {
            return 2.0f * controlPoints[n - 1] - controlPoints[n - 2];
        }
        return controlPoints[idx];
    };

    std::vector<SplineSample> samples;
    samples.reserve(static_cast<size_t>(numSegments * samplesPerSegment + 1));

    float totalLength = 0.0f;
    for (int seg = 0; seg < numSegments; ++seg) {
        glm::vec3 p0 = getPoint(seg - 1);
        glm::vec3 p1 = getPoint(seg);
        glm::vec3 p2 = getPoint(seg + 1);
        glm::vec3 p3 = getPoint(seg + 2);

        int steps = samplesPerSegment;
        for (int j = 0; j < steps; ++j) {
            float t = static_cast<float>(j) / static_cast<float>(steps);
            glm::vec3 pos = evaluateCatmullRom(p0, p1, p2, p3, t, mode);
            glm::vec3 tan = evaluateCatmullRomTangent(p0, p1, p2, p3, t, mode);
            if (!samples.empty()) {
                totalLength += glm::length(pos - samples.back().position);
            }
            samples.push_back({pos, tan, totalLength});
        }
    }

    // Final endpoint (or closing seam sample matching controlPoints[0] when closed).
    int lastSeg = numSegments - 1;
    glm::vec3 p0 = getPoint(lastSeg - 1);
    glm::vec3 p1 = getPoint(lastSeg);
    glm::vec3 p2 = getPoint(lastSeg + 1);
    glm::vec3 p3 = getPoint(lastSeg + 2);
    glm::vec3 endPos = evaluateCatmullRom(p0, p1, p2, p3, 1.0f, mode);
    glm::vec3 endTan = evaluateCatmullRomTangent(p0, p1, p2, p3, 1.0f, mode);
    if (!samples.empty()) {
        totalLength += glm::length(endPos - samples.back().position);
    }
    samples.push_back({endPos, endTan, totalLength});
    return samples;
}

} // namespace gfx
