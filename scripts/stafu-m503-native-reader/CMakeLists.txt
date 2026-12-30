cmake_minimum_required(VERSION 3.24)

# Can also be configured by itself with no SDL, ImGui, zlib or engine inputs.
if(CMAKE_CURRENT_SOURCE_DIR STREQUAL CMAKE_SOURCE_DIR)
    project(stafu_synthetic_reader LANGUAGES CXX)
    include(CTest)
    if(NOT BUILD_TESTING)
        return()
    endif()
endif()

add_executable(reluva_stafu_synthetic_reader_tests native_test.cpp)
add_executable(reluva_stafu_synthetic_contract_tests contract_test.cpp)
foreach(target IN ITEMS reluva_stafu_synthetic_reader_tests reluva_stafu_synthetic_contract_tests)
    set_target_properties(${target} PROPERTIES
        CXX_STANDARD 17
        CXX_STANDARD_REQUIRED YES
        CXX_EXTENSIONS NO)
    if(MSVC)
        target_compile_options(${target} PRIVATE /W4 /permissive-)
    else()
        target_compile_options(${target} PRIVATE
            -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion)
    endif()
endforeach()

add_test(NAME stafu_synthetic_reader_native
    COMMAND reluva_stafu_synthetic_reader_tests --selftest)
set_tests_properties(stafu_synthetic_reader_native PROPERTIES
    LABELS "stafu;synthetic" TIMEOUT 30)
add_test(NAME stafu_synthetic_parser_contract
    COMMAND reluva_stafu_synthetic_contract_tests)
set_tests_properties(stafu_synthetic_parser_contract PROPERTIES
    LABELS "stafu;synthetic" TIMEOUT 30)

# AUTO preserves ordinary builds without Python. CI selects ON so an
# unavailable interpreter cannot silently omit the differential test.
set(RELUVA_STAFU_SYNTHETIC_DIFFERENTIAL "AUTO" CACHE STRING
    "Synthetic cross-language test: AUTO, ON (required Python), or OFF")
set_property(CACHE RELUVA_STAFU_SYNTHETIC_DIFFERENTIAL PROPERTY STRINGS AUTO ON OFF)
if(NOT RELUVA_STAFU_SYNTHETIC_DIFFERENTIAL MATCHES "^(AUTO|ON|OFF)$")
    message(FATAL_ERROR "RELUVA_STAFU_SYNTHETIC_DIFFERENTIAL must be AUTO, ON, or OFF")
endif()
if(NOT RELUVA_STAFU_SYNTHETIC_DIFFERENTIAL STREQUAL "OFF")
    if(RELUVA_STAFU_SYNTHETIC_DIFFERENTIAL STREQUAL "ON")
        find_package(Python3 3.9 REQUIRED COMPONENTS Interpreter)
    else()
        find_package(Python3 3.9 QUIET COMPONENTS Interpreter)
    endif()
    if(Python3_Interpreter_FOUND)
        add_test(NAME stafu_synthetic_reader_differential
            COMMAND "${Python3_EXECUTABLE}"
                "${CMAKE_CURRENT_SOURCE_DIR}/../stafu-m503-native-reader-validation.py"
                --exe "$<TARGET_FILE:reluva_stafu_synthetic_reader_tests>")
        set_tests_properties(stafu_synthetic_reader_differential PROPERTIES
            LABELS "stafu;synthetic" TIMEOUT 180
            ENVIRONMENT "PYTHONDONTWRITEBYTECODE=1")
    else()
        message(STATUS "STAFU synthetic differential test omitted: Python 3.9+ not found (AUTO)")
    endif()
endif()
