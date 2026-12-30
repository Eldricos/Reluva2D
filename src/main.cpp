// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 The Reluva contributors

#include "backends/sdl3/sdl_system.h"
#include "common/config.h"
#include "common/detection.h"
#include "common/fs.h"
#include "engines/registry.h"
#include "host/launch_dispatch.h"
#include "host/launch_options.h"
#include "launcher/launcher.h"

#include <SDL3/SDL_main.h>

#include <cstdio>
#include <filesystem>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

namespace reluva { void registerStafuRuntimeUi(); }
using namespace reluva;

static Error defaultConfigPath(std::filesystem::path& path) {
    std::filesystem::path dir;
    if (char* pref = SDL_GetPrefPath("reluva", "reluva")) {
        dir = std::filesystem::u8path(pref);
        SDL_free(pref);
    }
    if (dir.empty())
        return Error::fail(std::string("Cannot locate configuration directory: ") + SDL_GetError());
    path = dir / "reluva.ini";
    return Error::success();
}

// `reluva --hash <file>...` prints detection signatures for building tables.
static int printHashes(int argc, char** argv) {
    for (int i = 2; i < argc; ++i) {
        std::error_code ec;
        auto size = std::filesystem::file_size(argv[i], ec);
        auto md5 = fs::md5File(argv[i], kDetectionHashBytes);
        if (ec || !md5) {
            std::fprintf(stderr, "%s: cannot read\n", argv[i]);
            continue;
        }
        std::printf("{\"%s\", \"%s\", %llu},\n", std::filesystem::path(argv[i]).filename().string().c_str(),
                    md5->c_str(), static_cast<unsigned long long>(size));
    }
    return 0;
}

int main(int argc, char** argv) {
    std::vector<std::string_view> args;
    for (int i = 1; i < argc; ++i) args.emplace_back(argv[i]);
    LaunchOptions options;
    if (Error err = parseLaunchOptions(args, options)) {
        std::fprintf(stderr, "%s\nUsage: reluva [--config <file>] [target]\n"
                            "       reluva --hash <files...>\n", err.message.c_str());
        return 1;
    }
    if (options.hashMode) return printHashes(argc, argv);

    SdlSystem system;
    if (Error err = system.init()) {
        SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_ERROR, "Reluva", err.message.c_str(), nullptr);
        SDL_Log("%s", err.message.c_str());
        return 1;
    }

    Config config;
    Error configError = loadLaunchConfig(options, config, defaultConfigPath);
    if (configError) {
        std::fprintf(stderr, "%s\n", configError.message.c_str());
        SDL_Log("%s", configError.message.c_str());
        SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_ERROR, "Reluva", configError.message.c_str(), nullptr);
        return 1;
    }

    if (options.configPath) SDL_Log("Using explicit configuration: %s", options.configPath->c_str());

    // Keep ImGui initialized for valid direct runs as well as launcher mode.
    // Invalid target/engine requests never need to construct the launcher.
    std::unique_ptr<Launcher> launcher;
    const auto ensureLauncher = [&]() -> Launcher& {
        if (!launcher) launcher = std::make_unique<Launcher>(system, config);
        return *launcher;
    };
    registerStafuRuntimeUi();
    HostHooks hooks;
    hooks.resolveEngine = findEngine;
    hooks.nextTarget = [&] { return ensureLauncher().run(); };
    hooks.quitRequested = [&] { return system.quitRequested(); };
    hooks.starting = [&](const GameTarget& target, const MetaEngine& meta) {
        ensureLauncher();
        SDL_Log("Starting %s (%s)", target.description.c_str(), meta.name());
    };
    hooks.launcherStatus = [&](const std::string& status) { ensureLauncher().setStatus(status); };
    hooks.directError = [](const std::string& error) { std::fprintf(stderr, "%s\n", error.c_str()); };
    return runHost(system, config, options.directTarget, hooks);
}
