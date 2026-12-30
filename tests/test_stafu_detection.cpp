// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 The Reluva contributors

#include "engines/stafu/source_detection.h"

#include <cstdio>
#include <filesystem>
#include <fstream>

namespace {
int failures = 0;
unsigned checks = 0;
#define CHECK(x) do { ++checks; if (!(x)) { std::fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); ++failures; } } while (0)

void write(const std::filesystem::path& root, const char* name) {
    std::filesystem::create_directories(root);
    std::ofstream(root / name, std::ios::binary) << "test";
}

void test(const std::filesystem::path& root) {
    namespace st = reluva::stafu;
    std::filesystem::remove_all(root);
    const auto absent = st::detectSource(root, st::DetectedSourceKind::InstalledGame);
    CHECK(absent.status == st::DetectionStatus::Unknown);
    CHECK(!absent.errors.empty());
    CHECK(st::sourceDiagnostic(absent).find("Cannot inspect source directory") != std::string::npos);
    CHECK(st::sourceDiagnostic(absent).find("Choose the installed files folder") != std::string::npos);
    std::filesystem::create_directories(root);
    CHECK(st::detectSource(root, st::DetectedSourceKind::InstalledGame).status == st::DetectionStatus::Unknown);
    write(root, "sttng.exe");
    const auto partial = st::detectSource(root, st::DetectedSourceKind::InstalledGame);
    CHECK(partial.status == st::DetectionStatus::Incomplete);
    const auto partialMessage = st::sourceDiagnostic(partial);
    CHECK(partialMessage.find("Installed source: incomplete (1 marker found)") != std::string::npos);
    CHECK(partialMessage.find("Missing or invalid: STTNG.OVL, ASTRO.DB, COMPUTER.DB") != std::string::npos);
    CHECK(partialMessage.find("Candidate only") == std::string::npos);
    write(root, "STTNG.OVL");
    write(root, "ASTRO.DB");
    write(root, "COMPUTER.DB");
    auto installed = st::detectSource(root, st::DetectedSourceKind::InstalledGame);
    CHECK(installed.status == st::DetectionStatus::Recognized);
    CHECK(installed.found.size() == 4);
    CHECK(installed.missing.empty());
    CHECK(st::sourceDiagnostic(installed) == "Installed source: recognized (4 markers found). Candidate only; integrity and playability are not verified.");
    std::ofstream(root / "COMPUTER.DB", std::ios::binary | std::ios::trunc).close();
    const auto empty = st::detectSource(root, st::DetectedSourceKind::InstalledGame);
    CHECK(empty.status == st::DetectionStatus::Incomplete);
    CHECK(st::sourceDiagnostic(empty).find("Cannot verify nonempty file: COMPUTER.DB") != std::string::npos);
    CHECK(st::sourceDiagnostic(empty).find("Missing or invalid: COMPUTER.DB") != std::string::npos);
    write(root, "COMPUTER.DB");
    if (!std::filesystem::exists(root / "computer.db")) {
        write(root, "computer.db");
        const auto ambiguous = st::detectSource(root, st::DetectedSourceKind::InstalledGame);
        CHECK(ambiguous.status == st::DetectionStatus::Incomplete);
        CHECK(st::sourceDiagnostic(ambiguous).find("ambiguous") != std::string::npos);
        std::filesystem::remove(root / "computer.db");
    } else std::printf("M514 marker collision skipped: case-insensitive fixture filesystem\n");
    std::filesystem::remove(root / "COMPUTER.DB");
    std::filesystem::create_directory(root / "COMPUTER.DB");
    const auto invalid = st::detectSource(root, st::DetectedSourceKind::InstalledGame);
    CHECK(invalid.status == st::DetectionStatus::Incomplete && !invalid.errors.empty());
    std::filesystem::remove(root / "COMPUTER.DB");
    write(root, "COMPUTER.DB");
    CHECK(st::detectSource(root, st::DetectedSourceKind::CdContents).status == st::DetectionStatus::Unknown);

    std::filesystem::remove_all(root);
    write(root, "STTNG.ZIP");
    write(root, "STTNG.DIR");
    write(root, "STTNGINS.ZIP");
    write(root, "TITLE.FVF");
    const auto cd = st::detectSource(root, st::DetectedSourceKind::CdContents);
    CHECK(cd.status == st::DetectionStatus::Recognized);
    CHECK(st::sourceDiagnostic(cd).find("CD source: recognized") != std::string::npos);
    CHECK(st::sourceDiagnostic(cd).find("Candidate only") != std::string::npos);
    std::filesystem::remove(root / "TITLE.FVF");
    const auto partialCd = st::detectSource(root, st::DetectedSourceKind::CdContents);
    CHECK(partialCd.status == st::DetectionStatus::Incomplete);
    CHECK(st::sourceDiagnostic(partialCd).find("Choose the CD contents folder (not an ISO file)") != std::string::npos);
    std::filesystem::remove_all(root);
}
} // namespace

int main() {
    test(std::filesystem::temp_directory_path() / "reluva_stafu_detection_tests");
    std::printf("M514_SUMMARY suite=detection checks=%u failures=%d syntheticOnly=1\n", checks, failures);
    return failures ? 1 : 0;
}
