// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 The Reluva contributors

#include "common/fs.h"
#include "common/md5.h"

#include <algorithm>
#include <cctype>
#include <fstream>
#include <limits>
#include <system_error>
#include <utility>
#ifdef _WIN32
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#endif
#include <vector>

namespace reluva::fs {

std::string toLower(std::string_view s) {
    std::string out(s);
    std::transform(out.begin(), out.end(), out.begin(),
                   [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
    return out;
}

static std::optional<stdfs::path> findEntry(const stdfs::path& dir, const std::string& lowerName) {
    std::error_code ec;
    for (stdfs::directory_iterator it(dir, ec), end; !ec && it != end; it.increment(ec)) {
        if (toLower(it->path().filename().string()) == lowerName)
            return it->path();
    }
    return std::nullopt;
}

std::optional<stdfs::path> findFile(const stdfs::path& dir, std::string_view relative) {
    stdfs::path current = dir;
    size_t start = 0;
    while (start <= relative.size()) {
        size_t slash = relative.find('/', start);
        if (slash == std::string_view::npos)
            slash = relative.size();
        std::string_view part = relative.substr(start, slash - start);
        if (!part.empty()) {
            auto found = findEntry(current, toLower(part));
            if (!found)
                return std::nullopt;
            current = *found;
        }
        start = slash + 1;
    }
    std::error_code ec;
    if (!stdfs::is_regular_file(current, ec))
        return std::nullopt;
    return current;
}

namespace {
std::string asciiFold(std::string_view s) {
    std::string out(s);
    for (char& c : out)
        if (c >= 'A' && c <= 'Z') c = char(c + ('a' - 'A'));
    return out;
}
std::string utf8Name(const stdfs::path& path) {
    const auto s = path.u8string();
    return std::string(s.begin(), s.end());
}
FlatResult flatFailure(FlatStatus status, std::string error) {
    return {status, {}, std::move(error)};
}
}

bool validFlatName(std::string_view name) {
    if (name.empty() || name == "." || name == ".." ||
        name.find_first_of("/\\:<>|?*\"") != std::string_view::npos ||
        name.back() == '.' || name.back() == ' ')
        return false;
    for (unsigned char c : name)
        if (c < 32 || c == 127) return false;
    auto base = asciiFold(name.substr(0, name.find('.')));
    while (!base.empty() && base.back() == ' ') base.pop_back();
    if (base == "con" || base == "prn" || base == "aux" || base == "nul" ||
        base == "conin$" || base == "conout$") return false;
    if (base.starts_with("com") || base.starts_with("lpt")) {
        const auto suffix = base.substr(3);
        if ((suffix.size() == 1 && suffix[0] >= '1' && suffix[0] <= '9') ||
            suffix == "\xc2\xb9" || suffix == "\xc2\xb2" || suffix == "\xc2\xb3")
            return false;
    }
    return true;
}

FlatResult inspectSelectedFile(const stdfs::path& path) {
    if (path.empty() || !path.is_absolute() ||
        path.native().find(stdfs::path::value_type{}) != stdfs::path::string_type::npos)
        return flatFailure(FlatStatus::Invalid, "invalid selected file path");
    std::error_code ec;
    const auto status = stdfs::symlink_status(path, ec);
    if (ec || status.type() == stdfs::file_type::not_found)
        return flatFailure(FlatStatus::Inaccessible, "cannot inspect selected file" +
                           (ec ? ": " + ec.message() : std::string{}));
    if (!stdfs::is_regular_file(status))
        return flatFailure(FlatStatus::Invalid, "selected entry is not a regular file (links unsupported)");
#ifdef _WIN32
    const auto attrs = GetFileAttributesW(path.c_str());
    if (attrs == INVALID_FILE_ATTRIBUTES)
        return flatFailure(FlatStatus::Inaccessible, "cannot inspect selected file attributes");
    if ((attrs & FILE_ATTRIBUTE_REPARSE_POINT) != 0)
        return flatFailure(FlatStatus::Invalid, "selected entry is a reparse point");
#endif
    return {FlatStatus::Found, path, {}};
}

FlatResult resolveFlatFile(const stdfs::path& root, std::string_view name) {
    if (!validFlatName(name))
        return flatFailure(FlatStatus::Invalid, "invalid flat resource name");
    if (root.empty() || root.native().find(stdfs::path::value_type{}) != stdfs::path::string_type::npos)
        return flatFailure(FlatStatus::Invalid, "invalid source directory");
    std::error_code ec;
    const auto absolute = stdfs::absolute(root, ec);
    if (ec)
        return flatFailure(FlatStatus::Inaccessible, "cannot resolve source directory: " + ec.message());
    stdfs::directory_iterator it(absolute, ec), end;
    const auto folded = asciiFold(name);
    stdfs::path selected;
    bool ambiguous = false;
    for (; !ec && it != end; it.increment(ec)) {
        // Match names before checking the type. A directory or link with
        // the same folded name must not hide a collision with a regular file.
        try {
            if (asciiFold(utf8Name(it->path().filename())) == folded) {
                if (!selected.empty()) ambiguous = true;
                else selected = it->path();
            }
        } catch (const stdfs::filesystem_error&) {
            return flatFailure(FlatStatus::Inaccessible, "cannot convert source entry filename");
        }
    }
    if (ec)
        return flatFailure(FlatStatus::Inaccessible, "cannot scan source directory: " + ec.message());
    if (ambiguous)
        return flatFailure(FlatStatus::Ambiguous, "ambiguous case-insensitive resource name");
    if (selected.empty())
        return flatFailure(FlatStatus::Missing, "resource not found");
    return inspectSelectedFile(selected);
}

bool readSelectedFile(const FlatResult& selected, std::vector<uint8_t>& bytes,
                      std::string& error, uint64_t maxBytes) {
    bytes.clear();
    if (selected.status != FlatStatus::Found) {
        error = selected.error.empty() ? "no selected file" : selected.error;
        return false;
    }
    const auto checked = inspectSelectedFile(selected.path);
    if (checked.status != FlatStatus::Found) { error = checked.error; return false; }
    std::error_code ec;
    const auto size = stdfs::file_size(checked.path, ec);
    if (ec) { error = "cannot read selected file size: " + ec.message(); return false; }
    if (size > maxBytes || size > uint64_t(std::numeric_limits<std::streamsize>::max()) ||
        size > uint64_t(std::numeric_limits<size_t>::max())) {
        error = "loose resource exceeds memory limit"; return false;
    }
    std::ifstream f(checked.path, std::ios::binary);
    if (!f) { error = "cannot open loose resource"; return false; }
    std::vector<uint8_t> data(static_cast<size_t>(size));
    if (size && !f.read(reinterpret_cast<char*>(data.data()), static_cast<std::streamsize>(size))) {
        error = "cannot read loose resource"; return false;
    }
    if (f.peek() != std::char_traits<char>::eof() || !f.eof() || f.bad()) {
        error = "loose resource changed size or read failed"; return false;
    }
    bytes = std::move(data);
    error.clear();
    return true;
}

std::optional<std::string> md5File(const stdfs::path& file, uint64_t maxBytes) {
    std::ifstream in(file, std::ios::binary);
    if (!in)
        return std::nullopt;

    Md5 md5;
    std::vector<char> buf(64 * 1024);
    uint64_t remaining = maxBytes ? maxBytes : UINT64_MAX;
    while (remaining > 0 && in) {
        auto want = static_cast<std::streamsize>(std::min<uint64_t>(buf.size(), remaining));
        in.read(buf.data(), want);
        std::streamsize got = in.gcount();
        if (got <= 0)
            break;
        md5.update(buf.data(), static_cast<size_t>(got));
        remaining -= static_cast<uint64_t>(got);
    }
    if (in.bad())
        return std::nullopt;
    return md5.hexDigest();
}

} // namespace reluva::fs
