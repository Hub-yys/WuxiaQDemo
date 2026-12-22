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
# 产物名必须与 godot/bin/canghai.gdextension 里写的库名一致。
# godot-cpp 会把 ${GODOTCPP_TARGET} 拼进后缀：editor -> libcanghai.windows.editor.x86_64.dll
# 若这里被切到 template_debug/template_release，DLL 会改名，Godot 就找不到模块，
# 日志退回「内核: GDScript(兜底)」。所以默认值要能覆盖缓存里的旧值。
if(NOT DEFINED GODOTCPP_TARGET OR GODOTCPP_TARGET STREQUAL "")
    set(GODOTCPP_TARGET "editor" CACHE STRING "Godot 构建目标" FORCE)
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
    "${CMAKE_CURRENT_SOURCE_DIR}/src/world/*.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/world/*.h"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/rtbattle/*.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/rtbattle/*.h"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/quest/*.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/quest/*.h"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/npc/*.cpp"
    "${CMAKE_CURRENT_SOURCE_DIR}/src/npc/*.h"
)

set(TARGET_NAME "canghai")

add_library(${TARGET_NAME} SHARED ${GAME_CORE_SOURCES} ${GAME_SUB_SOURCES})

target_include_directories(${TARGET_NAME} PRIVATE
    ${CMAKE_CURRENT_SOURCE_DIR}/src
    ${CMAKE_CURRENT_SOURCE_DIR}/src/world
    ${CMAKE_CURRENT_SOURCE_DIR}/src/rtbattle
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

# 产物名与描述文件对不上时提前报警，而不是等运行时静默退回 GDScript。
if(NOT GODOTCPP_TARGET STREQUAL "editor")
    message(WARNING
        "GODOTCPP_TARGET='${GODOTCPP_TARGET}'，产物会变成 libcanghai.windows.${GODOTCPP_TARGET}.x86_64.dll，\n"
        "但 godot/bin/canghai.gdextension 只登记了 libcanghai.windows.editor.x86_64.dll。\n"
        "Godot 将加载不到 C++ 模块（日志显示「内核: GDScript(兜底)」）。\n"
        "请配置 -DGODOTCPP_TARGET=editor，或同步修改 canghai.gdextension。")
endif()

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

# ===========================================================================
# CLion 运行配置支持
#
# 为什么不用 add_custom_target：
#   CLion 通过 CMake File API 发现目标，只有产出可执行文件的目标才会在
#   Targets/Run 里出现绿三角。custom target 被导出成 type="UTILITY"、没有
#   artifact，CLion 只把它当构建目标，Run 配置里 Target 下拉框是空的，
#   于是报 “Error: Target is not specified”。
#
# 本工程的 canghai 是 SHARED 库（GDExtension DLL），本身就不是可执行文件，
# 所以必须额外生成一个真正的小 exe 来拉起 Godot。
# ===========================================================================

find_program(GODOT_EXE
    NAMES Godot_v4.7.2-stable_win64_console.exe godot
    PATHS "D:/Godot"
    NO_DEFAULT_PATH
)
if(NOT GODOT_EXE)
    find_program(GODOT_EXE NAMES Godot_v4.7.2-stable_win64_console.exe godot)
endif()

if(GODOT_EXE)
    message(STATUS "Godot found: ${GODOT_EXE}")

    # 启动器源码由 CMake 生成，不额外维护文件。
    set(_launcher_src "${CMAKE_CURRENT_BINARY_DIR}/canghai_launcher.cpp")
    file(WRITE "${_launcher_src}" [=[
// Generated by CMakeLists.txt. 启动《沧海行》Godot 工程。
//
// 用 console 版 Godot 作为子进程启动：GDExtension DLL 就在 --path 指向的
// godot/bin/ 里，因此 Godot 加载的是刚编译出来的模块。
#include <windows.h>
#include <cstdio>

#ifndef CANGHAI_GODOT_EXE
#define CANGHAI_GODOT_EXE ""
#endif
#ifndef CANGHAI_PROJECT_DIR
#define CANGHAI_PROJECT_DIR ""
#endif
#ifndef CANGHAI_ARGS
#define CANGHAI_ARGS ""
#endif

int main() {
    // Godot 会往 %APPDATA%\Godot 写 user:// 日志，这里保持默认即可。
    char cmd[4096];
    _snprintf_s(cmd, sizeof(cmd), _TRUNCATE, "\"%s\" %s --path \"%s\"",
                CANGHAI_GODOT_EXE, CANGHAI_ARGS, CANGHAI_PROJECT_DIR);

    std::printf("Launching: %s\n", cmd);
    std::fflush(stdout);

    STARTUPINFOA si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    ZeroMemory(&pi, sizeof(pi));

    if (!CreateProcessA(NULL, cmd, NULL, NULL, TRUE, 0, NULL,
                        CANGHAI_PROJECT_DIR, &si, &pi)) {
        std::fprintf(stderr, "Failed to start Godot (error %lu)\n", GetLastError());
        return 1;
    }

    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD code = 0;
    GetExitCodeProcess(pi.hProcess, &code);
    CloseHandle(pi.hProcess);
    CloseHandle(pi.hThread);
    return static_cast<int>(code);
}
]=])

    set(CANGHAI_PROJECT_DIR "${CMAKE_CURRENT_SOURCE_DIR}/godot")

    function(canghai_add_launcher name args)
        add_executable(${name} "${_launcher_src}")
        target_compile_definitions(${name} PRIVATE
            CANGHAI_GODOT_EXE="${GODOT_EXE}"
            CANGHAI_PROJECT_DIR="${CANGHAI_PROJECT_DIR}"
            CANGHAI_ARGS="${args}"
        )
        # 先构建 GDExtension，保证 Run 用的是最新 DLL。
        add_dependencies(${name} ${TARGET_NAME})
        set_target_properties(${name} PROPERTIES
            RUNTIME_OUTPUT_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}"
            RUNTIME_OUTPUT_DIRECTORY_DEBUG "${CMAKE_CURRENT_BINARY_DIR}"
            RUNTIME_OUTPUT_DIRECTORY_RELEASE "${CMAKE_CURRENT_BINARY_DIR}"
        )
    endfunction()

    # 这几个才是 CLion 里能点绿三角运行/调试的目标。
    canghai_add_launcher(run_game       "")
    canghai_add_launcher(run_editor     "--editor")
    canghai_add_launcher(run_import     "--headless --import")
else()
    message(WARNING
        "未找到 Godot 可执行文件，CLion 运行目标（run_game / run_editor）不会生成。\n"
        "配置时加 -DGODOT_EXE=<Godot_v4.7.2-stable_win64_console.exe 的完整路径> 即可。")
endif()
