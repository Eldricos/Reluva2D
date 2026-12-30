// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 The Reluva contributors

#include "engines/engine.h"
#include "engines/stafu/source_session.h"
#include "engines/stafu/source_detection.h"
#include "engines/stafu/computer_navigation_index.h"
#include "engines/stafu/computer_string_index.h"
#include "engines/stafu/runtime_ui.h"

#include <array>
#include <filesystem>
#include <memory>
#include <string>
#include <utility>
#include <vector>

namespace reluva {
namespace stafu {
namespace { ComputerUiRunner computerRunner; }
void setComputerUiRunner(ComputerUiRunner runner) { computerRunner = std::move(runner); }
}
namespace {

class StafuEngine : public Engine {
public:
    StafuEngine(System& system, GameTarget target)
        : system_(system), target_(std::move(target)) {}

    Error run() override {
        // Runtime requires recognized sources and both successful reads.
        // Only the resource consumed below needs to retain its bytes.
        const std::array required{
            stafu::RequiredResource{"astro.db", false},
            stafu::RequiredResource{"computer.db", true},
        };
        stafu::SourceSession session;
        std::string error;
        if (!stafu::preflightSourceSession(target_.path, target_.cdPath,
                stafu::RecognitionPolicy::Required, required, session, error))
            return Error::fail("STAFU " + error);
        const auto& computerBytes = session.verified[1].bytes;

        stafu::ComputerNavigationIndex graph;
        stafu::ComputerStringIndex strings;
        if (!graph.parse(computerBytes, error) || !strings.parse(computerBytes, error))
            return Error::fail("STAFU computer database: " + error);
        if (graph.nodes().empty() || graph.nodes().size() != strings.entries().size())
            return Error::fail("STAFU computer database has inconsistent records.");
        if (!stafu::computerRunner)
            return Error::fail("STAFU graphical runtime is unavailable.");
        return stafu::computerRunner(system_, graph, strings, session.resources);
    }

private:
    System& system_;
    GameTarget target_;
};

class StafuMetaEngine : public MetaEngine {
public:
    const char* id() const override { return "stafu"; }
    const char* name() const override {
        return "Star Trek: A Final Unity (STAFU)";
    }

    std::vector<DetectedGame> detect(const std::filesystem::path& dir) const override {
        const auto source = stafu::detectSource(
            dir, stafu::DetectedSourceKind::InstalledGame);
        if (source.status != stafu::DetectionStatus::Recognized)
            return {};
        // These markers are verified for one original DOS installation.
        // They do not yet establish a specific language or release variant.
        return {DetectedGame{"stafu", "stafu", "Star Trek: The Next Generation - A Final Unity",
                             "unknown", "dos"}};
    }

    std::unique_ptr<Engine> create(
        System& system, const GameTarget& target) const override {
        return std::make_unique<StafuEngine>(system, target);
    }
};
} // namespace

const MetaEngine& stafuMetaEngine() {
    static const StafuMetaEngine instance;
    return instance;
}
} // namespace reluva
