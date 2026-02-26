cmake_minimum_required(VERSION 3.21)
project(widget-sdk VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(Qt6 REQUIRED COMPONENTS Widgets)

include(GNUInstallDirs)
include(CMakePackageConfigHelpers)

add_library(widget-sdk INTERFACE)
target_include_directories(widget-sdk INTERFACE
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>
)
target_link_libraries(widget-sdk INTERFACE Qt6::Widgets)

install(TARGETS widget-sdk
    EXPORT widget-sdk-targets
)
install(DIRECTORY include/
    DESTINATION ${CMAKE_INSTALL_INCLUDEDIR}
)
install(EXPORT widget-sdk-targets
    FILE widget-sdk-targets.cmake
    DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/widget-sdk
)
configure_package_config_file(
    cmake/widget-sdk-config.cmake.in
    ${CMAKE_CURRENT_BINARY_DIR}/widget-sdk-config.cmake
    INSTALL_DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/widget-sdk
)
install(FILES ${CMAKE_CURRENT_BINARY_DIR}/widget-sdk-config.cmake
    DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/widget-sdk
)
