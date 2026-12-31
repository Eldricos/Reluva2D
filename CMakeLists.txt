cmake_minimum_required(VERSION 3.24)
option(RELUVA_COMMON_ONLY "Build only the dependency-free common library and optional tests" OFF)
option(RELUVA_HOST_ONLY "Build only common and headless host dispatch with optional tests" OFF)
if(RELUVA_COMMON_ONLY AND RELUVA_HOST_ONLY)
    message(FATAL_ERROR "Choose either RELUVA_COMMON_ONLY or RELUVA_HOST_ONLY, not both")
endif()
if(RELUVA_COMMON_ONLY OR RELUVA_HOST_ONLY)
    project(reluva VERSION 0.1.0 LANGUAGES CXX)
else()
    project(reluva VERSION 0.1.0 LANGUAGES C CXX)
endif()

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

option(RELUVA_USE_SYSTEM_SDL "Use an installed SDL3 instead of building it" OFF)
option(RELUVA_BUILD_TESTS "Build unit tests" ON)
option(RELUVA_WINDOWS_DEV_PACKAGE "Enable the x64 MSVC Release development package" OFF)
if(RELUVA_WINDOWS_DEV_PACKAGE)
    if(NOT WIN32 OR NOT MSVC OR NOT CMAKE_SIZEOF_VOID_P EQUAL 8 OR
       RELUVA_COMMON_ONLY OR RELUVA_HOST_ONLY OR RELUVA_USE_SYSTEM_SDL OR NOT RELUVA_BUILD_TESTS)
        message(FATAL_ERROR "Development packaging requires a full x64 MSVC build with bundled SDL and tests")
    endif()
    # Keep Debug's ordinary /MDd baseline, use /MT for Release packaging.
    # CMake 3.24 sets CMP0091 NEW before project() and target creation.
    set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:DebugDLL>")
endif()

# --- Warnings -----------------------------------------------------------------
add_library(reluva_warnings INTERFACE)
if(MSVC)
    target_compile_options(reluva_warnings INTERFACE /W4 /permissive-)
else()
    target_compile_options(reluva_warnings INTERFACE -Wall -Wextra -Wpedantic)
endif()

# --- common: platform-independent core, no SDL allowed here -------------------
add_library(reluva_common STATIC
    src/common/config.cpp
    src/common/fs.cpp
    src/common/md5.cpp
    src/common/detection.cpp
    src/common/text.cpp)
target_include_directories(reluva_common PUBLIC src)
target_link_libraries(reluva_common PRIVATE reluva_warnings)

# Register the same common test in either mode, at the root build directory.
if(RELUVA_BUILD_TESTS)
    enable_testing()
    add_executable(reluva_tests tests/test_common.cpp)
    target_link_libraries(reluva_tests PRIVATE reluva_common reluva_warnings)
    add_test(NAME common COMMAND reluva_tests)
endif()

# Stop before any external dependency discovery or engine/backend targets.
if(RELUVA_COMMON_ONLY)
    return()
endif()

# --- host: dependency-free dispatch using only engine interfaces ----------------
add_library(reluva_host STATIC
    src/host/launch_dispatch.cpp
    src/host/launch_options.cpp
    src/host/folder_dialog.cpp)
find_package(Threads REQUIRED)
target_link_libraries(reluva_host PRIVATE Threads::Threads)
target_link_libraries(reluva_host PUBLIC reluva_common PRIVATE reluva_warnings)
if(RELUVA_BUILD_TESTS)
    add_executable(reluva_host_tests tests/test_host_dispatch.cpp)
    target_link_libraries(reluva_host_tests PRIVATE reluva_host reluva_warnings Threads::Threads)
    add_test(NAME host_dispatch COMMAND reluva_host_tests)
    set_tests_properties(host_dispatch PROPERTIES TIMEOUT 30)
endif()

if(RELUVA_HOST_ONLY)
    return()
endif()

include(FetchContent)

# --- SDL3 -------------------------------------------------------------------
if(RELUVA_USE_SYSTEM_SDL)
    find_package(SDL3 REQUIRED CONFIG)
else()
    set(SDL_SHARED OFF CACHE BOOL "" FORCE)
    set(SDL_STATIC ON CACHE BOOL "" FORCE)
    set(SDL_TEST_LIBRARY OFF CACHE BOOL "" FORCE)
    FetchContent_Declare(SDL3
        GIT_REPOSITORY https://github.com/libsdl-org/SDL.git
        GIT_TAG release-3.4.14
        GIT_SHALLOW TRUE)
    FetchContent_MakeAvailable(SDL3)
endif()

# --- Dear ImGui (no CMake support upstream, so build it here) -----------------
FetchContent_Declare(imgui
    GIT_REPOSITORY https://github.com/ocornut/imgui.git
    GIT_TAG v1.92.9b
    GIT_SHALLOW TRUE)
FetchContent_MakeAvailable(imgui)

add_library(imgui STATIC
    ${imgui_SOURCE_DIR}/imgui.cpp
    ${imgui_SOURCE_DIR}/imgui_draw.cpp
    ${imgui_SOURCE_DIR}/imgui_tables.cpp
    ${imgui_SOURCE_DIR}/imgui_widgets.cpp
    ${imgui_SOURCE_DIR}/imgui_demo.cpp
    ${imgui_SOURCE_DIR}/backends/imgui_impl_sdl3.cpp
    ${imgui_SOURCE_DIR}/backends/imgui_impl_sdlrenderer3.cpp)
target_include_directories(imgui PUBLIC ${imgui_SOURCE_DIR} ${imgui_SOURCE_DIR}/backends)
target_link_libraries(imgui PUBLIC SDL3::SDL3)

# --- generic managed directory import ------------------------------------------
add_library(reluva_managed_import STATIC src/tools/managed_import_stage.cpp)
target_include_directories(reluva_managed_import PUBLIC src)
target_link_libraries(reluva_managed_import PRIVATE reluva_warnings)

# --- engines: talk only to common/ --------------------------------------------
add_library(reluva_engines STATIC
    src/engines/registry.cpp
    src/engines/testbed/testbed.cpp
    src/engines/newworlds/newworlds.cpp
    src/engines/newworlds/cat_archive.cpp
    src/engines/newworlds/string_table.cpp
    src/engines/newworlds/texture.cpp
    src/engines/newworlds/geo.cpp
    src/engines/newworlds/gmf.cpp
    src/engines/newworlds/model_textures.cpp
    src/engines/newworlds/map_viewer.cpp
    src/engines/newworlds/model_viewer.cpp
    src/engines/newworlds/texture_viewer.cpp
    src/engines/stafu/stafu.cpp
    src/engines/stafu/source_inventory.cpp
    src/engines/stafu/source_detection.cpp
    src/engines/stafu/source_session.cpp
    src/engines/stafu/zip_archive.cpp
    src/engines/stafu/resource_manager.cpp
    src/engines/stafu/computer_database_index.cpp
    src/engines/stafu/computer_string_index.cpp
    src/engines/stafu/computer_hierarchy_candidate.cpp
    src/engines/stafu/computer_navigation_index.cpp)
target_link_libraries(reluva_engines PUBLIC reluva_common PRIVATE reluva_warnings)

# --- executable: SDL3 backend + ImGui launcher --------------------------------
add_executable(reluva
    src/main.cpp
    src/backends/sdl3/sdl_system.cpp
    src/launcher/launcher.cpp
    src/launcher/stafu_runtime_ui.cpp
    src/tools/stafu_install_extract.cpp
    src/tools/stafu_install_validate.cpp
    src/tools/stafu_install_stage.cpp
    src/tools/stafu_install_from_cd.cpp)
target_link_libraries(reluva PRIVATE reluva_host reluva_engines imgui SDL3::SDL3 reluva_warnings reluva_managed_import)

# Real SDL integration on the existing full-build lane, with forced dummy
# video/audio and software rendering in the test itself. No game data needed.
if(RELUVA_BUILD_TESTS)
    add_executable(reluva_sdl_smoke
        tests/test_sdl_smoke.cpp
        src/backends/sdl3/sdl_system.cpp
        src/engines/testbed/testbed.cpp)
    target_link_libraries(reluva_sdl_smoke PRIVATE reluva_host SDL3::SDL3 reluva_warnings)
    add_test(NAME sdl_backend_smoke COMMAND reluva_sdl_smoke)
    set_tests_properties(sdl_backend_smoke PROPERTIES TIMEOUT 30)
endif()

# --- developer tools -----------------------------------------------------------
add_executable(reluva-tool
    src/tools/reluva_tool.cpp
    src/tools/stafu_archive_probe.cpp
    src/tools/stafu_archive_directory.cpp
    src/tools/stafu_archive_reader.cpp
    src/tools/stafu_resource_tool.cpp
    src/tools/stafu_resource_inspect.cpp
    src/tools/stafu_offset_inspect.cpp
    src/tools/stafu_range_inspect.cpp
    src/tools/stafu_reference_inspect.cpp
    src/tools/stafu_index_inspect.cpp
    src/tools/stafu_computer_index.cpp
    src/tools/stafu_computer_record_inspect.cpp
    src/tools/stafu_computer_string_inspect.cpp
    src/tools/stafu_computer_header_compare.cpp
    src/tools/stafu_computer_article_scan.cpp
    src/tools/stafu_computer_reference_layout.cpp
    src/tools/stafu_computer_byte_patterns.cpp
    src/tools/stafu_computer_region_compare.cpp
    src/tools/stafu_computer_run_boundaries.cpp
    src/tools/stafu_computer_run_references.cpp
    src/tools/stafu_computer_primary_correlation.cpp
    src/tools/stafu_computer_source_displacement.cpp
    src/tools/stafu_computer_layout_validate.cpp
    src/tools/stafu_computer_group_surroundings.cpp
    src/tools/stafu_computer_field_layout.cpp
    src/tools/stafu_computer_triple_targets.cpp
    src/tools/stafu_computer_string_lengths.cpp
    src/tools/stafu_computer_gap_lengths.cpp
    src/tools/stafu_computer_global_layout.cpp
    src/tools/stafu_computer_source_ordering.cpp
    src/tools/stafu_computer_offset_base.cpp
    src/tools/stafu_computer_strings.cpp
    src/tools/stafu_computer_rejected_fields.cpp
    src/tools/stafu_computer_text_headers.cpp
    src/tools/stafu_computer_hierarchy.cpp
    src/tools/stafu_computer_boundaries.cpp
    src/tools/stafu_computer_structure.cpp
    src/tools/stafu_computer_navigation.cpp
    src/tools/stafu_computer_content_audit.cpp
    src/tools/stafu_spr_structure.cpp
    src/tools/stafu_spr_payload_diff.cpp
    src/tools/stafu_spr_payload_catalog.cpp
    src/tools/stafu_spr_resolved_inspect.cpp
    src/tools/stafu_spr_offset_targets.cpp
    src/tools/stafu_spr_repeated_spacing.cpp
    src/tools/stafu_spr_bit_period.cpp
    src/tools/stafu_spr_period_compare.cpp
    src/tools/stafu_spr_boundary_correspondence.cpp
    src/tools/stafu_spr_displacement_segments.cpp
    src/tools/stafu_spr_interior_verify.cpp
    src/tools/stafu_spr_maximal_spans.cpp
    src/tools/stafu_spr_span_gaps.cpp
    src/tools/stafu_spr_gap_content.cpp
    src/tools/stafu_spr_local_differences.cpp
    src/tools/stafu_spr_run_boundaries.cpp
    src/tools/stafu_spr_sparse_bits.cpp
    src/tools/stafu_spr_substitution_context.cpp
    src/tools/stafu_spr_gap_classification.cpp
    src/tools/stafu_spr_boundary_transitions.cpp
    src/tools/stafu_spr_cross_gap.cpp
    src/tools/stafu_spr_run_flanks.cpp
    src/tools/stafu_spr_boundary_signatures.cpp
    src/tools/stafu_spr_boundary_crossing.cpp
    src/tools/stafu_spr_displacement_transitions.cpp
    src/tools/stafu_spr_transition_intervals.cpp
    src/tools/stafu_spr_local_alignment.cpp
    src/tools/stafu_spr_alignment_stability.cpp
    src/tools/stafu_spr_stable_anchors.cpp
    src/tools/stafu_spr_boundary_refinement.cpp
    src/tools/stafu_spr_short_match_significance.cpp
    src/tools/stafu_spr_constrained_correspondence.cpp
    src/tools/stafu_spr_segment_bit_analysis.cpp
    src/tools/stafu_spr_edit_path_enumeration.cpp
    src/tools/stafu_spr_anchor_sensitivity.cpp
    src/tools/stafu_spr_gap_cost_sensitivity.cpp
    src/tools/stafu_spr_anchor_context.cpp
    src/tools/stafu_spr_cross_interval_context.cpp
    src/tools/stafu_spr_alternative_chain_inspection.cpp
    src/tools/stafu_spr_payload_structural_survey.cpp
    src/tools/stafu_spr_direct_payload_prefix_classification.cpp
    src/tools/stafu_spr_record2_common_prefix_structure.cpp
    src/tools/stafu_spr_record2_shared_region_mapping.cpp
    src/tools/stafu_spr_record2_shifted_region_correspondence.cpp
    src/tools/stafu_spr_record2_shifted_match_boundary_analysis.cpp
    src/tools/stafu_spr_record2_unmatched_interval_bit_analysis.cpp
    src/tools/stafu_spr_record2_bit_match_uniqueness_alignment.cpp
    src/tools/stafu_spr_record2_bit_chain_transition_analysis.cpp
    src/tools/stafu_spr_record2_bit_chain_local_realignment.cpp
    src/tools/stafu_spr_record2_global_bit_chain_optimization.cpp
    src/tools/stafu_spr_record2_anchor_preserving_global_chain.cpp
    src/tools/stafu_spr_record2_anchor_conflict_interval_analysis.cpp
    src/tools/stafu_spr_record2_competing_alignment_validation.cpp
    src/tools/stafu_spr_record2_anchor_reliability_scoring.cpp
    src/tools/stafu_spr_record2_weighted_global_chain.cpp
    src/tools/stafu_spr_record2_chain_sensitivity.cpp
    src/tools/stafu_spr_record2_pool_robustness.cpp
    src/tools/stafu_spr_record2_chain_dependencies.cpp
    src/tools/stafu_spr_span_reconcile.cpp
    src/tools/stafu_bridge_inventory.cpp
    src/tools/stafu_computer_browse.cpp
    src/tools/stafu_install_analyze.cpp
    src/tools/stafu_install_manifest.cpp
    src/tools/stafu_install_extract.cpp
    src/tools/stafu_install_validate.cpp
    src/tools/stafu_install_stage.cpp
    src/tools/stafu_install_from_cd.cpp)
# ZIP method 8 requires raw DEFLATE support. Prefer an installed zlib;
# otherwise fetch a pinned upstream release for reproducible Windows builds.
if(NOT RELUVA_WINDOWS_DEV_PACKAGE)
    find_package(ZLIB QUIET)
endif()
if(RELUVA_WINDOWS_DEV_PACKAGE OR NOT ZLIB_FOUND)
    set(ZLIB_BUILD_EXAMPLES OFF CACHE BOOL "" FORCE)
    FetchContent_Declare(stafu_zlib
        GIT_REPOSITORY https://github.com/madler/zlib.git
        GIT_TAG v1.3.1
        GIT_SHALLOW TRUE)
    FetchContent_MakeAvailable(stafu_zlib)
    add_library(ZLIB::ZLIB ALIAS zlibstatic)
endif()
target_link_libraries(reluva_engines PUBLIC ZLIB::ZLIB)
target_link_libraries(reluva-tool PRIVATE reluva_engines reluva_warnings reluva_managed_import)

if(RELUVA_WINDOWS_DEV_PACKAGE)
    find_package(Python3 REQUIRED COMPONENTS Interpreter)
    add_custom_target(reluva_windows_dev_package
        COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/scripts/windows_dev_package.py"
            --config "$<CONFIG>"
            --reluva "$<TARGET_FILE:reluva>"
            --tool "$<TARGET_FILE:reluva-tool>"
            --smoke "$<TARGET_FILE:reluva_sdl_smoke>"
            --source-root "${CMAKE_CURRENT_SOURCE_DIR}"
            --sdl-source "${sdl3_SOURCE_DIR}"
            --imgui-source "${imgui_SOURCE_DIR}"
            --zlib-source "${stafu_zlib_SOURCE_DIR}"
            --output "${CMAKE_CURRENT_BINARY_DIR}/packages/$<CONFIG>/reluva-windows-x64-dev.zip"
        DEPENDS reluva reluva-tool reluva_sdl_smoke
        VERBATIM
        COMMENT "Build and verify the allowlisted Windows development package")
endif()


add_executable(reluva-stafu-inventory src/tools/stafu_inventory_tool.cpp)
target_link_libraries(reluva-stafu-inventory PRIVATE reluva_engines reluva_warnings)

add_executable(reluva-stafu-spr-browser src/tools/stafu_spr_browser.cpp)
add_executable(reluva-stafu-spr-suffix src/tools/stafu_spr_suffix.cpp)
add_executable(reluva-stafu-spr-relations src/tools/stafu_spr_relations.cpp)
add_executable(reluva-stafu-spr-triples src/tools/stafu_spr_triples.cpp)
add_executable(reluva-stafu-spr-sequence src/tools/stafu_spr_sequence.cpp)
add_executable(reluva-stafu-spr-segments src/tools/stafu_spr_segments.cpp)
add_executable(reluva-stafu-spr-structure-pairs src/tools/stafu_spr_structure_pairs.cpp)
add_executable(reluva-stafu-spr-changes src/tools/stafu_spr_changes.cpp)
add_executable(reluva-stafu-spr-headers src/tools/stafu_spr_headers.cpp)
add_executable(reluva-stafu-spr-short-bodies src/tools/stafu_spr_short_bodies.cpp)
add_executable(reluva-stafu-spr-offsets src/tools/stafu_spr_offsets.cpp)
add_executable(reluva-stafu-spr-translations src/tools/stafu_spr_translations.cpp)
add_executable(reluva-stafu-spr-event-structure src/tools/stafu_spr_event_structure.cpp)
add_executable(reluva-stafu-spr-event-bytes src/tools/stafu_spr_event_bytes.cpp)
add_executable(reluva-stafu-spr-dnar src/tools/stafu_spr_dnar.cpp)
add_executable(reluva-stafu-spr-dnar-survey src/tools/stafu_spr_dnar_survey.cpp)
add_executable(reluva-stafu-spr-dnar-relations src/tools/stafu_spr_dnar_relations.cpp)
add_executable(reluva-stafu-spr-dnar-normalized src/tools/stafu_spr_dnar_normalized.cpp)
add_executable(reluva-stafu-spr-dnar-packed src/tools/stafu_spr_dnar_packed.cpp)
add_executable(reluva-stafu-bridge-img src/tools/stafu_bridge_img.cpp)
add_executable(reluva-stafu-bridge-gif src/tools/stafu_bridge_gif.cpp)
add_executable(reluva-stafu-bridge-lzw src/tools/stafu_bridge_lzw.cpp)
add_executable(reluva-stafu-bridge-rgba src/tools/stafu_bridge_rgba.cpp)
add_executable(reluva-stafu-rm-survey src/tools/stafu_rm_survey.cpp)
add_executable(reluva-stafu-rm-layout src/tools/stafu_rm_layout.cpp)
add_executable(reluva-stafu-rm-palette-windows src/tools/stafu_rm_palette_windows.cpp)
target_link_libraries(reluva-stafu-rm-palette-windows PRIVATE reluva_engines reluva_warnings)
add_executable(reluva-stafu-rm-palette-coverage src/tools/stafu_rm_palette_coverage.cpp)
target_link_libraries(reluva-stafu-rm-palette-coverage PRIVATE reluva_engines reluva_warnings)
add_executable(reluva-stafu-rm-palette-discovery src/tools/stafu_rm_palette_discovery.cpp)
target_link_libraries(reluva-stafu-rm-palette-discovery PRIVATE reluva_engines reluva_warnings)
add_executable(reluva-stafu-rm-seam src/tools/stafu_rm_seam.cpp)
target_link_libraries(reluva-stafu-rm-seam PRIVATE reluva_engines reluva_warnings)
add_executable(reluva-stafu-rm-offset src/tools/stafu_rm_offset.cpp)
target_link_libraries(reluva-stafu-rm-offset PRIVATE reluva_engines reluva_warnings)
add_executable(reluva-stafu-rm-boundary src/tools/stafu_rm_boundary.cpp)
target_link_libraries(reluva-stafu-rm-boundary PRIVATE reluva_engines reluva_warnings)
add_executable(reluva-stafu-rm-trailer-index src/tools/stafu_rm_trailer_index.cpp)
target_link_libraries(reluva-stafu-rm-trailer-index PRIVATE reluva_engines reluva_warnings)
add_executable(reluva-stafu-rm-encoding src/tools/stafu_rm_encoding.cpp)
target_link_libraries(reluva-stafu-rm-encoding PRIVATE reluva_engines reluva_warnings)
add_executable(reluva-stafu-gif-palette-compare src/tools/stafu_gif_palette_compare.cpp)
target_link_libraries(reluva-stafu-gif-palette-compare PRIVATE reluva_engines reluva_warnings)
add_executable(reluva-stafu-color-img src/tools/stafu_color_img.cpp)
target_link_libraries(reluva-stafu-color-img PRIVATE reluva_engines reluva_warnings)
add_executable(reluva-stafu-rm-palette-check src/tools/stafu_rm_palette_check.cpp)
target_link_libraries(reluva-stafu-rm-palette-check PRIVATE reluva_engines reluva_warnings)
add_executable(reluva-stafu-standard-pal src/tools/stafu_standard_pal.cpp)
target_link_libraries(reluva-stafu-standard-pal PRIVATE reluva_engines reluva_warnings)
add_executable(reluva-stafu-palette-survey src/tools/stafu_palette_survey.cpp)
target_link_libraries(reluva-stafu-palette-survey PRIVATE reluva_engines reluva_warnings)
add_executable(reluva-stafu-palette-scan src/tools/stafu_palette_scan.cpp)
target_link_libraries(reluva-stafu-palette-scan PRIVATE reluva_engines reluva_warnings)
add_executable(reluva-stafu-rm-raster src/tools/stafu_rm_raster.cpp)
target_link_libraries(reluva-stafu-rm-raster PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-rm-layout PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-rm-survey PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-bridge-rgba PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-bridge-lzw PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-bridge-gif PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-bridge-img PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-dnar-packed PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-dnar-normalized PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-dnar-relations PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-dnar-survey PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-dnar PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-event-bytes PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-event-structure PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-translations PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-offsets PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-short-bodies PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-headers PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-changes PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-structure-pairs PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-segments PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-sequence PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-triples PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-relations PRIVATE reluva_engines reluva_warnings)
add_executable(reluva-stafu-spr-run-experiment src/tools/stafu_spr_run_experiment.cpp)
target_link_libraries(reluva-stafu-spr-run-experiment PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-suffix PRIVATE reluva_engines reluva_warnings)
target_link_libraries(reluva-stafu-spr-browser PRIVATE reluva_engines reluva_warnings)

add_executable(reluva-stafu-detect src/tools/stafu_detect_tool.cpp)
target_link_libraries(reluva-stafu-detect PRIVATE reluva_engines reluva_warnings)

# --- tests ----------------------------------------------------------------------
if(RELUVA_BUILD_TESTS)
    add_executable(reluva_newworlds_tests tests/test_newworlds_cat.cpp)
    target_link_libraries(reluva_newworlds_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME newworlds_cat COMMAND reluva_newworlds_tests)

    add_executable(reluva_stafu_inventory_tests tests/test_stafu_inventory.cpp)
    target_link_libraries(reluva_stafu_inventory_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_inventory COMMAND reluva_stafu_inventory_tests)

    add_executable(reluva_stafu_detection_tests tests/test_stafu_detection.cpp)
    target_link_libraries(reluva_stafu_detection_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_detection COMMAND reluva_stafu_detection_tests)

    # M509: exercise the actual diagnostic executable with authored markers.
    find_package(Python3 QUIET COMPONENTS Interpreter)
    if(Python3_Interpreter_FOUND)
        add_test(NAME stafu_detection_smoke
            COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/scripts/stafu-detection-smoke.py"
                    "$<TARGET_FILE:reluva-stafu-detect>")
        set_tests_properties(stafu_detection_smoke PROPERTIES LABELS "stafu;diagnostic" TIMEOUT 30)
    endif()

    add_executable(reluva_stafu_zip_tests tests/test_stafu_zip.cpp)
    target_link_libraries(reluva_stafu_zip_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_zip COMMAND reluva_stafu_zip_tests)

    add_executable(reluva_stafu_resource_tests tests/test_stafu_resources.cpp)
    target_link_libraries(reluva_stafu_resource_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_resources COMMAND reluva_stafu_resource_tests)

    add_executable(reluva_stafu_source_session_tests tests/test_stafu_source_session.cpp)
    target_link_libraries(reluva_stafu_source_session_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_source_session COMMAND reluva_stafu_source_session_tests)

    add_executable(reluva_stafu_computer_index_tests tests/test_stafu_computer_index.cpp)
    target_link_libraries(reluva_stafu_computer_index_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_computer_index COMMAND reluva_stafu_computer_index_tests)

    add_executable(reluva_stafu_computer_strings_tests tests/test_stafu_computer_strings.cpp)
    target_link_libraries(reluva_stafu_computer_strings_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_computer_strings COMMAND reluva_stafu_computer_strings_tests)

    add_executable(reluva_stafu_computer_hierarchy_tests tests/test_stafu_computer_hierarchy.cpp)
    target_link_libraries(reluva_stafu_computer_hierarchy_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_computer_hierarchy COMMAND reluva_stafu_computer_hierarchy_tests)

    add_executable(reluva_stafu_computer_navigation_tests tests/test_stafu_computer_navigation.cpp)
    target_link_libraries(reluva_stafu_computer_navigation_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_computer_navigation COMMAND reluva_stafu_computer_navigation_tests)

    add_executable(reluva_stafu_spr_candidate_tests tests/test_stafu_spr_candidate.cpp)
    target_link_libraries(reluva_stafu_spr_candidate_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_candidate COMMAND reluva_stafu_spr_candidate_tests)

    add_executable(reluva_stafu_spr_container_tests tests/test_stafu_spr_container.cpp)
    target_link_libraries(reluva_stafu_spr_container_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_container COMMAND reluva_stafu_spr_container_tests)

    add_executable(reluva_stafu_spr_image_reference_resolver_tests tests/test_stafu_spr_image_reference_resolver.cpp)
    target_link_libraries(reluva_stafu_spr_image_reference_resolver_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_image_reference_resolver COMMAND reluva_stafu_spr_image_reference_resolver_tests)

    add_executable(reluva_stafu_spr_sequence_index_tests tests/test_stafu_spr_sequence_index.cpp)
    target_link_libraries(reluva_stafu_spr_sequence_index_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_sequence_index COMMAND reluva_stafu_spr_sequence_index_tests)

    add_executable(reluva_stafu_rm_palette_windows_tests tests/test_stafu_rm_palette_windows.cpp)
    target_link_libraries(reluva_stafu_rm_palette_windows_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_palette_windows COMMAND reluva_stafu_rm_palette_windows_tests)

    add_executable(reluva_stafu_rm_palette_coverage_tests tests/test_stafu_rm_palette_coverage.cpp)
    target_link_libraries(reluva_stafu_rm_palette_coverage_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_palette_coverage COMMAND reluva_stafu_rm_palette_coverage_tests)

    add_executable(reluva_stafu_rm_palette_discovery_tests tests/test_stafu_rm_palette_discovery.cpp)
    target_link_libraries(reluva_stafu_rm_palette_discovery_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_palette_discovery COMMAND reluva_stafu_rm_palette_discovery_tests)

    add_executable(reluva_stafu_rm_working_geometry_tests tests/test_stafu_rm_working_geometry.cpp)
    target_link_libraries(reluva_stafu_rm_working_geometry_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_working_geometry COMMAND reluva_stafu_rm_working_geometry_tests)

    add_executable(reluva_stafu_rm_section_assembly_tests tests/test_stafu_rm_section_assembly.cpp)
    target_link_libraries(reluva_stafu_rm_section_assembly_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_section_assembly COMMAND reluva_stafu_rm_section_assembly_tests)

    add_executable(reluva_stafu_rm_seam_probe_tests tests/test_stafu_rm_seam_probe.cpp)
    target_link_libraries(reluva_stafu_rm_seam_probe_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_seam_probe COMMAND reluva_stafu_rm_seam_probe_tests)

    add_executable(reluva_stafu_rm_offset_probe_tests tests/test_stafu_rm_offset_probe.cpp)
    target_link_libraries(reluva_stafu_rm_offset_probe_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_offset_probe COMMAND reluva_stafu_rm_offset_probe_tests)

    add_executable(reluva_stafu_rm_boundary_probe_tests tests/test_stafu_rm_boundary_probe.cpp)
    target_link_libraries(reluva_stafu_rm_boundary_probe_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_boundary_probe COMMAND reluva_stafu_rm_boundary_probe_tests)

    add_executable(reluva_stafu_rm_trailer_index_tests tests/test_stafu_rm_trailer_index.cpp)
    target_link_libraries(reluva_stafu_rm_trailer_index_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_trailer_index COMMAND reluva_stafu_rm_trailer_index_tests)

    add_executable(reluva_stafu_rm_encoding_probe_tests tests/test_stafu_rm_encoding_probe.cpp)
    target_link_libraries(reluva_stafu_rm_encoding_probe_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_encoding_probe COMMAND reluva_stafu_rm_encoding_probe_tests)

    add_executable(reluva_stafu_gif_palette_compare_tests tests/test_stafu_gif_palette_compare.cpp)
    target_link_libraries(reluva_stafu_gif_palette_compare_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_gif_palette_compare COMMAND reluva_stafu_gif_palette_compare_tests)

    add_executable(reluva_stafu_color_img_probe_tests tests/test_stafu_color_img_probe.cpp)
    target_link_libraries(reluva_stafu_color_img_probe_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_color_img_probe COMMAND reluva_stafu_color_img_probe_tests)

    # Milestone 211: exact bridge palette assembly and RGBA conversion.
    add_executable(reluva_stafu_bridge_palette_tests tests/test_stafu_bridge_palette.cpp)
    target_link_libraries(reluva_stafu_bridge_palette_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_bridge_palette COMMAND reluva_stafu_bridge_palette_tests)

    add_executable(reluva_stafu_rm_standard_palette_tests tests/test_stafu_rm_standard_palette.cpp)
    target_link_libraries(reluva_stafu_rm_standard_palette_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_standard_palette COMMAND reluva_stafu_rm_standard_palette_tests)

    add_executable(reluva_stafu_standard_pal_tests tests/test_stafu_standard_pal.cpp)
    target_link_libraries(reluva_stafu_standard_pal_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_standard_pal COMMAND reluva_stafu_standard_pal_tests)

    add_executable(reluva_stafu_rm_palette_inventory_tests tests/test_stafu_rm_palette_inventory.cpp)
    target_link_libraries(reluva_stafu_rm_palette_inventory_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_palette_inventory COMMAND reluva_stafu_rm_palette_inventory_tests)

    add_executable(reluva_stafu_rm_palette_scan_tests tests/test_stafu_rm_palette_scan.cpp)
    target_link_libraries(reluva_stafu_rm_palette_scan_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_palette_scan COMMAND reluva_stafu_rm_palette_scan_tests)

    add_executable(reluva_stafu_rm_candidate_palette_tests tests/test_stafu_rm_candidate_palette.cpp)
    target_link_libraries(reluva_stafu_rm_candidate_palette_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_candidate_palette COMMAND reluva_stafu_rm_candidate_palette_tests)

    add_executable(reluva_stafu_rm_section_align_tests tests/test_stafu_rm_section_align.cpp)
    target_link_libraries(reluva_stafu_rm_section_align_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_section_align COMMAND reluva_stafu_rm_section_align_tests)

    add_executable(reluva_stafu_rm_horizontal_shift_tests tests/test_stafu_rm_horizontal_shift.cpp)
    target_link_libraries(reluva_stafu_rm_horizontal_shift_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_horizontal_shift COMMAND reluva_stafu_rm_horizontal_shift_tests)

    add_executable(reluva_stafu_rm_grayscale_tests tests/test_stafu_rm_grayscale.cpp)
    target_link_libraries(reluva_stafu_rm_grayscale_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_grayscale COMMAND reluva_stafu_rm_grayscale_tests)

    add_executable(reluva_stafu_rm_raster_tests tests/test_stafu_rm_raster.cpp)
    target_link_libraries(reluva_stafu_rm_raster_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_raster COMMAND reluva_stafu_rm_raster_tests)

    add_executable(reluva_stafu_rm_layout_tests tests/test_stafu_rm_layout.cpp)
    target_link_libraries(reluva_stafu_rm_layout_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_layout COMMAND reluva_stafu_rm_layout_tests)

    add_executable(reluva_stafu_rm_survey_tests tests/test_stafu_rm_survey.cpp)
    target_link_libraries(reluva_stafu_rm_survey_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_rm_survey COMMAND reluva_stafu_rm_survey_tests)

    add_executable(reluva_stafu_spr_gif_rgba_tests tests/test_stafu_spr_gif_rgba.cpp)
    target_link_libraries(reluva_stafu_spr_gif_rgba_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_gif_rgba COMMAND reluva_stafu_spr_gif_rgba_tests)

    add_executable(reluva_stafu_spr_gif_lzw_tests tests/test_stafu_spr_gif_lzw.cpp)
    target_link_libraries(reluva_stafu_spr_gif_lzw_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_gif_lzw COMMAND reluva_stafu_spr_gif_lzw_tests)

    add_test(NAME stafu_spr_m286_anchor_preservation COMMAND reluva-tool -stafu spr-m286-record2-anchor-preserving-global-chain __selftest__ unused)
    add_test(NAME stafu_spr_m287_anchor_conflict_intervals COMMAND reluva-tool -stafu spr-m287-record2-anchor-conflict-interval-analysis __selftest__ unused)
    add_test(NAME stafu_spr_m288_competing_alignment COMMAND reluva-tool -stafu spr-m288-record2-competing-alignment-validation __selftest__ unused)
    add_test(NAME stafu_spr_m289_anchor_reliability COMMAND reluva-tool -stafu spr-m289-record2-anchor-reliability-scoring __selftest__ unused)
    add_test(NAME stafu_spr_m290_weighted_global COMMAND reluva-tool -stafu spr-m290-record2-weighted-global-chain __selftest__ unused)
    add_test(NAME stafu_spr_m291_chain_sensitivity COMMAND reluva-tool -stafu spr-m291-record2-chain-sensitivity __selftest__ unused)
    add_test(NAME stafu_spr_m292_pool_robustness COMMAND reluva-tool -stafu spr-m292-record2-pool-robustness __selftest__ unused)
    add_test(NAME stafu_spr_m293_chain_dependencies COMMAND reluva-tool -stafu spr-m293-record2-chain-dependencies __selftest__ unused)
    add_test(NAME stafu_spr_m294_alternative_transitions COMMAND reluva-tool -stafu spr-m294-record2-alternative-transitions __selftest__ unused)
    add_test(NAME stafu_spr_m295_boundary_evidence COMMAND reluva-tool -stafu spr-m295-record2-boundary-evidence __selftest__ unused)
    add_test(NAME stafu_spr_m296_evidence_ranking COMMAND reluva-tool -stafu spr-m296-record2-evidence-ranking __selftest__ unused)
    add_test(NAME stafu_spr_m297_boundary_normalized COMMAND reluva-tool -stafu spr-m297-record2-boundary-normalized __selftest__ unused)
    add_test(NAME stafu_spr_m298_boundary_sensitivity COMMAND reluva-tool -stafu spr-m298-record2-boundary-sensitivity __selftest__ unused)
    add_test(NAME stafu_spr_m299_segment9_discrimination COMMAND reluva-tool -stafu spr-m299-record2-segment9-discrimination __selftest__ unused)
    add_test(NAME stafu_spr_m300_unmatched_patterns COMMAND reluva-tool -stafu spr-m300-record2-unmatched-patterns __selftest__ unused)
    add_test(NAME stafu_spr_m301_offset_robustness COMMAND reluva-tool -stafu spr-m301-record2-offset-robustness __selftest__ unused)
    add_test(NAME stafu_spr_m302_offset_significance COMMAND reluva-tool -stafu spr-m302-record2-offset-significance __selftest__ unused)
    add_test(NAME stafu_spr_m303_structure_controls COMMAND reluva-tool -stafu spr-m303-record2-structure-controls __selftest__ unused)
    add_test(NAME stafu_spr_m304_exact_extension COMMAND reluva-tool -stafu spr-m304-record2-exact-extension __selftest__ unused)
    add_test(NAME stafu_spr_m305_anchor_constrained COMMAND reluva-tool -stafu spr-m305-record2-anchor-constrained __selftest__ unused)
    add_test(NAME stafu_spr_m306_fixed_offset_specificity COMMAND reluva-tool -stafu spr-m306-record2-fixed-offset-specificity __selftest__ unused)
    add_test(NAME stafu_spr_m307_wide_matched_controls COMMAND reluva-tool -stafu spr-m307-record2-wide-matched-controls __selftest__ unused)
    add_test(NAME stafu_spr_m308_motif_census COMMAND reluva-tool -stafu spr-m308-record2-motif-census __selftest__ unused)
    add_test(NAME stafu_spr_m309_motif_context COMMAND reluva-tool -stafu spr-m309-record2-motif-context __selftest__ unused)
    add_test(NAME stafu_spr_m310_perfect_context_chains COMMAND reluva-tool -stafu spr-m310-record2-perfect-context-chains __selftest__ unused)
    add_test(NAME stafu_spr_m311_unique_exact_intervals COMMAND reluva-tool -stafu spr-m311-record2-unique-exact-intervals __selftest__ unused)
    add_test(NAME stafu_spr_m312_shift_boundary_analysis COMMAND reluva-tool -stafu spr-m312-record2-shift-boundary-analysis __selftest__ unused)
    add_test(NAME stafu_spr_m313_suffix_structure COMMAND reluva-tool -stafu spr-m313-record2-suffix-structure __selftest__ unused)
    add_test(NAME stafu_spr_m314_suffix_boundary COMMAND reluva-tool -stafu spr-m314-record2-suffix-boundary __selftest__ unused)
    add_test(NAME stafu_spr_m315_common_terminal COMMAND reluva-tool -stafu spr-m315-record2-common-terminal __selftest__ unused)
    add_test(NAME stafu_spr_m316_terminal_context COMMAND reluva-tool -stafu spr-m316-record2-terminal-context __selftest__ unused)
    add_test(NAME stafu_spr_m317_terminal_transition COMMAND reluva-tool -stafu spr-m317-record2-terminal-transition __selftest__ unused)
    add_test(NAME stafu_spr_m318_gap_alignment COMMAND reluva-tool -stafu spr-m318-record2-gap-alignment __selftest__ unused)
    add_test(NAME stafu_spr_m319_boundary_alternatives COMMAND reluva-tool -stafu spr-m319-record2-boundary-alternatives __selftest__ unused)
    add_test(NAME stafu_spr_m320_cross_record_candidates COMMAND reluva-tool -stafu spr-m320-record2-cross-record-candidates __selftest__ unused)
    add_test(NAME stafu_spr_m321_pre_overlap_boundary COMMAND reluva-tool -stafu spr-m321-record2-pre-overlap-boundary __selftest__ unused)
    add_test(NAME stafu_spr_m322_candidate_context COMMAND reluva-tool -stafu spr-m322-record2-candidate-context __selftest__ unused)
    add_test(NAME stafu_spr_m323_independent_alignment COMMAND reluva-tool -stafu spr-m323-record2-independent-alignment __selftest__ unused)
    add_test(NAME stafu_spr_m324_structural_transition COMMAND reluva-tool -stafu spr-m324-record2-structural-transition __selftest__ unused)
    add_test(NAME stafu_spr_m325_record_structure COMMAND reluva-tool -stafu spr-m325-record-structure __selftest__ unused)
    add_test(NAME stafu_spr_m326_image_header_inventory COMMAND reluva-tool -stafu spr-m326-image-header-inventory __selftest__ unused)

    add_executable(reluva_stafu_spr_gif_structure_tests tests/test_stafu_spr_gif_structure.cpp)
    target_link_libraries(reluva_stafu_spr_gif_structure_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_gif_structure COMMAND reluva_stafu_spr_gif_structure_tests)

    add_executable(reluva_stafu_spr_img_probe_tests tests/test_stafu_spr_img_probe.cpp)
    target_link_libraries(reluva_stafu_spr_img_probe_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_img_probe COMMAND reluva_stafu_spr_img_probe_tests)

    add_executable(reluva_stafu_spr_dnar_packed_tests tests/test_stafu_spr_dnar_packed.cpp)
    target_link_libraries(reluva_stafu_spr_dnar_packed_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_dnar_packed COMMAND reluva_stafu_spr_dnar_packed_tests)

    add_executable(reluva_stafu_spr_pair_relation_tests tests/test_stafu_spr_pair_relation.cpp)
    target_link_libraries(reluva_stafu_spr_pair_relation_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_pair_relation COMMAND reluva_stafu_spr_pair_relation_tests)

    add_executable(reluva_stafu_spr_run_experiment_tests tests/test_stafu_spr_run_experiment.cpp)
    target_link_libraries(reluva_stafu_spr_run_experiment_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_run_experiment COMMAND reluva_stafu_spr_run_experiment_tests)

    add_executable(reluva_stafu_spr_suffix_control_tests tests/test_stafu_spr_suffix_control.cpp)
    target_link_libraries(reluva_stafu_spr_suffix_control_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_suffix_control COMMAND reluva_stafu_spr_suffix_control_tests)

    add_executable(reluva_stafu_spr_terminal_bits_tests tests/test_stafu_spr_terminal_bits.cpp)
    target_link_libraries(reluva_stafu_spr_terminal_bits_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_terminal_bits COMMAND reluva_stafu_spr_terminal_bits_tests)

    add_executable(reluva_stafu_spr_boundary_report_tests tests/test_stafu_spr_boundary_report.cpp)
    target_link_libraries(reluva_stafu_spr_boundary_report_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_boundary_report COMMAND reluva_stafu_spr_boundary_report_tests)

    add_executable(reluva_stafu_spr_pattern_survey_tests tests/test_stafu_spr_pattern_survey.cpp)
    target_link_libraries(reluva_stafu_spr_pattern_survey_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_pattern_survey COMMAND reluva_stafu_spr_pattern_survey_tests)

    add_executable(reluva_stafu_spr_bit_reader_tests tests/test_stafu_spr_bit_reader.cpp)
    target_link_libraries(reluva_stafu_spr_bit_reader_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_bit_reader COMMAND reluva_stafu_spr_bit_reader_tests)

    add_executable(reluva_stafu_spr_suffix_compare_tests tests/test_stafu_spr_suffix_compare.cpp)
    target_link_libraries(reluva_stafu_spr_suffix_compare_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_suffix_compare COMMAND reluva_stafu_spr_suffix_compare_tests)

    add_executable(reluva_stafu_spr_match_boundary_tests tests/test_stafu_spr_match_boundary.cpp)
    target_link_libraries(reluva_stafu_spr_match_boundary_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_match_boundary COMMAND reluva_stafu_spr_match_boundary_tests)

    add_executable(reluva_stafu_spr_shift_verify_tests tests/test_stafu_spr_shift_verify.cpp)
    target_link_libraries(reluva_stafu_spr_shift_verify_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_shift_verify COMMAND reluva_stafu_spr_shift_verify_tests)

    add_executable(reluva_stafu_spr_shift_survey_tests tests/test_stafu_spr_shift_survey.cpp)
    target_link_libraries(reluva_stafu_spr_shift_survey_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_shift_survey COMMAND reluva_stafu_spr_shift_survey_tests)

    add_executable(reluva_stafu_spr_cross_bit_compare_tests tests/test_stafu_spr_cross_bit_compare.cpp)
    target_link_libraries(reluva_stafu_spr_cross_bit_compare_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_cross_bit_compare COMMAND reluva_stafu_spr_cross_bit_compare_tests)

    add_executable(reluva_stafu_spr_bit_survey_tests tests/test_stafu_spr_bit_survey.cpp)
    target_link_libraries(reluva_stafu_spr_bit_survey_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_bit_survey COMMAND reluva_stafu_spr_bit_survey_tests)

    add_executable(reluva_stafu_spr_middle_blocks_tests tests/test_stafu_spr_middle_blocks.cpp)
    target_link_libraries(reluva_stafu_spr_middle_blocks_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_middle_blocks COMMAND reluva_stafu_spr_middle_blocks_tests)

    add_executable(reluva_stafu_spr_byte_shift_tests tests/test_stafu_spr_byte_shift.cpp)
    target_link_libraries(reluva_stafu_spr_byte_shift_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_byte_shift COMMAND reluva_stafu_spr_byte_shift_tests)

    add_executable(reluva_stafu_spr_image_payload_tests tests/test_stafu_spr_image_payload.cpp)
    target_link_libraries(reluva_stafu_spr_image_payload_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_image_payload COMMAND reluva_stafu_spr_image_payload_tests)

    add_executable(reluva_stafu_spr_playback_cursor_tests tests/test_stafu_spr_playback_cursor.cpp)
    target_link_libraries(reluva_stafu_spr_playback_cursor_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_spr_playback_cursor COMMAND reluva_stafu_spr_playback_cursor_tests)

    add_executable(reluva_stafu_screen_manager_tests tests/test_stafu_screen_manager.cpp)
    target_link_libraries(reluva_stafu_screen_manager_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_screen_manager COMMAND reluva_stafu_screen_manager_tests)

    add_executable(reluva_stafu_computer_browser_tests tests/test_stafu_computer_browser.cpp)
    target_link_libraries(reluva_stafu_computer_browser_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_computer_browser COMMAND reluva_stafu_computer_browser_tests)

    add_executable(reluva_stafu_meta_tests tests/test_stafu_meta.cpp)
    target_link_libraries(reluva_stafu_meta_tests PRIVATE reluva_engines reluva_warnings)
    add_test(NAME stafu_meta COMMAND reluva_stafu_meta_tests)

    # M504: standalone synthetic reader tests; no engine dependency.
    add_subdirectory(scripts/stafu-m503-native-reader)
    add_subdirectory(tests/managed-import)
endif()
