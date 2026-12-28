# Download a URL to a local file with retries, then verify SHA-256.
# CMake FetchContent performs a single download and treats HTTP 5xx as fatal.
# GitHub archive endpoints intermittently return 504; this helper retries those
# transient failures and still fails closed on a persistent error or hash mismatch.
#
# Include this file to get t81_download_url_with_retry(), or invoke it as:
#   cmake -DT81_DOWNLOAD_URL=... -DT81_DOWNLOAD_DEST=... -DT81_DOWNLOAD_SHA256=... \
#         [-DT81_DOWNLOAD_URL_FALLBACK=...] [-DT81_DOWNLOAD_ATTEMPTS=5] \
#         [-DT81_DOWNLOAD_DELAY_SECONDS=5] [-DT81_DOWNLOAD_TIMEOUT=60] \
#         [-DT81_DOWNLOAD_INACTIVITY_TIMEOUT=30] \
#         -P cmake/download_url_with_retry.cmake

include_guard(GLOBAL)

function(t81_download_url_with_retry)
  cmake_parse_arguments(DL ""
    "DEST;SHA256;ATTEMPTS;DELAY_SECONDS;TIMEOUT;INACTIVITY_TIMEOUT"
    "URLS"
    ${ARGN})

  if(NOT DL_DEST OR NOT DL_SHA256 OR NOT DL_URLS)
    message(FATAL_ERROR
      "t81_download_url_with_retry requires URLS, DEST, and SHA256")
  endif()
  string(LENGTH "${DL_SHA256}" _t81_sha_len)
  if(NOT _t81_sha_len EQUAL 64 OR NOT DL_SHA256 MATCHES "^[0-9A-Fa-f]+$")
    message(FATAL_ERROR
      "t81_download_url_with_retry SHA256 must be a 64-character hex digest")
  endif()
  string(TOLOWER "${DL_SHA256}" DL_SHA256)

  if(NOT DL_ATTEMPTS)
    set(DL_ATTEMPTS 5)
  endif()
  if(NOT DEFINED DL_DELAY_SECONDS OR DL_DELAY_SECONDS STREQUAL "")
    set(DL_DELAY_SECONDS 5)
  endif()
  if(NOT DL_TIMEOUT)
    set(DL_TIMEOUT 60)
  endif()
  if(NOT DL_INACTIVITY_TIMEOUT)
    set(DL_INACTIVITY_TIMEOUT 30)
  endif()

  get_filename_component(_t81_dest_dir "${DL_DEST}" DIRECTORY)
  if(_t81_dest_dir)
    file(MAKE_DIRECTORY "${_t81_dest_dir}")
  endif()

  if(EXISTS "${DL_DEST}")
    file(SHA256 "${DL_DEST}" _t81_existing_sha)
    string(TOLOWER "${_t81_existing_sha}" _t81_existing_sha)
    if(_t81_existing_sha STREQUAL DL_SHA256)
      message(STATUS "Using cached download ${DL_DEST}")
      return()
    endif()
    message(STATUS
      "Cached download ${DL_DEST} failed SHA-256 verification; fetching again")
    file(REMOVE "${DL_DEST}")
  endif()

  set(_t81_last_error "no download attempted")
  foreach(_t81_attempt RANGE 1 ${DL_ATTEMPTS})
    foreach(_t81_url IN LISTS DL_URLS)
      message(STATUS
        "Downloading ${_t81_url} (attempt ${_t81_attempt}/${DL_ATTEMPTS})")
      file(DOWNLOAD
        "${_t81_url}"
        "${DL_DEST}"
        STATUS _t81_status
        TIMEOUT ${DL_TIMEOUT}
        INACTIVITY_TIMEOUT ${DL_INACTIVITY_TIMEOUT}
        TLS_VERIFY ON
        SHOW_PROGRESS)
      list(GET _t81_status 0 _t81_code)
      list(GET _t81_status 1 _t81_message)
      if(_t81_code EQUAL 0 AND EXISTS "${DL_DEST}")
        file(SHA256 "${DL_DEST}" _t81_got_sha)
        string(TOLOWER "${_t81_got_sha}" _t81_got_sha)
        if(_t81_got_sha STREQUAL DL_SHA256)
          message(STATUS "Downloaded ${DL_DEST}")
          return()
        endif()
        set(_t81_last_error
          "SHA-256 mismatch for ${_t81_url}: got ${_t81_got_sha}, expected ${DL_SHA256}")
      else()
        set(_t81_last_error
          "download of ${_t81_url} failed: ${_t81_message} (status ${_t81_code})")
      endif()
      file(REMOVE "${DL_DEST}")
      message(STATUS "${_t81_last_error}")
    endforeach()

    if(_t81_attempt LESS DL_ATTEMPTS AND DL_DELAY_SECONDS GREATER 0)
      math(EXPR _t81_sleep "${_t81_attempt} * ${DL_DELAY_SECONDS}")
      message(STATUS
        "Retrying download in ${_t81_sleep}s after transient failure")
      execute_process(COMMAND "${CMAKE_COMMAND}" -E sleep "${_t81_sleep}")
    endif()
  endforeach()

  message(FATAL_ERROR
    "Failed to download ${DL_DEST} after ${DL_ATTEMPTS} attempts: ${_t81_last_error}")
endfunction()

if(CMAKE_SCRIPT_MODE_FILE)
  if(NOT T81_DOWNLOAD_URL OR NOT T81_DOWNLOAD_DEST OR NOT T81_DOWNLOAD_SHA256)
    message(FATAL_ERROR
      "cmake -P download_url_with_retry.cmake requires "
      "T81_DOWNLOAD_URL, T81_DOWNLOAD_DEST, and T81_DOWNLOAD_SHA256")
  endif()
  set(_t81_script_urls "${T81_DOWNLOAD_URL}")
  if(T81_DOWNLOAD_URL_FALLBACK)
    list(APPEND _t81_script_urls "${T81_DOWNLOAD_URL_FALLBACK}")
  endif()
  t81_download_url_with_retry(
    URLS ${_t81_script_urls}
    DEST "${T81_DOWNLOAD_DEST}"
    SHA256 "${T81_DOWNLOAD_SHA256}"
    ATTEMPTS "${T81_DOWNLOAD_ATTEMPTS}"
    DELAY_SECONDS "${T81_DOWNLOAD_DELAY_SECONDS}"
    TIMEOUT "${T81_DOWNLOAD_TIMEOUT}"
    INACTIVITY_TIMEOUT "${T81_DOWNLOAD_INACTIVITY_TIMEOUT}")
endif()
