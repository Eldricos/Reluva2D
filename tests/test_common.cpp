// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 The Reluva contributors

// Small self-contained tests for common/. No framework, to keep deps at zero.

#include "common/config.h"
#include "common/detection.h"
#include "common/fs.h"
#include "common/md5.h"
#include "common/text.h"

#include <chrono>
#include <cstdio>
#include <iterator>
#include <fstream>
#include <string>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif

using namespace reluva;

static int failures = 0;

#define CHECK(cond)                                                     \
    do {                                                                \
        if (!(cond)) {                                                  \
            std::fprintf(stderr, "%s:%d: CHECK failed: %s\n", __FILE__, \
                         __LINE__, #cond);                              \
            ++failures;                                                 \
        }                                                               \
    } while (0)

static std::string md5Of(const std::string& s) {
    Md5 m;
    m.update(s.data(), s.size());
    return m.hexDigest();
}

static void testMd5() {
    CHECK(md5Of("") == "d41d8cd98f00b204e9800998ecf8427e");
    CHECK(md5Of("abc") == "900150983cd24fb0d6963f7d28e17f72");
    CHECK(md5Of("The quick brown fox jumps over the lazy dog") == "9e107d9d372bb6826bd81d3542a419d6");
    // Crosses the 56-byte padding boundary.
    CHECK(md5Of(std::string(64, 'a')) == "014842d480b571495a4a0363793f7367");
}

static void testFsAndDetection(const std::filesystem::path& tmp) {
    std::filesystem::remove_all(tmp);
    std::filesystem::create_directories(tmp / "Data");
    {
        std::ofstream(tmp / "Data" / "GAME.DAT", std::ios::binary) << "abc";
    }

    auto found = fs::findFile(tmp, "data/game.dat");
    CHECK(found.has_value());
    CHECK(!fs::findFile(tmp, "data/missing.dat"));
    CHECK(fs::md5File(*found, kDetectionHashBytes) == "900150983cd24fb0d6963f7d28e17f72");

    std::vector<GameVariant> table = {
        {"good", "Good", "en", "windows", {{"DATA/game.dat", "900150983cd24fb0d6963f7d28e17f72", 3}}},
        {"badsize", "Bad size", "en", "windows", {{"data/game.dat", "", 4}}},
        {"badmd5", "Bad md5", "en", "windows", {{"data/game.dat", "00000000000000000000000000000000", -1}}},
    };
    auto results = detectFromTable("eng", table, tmp);
    CHECK(results.size() == 1);
    CHECK(!results.empty() && results[0].gameId == "good");

    std::filesystem::remove_all(tmp);
}

static void testConfig(const std::filesystem::path& tmp) {
    std::filesystem::create_directories(tmp);
    auto path = tmp / "test.ini";
    {
        Config c;
        CHECK(!c.load(path));
        c.set(Config::kGlobalSection, "last_target", "foo");
        c.set("foo", "path", "/games/foo bar");
        CHECK(!c.save());
    }
    Config c;
    CHECK(!c.load(path));
    CHECK(c.get("foo", "path") == "/games/foo bar");
    CHECK(c.targets().size() == 1);
    CHECK(c.get("foo", "missing", "dflt") == "dflt");
    std::filesystem::remove_all(tmp);
}

// All persistence fixtures below are synthetic, in an exclusively owned
// directory. Each failed save must preserve live bytes and allow a retry.
static std::string readBytes(const std::filesystem::path& path) {
    std::ifstream in(path, std::ios::binary);
    CHECK(in.is_open());
    return {std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>()};
}

static void writeBytes(const std::filesystem::path& path, const std::string& bytes) {
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    out << bytes;
    out.close();
    CHECK(!!out);
}

static void testConfigPersistence() {
    namespace fs = std::filesystem;
    const auto unique = std::chrono::steady_clock::now().time_since_epoch().count();
    const auto root = fs::temp_directory_path() / ("reluva_config_" + std::to_string(unique));
    if (!fs::create_directory(root)) {
        CHECK(false);
        return;
    }
    struct Cleanup {
        fs::path path;
        ~Cleanup() { std::error_code ec; fs::remove_all(path, ec); }
    } cleanup{root};

    const auto path = root / "settings.ini";
    const auto stage = root / "settings.ini.reluva-save.tmp";
    const std::string original = "; comment\r\n[ reluva ]\r\nlast_target=demo\r\n"
                                 "ignored\r\n[demo]\r\npath=old\r\npath=old=path\r\n";
    Config c;
    CHECK(!!c.save());
    CHECK(!!c.load(root / "missing-parent" / "settings.ini"));
    CHECK(!!c.save());
    CHECK(!c.load(path));
    CHECK(c.targets().empty());
    c.set("demo", "path", "new path=with equals");

    for (auto phase : {Config::SavePhase::Write, Config::SavePhase::Flush,
                       Config::SavePhase::Close, Config::SavePhase::Publish}) {
        bool reached = false;
        CHECK(!!c.save([&](Config::SavePhase p) { if (p == phase) { reached = true; return false; } return true; }));
        CHECK(reached);
        CHECK(!fs::exists(path));
        CHECK(!fs::exists(stage));
    }

    // A destination appearing after staging is not ours to overwrite.
    CHECK(!!c.save([&](Config::SavePhase p) {
        if (p == Config::SavePhase::Publish) writeBytes(path, original);
        return true;
    }));
    CHECK(readBytes(path) == original);
    CHECK(!fs::exists(stage));

    CHECK(!c.load(path));
    CHECK(c.get("demo", "path") == "old=path");
    CHECK(c.get("reluva", "last_target") == "demo");
    c.set("demo", "path", "new path=with equals");
    for (auto phase : {Config::SavePhase::Write, Config::SavePhase::Flush,
                       Config::SavePhase::Close, Config::SavePhase::Publish}) {
        bool reached = false;
        CHECK(!!c.save([&](Config::SavePhase p) { if (p == phase) { reached = true; return false; } return true; }));
        CHECK(reached);
        CHECK(readBytes(path) == original);
        CHECK(!fs::exists(stage));
        CHECK(c.get("demo", "path") == "new path=with equals");
    }

    writeBytes(stage, "unrelated staging file");
    CHECK(!!c.save());
    CHECK(readBytes(stage) == "unrelated staging file");
    CHECK(readBytes(path) == original);
    fs::remove(stage);
    fs::create_directory(stage);
    CHECK(!!c.save());
    CHECK(fs::is_directory(stage));
    CHECK(readBytes(path) == original);
    fs::remove(stage);

    // Links are rejected where the OS grants permission to create them.
    const auto link = root / "link.ini";
    std::error_code ec;
    fs::create_symlink(path, link, ec);
    if (!ec) {
        CHECK(!!c.load(link));
        CHECK(fs::is_symlink(link));
        CHECK(readBytes(path) == original);
        fs::remove(link);
        fs::create_symlink(path, stage, ec);
        if (!ec) {
            CHECK(!!c.save());
            CHECK(fs::is_symlink(stage));
            CHECK(readBytes(path) == original);
            fs::remove(stage);
        }
    } else {
        std::printf("Config symlink check skipped: creation unsupported or not permitted\n");
    }

    // A present but unreadable file must not be treated as a fresh config.
    const auto blocked = root / "blocked.ini";
    writeBytes(blocked, "[blocked]\nkey=value\n");
#ifdef _WIN32
    HANDLE lock = CreateFileW(blocked.c_str(), GENERIC_READ, 0, nullptr,
                              OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    CHECK(lock != INVALID_HANDLE_VALUE);
    if (lock != INVALID_HANDLE_VALUE) {
        CHECK(!!c.load(blocked));
        CHECK(CloseHandle(lock) != 0);
    }
#else
    fs::permissions(blocked, fs::perms::none, fs::perm_options::replace, ec);
    CHECK(!ec);
    if (!ec) {
        if (!std::ifstream(blocked)) {
            CHECK(!!c.load(blocked));
        } else {
            std::printf("Config unreadable-file check skipped: effective permissions allow reads\n");
        }
        fs::permissions(blocked, fs::perms::owner_read | fs::perms::owner_write,
                        fs::perm_options::replace, ec);
        CHECK(!ec);
    }
#endif
    CHECK(readBytes(blocked) == "[blocked]\nkey=value\n");
    CHECK(c.get("demo", "path") == "new path=with equals");

    CHECK(!!c.load(root));
    CHECK(!!c.load(root / "missing-parent" / "settings.ini"));
    CHECK(!!c.load(fs::path(std::string("invalid\0name", 12))));
#ifdef _WIN32
    CHECK(!!c.load(root / "NUL.ini"));
    CHECK(!!c.load(root / "settings.ini:stream"));
    CHECK(!!c.load(root / "trailing.ini."));
#endif
    CHECK(c.get("demo", "path") == "new path=with equals");
    CHECK(c.get("reluva", "last_target") == "demo");

    c.set("demo", "path", "bad\nvalue");
    CHECK(!!c.save());
    CHECK(readBytes(path) == original);
    c.set("demo", "path", " padded ");
    CHECK(!!c.save());
    CHECK(readBytes(path) == original);
    c.set("demo", "path", "new path=with equals");
    c.set("demo", "invalid=key", "x");
    CHECK(!!c.save());
    CHECK(readBytes(path) == original);
    c.removeSection("demo");
    c.set("demo", "path", "new path=with equals");
    CHECK(!c.save());
    CHECK(!fs::exists(stage));
    CHECK(readBytes(path) == "[demo]\npath=new path=with equals\n\n[reluva]\nlast_target=demo\n\n");
    Config reload;
    CHECK(!reload.load(path));
    CHECK(reload.get("demo", "path") == "new path=with equals");
    CHECK(reload.get("reluva", "last_target") == "demo");

    const auto fresh = root / "fresh.ini";
    CHECK(!reload.load(fresh));
    CHECK(reload.targets().empty());
    reload.set("generic", "path", "new installation");
    CHECK(!reload.save());
    CHECK(readBytes(fresh) == "[generic]\npath=new installation\n\n");
    CHECK(readBytes(path) == "[demo]\npath=new path=with equals\n\n[reluva]\nlast_target=demo\n\n");
}

static void testFlatFiles() {
    namespace disk = std::filesystem;
    using Status = fs::FlatStatus;
    const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
    const auto root = disk::temp_directory_path() / ("reluva_flat_" + std::to_string(stamp));
    if (!disk::create_directory(root)) { CHECK(false); return; }
    struct Cleanup {
        disk::path path;
        ~Cleanup() { std::error_code ec; disk::remove_all(path, ec); }
    } cleanup{root};
    const auto selectedPath = root / "SAMPLE.DAT";
    writeBytes(selectedPath, "abc");
    auto found = fs::resolveFlatFile(root, "sample.dat");
    CHECK(found.status == Status::Found && found.path == selectedPath && found.error.empty());
    std::vector<uint8_t> bytes{0xaa};
    std::string error = "stale";
    CHECK(fs::readSelectedFile(found, bytes, error, 3));
    CHECK(std::string(bytes.begin(), bytes.end()) == "abc" && error.empty());
    CHECK(!fs::readSelectedFile(found, bytes, error, 2));
    CHECK(bytes.empty() && !error.empty());
    auto missing = fs::resolveFlatFile(root, "missing.dat");
    CHECK(missing.status == Status::Missing && missing.path.empty() && !missing.error.empty());
    CHECK(fs::resolveFlatFile(root / "absent", "sample.dat").status == Status::Inaccessible);
    CHECK(fs::resolveFlatFile(selectedPath, "sample.dat").status == Status::Inaccessible);
    CHECK(fs::resolveFlatFile({}, "sample.dat").status == Status::Invalid);
    CHECK(fs::resolveFlatFile(disk::path(std::string("bad\0root", 8)), "sample.dat").status == Status::Invalid);
    for (const auto& name : {std::string{}, std::string(".."), std::string("a/b"),
         std::string("a\\b"), std::string("a:b"), std::string("a\0b", 3),
         std::string("NUL.txt"), std::string("COM1.bin"), std::string("a."),
         std::string("a "), std::string("a*")}) {
        auto invalid = fs::resolveFlatFile(root, name);
        CHECK(invalid.status == Status::Invalid && invalid.path.empty() && !invalid.error.empty());
    }

    // Create distinct case variants only if the fixture filesystem supports them.
    const auto lower = root / "sample.dat";
    if (!disk::exists(lower)) {
        writeBytes(lower, "other");
        for (const char* name : {"sample.dat", "SAMPLE.DAT", "Sample.Dat"}) {
            auto collision = fs::resolveFlatFile(root, name);
            CHECK(collision.status == Status::Ambiguous && collision.path.empty());
        }
        disk::remove(lower);
        disk::create_directory(lower);
        CHECK(fs::resolveFlatFile(root, "SAMPLE.DAT").status == Status::Ambiguous);
        disk::remove(lower);
    } else {
        std::printf("M514 case collision check skipped: case-insensitive fixture filesystem\n");
    }

    disk::create_directory(root / "FOLDER.DAT");
    CHECK(fs::resolveFlatFile(root, "folder.dat").status == Status::Invalid);
    std::error_code ec;
    disk::create_symlink(selectedPath, root / "LINK.DAT", ec);
    if (!ec) {
        CHECK(fs::resolveFlatFile(root, "link.dat").status == Status::Invalid);
        disk::create_symlink(root / "absent", root / "DANGLING.DAT", ec);
        if (!ec) CHECK(fs::resolveFlatFile(root, "dangling.dat").status == Status::Invalid);
    } else {
        std::printf("M514 link check skipped: creation unsupported or not permitted\n");
    }

#ifndef _WIN32
    const auto denied = root / "denied";
    disk::create_directory(denied);
    disk::permissions(denied, disk::perms::none, disk::perm_options::replace, ec);
    CHECK(!ec);
    if (!ec) {
        std::error_code probe;
        disk::directory_iterator it(denied, probe);
        if (probe)
            CHECK(fs::resolveFlatFile(denied, "sample.dat").status == Status::Inaccessible);
        else
            std::printf("M514 directory permissions check skipped: effective access allowed\n");
        disk::permissions(denied, disk::perms::owner_all, disk::perm_options::replace, ec);
        CHECK(!ec);
    }
#endif
    disk::remove(selectedPath);
    CHECK(fs::inspectSelectedFile(found.path).status == Status::Inaccessible);
    bytes = {0xaa};
    CHECK(!fs::readSelectedFile(found, bytes, error, 100));
    CHECK(bytes.empty() && !error.empty());
    disk::create_directory(selectedPath);
    CHECK(!fs::readSelectedFile(found, bytes, error, 100));
    CHECK(bytes.empty() && !error.empty());
    disk::remove(selectedPath);
    writeBytes(selectedPath, "");
    const auto empty = fs::resolveFlatFile(root, "sample.dat");
    CHECK(fs::readSelectedFile(empty, bytes, error, 0) && bytes.empty() && error.empty());
}

static void testUtf16() {
    const uint16_t hello[] = {'H', 'i', ' ', 0x00e9, 0x20ac, 0xd83d, 0xde80}; // e-acute, euro, rocket
    CHECK(text::utf16leToUtf8(hello, 7) == "Hi \xc3\xa9\xe2\x82\xac\xf0\x9f\x9a\x80");
    const uint16_t lone[] = {0xd800, 'x'};
    CHECK(text::utf16leToUtf8(lone, 2) == "\xef\xbf\xbdx");
    CHECK(text::utf16leToUtf8(nullptr, 0).empty());
}

int main() {
    auto tmp = std::filesystem::temp_directory_path() / "reluva_tests";
    testMd5();
    testUtf16();
    testFsAndDetection(tmp / "fs");
    testConfig(tmp / "cfg");
    testConfigPersistence();
    testFlatFiles();
    if (failures)
        std::fprintf(stderr, "%d check(s) failed\n", failures);
    else
        std::printf("All tests passed\n");
    return failures ? 1 : 0;
}
