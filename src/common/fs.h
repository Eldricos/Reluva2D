// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 The Reluva contributors

#pragma once

#include <cstdint>
#include <filesystem>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace reluva::fs {

namespace stdfs = std::filesystem;

std::string toLower(std::string_view s);

// Find a file under `dir` ignoring case, as old Windows/DOS games expect.
// `relative` may contain '/' separated components ("data/sound.bin").
std::optional<stdfs::path> findFile(const stdfs::path& dir, std::string_view relative);

// Strict flat resource lookup. ASCII-only case folding, no traversal or
// aliases; ambiguity includes any matching directory entry, not just files.
enum class FlatStatus { Found, Missing, Ambiguous, Invalid, Inaccessible };
struct FlatResult {
    FlatStatus status = FlatStatus::Missing;
    stdfs::path path; // absolute selected path, populated only on Found
    std::string error;
};
bool validFlatName(std::string_view name);
FlatResult resolveFlatFile(const stdfs::path& root, std::string_view name);
// Recheck the exact selected leaf, without rescanning or following links.
// A lost selected file is Inaccessible, not a new lookup miss.
FlatResult inspectSelectedFile(const stdfs::path& path);
bool readSelectedFile(const FlatResult& selected, std::vector<uint8_t>& bytes,
                      std::string& error, uint64_t maxBytes);

// MD5 (hex) of the first `maxBytes` bytes of a file, or of the whole file
// when maxBytes is 0. Returns nullopt if the file can't be read.
std::optional<std::string> md5File(const stdfs::path& file, uint64_t maxBytes);

} // namespace reluva::fs
