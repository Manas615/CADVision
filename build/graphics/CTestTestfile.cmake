# CMake generated Testfile for 
# Source directory: C:/Users/manas/Downloads/VIZ/graphics_module
# Build directory: C:/Users/manas/Downloads/VIZ/build/graphics
# 
# This file includes the relevant testing commands required for 
# testing this directory and lists subdirectories to be tested as well.
if("${CTEST_CONFIGURATION_TYPE}" MATCHES "^([Dd][Ee][Bb][Uu][Gg])$")
  add_test(spline_unit_tests "C:/Users/manas/Downloads/VIZ/build/graphics/Debug/test_spline.exe")
  set_tests_properties(spline_unit_tests PROPERTIES  _BACKTRACE_TRIPLES "C:/Users/manas/Downloads/VIZ/graphics_module/CMakeLists.txt;61;add_test;C:/Users/manas/Downloads/VIZ/graphics_module/CMakeLists.txt;0;")
elseif("${CTEST_CONFIGURATION_TYPE}" MATCHES "^([Rr][Ee][Ll][Ee][Aa][Ss][Ee])$")
  add_test(spline_unit_tests "C:/Users/manas/Downloads/VIZ/build/graphics/Release/test_spline.exe")
  set_tests_properties(spline_unit_tests PROPERTIES  _BACKTRACE_TRIPLES "C:/Users/manas/Downloads/VIZ/graphics_module/CMakeLists.txt;61;add_test;C:/Users/manas/Downloads/VIZ/graphics_module/CMakeLists.txt;0;")
elseif("${CTEST_CONFIGURATION_TYPE}" MATCHES "^([Mm][Ii][Nn][Ss][Ii][Zz][Ee][Rr][Ee][Ll])$")
  add_test(spline_unit_tests "C:/Users/manas/Downloads/VIZ/build/graphics/MinSizeRel/test_spline.exe")
  set_tests_properties(spline_unit_tests PROPERTIES  _BACKTRACE_TRIPLES "C:/Users/manas/Downloads/VIZ/graphics_module/CMakeLists.txt;61;add_test;C:/Users/manas/Downloads/VIZ/graphics_module/CMakeLists.txt;0;")
elseif("${CTEST_CONFIGURATION_TYPE}" MATCHES "^([Rr][Ee][Ll][Ww][Ii][Tt][Hh][Dd][Ee][Bb][Ii][Nn][Ff][Oo])$")
  add_test(spline_unit_tests "C:/Users/manas/Downloads/VIZ/build/graphics/RelWithDebInfo/test_spline.exe")
  set_tests_properties(spline_unit_tests PROPERTIES  _BACKTRACE_TRIPLES "C:/Users/manas/Downloads/VIZ/graphics_module/CMakeLists.txt;61;add_test;C:/Users/manas/Downloads/VIZ/graphics_module/CMakeLists.txt;0;")
else()
  add_test(spline_unit_tests NOT_AVAILABLE)
endif()
subdirs("_deps/glfw-build")
subdirs("_deps/glm-build")
