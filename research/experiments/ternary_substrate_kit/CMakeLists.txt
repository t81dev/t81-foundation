cmake_minimum_required(VERSION 3.16)

add_executable(t81_substrate_kit_runner cpp/substrate_kit_runner.cpp)
target_link_libraries(t81_substrate_kit_runner PRIVATE t81_core)
target_include_directories(t81_substrate_kit_runner PRIVATE ${PROJECT_SOURCE_DIR}/runtime/src)

if(T81_BUILD_TESTS AND Python3_EXECUTABLE)
  set(_kit_tsv ${CMAKE_CURRENT_BINARY_DIR}/corpus.v1.tsv)

  add_test(NAME t81_substrate_kit_tsv_fixture
    COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/oracle.py --tsv-out ${_kit_tsv})
  set_tests_properties(t81_substrate_kit_tsv_fixture PROPERTIES
    FIXTURES_SETUP t81_substrate_kit_tsv)

  add_test(NAME t81_substrate_kit_cpp_test
    COMMAND $<TARGET_FILE:t81_substrate_kit_runner> ${_kit_tsv})
  set_tests_properties(t81_substrate_kit_cpp_test PROPERTIES
    FIXTURES_REQUIRED t81_substrate_kit_tsv
    ENVIRONMENT "T81_AXION_TRAP_STDERR=0"
    TIMEOUT 120)

  add_test(NAME t81_substrate_kit_python_test
    COMMAND ${Python3_EXECUTABLE} ${CMAKE_CURRENT_SOURCE_DIR}/test_substrate_kit.py)
  set_tests_properties(t81_substrate_kit_python_test PROPERTIES
    FIXTURES_REQUIRED t81_substrate_kit_tsv
    ENVIRONMENT "T81_AXION_TRAP_STDERR=0;T81_SUBSTRATE_KIT_RUNNER=$<TARGET_FILE:t81_substrate_kit_runner>;T81_SUBSTRATE_KIT_TSV=${_kit_tsv}"
    TIMEOUT 300)
endif()
