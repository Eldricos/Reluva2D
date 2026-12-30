// SPDX-License-Identifier: GPL-3.0-or-later
#include "host/launch_dispatch.h"
#include "common/config.h"

#include <cstdio>
#include <stdexcept>
#include <utility>
#include <vector>

namespace {
using namespace reluva;
int failures = 0;
unsigned checks = 0;
#define CHECK(x) do { ++checks; if (!(x)) { std::fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); ++failures; } } while (0)

enum class Behavior { Success, Failure, EmptyError, NullFactory, ThrowFactory, ThrowRun, UnknownThrow, Quit, FailQuit };

struct FakeSystem : System {
    std::vector<std::string> events;
    bool quit = false, audio = false;
    unsigned live = 0;
    Error initGraphics(int, int, PixelFormat) override { return Error::success(); }
    void setPalette(const Color*, int, int) override {}
    void updateScreen(const Surface&) override {}
    void setWindowTitle(const std::string&) override {}
    bool pollEvent(Event&) override { return false; }
    uint64_t getMillis() const override { return 0; }
    void delayMillis(uint32_t) override {}
    Error startAudio(AudioCallback) override { audio = true; return Error::success(); }
    void stopAudio() override { events.push_back("stop"); audio = false; }
    int audioRate() const override { return 44100; }
};

struct FakeEngine : Engine {
    FakeSystem& system;
    Behavior behavior;
    FakeEngine(FakeSystem& s, Behavior b) : system(s), behavior(b) {
        CHECK(system.live == 0);
        ++system.live;
    }
    ~FakeEngine() override {
        CHECK(!system.audio);
        CHECK(system.live == 1);
        --system.live;
        system.events.push_back("destroy");
    }
    Error run() override {
        CHECK(system.live == 1);
        system.events.push_back("run");
        system.startAudio({});
        if (behavior == Behavior::ThrowRun) throw std::runtime_error("run exception");
        if (behavior == Behavior::UnknownThrow) throw 42;
        if (behavior == Behavior::Quit || behavior == Behavior::FailQuit) system.quit = true;
        if (behavior == Behavior::Failure || behavior == Behavior::FailQuit)
            return Error::fail("run failed");
        if (behavior == Behavior::EmptyError) return Error::fail("");
        return Error::success();
    }
};

struct FakeMeta : MetaEngine {
    const char* engineId;
    Behavior behavior = Behavior::Success;
    explicit FakeMeta(const char* id) : engineId(id) {}
    const char* id() const override { return engineId; }
    const char* name() const override { return "Generic test engine"; }
    std::vector<DetectedGame> detect(const std::filesystem::path&) const override { return {}; }
    std::unique_ptr<Engine> create(System& s, const GameTarget&) const override {
        auto& system = static_cast<FakeSystem&>(s);
        CHECK(system.live == 0);
        system.events.push_back("create");
        if (behavior == Behavior::NullFactory || behavior == Behavior::ThrowFactory) {
            // Exercise teardown even if a factory started backend audio.
            system.startAudio({});
            if (behavior == Behavior::ThrowFactory) throw std::runtime_error("factory exception");
            return {};
        }
        return std::make_unique<FakeEngine>(system, behavior);
    }
};

struct Rig {
    Config config;
    FakeSystem system;
    FakeMeta generic{"generic"}, testbed{"testbed"};
    HostHooks hooks;
    std::vector<GameTarget> selections;
    std::vector<std::string> statuses, errors;
    std::vector<GameTarget> started;
    size_t next = 0;
    unsigned lookups = 0, choices = 0;
    bool quitOnChoose = false;
    Rig() {
        config.set("demo", "engine", "generic");
        config.set("demo", "gameid", "fixture");
        config.set("demo", "description", "Demo");
        config.set("demo", "path", "installed");
        config.set("demo", "cd_path", "cd");
        config.set("unknown", "engine", "missing-engine");
        config.set("unknown", "gameid", "fixture");
        config.set("invalid", "engine", "generic");
        config.set("testbed", "engine", "missing-engine"); // built-in CLI wins
        config.set("testbed", "gameid", "fixture");
        config.set(Config::kGlobalSection, "engine", "generic");
        hooks.resolveEngine = [&](std::string_view id) -> const MetaEngine* {
            ++lookups;
            if (id == generic.id()) return &generic;
            if (id == testbed.id()) return &testbed;
            return nullptr;
        };
        hooks.nextTarget = [&]() -> std::optional<GameTarget> {
            ++choices;
            CHECK(system.live == 0 && !system.audio);
            if (next >= selections.size()) return std::nullopt;
            if (quitOnChoose) system.quit = true;
            return selections[next++];
        };
        hooks.quitRequested = [&] { return system.quit; };
        hooks.starting = [&](const GameTarget& target, const MetaEngine&) {
            CHECK(system.live == 0 && !system.audio);
            started.push_back(target);
            system.events.push_back("starting");
        };
        hooks.launcherStatus = [&](const std::string& status) {
            CHECK(system.live == 0 && !system.audio);
            statuses.push_back(status);
            system.events.push_back("status");
        };
        hooks.directError = [&](const std::string& error) {
            CHECK(system.live == 0 && !system.audio);
            errors.push_back(error);
            system.events.push_back("error");
        };
    }
    int direct(const std::string& name) { return runHost(system, config, name, hooks); }
    int interactive() { return runHost(system, config, std::nullopt, hooks); }
    GameTarget demo() { return *configuredTarget(config, "demo"); }
};

void testDirect() {
    {
        Rig r;
        CHECK(r.direct("demo") == 0);
        CHECK(r.lookups == 1 && r.choices == 0 && r.started.size() == 1);
        CHECK(r.errors.empty() && r.statuses.empty());
        CHECK(r.started[0].target == "demo" && r.started[0].gameId == "fixture");
        CHECK(r.started[0].path == "installed" && r.started[0].cdPath == "cd");
        CHECK((r.system.events == std::vector<std::string>{"starting", "create", "run", "stop", "destroy"}));
    }
    {
        Rig r;
        CHECK(r.direct("testbed") == 0);
        CHECK(r.started.size() == 1 && r.started[0].engineId == "testbed");
        CHECK(r.started[0].path.empty() && r.started[0].cdPath.empty());
    }
    for (const auto& name : {"missing", "", Config::kGlobalSection}) {
        Rig r;
        CHECK(r.direct(name) == 1);
        CHECK(r.lookups == 0 && r.choices == 0 && r.started.empty());
        CHECK(r.errors.size() == 1 && r.errors[0].find("Unknown target") == 0);
    }
    {
        Rig r;
        CHECK(r.direct("unknown") == 1);
        CHECK(r.lookups == 1 && r.choices == 0 && r.started.empty());
        CHECK(r.errors.size() == 1 && r.errors[0].find("Unknown engine") == 0);
    }
    {
        Rig r;
        CHECK(r.direct("invalid") == 1);
        CHECK(r.lookups == 0 && r.started.empty());
        CHECK(r.errors.size() == 1 && r.errors[0].find("Invalid target") == 0);
    }
    for (auto behavior : {Behavior::Failure, Behavior::EmptyError, Behavior::ThrowRun,
                          Behavior::UnknownThrow, Behavior::NullFactory, Behavior::ThrowFactory}) {
        Rig r;
        r.generic.behavior = behavior;
        CHECK(r.direct("demo") == 1);
        CHECK(r.choices == 0 && r.errors.size() == 1 && !r.errors[0].empty());
        const bool created = behavior != Behavior::NullFactory && behavior != Behavior::ThrowFactory;
        CHECK((r.system.events == (created
            ? std::vector<std::string>{"starting", "create", "run", "stop", "destroy", "error"}
            : std::vector<std::string>{"starting", "create", "stop", "error"})));
    }
    for (const auto behavior : {Behavior::Quit, Behavior::FailQuit}) {
        Rig r;
        r.generic.behavior = behavior;
        CHECK(r.direct("demo") == (behavior == Behavior::Quit ? 0 : 1));
        CHECK(r.system.quit && r.choices == 0 && r.system.live == 0 && !r.system.audio);
        CHECK(r.errors.size() == (behavior == Behavior::Quit ? 0u : 1u));
    }
    {
        Rig r;
        r.system.quit = true;
        CHECK(r.direct("demo") == 0);
        CHECK(r.started.empty() && r.lookups == 0);
    }
}

void testInteractive() {
    {
        Rig r;
        r.selections = {*configuredTarget(r.config, "unknown"), *configuredTarget(r.config, "invalid"),
                        r.demo(), r.demo(), testbedTarget()};
        CHECK(r.interactive() == 0);
        CHECK(r.choices == 6 && r.lookups == 4 && r.started.size() == 3);
        CHECK(r.statuses.size() == 5 && r.errors.empty());
        CHECK(r.statuses[0].find("Unknown engine") != std::string::npos);
        CHECK(r.statuses[1].find("Invalid target") != std::string::npos);
        CHECK(r.statuses[2] == "Returned from Demo" && r.statuses[3] == "Returned from Demo");
        CHECK(r.statuses[4] == "Returned from Testbed");
        CHECK(r.system.live == 0 && !r.system.audio);
    }
    for (auto behavior : {Behavior::Failure, Behavior::ThrowRun, Behavior::NullFactory, Behavior::ThrowFactory}) {
        Rig r;
        r.generic.behavior = behavior;
        r.selections = {r.demo(), testbedTarget()};
        CHECK(r.interactive() == 0);
        CHECK(r.started.size() == 2 && r.choices == 3 && r.statuses.size() == 2);
        CHECK(r.statuses[0].find("Demo: ") == 0);
        CHECK(r.statuses[0].find("Returned from") == std::string::npos);
        CHECK(r.statuses[1] == "Returned from Testbed" && r.errors.empty());
    }
    for (auto behavior : {Behavior::Quit, Behavior::FailQuit}) {
        Rig r;
        r.generic.behavior = behavior;
        r.selections = {r.demo(), testbedTarget()};
        CHECK(r.interactive() == 0);
        CHECK(r.choices == 1 && r.started.size() == 1 && r.system.quit);
        CHECK(r.statuses.empty() && r.errors.empty());
        CHECK((r.system.events == std::vector<std::string>{"starting", "create", "run", "stop", "destroy"}));
    }
    {
        Rig r;
        r.quitOnChoose = true;
        r.selections = {r.demo()};
        CHECK(r.interactive() == 0);
        CHECK(r.choices == 1 && r.started.empty() && r.lookups == 0);
    }
    {
        Rig r;
        CHECK(r.interactive() == 0);
        CHECK(r.choices == 1 && r.started.empty());
    }
    {
        Rig r;
        r.system.quit = true;
        CHECK(r.interactive() == 0 && r.choices == 0);
    }
}
} // namespace

int main() {
    testDirect();
    testInteractive();
    std::printf("M516_SUMMARY checks=%u failures=%d fakeHost=1\n", checks, failures);
    return failures ? 1 : 0;
}
