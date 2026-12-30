include_guard(GLOBAL)

if(T81_ENABLE_LLAMA_CPP)
  set(T81_LLAMA_CPP_DIR "${CMAKE_CURRENT_SOURCE_DIR}/third_party/llama.cpp")
  if(NOT EXISTS "${T81_LLAMA_CPP_DIR}/CMakeLists.txt")
    message(FATAL_ERROR
      "T81_ENABLE_LLAMA_CPP=ON but llama.cpp was not found at ${T81_LLAMA_CPP_DIR}. "
      "Clone https://github.com/ggml-org/llama.cpp.git into third_party/llama.cpp.")
  endif()

  # Keep the embedded dependency minimal and deterministic: library-only build.
  set(LLAMA_BUILD_COMMON OFF CACHE BOOL "llama.cpp common helpers" FORCE)
  set(LLAMA_BUILD_TESTS OFF CACHE BOOL "llama.cpp tests" FORCE)
  set(LLAMA_BUILD_TOOLS OFF CACHE BOOL "llama.cpp tools" FORCE)
  set(LLAMA_BUILD_EXAMPLES OFF CACHE BOOL "llama.cpp examples" FORCE)
  set(LLAMA_BUILD_SERVER OFF CACHE BOOL "llama.cpp server" FORCE)
  add_subdirectory("${T81_LLAMA_CPP_DIR}" "${CMAKE_BINARY_DIR}/third_party/llama.cpp" EXCLUDE_FROM_ALL)
  message(STATUS "T81_ENABLE_LLAMA_CPP=ON (using ${T81_LLAMA_CPP_DIR})")
endif()

# System ONNX Runtime -- opt-in governed non-DCP adapter. Default remains OFF.
# Do not vendor or FetchContent the library; locate a host install and fail
# configure when the option is ON and headers/libs are missing.
if(T81_ENABLE_ONNX_RUNTIME)
  set(T81_ONNXRUNTIME_ROOT "" CACHE PATH "Prefix of a system ONNX Runtime install")
  set(_t81_ort_hints)
  if(T81_ONNXRUNTIME_ROOT)
    list(APPEND _t81_ort_hints "${T81_ONNXRUNTIME_ROOT}")
  endif()
  if(DEFINED ENV{ONNXRUNTIME_ROOT} AND NOT "$ENV{ONNXRUNTIME_ROOT}" STREQUAL "")
    list(APPEND _t81_ort_hints "$ENV{ONNXRUNTIME_ROOT}")
  endif()

  find_path(T81_ONNXRUNTIME_INCLUDE_DIR
    NAMES onnxruntime_cxx_api.h
    HINTS ${_t81_ort_hints}
    PATH_SUFFIXES include include/onnxruntime include/onnxruntime/core/session)
  find_library(T81_ONNXRUNTIME_LIBRARY
    NAMES onnxruntime
    HINTS ${_t81_ort_hints}
    PATH_SUFFIXES lib lib64)
  if(NOT T81_ONNXRUNTIME_INCLUDE_DIR OR NOT T81_ONNXRUNTIME_LIBRARY)
    find_package(onnxruntime CONFIG QUIET HINTS ${_t81_ort_hints})
  endif()
  if(T81_ONNXRUNTIME_INCLUDE_DIR AND T81_ONNXRUNTIME_LIBRARY)
    get_filename_component(T81_ONNXRUNTIME_LIBRARY_DIR "${T81_ONNXRUNTIME_LIBRARY}" DIRECTORY)
    add_library(t81_onnxruntime UNKNOWN IMPORTED)
    set_target_properties(t81_onnxruntime PROPERTIES
      IMPORTED_LOCATION "${T81_ONNXRUNTIME_LIBRARY}"
      INTERFACE_INCLUDE_DIRECTORIES "${T81_ONNXRUNTIME_INCLUDE_DIR}")
    set(T81_ONNXRUNTIME_TARGET t81_onnxruntime)
    message(STATUS
      "T81_ENABLE_ONNX_RUNTIME=ON (using ${T81_ONNXRUNTIME_LIBRARY})")
  elseif(onnxruntime_FOUND AND TARGET onnxruntime::onnxruntime)
    set(T81_ONNXRUNTIME_TARGET onnxruntime::onnxruntime)
    message(STATUS "T81_ENABLE_ONNX_RUNTIME=ON (CMake package onnxruntime)")
  else()
    message(FATAL_ERROR
      "T81_ENABLE_ONNX_RUNTIME=ON but system ONNX Runtime was not found. "
      "Install ONNX Runtime and set T81_ONNXRUNTIME_ROOT or ONNXRUNTIME_ROOT "
      "to the prefix that contains include/onnxruntime_cxx_api.h and the "
      "onnxruntime library.")
  endif()
endif()

# FTXUI -- TUI frontends (RFC-0033)
if(T81_BUILD_TUI)
  include(FetchContent)
  include("${CMAKE_CURRENT_LIST_DIR}/download_url_with_retry.cmake")

  # Pin the GitHub archive by SHA-256. FetchContent's default download is a
  # single request with no retry; GitHub archive hosts intermittently return 504.
  set(T81_FTXUI_ARCHIVE_SHA256
    "a2991cb222c944aee14397965d9f6b050245da849d8c5da7c72d112de2786b5b")
  set(T81_FTXUI_ARCHIVE_URL
    "https://github.com/ArthurSonzogni/FTXUI/archive/refs/tags/v5.0.0.tar.gz")
  set(T81_FTXUI_ARCHIVE_URL_FALLBACK
    "https://codeload.github.com/ArthurSonzogni/FTXUI/tar.gz/refs/tags/v5.0.0")
  set(T81_FTXUI_ARCHIVE_PATH
    "${CMAKE_BINARY_DIR}/_deps/t81-downloads/ftxui-v5.0.0.tar.gz")

  # Reuse an already populated tree so offline reconfigure does not need the
  # network. FetchContent stores that tree at FETCHCONTENT_BASE_DIR/ftxui-src.
  if(FETCHCONTENT_BASE_DIR)
    set(_t81_ftxui_populated_src "${FETCHCONTENT_BASE_DIR}/ftxui-src")
  else()
    set(_t81_ftxui_populated_src "${CMAKE_BINARY_DIR}/_deps/ftxui-src")
  endif()
  set(_t81_ftxui_reuse_existing OFF)
  if(FETCHCONTENT_SOURCE_DIR_FTXUI OR EXISTS "${_t81_ftxui_populated_src}/CMakeLists.txt")
    set(_t81_ftxui_reuse_existing ON)
  endif()

  if(NOT _t81_ftxui_reuse_existing)
    t81_download_url_with_retry(
      URLS
        "${T81_FTXUI_ARCHIVE_URL}"
        "${T81_FTXUI_ARCHIVE_URL_FALLBACK}"
      DEST "${T81_FTXUI_ARCHIVE_PATH}"
      SHA256 "${T81_FTXUI_ARCHIVE_SHA256}")
    FetchContent_Declare(
      ftxui
      URL "${T81_FTXUI_ARCHIVE_PATH}"
      URL_HASH "SHA256=${T81_FTXUI_ARCHIVE_SHA256}")
  else()
    FetchContent_Declare(
      ftxui
      URL "${T81_FTXUI_ARCHIVE_URL}"
      URL_HASH "SHA256=${T81_FTXUI_ARCHIVE_SHA256}")
  endif()
  set(FTXUI_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
  set(FTXUI_BUILD_DOCS OFF CACHE BOOL "" FORCE)
  set(FTXUI_ENABLE_INSTALL OFF CACHE BOOL "" FORCE)
  FetchContent_MakeAvailable(ftxui)
  message(STATUS "T81_BUILD_TUI=ON (FTXUI v5.0.0)")
endif()
