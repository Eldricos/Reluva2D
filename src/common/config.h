// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 The Reluva contributors

#pragma once

#include "common/types.h"

#include <filesystem>
#include <functional>
#include <map>
#include <string>
#include <vector>

namespace reluva {

// INI-style settings file. The [reluva] section holds global settings; every
// other section is a game target (one installed game the user added).
class Config {
public:
    static constexpr const char* kGlobalSection = "reluva";

    // Missing file in an existing directory is a fresh config. Errors leave
    // the prior path and contents intact; a failed initial load cannot save.
    Error load(const std::filesystem::path& path);
    // Checked sibling staging and publication; never truncates the live file.
    Error save() const;
    // Deterministic failure seam for tests. Return false before a phase to
    // simulate failure; callbacks must not manipulate the staging file.
    enum class SavePhase { Write, Flush, Close, Publish };
    using SaveCheck = std::function<bool(SavePhase)>;
    Error save(const SaveCheck& beforePhase) const;

    std::string get(const std::string& section, const std::string& key,
                    const std::string& fallback = {}) const;
    void set(const std::string& section, const std::string& key, const std::string& value);

    bool hasSection(const std::string& section) const;
    void removeSection(const std::string& section);
    std::vector<std::string> targets() const;

private:
    std::filesystem::path path_;
    std::map<std::string, std::map<std::string, std::string>> sections_;
};

} // namespace reluva
