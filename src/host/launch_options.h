// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 The Reluva contributors

#pragma once

#include "common/types.h"

#include <filesystem>
#include <functional>
#include <optional>
#include <span>
#include <string_view>

namespace reluva {
class Config;

struct LaunchOptions {
    bool hashMode = false;
    std::optional<std::string> configPath;
    std::optional<std::string> directTarget;
};

// Arguments exclude argv[0]. Leading --hash retains the historical
// interpretation of every remaining token as a filename. Otherwise accept
// at most one --config FILE and one target; -- ends option parsing.
// Failure leaves the caller's output unchanged.
Error parseLaunchOptions(std::span<const std::string_view> args, LaunchOptions& out);

// The platform provides the default path lazily. An explicit profile must
// never request that path or fall back to it after failure. Config::load
// retains its existing transactional semantics and filesystem constraints.
using DefaultConfigPath = std::function<Error(std::filesystem::path&)>;
Error loadLaunchConfig(const LaunchOptions& options, Config& config,
                       const DefaultConfigPath& defaultPath);
} // namespace reluva
