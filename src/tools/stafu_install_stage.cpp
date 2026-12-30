// SPDX-License-Identifier: GPL-3.0-or-later
// Managed installation adapter. Generic staging safety is tested separately.
#include "engines/stafu/source_detection.h"
#include "managed_import_stage.h"
#include <cstdio>

int stafuInstallValidate(const char* installed, const char* cd);

int stafuInstallStage(const char* installedArg, const char* cdArg, const char* destinationArg) {
    namespace mi = reluva::managed_import;
    mi::Callbacks callbacks;
    callbacks.validate_sources = [](const auto& installed, const auto& cd, std::string& message) {
        const auto game = reluva::stafu::detectSource(installed, reluva::stafu::DetectedSourceKind::InstalledGame);
        const auto disc = reluva::stafu::detectSource(cd, reluva::stafu::DetectedSourceKind::CdContents);
        if (game.status == reluva::stafu::DetectionStatus::Recognized &&
            disc.status == reluva::stafu::DetectionStatus::Recognized) return true;
        message = "source detection failed; run install-validate first";
        return false;
    };
    callbacks.validate_staged = [](const auto& staging, std::string& message) {
        std::puts("install-stage: validating staged installation...");
        if (stafuInstallValidate(staging.string().c_str(), nullptr) == 0) return true;
        message = "validation failed";
        return false;
    };
    const auto result = mi::stage({installedArg, cdArg, destinationArg, "cd"}, callbacks);
    if (!result.ok()) {
        std::fprintf(stderr, "install-stage: FAIL: %s\n", result.message.c_str());
        if (result.staging_created)
            std::fprintf(stderr, "Staging retained: %s\n", result.staging.string().c_str());
        return 1;
    }
    std::printf("PASS: managed installation staged and validated: %s\n", destinationArg);
    std::printf("Copied and byte-verified: %zu installed files, %zu CD files.\n",
                result.primary_count, result.secondary_count);
    std::puts("Launcher configuration unchanged. Gameplay is not yet implemented.");
    return 0;
}
