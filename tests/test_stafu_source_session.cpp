// SPDX-License-Identifier: GPL-3.0-or-later
#include "engines/stafu/source_session.h"
#include <array>
#include <chrono>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>

namespace {
namespace disk = std::filesystem;
namespace st = reluva::stafu;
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

std::string str(const std::vector<uint8_t>& bytes) { return {bytes.begin(), bytes.end()}; }
void textFile(const disk::path& path, const std::string& content = "fixture") {
    std::ofstream out(path, std::ios::binary);
    out << content;
    out.close();
    CHECK(!!out);
}
void installedMarkers(const disk::path& root) {
    for (const char* name : {"STTNG.EXE", "STTNG.OVL", "ASTRO.DB", "COMPUTER.DB"})
        textFile(root / name);
}
void cdMarkers(const disk::path& root) {
    // Synthetic marker filenames and valid one-entry archives; no game data.
    makeZip(root / "STTNG.ZIP", "fixture.dat", "main");
    makeZip(root / "STTNGINS.ZIP", "second.dat", "secondary");
    textFile(root / "STTNG.DIR");
    textFile(root / "TITLE.FVF");
}
void checkCleared(const st::SourceSession& session) {
    CHECK(!session.ready);
    CHECK(session.roots.installed.empty() && session.roots.cd.empty());
    CHECK(session.roots.cdSelection == st::CdSelection::None);
    CHECK(session.verified.empty());
    CHECK(session.resources.lookup("computer.db").status == reluva::fs::FlatStatus::Missing);
    CHECK(session.resources.lookup("fixture.dat").status == reluva::fs::FlatStatus::Missing);
    CHECK(session.resources.lookup("second.dat").status == reluva::fs::FlatStatus::Missing);
}

void test(const disk::path& root) {
    using Policy = st::RecognitionPolicy;
    const auto installed = root / "installed";
    const auto managed = installed / "cd";
    const auto explicitCd = root / "explicit";
    disk::create_directory(installed);
    disk::create_directory(explicitCd);
    const std::array browser{st::RequiredResource{"computer.db"}};
    const std::array runtime{st::RequiredResource{"astro.db", false},
                             st::RequiredResource{"computer.db"}};
    st::SourceSession session;
    std::string error = "stale";
    const auto open = [&](const disk::path& i, const disk::path& cd, Policy policy,
                          std::span<const st::RequiredResource> requirements) {
        return st::preflightSourceSession(i, cd, policy, requirements, session, error);
    };

    // An installed-only partial source is usable for the browser's explicit
    // requirements, but not for runtime recognition.
    textFile(installed / "COMPUTER.DB", "local");
    CHECK(open(installed, {}, Policy::ResourceAccessOnly, browser));
    CHECK(session.ready && error.empty() && session.verified.size() == 1);
    CHECK(session.roots.installed == installed && session.roots.cd.empty());
    CHECK(session.roots.cdSelection == st::CdSelection::None);
    CHECK(session.verified[0].location.origin == st::ResourceOrigin::InstalledFile);
    CHECK(session.verified[0].location.path == installed / "COMPUTER.DB");
    CHECK(str(session.verified[0].bytes) == "local");
    CHECK(!open(installed, {}, Policy::Required, runtime));
    CHECK(error.find("source recognition") != std::string::npos);
    CHECK(error.find("installed") != std::string::npos);
    checkCleared(session);

    // Managed child supplies archive resources, explicit CD overrides it.
    disk::create_directory(managed);
    makeZip(managed / "STTNG.ZIP", "computer.db", "managed");
    makeZip(explicitCd / "sttng.zip", "COMPUTER.DB", "explicit");
    disk::remove(installed / "COMPUTER.DB");
    CHECK(open(installed, {}, Policy::ResourceAccessOnly, browser));
    CHECK(session.roots.cdSelection == st::CdSelection::ManagedChild && session.roots.cd == managed);
    CHECK(session.verified[0].location.origin == st::ResourceOrigin::MainArchive);
    CHECK(session.verified[0].location.path == managed / "STTNG.ZIP");
    CHECK(str(session.verified[0].bytes) == "managed");
    CHECK(open(installed, explicitCd, Policy::ResourceAccessOnly, browser));
    CHECK(session.roots.cdSelection == st::CdSelection::Explicit && session.roots.cd == explicitCd);
    CHECK(session.verified[0].location.path == explicitCd / "sttng.zip");
    CHECK(str(session.verified[0].bytes) == "explicit" && error.empty());

    CHECK(!open(installed, root / "missing", Policy::ResourceAccessOnly, browser));
    CHECK(error.find("source selection (explicit CD") != std::string::npos);
    checkCleared(session);
    textFile(root / "not-a-directory");
    CHECK(!open(installed, root / "not-a-directory", Policy::ResourceAccessOnly, browser));
    CHECK(error.find("explicit CD") != std::string::npos);
    checkCleared(session);

    // An explicit source is authoritative, including when the managed child
    // is malformed; without explicit override that child is not ignored.
    disk::remove_all(managed);
    textFile(managed);
    CHECK(open(installed, explicitCd, Policy::ResourceAccessOnly, browser));
    CHECK(str(session.verified[0].bytes) == "explicit");
    CHECK(!open(installed, {}, Policy::ResourceAccessOnly, browser));
    CHECK(error.find("managed CD") != std::string::npos);
    checkCleared(session);
    disk::remove(managed);
    std::error_code ec;
    disk::create_directory_symlink(explicitCd, managed, ec);
    if (!ec) {
        CHECK(!open(installed, {}, Policy::ResourceAccessOnly, browser));
        CHECK(error.find("managed CD") != std::string::npos);
        checkCleared(session);
        disk::remove(managed);
    } else {
        std::printf("M515 managed link check skipped: creation unsupported or not permitted\n");
    }
    CHECK(open({}, explicitCd, Policy::ResourceAccessOnly, browser));
    CHECK(session.roots.installed.empty() && str(session.verified[0].bytes) == "explicit");
    CHECK(!open({}, explicitCd, Policy::Required, runtime));
    CHECK(error.find("installed source is required") != std::string::npos);
    checkCleared(session);
    CHECK(!open({}, {}, Policy::ResourceAccessOnly, browser));
    CHECK(error.find("source selection") != std::string::npos);
    checkCleared(session);

    // The selected archive is corrupt; do not fall back to a working source.
    disk::create_directory(managed);
    makeZip(managed / "STTNG.ZIP", "computer.db", "managed");
    write(explicitCd / "sttng.zip", {1, 2, 3});
    CHECK(!open(installed, explicitCd, Policy::ResourceAccessOnly, browser));
    CHECK(error.find("resource initialization") != std::string::npos);
    CHECK(error.find("STTNG.ZIP") != std::string::npos && error.find("explicit") != std::string::npos);
    checkCleared(session);
    makeZip(explicitCd / "sttng.zip", "computer.db", "explicit");
    write(explicitCd / "STTNGINS.ZIP", {1, 2, 3});
    CHECK(!open(installed, explicitCd, Policy::ResourceAccessOnly, browser));
    CHECK(error.find("STTNGINS.ZIP") != std::string::npos);
    checkCleared(session);
    disk::remove(explicitCd / "STTNGINS.ZIP");

    // Multiple required reads publish nothing if a later requirement fails.
    const std::array absent{st::RequiredResource{"computer.db"}, st::RequiredResource{"missing.dat"}};
    CHECK(!open(installed, explicitCd, Policy::ResourceAccessOnly, absent));
    CHECK(error.find("required resource missing.dat") != std::string::npos);
    checkCleared(session);
    textFile(installed / "COMPUTER.DB", "");
    CHECK(!open(installed, explicitCd, Policy::ResourceAccessOnly, browser));
    CHECK(error.find("empty resource") != std::string::npos);
    checkCleared(session);
    textFile(installed / "COMPUTER.DB", "loose");
    const std::array shortLimit{st::RequiredResource{"computer.db", true, 4}};
    CHECK(!open(installed, explicitCd, Policy::ResourceAccessOnly, shortLimit));
    CHECK(error.find("memory limit") != std::string::npos);
    checkCleared(session);
    const std::array exactLimit{st::RequiredResource{"computer.db", true, 5}};
    CHECK(open(installed, explicitCd, Policy::ResourceAccessOnly, exactLimit));
    CHECK(session.verified[0].size == 5 && str(session.verified[0].bytes) == "loose");

    // Runtime recognition is a separate gate; it retains its two required
    // reads, retaining only the bytes the consumer needs.
    installedMarkers(installed);
    CHECK(!open(installed, {}, Policy::Required, runtime)); // incomplete managed CD
    CHECK(error.find("source recognition") != std::string::npos && error.find("CD source") != std::string::npos);
    checkCleared(session);
    disk::remove_all(managed);
    CHECK(open(installed, {}, Policy::Required, runtime));
    CHECK(session.ready && error.empty() && session.verified.size() == 2);
    CHECK(session.verified[0].size == 7 && session.verified[0].bytes.empty());
    CHECK(session.verified[1].size == 7 && str(session.verified[1].bytes) == "fixture");
    CHECK(session.roots.cdSelection == st::CdSelection::None);

    disk::remove(explicitCd / "sttng.zip");
    cdMarkers(explicitCd);
    CHECK(open(installed, explicitCd, Policy::Required, runtime));
    CHECK(session.ready && session.roots.cdSelection == st::CdSelection::Explicit);
    std::vector<uint8_t> extra;
    CHECK(session.resources.read("second.dat", extra, error) && str(extra) == "secondary");
    // Retry can safely take the input roots from the existing result.
    CHECK(open(session.roots.installed, session.roots.cd, Policy::Required, runtime));
    CHECK(session.ready && session.roots.cdSelection == st::CdSelection::Explicit);
    // Nonempty markers still recognize a candidate, but archive validation
    // must independently reject a corrupt ZIP.
    write(explicitCd / "STTNGINS.ZIP", {1, 2, 3});
    CHECK(!open(installed, explicitCd, Policy::Required, runtime));
    CHECK(error.find("resource initialization") != std::string::npos);
    CHECK(error.find("STTNGINS.ZIP") != std::string::npos);
    checkCleared(session);
    cdMarkers(explicitCd);
    CHECK(open(installed, explicitCd, Policy::Required, runtime));
    disk::create_directory(managed);
    cdMarkers(managed);
    CHECK(open(installed, {}, Policy::Required, runtime));
    CHECK(session.roots.cdSelection == st::CdSelection::ManagedChild);
    disk::remove(installed / "ASTRO.DB");
    CHECK(!open(installed, {}, Policy::Required, runtime));
    CHECK(error.find("ASTRO.DB") != std::string::npos);
    checkCleared(session);
    textFile(installed / "ASTRO.DB");
    CHECK(open(installed, {}, Policy::Required, runtime));
    CHECK(session.ready && error.empty());
}
} // namespace

int main() {
    const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
    const auto root = disk::temp_directory_path() / ("reluva_source_session_" + std::to_string(stamp));
    if (!disk::create_directory(root)) return 1;
    struct Cleanup {
        disk::path path;
        ~Cleanup() { std::error_code ec; disk::remove_all(path, ec); }
    } cleanup{root};
    test(root);
    std::printf("M515_SUMMARY checks=%u failures=%d syntheticOnly=1\n", checks, failures);
    return failures ? 1 : 0;
}
