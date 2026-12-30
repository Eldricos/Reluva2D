// SPDX-License-Identifier: GPL-3.0-or-later
#include "host/launch_dispatch.h"
#include "host/launch_options.h"
#include "host/folder_dialog.h"
#include "common/config.h"

#include <chrono>
#include <cstdio>
#include <fstream>
#include <initializer_list>
#include <iterator>
#include <latch>
#include <thread>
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
Error parse(std::initializer_list<std::string_view> args, LaunchOptions& options) {
    return parseLaunchOptions({args.begin(), args.size()}, options);
}

void testLaunchOptions() {
    LaunchOptions options;
    CHECK(!parse({}, options));
    CHECK(!options.hashMode && !options.configPath && !options.directTarget);
    CHECK(!parse({"demo"}, options));
    CHECK(options.directTarget == "demo" && !options.configPath);
    CHECK(!parse({"--config", "profile with spaces.ini"}, options));
    CHECK(options.configPath == "profile with spaces.ini" && !options.directTarget);
    CHECK(!parse({"--config", "profile.ini", "testbed"}, options));
    CHECK(options.configPath == "profile.ini" && options.directTarget == "testbed");
    CHECK(!parse({"demo", "--config", "profile.ini"}, options));
    CHECK(options.configPath == "profile.ini" && options.directTarget == "demo");
    CHECK(!parse({"--config", "profile.ini", "--", "--literal-target"}, options));
    CHECK(options.directTarget == "--literal-target" && options.configPath == "profile.ini");
    CHECK(!parse({"--", "--config"}, options));
    CHECK(options.directTarget == "--config" && !options.configPath);
    CHECK(!parse({"--hash"}, options));
    CHECK(options.hashMode && !options.configPath && !options.directTarget);
    CHECK(!parse({"--hash", "--config", "file", "--", "other"}, options));
    CHECK(options.hashMode && !options.configPath && !options.directTarget);

    // Errors are transactional, reject ambiguous invocation before SDL.
    CHECK(!parse({"--config", "sentinel.ini", "demo"}, options));
    const auto rejected = [&](std::initializer_list<std::string_view> args) {
        const auto err = parse(args, options);
        CHECK(!!err && !err.message.empty());
        CHECK(options.configPath == "sentinel.ini" && options.directTarget == "demo" && !options.hashMode);
    };
    rejected({"--config"});
    rejected({"--config", ""});
    rejected({"--config", "--hash"});
    rejected({"--config", "--config", "profile.ini"});
    rejected({"--config", "a.ini", "--config", "b.ini"});
    rejected({"demo", "other"});
    rejected({"--unknown"});
    rejected({"--config=profile.ini"});
    rejected({"--config", "a.ini", "--hash", "file"});
    rejected({"demo", "--"});
    rejected({"--"});
    rejected({""});
    rejected({"--", "demo", "other"});
}

std::string readProfile(const std::filesystem::path& path) {
    std::ifstream in(path, std::ios::binary);
    CHECK(in.is_open());
    return {std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>()};
}

void writeProfile(const std::filesystem::path& path, const std::string& bytes) {
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    out << bytes;
    out.close();
    CHECK(!!out);
}

std::string utf8(const std::filesystem::path& path) {
    const auto bytes = path.u8string();
    return {bytes.begin(), bytes.end()};
}

void testProfiles() {
    namespace fs = std::filesystem;
    const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
    const auto root = fs::temp_directory_path() / ("reluva_profiles_" + std::to_string(stamp));
    if (!fs::create_directory(root)) { CHECK(false); return; }
    struct Cleanup {
        fs::path root;
        ~Cleanup() { std::error_code ec; fs::remove_all(root, ec); }
    } cleanup{root};
    const auto defaultFile = root / "default.ini";
    const auto a = root / "profile A.ini";
    const auto b = root / "profile B.ini";
    const std::string defaultBytes = "; preserve exact default bytes\r\n[demo]\r\n"
        "engine=generic\r\ngameid=fixture\r\npath=default root\r\n";
    const std::string aBytes = "[demo]\nengine=generic\ngameid=fixture\npath=profile A root\n";
    const std::string bBytes = "[demo]\nengine=generic\ngameid=fixture\npath=profile B root\n";
    writeProfile(defaultFile, defaultBytes);
    writeProfile(a, aBytes);
    writeProfile(b, bBytes);

    unsigned defaultLookups = 0;
    const DefaultConfigPath provider = [&](fs::path& path) {
        ++defaultLookups;
        path = defaultFile;
        return Error::success();
    };
    LaunchOptions options;
    Config defaultConfig;
    CHECK(!parse({}, options));
    CHECK(!loadLaunchConfig(options, defaultConfig, provider));
    CHECK(defaultLookups == 1 && defaultConfig.get("demo", "path") == "default root");

    // Both routes use the same selected Config object, with identical target
    // IDs but different source roots. Neither may consult default settings.
    Rig direct;
    CHECK(!parse({"--config", utf8(a), "demo"}, options));
    CHECK(!loadLaunchConfig(options, direct.config, provider));
    CHECK(runHost(direct.system, direct.config, options.directTarget, direct.hooks) == 0);
    CHECK(direct.choices == 0 && direct.started.size() == 1);
    if (!direct.started.empty()) CHECK(direct.started[0].path == "profile A root");
    CHECK(readProfile(a) == aBytes && readProfile(b) == bBytes);

    Rig interactive;
    CHECK(!parse({"--config", utf8(b)}, options));
    CHECK(!loadLaunchConfig(options, interactive.config, provider));
    if (const auto target = configuredTarget(interactive.config, "demo"))
        interactive.selections = {*target};
    CHECK(runHost(interactive.system, interactive.config, options.directTarget, interactive.hooks) == 0);
    CHECK(interactive.choices == 2 && interactive.started.size() == 1);
    if (!interactive.started.empty()) CHECK(interactive.started[0].path == "profile B root");

    // Emulate settings mutations on the same object supplied to the launcher.
    direct.config.set("reluva", "last_target", "demo");
    CHECK(!direct.config.save());
    const auto savedA = readProfile(a);
    CHECK(savedA != aBytes && readProfile(b) == bBytes);
    interactive.config.removeSection("demo");
    CHECK(!interactive.config.save());
    CHECK(readProfile(a) == savedA && readProfile(defaultFile) == defaultBytes);
    Config reopened;
    CHECK(!reopened.load(a));
    CHECK(reopened.get("reluva", "last_target") == "demo");
    CHECK(!reopened.load(b) && reopened.targets().empty());

    const auto fresh = root / "fresh.ini";
    CHECK(!parse({"--config", utf8(fresh)}, options));
    Config newConfig;
    CHECK(!loadLaunchConfig(options, newConfig, provider));
    CHECK(!fs::exists(fresh) && newConfig.targets().empty());
    newConfig.set("demo", "path", "fresh root");
    CHECK(!newConfig.save());
    CHECK(!reopened.load(fresh) && reopened.get("demo", "path") == "fresh root");

    // The existing M512 staging contract also applies to an override.
    const auto stage = root / "fresh.ini.reluva-save.tmp";
    const auto savedFresh = readProfile(fresh);
    writeProfile(stage, "unrelated stage");
    newConfig.set("demo", "path", "retry");
    CHECK(!!newConfig.save());
    CHECK(readProfile(fresh) == savedFresh && readProfile(stage) == "unrelated stage");
    CHECK(fs::remove(stage));
    CHECK(!newConfig.save());
    CHECK(!reopened.load(fresh) && reopened.get("demo", "path") == "retry");

    for (const auto& bad : {root / "absent-parent" / "profile.ini", root, root / "."}) {
        CHECK(!parse({"--config", utf8(bad)}, options));
        Config invalid;
        CHECK(!!loadLaunchConfig(options, invalid, provider));
        CHECK(!!invalid.save());
    }
    CHECK(!fs::exists(root / "absent-parent"));
    // An explicit error must also preserve a previously loaded Config.
    CHECK(!parse({"--config", utf8(root / "absent" / "profile.ini")}, options));
    CHECK(!!loadLaunchConfig(options, reopened, provider));
    CHECK(reopened.get("demo", "path") == "retry");
    CHECK(!parse({"--hash", "file"}, options));
    CHECK(!!loadLaunchConfig(options, reopened, provider));
    CHECK(defaultLookups == 1);
    CHECK(readProfile(defaultFile) == defaultBytes && readProfile(a) == savedA);

    // Legacy default path failure is propagated, not replaced with an empty profile.
    CHECK(!parse({}, options));
    CHECK(!!loadLaunchConfig(options, reopened, {}));
    CHECK(!!loadLaunchConfig(options, reopened, [](fs::path&) {
        return Error::fail("Unavailable default preferences");
    }));
    CHECK(reopened.get("demo", "path") == "retry");

    // Relative paths are resolved once when loaded, even if cwd later changes.
    const auto previous = fs::current_path();
    struct RestoreCwd {
        fs::path path;
        ~RestoreCwd() { std::error_code ec; fs::current_path(path, ec); }
    } restore{previous};
    fs::current_path(root);
    CHECK(!parse({"--config", "relative profile.ini"}, options));
    Config relative;
    CHECK(!loadLaunchConfig(options, relative, provider));
    fs::current_path(previous);
    relative.set("demo", "path", "relative");
    CHECK(!relative.save());
    CHECK(!reopened.load(root / "relative profile.ini"));
    CHECK(reopened.get("demo", "path") == "relative");
    CHECK(defaultLookups == 1 && readProfile(defaultFile) == defaultBytes);
}

void testFolderDialogs() {
    FolderDialog picker;
    CHECK(!picker.busy() && !picker.take());
    CHECK(!picker.begin(FolderPurpose::SetCdFolder));
    CHECK(!picker.begin(FolderPurpose::AddGame, "unexpected"));
    const auto cd = picker.begin(FolderPurpose::SetCdFolder, "target A");
    CHECK(cd && picker.busy() && !picker.take());
    CHECK(!picker.begin(FolderPurpose::InstallSource));
    char path[] = "fixture folder";
    const char* selection[] = {path, nullptr};
    std::thread callback([&] { FolderDialog::complete(cd, selection); });
    callback.join();
    path[0] = 'X'; // SDL owns and releases callback buffers.
    CHECK(picker.busy() && !picker.begin(FolderPurpose::AddGame));
    const char* duplicate[] = {"wrong result", nullptr};
    FolderDialog::complete(cd, duplicate);
    auto result = picker.take();
    CHECK(result && result->purpose == FolderPurpose::SetCdFolder &&
          result->target == "target A" && result->outcome == FolderOutcome::Selected &&
          result->text == "fixture folder");
    CHECK(!picker.busy() && !picker.take());

    const auto install = picker.begin(FolderPurpose::InstallSource);
    CHECK(install && install != cd);
    FolderDialog::complete(cd, duplicate); // stale result from old operation
    CHECK(!picker.take() && picker.busy());
    const char* cancelled[] = {nullptr};
    FolderDialog::complete(install, cancelled);
    result = picker.take();
    CHECK(result && result->purpose == FolderPurpose::InstallSource &&
          result->target.empty() && result->outcome == FolderOutcome::Cancelled &&
          result->text.empty());

    const auto add = picker.begin(FolderPurpose::AddGame);
    CHECK(add && add != install);
    char error[] = "native picker error";
    FolderDialog::complete(add, nullptr, error);
    error[0] = 'X';
    result = picker.take();
    CHECK(result && result->purpose == FolderPurpose::AddGame &&
          result->outcome == FolderOutcome::Failed && result->text == "native picker error");
    CHECK(!picker.busy());
    const auto empty = picker.begin(FolderPurpose::AddGame);
    const char* emptyPath[] = {"", nullptr};
    FolderDialog::complete(empty, emptyPath);
    result = picker.take();
    CHECK(result && result->outcome == FolderOutcome::Failed);

    // Closing a launcher while a callback is in flight must not block it
    // or retain an entry. The callback runs only after the owner is gone.
    void* abandoned = nullptr;
    std::latch release(1);
    std::thread delayed;
    {
        FolderDialog owner;
        abandoned = owner.begin(FolderPurpose::AddGame);
        CHECK(abandoned);
        delayed = std::thread([&, abandoned] {
            release.wait();
            FolderDialog::complete(abandoned, duplicate);
        });
    }
    const auto current = picker.begin(FolderPurpose::SetCdFolder, "target B");
    CHECK(current && current != abandoned);
    release.count_down();
    delayed.join();
    CHECK(picker.busy() && !picker.take());

    FolderDialog other;
    const auto separate = other.begin(FolderPurpose::InstallSource);
    CHECK(separate && separate != current);
    FolderDialog::complete(separate, duplicate);
    CHECK(!picker.take());
    result = other.take();
    CHECK(result && result->purpose == FolderPurpose::InstallSource &&
          result->outcome == FolderOutcome::Selected);
    FolderDialog::complete(current, duplicate);
    picker.abandon(); // discard even a completed-but-not-consumed response
    CHECK(!picker.busy() && !picker.take());
    picker.abandon();

    // Race abandonment against completion and retry. Neither ordering
    // permits a result to cross into a subsequent request.
    for (int i = 0; i < 64; ++i) {
        const auto stale = picker.begin(FolderPurpose::AddGame);
        CHECK(stale);
        std::thread racing([&] { FolderDialog::complete(stale, duplicate); });
        picker.abandon();
        const auto retry = picker.begin(FolderPurpose::SetCdFolder, "retry");
        racing.join();
        CHECK(retry && retry != stale && !picker.take());
        FolderDialog::complete(stale, nullptr, "late failure");
        CHECK(!picker.take());
        FolderDialog::complete(retry, cancelled);
        result = picker.take();
        CHECK(result && result->target == "retry" && result->outcome == FolderOutcome::Cancelled);
        CHECK(!picker.busy());
    }
    FolderDialog::complete(nullptr, duplicate);
    CHECK(!picker.take());
}

} // namespace

int main() {
    testDirect();
    testInteractive();
    std::printf("M516_SUMMARY checks=%u failures=%d fakeHost=1\n", checks, failures);
    const auto priorChecks = checks;
    const auto priorFailures = failures;
    testLaunchOptions();
    testProfiles();
    std::printf("M518_SUMMARY checks=%u failures=%d headlessProfile=1\n",
                checks - priorChecks, failures - priorFailures);
    const auto beforeDialogs = checks;
    const auto priorDialogFailures = failures;
    testFolderDialogs();
    std::printf("M519_SUMMARY checks=%u failures=%d headlessDialog=1\n",
                checks - beforeDialogs, failures - priorDialogFailures);
    return failures ? 1 : 0;
}
