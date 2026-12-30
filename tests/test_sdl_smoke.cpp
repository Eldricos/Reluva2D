// SPDX-License-Identifier: GPL-3.0-or-later
// Project-owned synthetic backend smoke. No installed resources or settings.

#include "backends/sdl3/sdl_system.h"
#include "common/config.h"
#include "host/launch_dispatch.h"

#include <SDL3/SDL_main.h>

#include <algorithm>
#include <atomic>
#include <cstdio>
#include <memory>
#include <string>
#include <string_view>

namespace reluva { const MetaEngine& testbedMetaEngine(); }

namespace {
using namespace reluva;
unsigned checks = 0, failures = 0;
#define CHECK(expr) do { ++checks; if (!(expr)) { ++failures; \
    std::fprintf(stderr, "FAIL line %d: %s (SDL: %s)\n", __LINE__, #expr, SDL_GetError()); \
} } while (0)

bool ok(Error error) {
    ++checks;
    if (!error) return true;
    ++failures;
    std::fprintf(stderr, "FAIL: %s\n", error.message.c_str());
    return false;
}

void checkPixel(SDL_Surface* image, int x, int y, Color expected) {
    Uint8 r = 0, g = 0, b = 0, a = 0;
    CHECK(SDL_ReadSurfacePixel(image, x, y, &r, &g, &b, &a));
    CHECK(r == expected.r && g == expected.g && b == expected.b);
}

void readFrame(SdlSystem& system, const Surface& frame, Color left, Color right) {
    if (!ok(system.drawFrame(frame))) return;
    std::unique_ptr<SDL_Surface, decltype(&SDL_DestroySurface)> image(
        SDL_RenderReadPixels(system.renderer(), nullptr), SDL_DestroySurface);
    CHECK(image != nullptr);
    if (image) {
        CHECK(image->w >= 4 && image->h >= 2);
        checkPixel(image.get(), image->w / 4, image->h / 2, left);
        checkPixel(image.get(), image->w * 3 / 4, image->h / 2, right);
    }
    CHECK(SDL_RenderPresent(system.renderer()));
}

void checkReset(SdlSystem& system, const Surface& previous) {
    system.resetForLauncher();
    CHECK(!!system.drawFrame(previous));
    int w = -1, h = -1;
    SDL_RendererLogicalPresentation mode = SDL_LOGICAL_PRESENTATION_LETTERBOX;
    CHECK(SDL_GetRenderLogicalPresentation(system.renderer(), &w, &h, &mode));
    CHECK(mode == SDL_LOGICAL_PRESENTATION_DISABLED);
    const char* title = SDL_GetWindowTitle(system.window());
    CHECK(title && std::string_view(title) == "Reluva");
    // Exercise a launcher-like native render after the framebuffer is gone.
    CHECK(SDL_SetRenderDrawColor(system.renderer(), 11, 22, 33, 255));
    CHECK(SDL_RenderClear(system.renderer()));
    std::unique_ptr<SDL_Surface, decltype(&SDL_DestroySurface)> image(
        SDL_RenderReadPixels(system.renderer(), nullptr), SDL_DestroySurface);
    CHECK(image != nullptr);
    if (image) checkPixel(image.get(), image->w / 2, image->h / 2, {11,22,33});
    CHECK(SDL_RenderPresent(system.renderer()));
}

void testGraphics(SdlSystem& system) {
    CHECK(!!system.initGraphics(0, 40, PixelFormat::CLUT8));
    Surface indexed;
    indexed.create(64, 40, PixelFormat::CLUT8);
    if (!ok(system.initGraphics(64, 40, PixelFormat::CLUT8))) return;
    Color colors[2] = {{230, 12, 34}, {15, 210, 56}};
    system.setPalette(colors, 1, 2);
    for (int y = 0; y < indexed.h; ++y)
        for (int x = 0; x < indexed.w; ++x)
            indexed.row(y)[x] = x < indexed.w / 2 ? 1 : 2;
    readFrame(system, indexed, colors[0], colors[1]);
    std::swap(colors[0], colors[1]);
    system.setPalette(colors, 1, 2);
    readFrame(system, indexed, colors[0], colors[1]);
    Surface truncated = indexed;
    truncated.pixels.pop_back();
    CHECK(!!system.drawFrame(truncated));

    Surface rgba;
    rgba.create(64, 40, PixelFormat::RGBA32);
    if (!ok(system.initGraphics(64, 40, PixelFormat::RGBA32))) return;
    CHECK(!!system.drawFrame(indexed));
    Color left{30, 60, 220}, right{240, 200, 20};
    for (int y = 0; y < rgba.h; ++y)
        for (int x = 0; x < rgba.w; ++x) {
            const auto c = x < rgba.w / 2 ? left : right;
            auto* p = rgba.row(y) + 4 * x;
            p[0] = c.r; p[1] = c.g; p[2] = c.b; p[3] = 255;
        }
    readFrame(system, rgba, left, right);
    checkReset(system, rgba);
    checkReset(system, rgba); // repeat reset, including audio stop
    if (ok(system.initGraphics(64, 40, PixelFormat::RGBA32)))
        readFrame(system, rgba, left, right);
    checkReset(system, rgba);
}

void testAudio(SdlSystem& system) {
    std::atomic<unsigned> callbacks{0};
    // Silence is deliberate: count actual SDL device-stream requests without
    // producing audio content or relying on a physical playback device.
    auto callback = [&](int16_t* out, int frames) {
        std::fill_n(out, static_cast<size_t>(frames) * 2, int16_t{0});
        ++callbacks;
    };
    CHECK(!!system.startAudio({}));
    for (int cycle = 0; cycle < 2; ++cycle) {
        const unsigned before = callbacks.load();
        if (!ok(system.startAudio(callback))) break;
        const auto deadline = system.getMillis() + 2000;
        while (callbacks.load() == before && system.getMillis() < deadline)
            system.delayMillis(5);
        CHECK(callbacks.load() > before);
        if (cycle == 0) system.stopAudio();
        else system.resetForLauncher();
        const auto stopped = callbacks.load();
        system.delayMillis(80);
        CHECK(callbacks.load() == stopped);
        system.stopAudio();
    }
    system.stopAudio();
}

bool pushKey(SdlSystem& system, SDL_Keycode keycode, SDL_Keymod mods) {
    SDL_Event event{};
    event.type = SDL_EVENT_KEY_DOWN;
    event.key.windowID = SDL_GetWindowID(system.window());
    event.key.key = keycode;
    event.key.mod = mods;
    event.key.down = true;
    const bool pushed = SDL_PushEvent(&event);
    CHECK(pushed);
    return pushed;
}

void testEvents(SdlSystem& system) {
    SDL_FlushEvents(SDL_EVENT_FIRST, SDL_EVENT_LAST);
    if (!pushKey(system, SDLK_SPACE, SDL_KMOD_NONE)) return;
    if (!pushKey(system, SDLK_F5, SDL_KMOD_CTRL)) return;
    SDL_Event mouse{};
    mouse.type = SDL_EVENT_MOUSE_MOTION;
    mouse.motion.windowID = SDL_GetWindowID(system.window());
    mouse.motion.x = 42.0f;
    mouse.motion.y = 61.0f;
    CHECK(SDL_PushEvent(&mouse));
    bool space = false, back = false, move = false;
    Event e;
    for (unsigned i = 0; i < 128 && system.pollEvent(e); ++i) {
        if (e.type == EventType::KeyDown && e.key == key::Space) space = true;
        if (e.type == EventType::ReturnToLauncher) back = true;
        if (e.type == EventType::MouseMove && e.mouseX == 42 && e.mouseY == 61) move = true;
    }
    CHECK(space && back && move && !system.quitRequested());
}

void testTestbedHost(SdlSystem& system) {
    Config config; // never loaded/saved
    HostHooks hooks;
    unsigned selections = 0, starts = 0, returns = 0;
    hooks.resolveEngine = [](std::string_view id) -> const MetaEngine* {
        return id == "testbed" ? &testbedMetaEngine() : nullptr;
    };
    hooks.quitRequested = [&] { return system.quitRequested(); };
    // First exercise direct dispatch using the original Testbed and real SDL
    // events. It must return once without asking for another target.
    SDL_FlushEvents(SDL_EVENT_FIRST, SDL_EVENT_LAST);
    if (!pushKey(system, SDLK_ESCAPE, SDL_KMOD_NONE)) return;
    hooks.nextTarget = [&]() -> std::optional<GameTarget> { ++selections; return std::nullopt; };
    hooks.starting = [&](const GameTarget&, const MetaEngine&) { ++starts; };
    hooks.directError = [&](const std::string& error) {
        std::fprintf(stderr, "Direct Testbed error: %s\n", error.c_str());
        CHECK(false);
    };
    CHECK(runHost(system, config, std::string("testbed"), hooks) == 0);
    CHECK(selections == 0 && starts == 1 && !system.quitRequested());
    starts = 0;
    hooks.nextTarget = [&]() -> std::optional<GameTarget> {
        // Real backend reset at each launcher boundary; the selector is a
        // test double, not an ImGui or native-folder-dialog test.
        system.resetForLauncher();
        ++selections;
        if (selections > 3) return std::nullopt;
        SDL_FlushEvents(SDL_EVENT_FIRST, SDL_EVENT_LAST);
        bool pushed = false;
        if (selections == 1) pushed = pushKey(system, SDLK_ESCAPE, SDL_KMOD_NONE);
        else if (selections == 2) pushed = pushKey(system, SDLK_F5, SDL_KMOD_CTRL);
        else {
            SDL_Event e{};
            e.type = SDL_EVENT_QUIT;
            pushed = SDL_PushEvent(&e);
            CHECK(pushed);
        }
        if (!pushed) return std::nullopt;
        return testbedTarget();
    };
    hooks.starting = [&](const GameTarget&, const MetaEngine&) { ++starts; };
    hooks.launcherStatus = [&](const std::string& status) {
        CHECK(status == "Returned from Testbed");
        ++returns;
    };
    CHECK(runHost(system, config, std::nullopt, hooks) == 0);
    CHECK(selections == 3 && starts == 3 && returns == 2);
    CHECK(system.quitRequested()); // real SDL quit event is sticky
    system.resetForLauncher();
    CHECK(system.quitRequested());
}
} // namespace

int main(int, char**) {
    // No fallback to a physical window/audio device, including on a developer PC.
    if (!SDL_SetHintWithPriority(SDL_HINT_VIDEO_DRIVER, "dummy", SDL_HINT_OVERRIDE) ||
        !SDL_SetHintWithPriority(SDL_HINT_AUDIO_DRIVER, "dummy", SDL_HINT_OVERRIDE) ||
        !SDL_SetHintWithPriority(SDL_HINT_RENDER_DRIVER, "software", SDL_HINT_OVERRIDE)) {
        std::fprintf(stderr, "Cannot set required dummy SDL drivers: %s\n", SDL_GetError());
        return 1;
    }
    {
        SdlSystem system;
        if (!ok(system.init())) return 1;
        const char* video = SDL_GetCurrentVideoDriver();
        const char* audio = SDL_GetCurrentAudioDriver();
        const char* renderer = SDL_GetRendererName(system.renderer());
        CHECK(video && std::string_view(video) == "dummy");
        CHECK(audio && std::string_view(audio) == "dummy");
        CHECK(renderer && std::string_view(renderer) == "software");
        if (failures) return 1;
        std::printf("M520_DRIVERS video=%s audio=%s renderer=%s\n", video, audio, renderer);
        // The smoke verifies actual render pixels without waiting on vsync.
        CHECK(SDL_SetRenderVSync(system.renderer(), 0));
        testGraphics(system);
        testAudio(system);
        testEvents(system);
        testTestbedHost(system);
    }
    CHECK(SDL_WasInit(SDL_INIT_VIDEO | SDL_INIT_AUDIO | SDL_INIT_GAMEPAD) == 0);
    std::printf("M520_SUMMARY checks=%u failures=%u realSDL=1 dummyDevices=1\n", checks, failures);
    return failures ? 1 : 0;
}
