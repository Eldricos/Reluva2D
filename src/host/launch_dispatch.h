// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once

#include "engines/engine.h"
#include <functional>
#include <optional>
#include <string_view>

namespace reluva {
class Config;

// Mapping shared by the launcher and direct CLI. The built-in testbed remains
// a separate explicit choice; it does not depend on a configured section.
std::optional<GameTarget> configuredTarget(const Config& config, const std::string& name);
GameTarget testbedTarget();

// All platform presentation and registry access remain outside the dispatcher.
// The engine resolver and (for interactive mode) nextTarget are required;
// other hooks are optional. Quit is sticky in the platform implementation.
struct HostHooks {
    std::function<const MetaEngine*(std::string_view)> resolveEngine;
    std::function<std::optional<GameTarget>()> nextTarget;
    std::function<bool()> quitRequested;
    std::function<void(const GameTarget&, const MetaEngine&)> starting;
    std::function<void(const std::string&)> launcherStatus;
    std::function<void(const std::string&)> directError;
};

// Direct mode makes at most one dispatch attempt and returns nonzero on
// invalid target/engine, factory failure or engine error. Interactive mode
// returns to the launcher after recoverable errors until quit/no selection.
// Successfully constructed engines are destroyed before status/nextTarget;
// backend audio is stopped before destruction even if run failed.
int runHost(System& system, const Config& config,
            const std::optional<std::string>& directName, const HostHooks& hooks);
} // namespace reluva
