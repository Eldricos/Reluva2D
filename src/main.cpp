// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 The Reluva contributors

#include "backends/sdl3/sdl_system.h"
#include "common/config.h"
#include "common/detection.h"
#include "common/fs.h"
#include "engines/registry.h"
#include "host/launch_dispatch.h"
#include "launcher/launcher.h"

#include <SDL3/SDL_main.h>

#include <cstdio>
#include <cstring>
#include <filesystem>
#include <memory>
#include <optional>
#include <string>

namespace reluva { void registerStafuRuntimeUi(); }
using namespace reluva;

static std::filesystem::path configPath() {
    std::filesystem::path dir;
    if (char* pref = SDL_GetPrefPath("reluva", "reluva")) {
        dir = std::filesystem::u8path(pref);
        SDL_free(pref);
    }
    return dir.empty() ? dir : dir / "reluva.ini";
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
    if (argc >= 2 && std::strcmp(argv[1], "--hash") == 0)
        return printHashes(argc, argv);

    SdlSystem system;
    if (Error err = system.init()) {
        SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_ERROR, "Reluva", err.message.c_str(), nullptr);
        SDL_Log("%s", err.message.c_str());
        return 1;
    }

    Config config;
    auto path = configPath();
    Error configError = path.empty()
        ? Error::fail(std::string("Cannot locate configuration directory: ") + SDL_GetError())
        : config.load(path);
    if (configError) {
        SDL_Log("%s", configError.message.c_str());
        SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_ERROR, "Reluva", configError.message.c_str(), nullptr);
        return 1;
    }

    // Keep ImGui initialized for valid direct runs as well as launcher mode.
    // Invalid target/engine requests never need to construct the launcher.
    const std::optional<std::string> direct = argc >= 2
        ? std::optional<std::string>{argv[1]} : std::nullopt;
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
    return runHost(system, config, direct, hooks);
}
