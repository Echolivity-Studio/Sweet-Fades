cmake_minimum_required(VERSION 3.24)
project(foo_sweetfades LANGUAGES CXX)

if(NOT WIN32 OR NOT MSVC)
    message(FATAL_ERROR "Sweet Fades native component currently targets Windows x64 with MSVC.")
endif()
if(NOT CMAKE_SIZEOF_VOID_P EQUAL 8)
    message(FATAL_ERROR "Build Sweet Fades as x64.")
endif()

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>DLL")

set(FB2K_SDK_ROOT "" CACHE PATH "Root of extracted foobar2000 SDK (contains pfc/ and foobar2000/)")
if(NOT EXISTS "${FB2K_SDK_ROOT}/pfc" OR
   NOT EXISTS "${FB2K_SDK_ROOT}/foobar2000/SDK/foobar2000.h" OR
   NOT EXISTS "${FB2K_SDK_ROOT}/foobar2000/foobar2000_component_client/component_client.cpp")
    message(FATAL_ERROR "Set FB2K_SDK_ROOT to the extracted foobar2000 SDK root.")
endif()

set(FB2K_ROOT "${FB2K_SDK_ROOT}/foobar2000")
set(FB2K_SHARED "${FB2K_ROOT}/shared/shared-x64.lib")
if(NOT EXISTS "${FB2K_SHARED}")
    message(FATAL_ERROR "Missing x64 SDK import library: ${FB2K_SHARED}")
endif()

file(GLOB PFC_SOURCES CONFIGURE_DEPENDS "${FB2K_SDK_ROOT}/pfc/*.cpp")
list(FILTER PFC_SOURCES EXCLUDE REGEX "(stdafx|nix-objects|synchro_nix)\\.cpp$")
add_library(sweetfades_pfc STATIC ${PFC_SOURCES})
target_include_directories(sweetfades_pfc PUBLIC "${FB2K_SDK_ROOT}")
target_compile_definitions(sweetfades_pfc PUBLIC UNICODE _UNICODE _CRT_SECURE_NO_WARNINGS)

file(GLOB FB2K_SDK_SOURCES CONFIGURE_DEPENDS "${FB2K_ROOT}/SDK/*.cpp")
list(FILTER FB2K_SDK_SOURCES EXCLUDE REGEX "stdafx\\.cpp$")
add_library(sweetfades_sdk STATIC ${FB2K_SDK_SOURCES})
target_include_directories(sweetfades_sdk PUBLIC "${FB2K_ROOT}" "${FB2K_SDK_ROOT}")
target_compile_definitions(sweetfades_sdk PUBLIC UNICODE _UNICODE _CRT_SECURE_NO_WARNINGS)
target_link_libraries(sweetfades_sdk PUBLIC sweetfades_pfc)

add_library(sweetfades_component_client STATIC
    "${FB2K_ROOT}/foobar2000_component_client/component_client.cpp")
target_include_directories(sweetfades_component_client PUBLIC "${FB2K_ROOT}" "${FB2K_SDK_ROOT}")
target_compile_definitions(sweetfades_component_client PUBLIC UNICODE _UNICODE _CRT_SECURE_NO_WARNINGS)
target_link_libraries(sweetfades_component_client PUBLIC sweetfades_sdk sweetfades_pfc)

add_library(foo_sweetfades SHARED src/component.cpp)
target_include_directories(foo_sweetfades PRIVATE "${FB2K_ROOT}" "${FB2K_SDK_ROOT}")
target_compile_definitions(foo_sweetfades PRIVATE UNICODE _UNICODE _CRT_SECURE_NO_WARNINGS)
target_compile_options(foo_sweetfades PRIVATE /W4 /permissive-)
target_link_libraries(foo_sweetfades PRIVATE
    sweetfades_component_client
    sweetfades_sdk
    sweetfades_pfc
    "${FB2K_SHARED}"
    winmm
    comctl32
    shell32
    ole32
    uuid
)
set_target_properties(foo_sweetfades PROPERTIES
    PREFIX ""
    OUTPUT_NAME "foo_sweetfades"
    SUFFIX ".dll"
)
