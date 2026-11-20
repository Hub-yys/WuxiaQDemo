cmake_minimum_required(VERSION 3.17)

# ============================================================================
#  沧海行 - 2D 武侠 RPG (Q版)   C++ + Godot 4.7 GDExtension
#  Pure C++ game logic module. Godot只做渲染/输入/音频外壳。
# ============================================================================

project(canghai_gdextension LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# ---- godot-cpp -------------------------------------------------------------
set(GODOTCPP_API_VERSION "4.7")
if(NOT DEFINED GODOTCPP_TARGET)
    set(GODOTCPP_TARGET "editor")
endif()

# MinGW 下必须关掉静态 CRT 链接:CLion 自带的 GCC 15 是 ucrt/msvcrt 混合环境,
# -static 会拉入冲突的 libmsvcrt,导致 __ms_vsnprintf / __intrinsic_setjmpex 未定义。
set(GODOTCPP_USE_STATIC_CPP OFF CACHE BOOL "" FORCE)

add_subdirectory(godot-cpp)

# ---- 游戏源码 --------------------------------------------------------------
file(GLOB GAME_CORE_SOURCES CONFIGURE_DEPENDS
    "${CMAKE_CURRENT_SOURCE_DIR}/src/*.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/*.h"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/*.hpp"
)
file(GLOB GAME_SUB_SOURCES CONFIGURE_DEPENDS
    "${CMAKE_CURRENT_SOURCE_DIR}/src/battle/*.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/battle/*.h"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/world/*.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/world/*.h"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/quest/*.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/quest/*.h"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/npc/*.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/npc/*.h"
)

set(TARGET_NAME "canghai")

add_library(${TARGET_NAME} SHARED ${GAME_CORE_SOURCES} ${GAME_SUB_SOURCES})

target_include_directories(${TARGET_NAME} PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/src
    ${CMAKE_CURRENT_SOURCE_DIR}/src/battle
    ${CMAKE_CURRENT_SOURCE_DIR}/src/world
    ${CMAKE_CURRENT_SOURCE_DIR}/src/quest
    ${CMAKE_CURRENT_SOURCE_DIR}/src/npc
)

target_link_libraries(${TARGET_NAME} PRIVATE godot-cpp)

# 强制以 UTF-8 作为源码输入/执行字符集。
# 不加这两行,MinGW 在中文 Windows 上会按 GBK(936) 解释源文件里的中文字面量,
# 导致运行时 Godot 控制台与界面上的中文全部乱码。
if(MINGW)
    target_compile_options(${TARGET_NAME} PRIVATE -finput-charset=UTF-8 -fexec-charset=UTF-8)
endif()

get_target_property(GODOTCPP_SUFFIX godot-cpp GODOTCPP_SUFFIX)

set(OUTPUT_DIR "${CMAKE_CURRENT_SOURCE_DIR}/godot/bin/")

set_target_properties(${TARGET_NAME} PROPERTIES
    CXX_VISIBILITY_PRESET hidden
    POSITION_INDEPENDENT_CODE ON
    LIBRARY_OUTPUT_DIRECTORY "$<1:${OUTPUT_DIR}>"
    RUNTIME_OUTPUT_DIRECTORY "$<1:${OUTPUT_DIR}>"
    PREFIX "lib"
    OUTPUT_NAME "canghai${GODOTCPP_SUFFIX}"
)

# 静态链接 libgcc / libstdc++(其余保持动态,避免 MinGW 静态 CRT 的符号冲突)
target_link_options(${TARGET_NAME} PRIVATE -static-libgcc -static-libstdc++)

# MinGW 的 libwinpthread 无法静态链接进 DLL,需要把运行时 DLL 一并放到产物目录,
# 否则 Godot 加载时报 "Error 126: 找不到指定的模块"。
if(MINGW)
    get_filename_component(MINGW_BIN_DIR "${CMAKE_CXX_COMPILER}" DIRECTORY)
    set(WINPTHREAD_DLL "${MINGW_BIN_DIR}/libwinpthread-1.dll")
    if(EXISTS "${WINPTHREAD_DLL}")
        add_custom_command(TARGET ${TARGET_NAME} POST_BUILD
            COMMAND ${CMAKE_COMMAND} -E copy_if_different
                "${WINPTHREAD_DLL}" "${OUTPUT_DIR}libwinpthread-1.dll"
            COMMENT "复制 libwinpthread-1.dll 到产物目录"
        )
    endif()
endif()

if(CMAKE_BUILD_TYPE STREQUAL "Debug")
    target_compile_definitions(${TARGET_NAME} PRIVATE DEBUG_ENABLED)
endif()
