// SPDX-License-Identifier: GPL-3.0-or-later
#include "host/launch_dispatch.h"
#include "common/config.h"

#include <exception>

namespace reluva {

std::optional<GameTarget> configuredTarget(const Config& config, const std::string& name) {
    if (name.empty() || name == Config::kGlobalSection || !config.hasSection(name))
        return std::nullopt;
    return GameTarget{name, config.get(name, "engine"), config.get(name, "gameid"),
                      config.get(name, "description", name), config.get(name, "path"),
                      config.get(name, "cd_path")};
}

GameTarget testbedTarget() {
    return GameTarget{"testbed", "testbed", "testbed", "Testbed", {}, {}};
}

namespace {
bool quitting(const HostHooks& hooks) {
    return hooks.quitRequested && hooks.quitRequested();
}

Error dispatch(System& system, const GameTarget& target, const HostHooks& hooks) {
    // Paths and game-specific constraints remain the engine's responsibility.
    if (target.target.empty() || target.target == Config::kGlobalSection ||
        target.engineId.empty() || target.gameId.empty())
        return Error::fail("Invalid target '" + target.target + "': missing or reserved launch fields");
    const MetaEngine* meta = hooks.resolveEngine ? hooks.resolveEngine(target.engineId) : nullptr;
    if (!meta)
        return Error::fail("Unknown engine '" + target.engineId + "' for " + target.target);

    if (hooks.starting) hooks.starting(target, *meta);
    std::unique_ptr<Engine> engine;
    Error result;
    try {
        engine = meta->create(system, target);
        if (!engine)
            result = Error::fail("Engine factory returned no instance");
        else
            result = engine->run();
    } catch (const std::exception& e) {
        result = Error::fail(std::string(engine ? "Engine execution failed: " : "Engine creation failed: ") + e.what());
    } catch (...) {
        result = Error::fail(engine ? "Engine execution failed with an unknown exception"
                                   : "Engine creation failed with an unknown exception");
    }
    // Audio callbacks may refer to the engine. Stop them before disposing
    // of the instance, including on failed runs or factory failures.
    system.stopAudio();
    engine.reset();
    if (result && result.message.empty()) result.message = "Engine failed without a diagnostic";
    return result;
}
}

int runHost(System& system, const Config& config,
            const std::optional<std::string>& directName, const HostHooks& hooks) {
    if (directName) {
        const auto target = *directName == "testbed"
            ? std::optional<GameTarget>{testbedTarget()}
            : configuredTarget(config, *directName);
        if (!target) {
            if (hooks.directError) hooks.directError("Unknown target '" + *directName + "'");
            return 1;
        }
        if (quitting(hooks)) return 0;
        const auto result = dispatch(system, *target, hooks);
        if (result && hooks.directError) hooks.directError(result.message);
        return result ? 1 : 0;
    }

    while (!quitting(hooks)) {
        const auto target = hooks.nextTarget ? hooks.nextTarget() : std::nullopt;
        // Quit wins over a selection from the same launcher iteration.
        if (!target || quitting(hooks)) break;
        const auto result = dispatch(system, *target, hooks);
        if (quitting(hooks)) break;
        if (hooks.launcherStatus) {
            const auto& label = target->description.empty() ? target->target : target->description;
            hooks.launcherStatus(result ? label + ": " + result.message
                                        : "Returned from " + label);
        }
    }
    return 0;
}

} // namespace reluva
