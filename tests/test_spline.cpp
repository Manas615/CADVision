#include "mesh_extruder.h"
#include "spline.h"

#include <cmath>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <vector>

namespace fs = std::filesystem;

#define REQUIRE(cond)                                                                              \
    do {                                                                                           \
        if (!(cond)) {                                                                             \
            std::ostringstream oss;                                                                \
            oss << "Assertion failed (" #cond ") at " << __FILE__ << ":" << __LINE__;             \
            throw std::runtime_error(oss.str());                                                   \
        }                                                                                          \
    } while (false)

namespace {

bool approxVec(const glm::vec3& a, const glm::vec3& b, float tol = 1e-3f) {
    return glm::length(a - b) <= tol;
}

void testInterpolatesControlPoints() {
    std::vector<glm::vec3> pts = {
        {0.0f, 0.0f, 0.0f},
        {1.0f, 1.0f, 0.0f},
        {2.0f, 3.0f, 0.0f},
        {5.0f, 1.0f, 0.0f},
        {7.0f, 8.0f, 0.0f}
    };

    const int res = 20;
    for (auto mode : {gfx::SplineParameterization::Centripetal, gfx::SplineParameterization::Uniform}) {
        auto samples = gfx::sampleCatmullRomSpline(pts, res, false, mode);
        REQUIRE(samples.size() == (pts.size() - 1) * res + 1);
        for (size_t i = 0; i < pts.size(); ++i) {
            REQUIRE(approxVec(samples[i * res].position, pts[i], 1e-3f));
        }
        for (size_t i = 1; i < samples.size(); ++i) {
            REQUIRE(samples[i].arcLength >= samples[i - 1].arcLength);
            REQUIRE(std::abs(glm::length(samples[i].tangent) - 1.0f) < 1e-3f);
        }
    }
}

void testClosedSplineAndExtrusionGeometry() {
    std::vector<glm::vec3> square = {
        {0.0f, 0.0f, 0.0f},
        {4.0f, 0.0f, 0.0f},
        {4.0f, 4.0f, 0.0f},
        {0.0f, 4.0f, 0.0f}
    };
    auto samples = gfx::sampleCatmullRomSpline(square, 12, true);
    REQUIRE(samples.size() == square.size() * 12 + 1);
    REQUIRE(approxVec(samples.front().position, samples.back().position, 1e-3f));

    auto mesh = gfx::extrudeSplineRibbon(samples, 0.6f, true);
    REQUIRE(mesh.vertices.size() == samples.size() * 2);
    REQUIRE(mesh.indices.size() == (samples.size() - 1) * 6);
    for (const auto& v : mesh.vertices) {
        REQUIRE(!std::isnan(v.position.x) && !std::isnan(v.position.y) && !std::isnan(v.position.z));
        REQUIRE(std::abs(glm::length(v.normal) - 1.0f) < 1e-3f);
        REQUIRE(v.texCoord.x == 0.0f || v.texCoord.x == 1.0f);
        REQUIRE(v.texCoord.y >= 0.0f);
    }
}

void testStraightLineWidthAndSharpTurn() {
    std::vector<glm::vec3> line = {{0.0f, 0.0f, 0.0f}, {10.0f, 0.0f, 0.0f}};
    auto lineSamples = gfx::sampleCatmullRomSpline(line, 10, false);
    auto narrow = gfx::extrudeSplineRibbon(lineSamples, 0.05f, false);
    auto wide = gfx::extrudeSplineRibbon(lineSamples, 3.0f, false);

    float narrowWidth = glm::length(narrow.vertices[1].position - narrow.vertices[0].position);
    float wideWidth = glm::length(wide.vertices[1].position - wide.vertices[0].position);
    REQUIRE(std::abs(narrowWidth - 0.05f) < 1e-3f);
    REQUIRE(std::abs(wideWidth - 3.0f) < 1e-3f);

    std::vector<glm::vec3> hairpin = {
        {0.0f, 0.0f, 0.0f},
        {2.0f, 0.0f, 0.0f},
        {0.0f, 0.2f, 0.0f}
    };
    auto sharpSamples = gfx::sampleCatmullRomSpline(hairpin, 16, false);
    auto sharpMesh = gfx::extrudeSplineRibbon(sharpSamples, 0.5f, false);
    for (size_t i = 0; i < sharpSamples.size(); ++i) {
        float w = glm::length(sharpMesh.vertices[2 * i + 1].position - sharpMesh.vertices[2 * i].position);
        REQUIRE(w > 0.1f && w < 2.0f);
    }
}

void testFileLoadingAndErrors() {
    fs::path tmp = fs::temp_directory_path() / "viz_test_points.txt";
    {
        std::ofstream out(tmp);
        out << "# header comment\n0,0\n1,2,3\n";
    }
    auto pts = gfx::loadPointsFromFile(tmp.string());
    fs::remove(tmp);
    REQUIRE(pts.size() == 2);
    REQUIRE(approxVec(pts[1], glm::vec3(1.0f, 2.0f, 3.0f)));

    bool threw = false;
    try {
        gfx::loadPointsFromFile("nonexistent_points_file_xyz.txt");
    } catch (const std::runtime_error&) {
        threw = true;
    }
    REQUIRE(threw);
}

} // namespace

int main() {
    testInterpolatesControlPoints();
    testClosedSplineAndExtrusionGeometry();
    testStraightLineWidthAndSharpTurn();
    testFileLoadingAndErrors();
    std::cout << "All C++ spline & extrusion tests passed.\n";
    return 0;
}
