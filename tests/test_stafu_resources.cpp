// SPDX-License-Identifier: GPL-3.0-or-later
#include "engines/stafu/resource_manager.h"
#include <chrono>
#include <cstdio>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>

namespace {
int failures = 0;
unsigned checks = 0;
#define CHECK(x) do { ++checks; if (!(x)) { std::fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); ++failures; } } while (0)
void w16(std::vector<uint8_t>& v, uint16_t n) { v.push_back(uint8_t(n)); v.push_back(uint8_t(n >> 8)); }
void w32(std::vector<uint8_t>& v, uint32_t n) { w16(v, uint16_t(n)); w16(v, uint16_t(n >> 16)); }
void write(const std::filesystem::path& path, const std::vector<uint8_t>& data) {
    std::ofstream f(path, std::ios::binary);
    f.write(reinterpret_cast<const char*>(data.data()), std::streamsize(data.size()));
}
void makeZip(const std::filesystem::path& path, const std::string& name, const std::string& value) {
    std::vector<uint8_t> v;
    const uint32_t crc = [] (const std::string& s) {
        // CRC32 of ASCII strings; test fixture uses known values supplied below.
        uint32_t c = 0xffffffffu;
        for (unsigned char b : s) { c ^= b; for (int i = 0; i < 8; ++i) c = (c >> 1) ^ ((c & 1) ? 0xedb88320u : 0u); }
        return ~c;
    }(value);
    w32(v, 0x04034b50); w16(v, 20); w16(v, 0); w16(v, 0); w16(v, 0); w16(v, 0);
    w32(v, crc); w32(v, uint32_t(value.size())); w32(v, uint32_t(value.size()));
    w16(v, uint16_t(name.size())); w16(v, 0);
    v.insert(v.end(), name.begin(), name.end()); v.insert(v.end(), value.begin(), value.end());
    const uint32_t offset = uint32_t(v.size());
    w32(v, 0x02014b50); w16(v, 20); w16(v, 20); w16(v, 0); w16(v, 0);
    w16(v, 0); w16(v, 0); w32(v, crc); w32(v, uint32_t(value.size()));
    w32(v, uint32_t(value.size())); w16(v, uint16_t(name.size()));
    w16(v, 0); w16(v, 0); w16(v, 0); w16(v, 0); w32(v, 0); w32(v, 0);
    v.insert(v.end(), name.begin(), name.end());
    const uint32_t size = uint32_t(v.size()) - offset;
    w32(v, 0x06054b50); w16(v, 0); w16(v, 0); w16(v, 1); w16(v, 1);
    w32(v, size); w32(v, offset); w16(v, 0);
    write(path, v);
}
std::string str(const std::vector<uint8_t>& v) { return {v.begin(), v.end()}; }
}
int main() {
    namespace fs = std::filesystem;
    namespace st = reluva::stafu;
    const auto root = fs::temp_directory_path() / ("reluva_stafu_resource_manager_tests_" +
        std::to_string(std::chrono::steady_clock::now().time_since_epoch().count()));
    if (!fs::create_directory(root)) return 1;
    const auto installed = root / "installed", cd = root / "cd";
    fs::create_directories(installed); fs::create_directories(cd);
    makeZip(cd / "STTNG.ZIP", "shared.db", "main");
    makeZip(cd / "STTNGINS.ZIP", "installer.exe", "installer");
    st::ResourceManager resources;
    std::string error;
    std::vector<uint8_t> bytes;
    st::ResourceLocation loc{};
    CHECK(resources.open(installed, cd, error));
    CHECK(resources.locate("shared.db", loc) && loc.origin == st::ResourceOrigin::MainArchive);
    CHECK(resources.read("shared.db", bytes, error) && str(bytes) == "main");
    CHECK(resources.read("installer.exe", bytes, error) && str(bytes) == "installer");
    CHECK(!resources.read("missing", bytes, error));
    CHECK(!resources.read("../shared.db", bytes, error));
    CHECK(!resources.read("shared.db", bytes, error, 2));
    std::ofstream(installed / "SHARED.DB", std::ios::binary) << "loose";
    CHECK(resources.locate("shared.db", loc) && loc.origin == st::ResourceOrigin::InstalledFile);
    CHECK(resources.read("shared.db", bytes, error) && str(bytes) == "loose");
    CHECK(!resources.read("shared.db", bytes, error, 2));
    CHECK(resources.open(installed, {}, error));
    CHECK(resources.read("shared.db", bytes, error) && str(bytes) == "loose");
    CHECK(!resources.read("installer.exe", bytes, error));
    CHECK(!resources.open({}, {}, error));
    // A failed open must not leave an already parsed archive visible.
    CHECK(resources.open(installed, cd, error));
    write(cd / "STTNGINS.ZIP", {1, 2, 3});
    CHECK(!resources.open(installed, cd, error));
    CHECK(error == "STTNGINS.ZIP: ZIP end record missing");
    CHECK(!resources.locate("shared.db", loc));
    bytes = {0xaa};
    CHECK(!resources.read("shared.db", bytes, error));
    CHECK(bytes.empty() && error == "resource not found");
    makeZip(cd / "STTNGINS.ZIP", "installer.exe", "installer");
    CHECK(resources.open(installed, cd, error));
    CHECK(resources.read("shared.db", bytes, error, 5) && str(bytes) == "loose");
    CHECK(!resources.read("shared.db", bytes, error, 4));
    CHECK(bytes.empty() && error == "loose resource exceeds memory limit");
    CHECK(resources.read("shared.db", bytes, error, 5) && str(bytes) == "loose" && error.empty());
    std::ofstream(installed / "EMPTY.DAT", std::ios::binary).close();
    CHECK(resources.read("empty.dat", bytes, error, 0) && bytes.empty() && error.empty());
    CHECK(resources.read("installer.exe", bytes, error, 9) && str(bytes) == "installer");
    CHECK(!resources.read("installer.exe", bytes, error, 8));
    CHECK(bytes.empty() && error == "entry exceeds requested memory limit");
    CHECK(resources.read("installer.exe", bytes, error, 9) && error.empty());
    for (const std::string& unsafe : {std::string{}, std::string("."), std::string(".."),
         std::string("a/b"), std::string("a\\b"), std::string("a:b"), std::string("a\0b", 3)}) {
        bytes = {0xaa};
        CHECK(!resources.read(unsafe, bytes, error));
        CHECK(bytes.empty() && error == "invalid flat resource name");
    }
    // Missing archive is allowed; malformed present archive is not.
    fs::remove(cd / "STTNGINS.ZIP");
    CHECK(resources.open(installed, cd, error));
    CHECK(!resources.locate("installer.exe", loc));
    CHECK(resources.locate("shared.db", loc) && loc.origin == st::ResourceOrigin::InstalledFile);
    write(cd / "STTNG.ZIP", {1, 2, 3});
    CHECK(!resources.open(installed, cd, error));
    CHECK(error == "STTNG.ZIP: ZIP end record missing");
    CHECK(!resources.locate("shared.db", loc));
    makeZip(cd / "STTNG.ZIP", "shared.db", "main");
    CHECK(resources.open({}, cd, error));
    CHECK(resources.read("shared.db", bytes, error, 4) && str(bytes) == "main" && error.empty());
    using Status = reluva::fs::FlatStatus;
    // All three sources contain the same logical resource, with exact spelling
    // and location reported by the read that actually selected the bytes.
    makeZip(cd / "STTNGINS.ZIP", "Shared.DB", "secondary");
    CHECK(resources.open(installed, cd, error));
    CHECK(resources.read("shared.db", bytes, error, 5, &loc) && str(bytes) == "loose");
    CHECK(loc.origin == st::ResourceOrigin::InstalledFile && loc.name == "SHARED.DB" &&
          loc.path == installed / "SHARED.DB");
    CHECK(resources.lookup("missing").status == Status::Missing);
    CHECK(resources.lookup("NUL.txt").status == Status::Invalid);
    CHECK(!resources.locate("missing", loc) && loc.name.empty() && loc.path.empty());

    const auto duplicate = installed / "shared.db";
    if (!fs::exists(duplicate)) {
        std::ofstream(duplicate) << "other";
        CHECK(resources.lookup("SHARED.DB").status == Status::Ambiguous);
        CHECK(!resources.read("shared.db", bytes, error, 100, &loc));
        CHECK(bytes.empty() && loc.path.empty() && error.find("ambiguous") != std::string::npos);
        fs::remove(duplicate);
    } else {
        std::printf("M514 loose case collision skipped: case-insensitive fixture filesystem\n");
    }
    // Access denial from a selected loose file does not fall back.
#ifdef _WIN32
    HANDLE lock = CreateFileW((installed / "SHARED.DB").c_str(), GENERIC_READ, 0, nullptr,
                              OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    CHECK(lock != INVALID_HANDLE_VALUE);
    if (lock != INVALID_HANDLE_VALUE) {
        CHECK(!resources.read("shared.db", bytes, error, 100, &loc));
        CHECK(bytes.empty() && loc.path.empty() && !error.empty());
        CHECK(CloseHandle(lock) != 0);
    }
#else
    fs::permissions(installed / "SHARED.DB", fs::perms::none);
    if (!std::ifstream(installed / "SHARED.DB")) {
        CHECK(!resources.read("shared.db", bytes, error, 100, &loc));
        CHECK(bytes.empty() && loc.path.empty() && !error.empty());
    } else {
        std::printf("M514 loose access test skipped: effective permissions allow reads\n");
    }
    fs::permissions(installed / "SHARED.DB", fs::perms::owner_read | fs::perms::owner_write);
#endif
    fs::remove(installed / "SHARED.DB");
    fs::create_directory(installed / "SHARED.DB");
    CHECK(resources.lookup("shared.db").status == Status::Invalid);
    CHECK(!resources.read("shared.db", bytes, error, 100, &loc));
    CHECK(bytes.empty() && loc.path.empty());
    fs::remove(installed / "SHARED.DB");
    std::error_code ec;
    fs::create_symlink(cd / "STTNG.ZIP", installed / "SHARED.DB", ec);
    if (!ec) {
        CHECK(resources.lookup("shared.db").status == Status::Invalid);
        CHECK(!resources.read("shared.db", bytes, error));
        CHECK(bytes.empty());
        fs::remove(installed / "SHARED.DB");
    } else std::printf("M514 resource link check skipped: creation not permitted\n");

    CHECK(resources.read("SHARED.DB", bytes, error, 4, &loc) && str(bytes) == "main");
    CHECK(loc.origin == st::ResourceOrigin::MainArchive && loc.name == "shared.db" &&
          loc.path == cd / "STTNG.ZIP");
    fs::remove(cd / "STTNG.ZIP");
    CHECK(resources.lookup("shared.db").status == Status::Inaccessible);
    CHECK(!resources.read("shared.db", bytes, error, 100, &loc));
    CHECK(bytes.empty() && loc.path.empty()); // no installer fallback
    CHECK(resources.open(installed, cd, error));
    CHECK(resources.read("shared.db", bytes, error, 9, &loc) && str(bytes) == "secondary");
    CHECK(loc.origin == st::ResourceOrigin::InstallerArchive && loc.name == "Shared.DB" &&
          loc.path == cd / "STTNGINS.ZIP");

    // Directory disappears after open: not an absent resource.
    fs::remove(installed / "EMPTY.DAT");
    fs::remove(installed);
    CHECK(resources.lookup("shared.db").status == Status::Inaccessible);
    CHECK(!resources.read("shared.db", bytes, error));
    CHECK(bytes.empty());
    fs::create_directory(installed);

    // Invalid and ambiguous CD archive names fail transactionally, including
    // if the other archive would have been usable.
    fs::create_directory(cd / "STTNG.ZIP");
    CHECK(!resources.open(installed, cd, error));
    CHECK(error.find("STTNG.ZIP:") == 0 && !resources.locate("shared.db", loc));
    fs::remove(cd / "STTNG.ZIP");
    fs::create_symlink(cd / "STTNGINS.ZIP", cd / "STTNG.ZIP", ec);
    if (!ec) {
        CHECK(!resources.open(installed, cd, error));
        CHECK(error.find("STTNG.ZIP:") == 0 && !resources.locate("shared.db", loc));
        fs::remove(cd / "STTNG.ZIP");
    } else std::printf("M514 archive link check skipped: creation not permitted\n");
    makeZip(cd / "STTNG.ZIP", "shared.db", "main");
    if (!fs::exists(cd / "sttng.zip")) {
        makeZip(cd / "sttng.zip", "shared.db", "other");
        CHECK(!resources.open(installed, cd, error));
        CHECK(error.find("ambiguous") != std::string::npos && !resources.locate("shared.db", loc));
        fs::remove(cd / "sttng.zip");
    } else std::printf("M514 archive case collision skipped: case-insensitive fixture filesystem\n");
    CHECK(resources.open(installed, cd, error));
    CHECK(resources.read("shared.db", bytes, error, 4, &loc) && str(bytes) == "main");
    CHECK(loc.origin == st::ResourceOrigin::MainArchive && error.empty());
    fs::remove_all(root);
    std::printf("M514_SUMMARY suite=resources checks=%u failures=%d syntheticOnly=1\n", checks, failures);
    return failures ? 1 : 0;
}
