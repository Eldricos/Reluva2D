// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 The Reluva contributors

#include "common/config.h"

#include <cstdio>
#include <fstream>
#include <sstream>
#include <system_error>
#include <utility>

#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#include <fcntl.h>
#include <io.h>
#include <sys/stat.h>
#else
#include <fcntl.h>
#include <unistd.h>
#ifdef __linux__
#include <linux/fs.h>
#include <sys/syscall.h>
#endif
#endif

namespace reluva {
namespace {
namespace fs = std::filesystem;
using Sections = std::map<std::string, std::map<std::string, std::string>>;

std::string trim(const std::string& s) {
    const char* ws = " \t\r\n";
    size_t b = s.find_first_not_of(ws);
    if (b == std::string::npos)
        return {};
    size_t e = s.find_last_not_of(ws);
    return s.substr(b, e - b + 1);
}

// Preserve the established permissive INI grammar (comments and unknown
// lines ignored, whitespace trimmed, duplicate keys last-wins).
bool parse(std::istream& in, Sections& sections) {
    std::string line, section;
    while (std::getline(in, line)) {
        line = trim(line);
        if (line.empty() || line[0] == '#' || line[0] == ';')
            continue;
        if (line.front() == '[' && line.back() == ']') {
            section = trim(line.substr(1, line.size() - 2));
            sections[section];
            continue;
        }
        size_t eq = line.find('=');
        if (eq == std::string::npos || section.empty())
            continue;
        sections[section][trim(line.substr(0, eq))] = trim(line.substr(eq + 1));
    }
    return in.eof() && !in.bad();
}

bool hasControl(const std::string& value) {
    return value.find_first_of("\r\n") != std::string::npos ||
           value.find('\0') != std::string::npos;
}

bool serialize(const Sections& sections, std::string& bytes) {
    std::ostringstream stream;
    for (const auto& [name, values] : sections) {
        if (hasControl(name)) return false;
        stream << '[' << name << "]\n";
        for (const auto& [k, v] : values) {
            if (hasControl(k) || hasControl(v)) return false;
            stream << k << '=' << v << '\n';
        }
        stream << '\n';
    }
    if (!stream) return false;
    bytes = stream.str();
    // Reject values that cannot be represented losslessly by our existing
    // grammar (e.g. newlines, comments-as-keys, or trimmed whitespace).
    std::istringstream roundtrip(bytes);
    Sections decoded;
    return parse(roundtrip, decoded) && decoded == sections;
}

bool validPath(const fs::path& path) {
    if (path.empty() || path.filename().empty() || path.filename() == "." ||
        path.filename() == ".." ||
        path.native().find(static_cast<fs::path::value_type>(0)) != fs::path::string_type::npos)
        return false;
#ifdef _WIN32
    if (path.has_root_name() != path.has_root_directory()) return false;
    const auto native = path.native();
    if (native.rfind(L"\\\\?\\", 0) == 0 || native.rfind(L"\\\\.\\", 0) == 0)
        return false;
    for (const auto& part : path.relative_path()) {
        auto name = part.native();
        if (name.empty() || name == L"." || name == L"..") continue;
        if (name.find_first_of(L":*?<>|\"") != std::wstring::npos ||
            name.back() == L'.' || name.back() == L' ') return false;
        name.resize(name.find(L'.') == std::wstring::npos ? name.size() : name.find(L'.'));
        while (!name.empty() && name.back() == L' ') name.pop_back();
        for (auto& c : name) if (c >= L'a' && c <= L'z') c = wchar_t(c - L'a' + L'A');
        if (name == L"CON" || name == L"PRN" || name == L"AUX" || name == L"NUL" ||
            name == L"CONIN$" || name == L"CONOUT$") return false;
        if (name.size() == 4 && (name.substr(0, 3) == L"COM" || name.substr(0, 3) == L"LPT") &&
            std::wstring(L"123456789\u00b9\u00b2\u00b3").find(name[3]) != std::wstring::npos) return false;
    }
#endif
    return true;
}

std::string pathText(const fs::path& path) {
    const auto utf8 = path.u8string();
    return std::string(utf8.begin(), utf8.end());
}

enum class FileKind { Missing, Regular, Invalid };
FileKind inspect(const fs::path& path) {
    std::error_code ec;
    const auto status = fs::symlink_status(path, ec);
    if (ec == std::errc::no_such_file_or_directory) return FileKind::Missing;
    if (ec) return FileKind::Invalid;
    if (status.type() == fs::file_type::not_found) return FileKind::Missing;
    if (!fs::is_regular_file(status)) return FileKind::Invalid;
#ifdef _WIN32
    const DWORD attrs = GetFileAttributesW(path.c_str());
    if (attrs == INVALID_FILE_ATTRIBUTES || (attrs & FILE_ATTRIBUTE_REPARSE_POINT))
        return FileKind::Invalid;
#endif
    return FileKind::Regular;
}

bool validParent(const fs::path& path) {
    std::error_code ec;
    return fs::is_directory(path.parent_path(), ec) && !ec;
}

// One fixed sibling, created exclusively. Never open/truncate or delete an
// existing staging file. The guard only cleans up a file this call created.
struct Stage {
    fs::path path;
    std::FILE* file = nullptr;
    bool owned = false;
    explicit Stage(fs::path p) : path(std::move(p)) {}
    Stage(const Stage&) = delete;
    Stage& operator=(const Stage&) = delete;
    ~Stage() {
        if (file) std::fclose(file);
        if (owned) { std::error_code ec; fs::remove(path, ec); }
    }
    bool create() {
#ifdef _WIN32
        const int fd = _wopen(path.c_str(), _O_WRONLY | _O_CREAT | _O_EXCL | _O_BINARY | _O_NOINHERIT,
                              _S_IREAD | _S_IWRITE);
#else
        const int fd = ::open(path.c_str(), O_WRONLY | O_CREAT | O_EXCL, 0600);
#endif
        if (fd < 0) return false;
        owned = true;
#ifdef _WIN32
        file = _fdopen(fd, "wb");
        if (!file) _close(fd);
#else
        file = ::fdopen(fd, "wb");
        if (!file) ::close(fd);
#endif
        return file != nullptr;
    }
    bool close() {
        auto* handle = file;
        file = nullptr;
        return std::fclose(handle) == 0;
    }
};

bool publish(const fs::path& staged, const fs::path& destination, FileKind expected) {
    // Stable, caller-controlled directory model. Recheck for ordinary
    // collisions; new-file publication is atomic no-replace.
    if (inspect(destination) != expected) return false;
#ifdef _WIN32
    return MoveFileExW(staged.c_str(), destination.c_str(),
                       expected == FileKind::Regular ? MOVEFILE_REPLACE_EXISTING : 0) != 0;
#else
    if (expected == FileKind::Regular) {
        std::error_code ec;
        fs::rename(staged, destination, ec);
        return !ec;
    }
#if defined(__linux__) && defined(SYS_renameat2) && defined(RENAME_NOREPLACE)
    return ::syscall(SYS_renameat2, AT_FDCWD, staged.c_str(), AT_FDCWD,
                     destination.c_str(), RENAME_NOREPLACE) == 0;
#else
    // No overwrite fallback for a platform without the required primitive.
    return false;
#endif
#endif
}
} // namespace

Error Config::load(const fs::path& path) {
    if (!validPath(path)) return Error::fail("Invalid configuration path");
    std::error_code ec;
    auto absolute = fs::absolute(path, ec);
    if (ec || !validParent(absolute))
        return Error::fail("Cannot inspect configuration directory: " + pathText(path));
    const auto kind = inspect(absolute);
    if (kind == FileKind::Invalid)
        return Error::fail("Configuration is not an accessible regular file: " + pathText(path));
    Sections loaded;
    if (kind == FileKind::Regular) {
        std::ifstream in(absolute, std::ios::binary);
        if (!in || !parse(in, loaded))
            return Error::fail("Cannot read configuration: " + pathText(path));
    }
    path_ = std::move(absolute);
    sections_ = std::move(loaded);
    return Error::success();
}

Error Config::save() const { return save({}); }

Error Config::save(const SaveCheck& beforePhase) const {
    if (!validPath(path_) || !validParent(path_))
        return Error::fail("Invalid configuration destination");
    const auto kind = inspect(path_);
    if (kind == FileKind::Invalid)
        return Error::fail("Configuration destination is not an accessible regular file: " + pathText(path_));
    std::string bytes;
    if (!serialize(sections_, bytes))
        return Error::fail("Configuration contains values that cannot be represented in INI");
    auto sibling = path_;
    sibling += ".reluva-save.tmp";
    Stage stage(std::move(sibling));
    if (!stage.create())
        return Error::fail("Cannot exclusively create configuration staging file: " + pathText(stage.path));
    const auto permitted = [&](SavePhase phase) { return !beforePhase || beforePhase(phase); };
    if (!permitted(SavePhase::Write) ||
        std::fwrite(bytes.data(), 1, bytes.size(), stage.file) != bytes.size())
        return Error::fail("Cannot write configuration staging file: " + pathText(stage.path));
    if (!permitted(SavePhase::Flush) || std::fflush(stage.file) != 0)
        return Error::fail("Cannot flush configuration staging file: " + pathText(stage.path));
    if (!permitted(SavePhase::Close) || !stage.close())
        return Error::fail("Cannot close configuration staging file: " + pathText(stage.path));
    if (!permitted(SavePhase::Publish) || !publish(stage.path, path_, kind))
        return Error::fail("Cannot publish configuration: " + pathText(path_) + "; staging path: " + pathText(stage.path));
    stage.owned = false;
    return Error::success();
}

std::string Config::get(const std::string& section, const std::string& key,
                        const std::string& fallback) const {
    auto s = sections_.find(section);
    if (s == sections_.end())
        return fallback;
    auto v = s->second.find(key);
    return v == s->second.end() ? fallback : v->second;
}

void Config::set(const std::string& section, const std::string& key, const std::string& value) {
    sections_[section][key] = value;
}

bool Config::hasSection(const std::string& section) const { return sections_.count(section) != 0; }

void Config::removeSection(const std::string& section) { sections_.erase(section); }

std::vector<std::string> Config::targets() const {
    std::vector<std::string> out;
    for (const auto& [name, values] : sections_)
        if (name != kGlobalSection)
            out.push_back(name);
    return out;
}

} // namespace reluva
