// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 The Reluva contributors

#include "host/launch_options.h"
#include "common/config.h"

#include <exception>
#include <utility>

namespace reluva {
Error parseLaunchOptions(std::span<const std::string_view> args, LaunchOptions& out) {
    LaunchOptions parsed;
    if (!args.empty() && args.front() == "--hash") {
        parsed.hashMode = true;
        out = std::move(parsed);
        return Error::success();
    }

    bool positional = false;
    for (size_t i = 0; i < args.size(); ++i) {
        const auto arg = args[i];
        if (!positional && arg == "--") {
            if (i + 1 == args.size()) return Error::fail("Expected a target after --");
            positional = true;
        } else if (!positional && arg == "--config") {
            if (parsed.configPath) return Error::fail("Duplicate --config option");
            if (i + 1 == args.size() || args[i + 1].empty() || args[i + 1].starts_with("--"))
                return Error::fail("--config requires a file path");
            parsed.configPath = std::string(args[++i]);
        } else if (!positional && arg.starts_with("--")) {
            return Error::fail("Unknown option: " + std::string(arg));
        } else {
            if (arg.empty()) return Error::fail("Target must not be empty");
            if (parsed.directTarget) return Error::fail("Expected at most one target");
            parsed.directTarget = std::string(arg);
        }
    }
    out = std::move(parsed);
    return Error::success();
}

Error loadLaunchConfig(const LaunchOptions& options, Config& config,
                       const DefaultConfigPath& defaultPath) {
    if (options.hashMode) return Error::fail("Hash mode does not load configuration");
    std::filesystem::path path;
    if (options.configPath) {
        try {
            const auto& bytes = *options.configPath;
            path = std::filesystem::path(std::u8string(bytes.begin(), bytes.end()));
        } catch (const std::exception& e) {
            return Error::fail(std::string("Invalid explicit configuration path: ") + e.what());
        }
    } else {
        if (!defaultPath) return Error::fail("No default configuration path provider");
        if (Error err = defaultPath(path)) return err;
    }
    return config.load(path);
}
} // namespace reluva
