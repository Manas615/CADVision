cmake_minimum_required(VERSION 3.16)
project(catmull_rom_extrusion LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

include(FetchContent)
set(GLFW_BUILD_DOCS OFF CACHE BOOL "" FORCE)
set(GLFW_BUILD_TESTS OFF CACHE BOOL "" FORCE)
set(GLFW_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)

FetchContent_Declare(
  glfw
  GIT_REPOSITORY https://github.com/glfw/glfw.git
  GIT_TAG 3.4
)
FetchContent_Declare(
  glm
  GIT_REPOSITORY https://github.com/g-truc/glm.git
  GIT_TAG 1.0.1
)
FetchContent_MakeAvailable(glfw glm)

add_library(glad STATIC
  third_party/glad/src/glad.c
)
target_include_directories(glad PUBLIC third_party/glad/include)

add_library(spline_core STATIC
  src/spline.cpp
  src/mesh_extruder.cpp
)
target_include_directories(spline_core PUBLIC include)
target_link_libraries(spline_core PUBLIC glm::glm)

add_executable(spline_extrusion
  src/main.cpp
  src/shader.cpp
  src/texture_loader.cpp
)
target_include_directories(spline_extrusion PRIVATE include)
target_link_libraries(spline_extrusion PRIVATE spline_core glfw glm::glm glad)
target_compile_definitions(spline_extrusion PRIVATE GLFW_INCLUDE_NONE)

add_executable(test_spline
  ../tests/test_spline.cpp
)
target_link_libraries(test_spline PRIVATE spline_core)

if(MSVC)
  target_compile_options(spline_core PRIVATE /W4 /permissive-)
  target_compile_options(spline_extrusion PRIVATE /W4 /permissive- /wd4996)
  target_compile_options(test_spline PRIVATE /W4 /permissive-)
else()
  target_compile_options(spline_core PRIVATE -Wall -Wextra -Wpedantic)
  target_compile_options(spline_extrusion PRIVATE -Wall -Wextra -Wpedantic)
  target_compile_options(test_spline PRIVATE -Wall -Wextra -Wpedantic)
endif()

enable_testing()
add_test(NAME spline_unit_tests COMMAND test_spline)
