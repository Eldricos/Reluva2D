// SPDX-License-Identifier: GPL-3.0-or-later
// Copyright (C) 2026 The Reluva contributors

#include "launcher/launcher.h"

#include "backends/sdl3/sdl_system.h"
#include "engines/registry.h"
#include "host/launch_dispatch.h"
#include "engines/stafu/source_detection.h"
#include "engines/stafu/source_session.h"

#include <imgui.h>
#include <array>
#include <utility>
#include <filesystem>

int stafuInstallFromCd(const char* cd, const char* destination);
#include <imgui_impl_sdl3.h>
#include <imgui_impl_sdlrenderer3.h>

namespace reluva {

Launcher::Launcher(SdlSystem& system, Config& config) : sys_(system), config_(config) {
    IMGUI_CHECKVERSION();
    ImGui::CreateContext();
    ImGuiIO& io = ImGui::GetIO();
    io.ConfigFlags |= ImGuiConfigFlags_NavEnableKeyboard | ImGuiConfigFlags_NavEnableGamepad;
    io.IniFilename = nullptr; // our layout is fixed; don't litter imgui.ini

    float scale = SDL_GetDisplayContentScale(SDL_GetPrimaryDisplay());
    if (scale <= 0)
        scale = 1.0f;
    ImGui::StyleColorsDark();
    ImGui::GetStyle().ScaleAllSizes(scale);
    ImGui::GetStyle().FontScaleDpi = scale;

    ImGui_ImplSDL3_InitForSDLRenderer(sys_.window(), sys_.renderer());
    ImGui_ImplSDLRenderer3_Init(sys_.renderer());

    selected_ = config_.get(Config::kGlobalSection, "last_target");
}

Launcher::~Launcher() {
    folderDialog_.abandon();
    if (installThread_.joinable()) installThread_.join();
    ImGui_ImplSDLRenderer3_Shutdown();
    ImGui_ImplSDL3_Shutdown();
    ImGui::DestroyContext();
}

std::optional<GameTarget> Launcher::run() {
    sys_.resetForLauncher();
    SDL_Renderer* renderer = sys_.renderer();

    std::optional<GameTarget> launch;
    bool quit = false;
    while (!launch && !quit) {
        SDL_Event ev;
        while (SDL_PollEvent(&ev)) {
            ImGui_ImplSDL3_ProcessEvent(&ev);
            if (ev.type == SDL_EVENT_QUIT) {
                sys_.requestQuit();
                quit = true;
                break;
            }
        }
        if (quit) break;
        finishStafuInstall();
        if (SDL_GetWindowFlags(sys_.window()) & SDL_WINDOW_MINIMIZED) {
            SDL_Delay(16);
            continue;
        }

        handlePickedFolder();

        ImGui_ImplSDLRenderer3_NewFrame();
        ImGui_ImplSDL3_NewFrame();
        ImGui::NewFrame();
        drawUi(launch, quit);
        // Guard even simultaneous UI activations in one frame.
        if (folderDialog_.busy() || installRunning_) launch.reset();
        ImGui::Render();

        ImGuiIO& io = ImGui::GetIO();
        SDL_SetRenderScale(renderer, io.DisplayFramebufferScale.x, io.DisplayFramebufferScale.y);
        SDL_SetRenderDrawColor(renderer, 20, 22, 28, 255);
        SDL_RenderClear(renderer);
        ImGui_ImplSDLRenderer3_RenderDrawData(ImGui::GetDrawData(), renderer);
        SDL_RenderPresent(renderer);
    }
    folderDialog_.abandon();
    SDL_SetRenderScale(renderer, 1.0f, 1.0f);

    if (quit) {
        sys_.requestQuit();
        return std::nullopt;
    }
    if (launch) {
        config_.set(Config::kGlobalSection, "last_target", launch->target);
        if (Error err = config_.save()) {
            status_ = "Last target changed in memory, but could not save settings: " + err.message;
            SDL_Log("%s", status_.c_str());
            SDL_ShowSimpleMessageBox(SDL_MESSAGEBOX_WARNING, "Reluva", status_.c_str(), sys_.window());
        }
    }
    return launch;
}

void Launcher::drawUi(std::optional<GameTarget>& launch, bool& quit) {
    if (computerOpen_) { drawComputerUi(); return; }
    const ImGuiViewport* vp = ImGui::GetMainViewport();
    ImGui::SetNextWindowPos(vp->WorkPos);
    ImGui::SetNextWindowSize(vp->WorkSize);
    ImGui::Begin("Reluva", nullptr,
                 ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_NoMove |
                     ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoBringToFrontOnFocus);

    ImGui::TextUnformatted("Reluva");
    ImGui::SameLine();
    ImGui::TextDisabled("v0.1 - classic game engine reimplementations");
    ImGui::Separator();

    const float buttonsWidth = 200.0f * ImGui::GetStyle().FontScaleDpi;
    // Reserve a scrollable, wrapped diagnostic area rather than clipping long
    // missing-file lists and paths in the original single-line footer.
    const float footer = 3.0f * ImGui::GetTextLineHeightWithSpacing() +
                         2.0f * ImGui::GetStyle().ItemSpacing.y;

    // Game list
    ImGui::BeginChild("games", ImVec2(-buttonsWidth, -footer), ImGuiChildFlags_Borders);
    const bool operationBusy = folderDialog_.busy() || installRunning_;
    const auto targets = config_.targets();
    if (targets.empty())
        ImGui::TextDisabled("No games yet. Use \"Add Game...\" and pick a game's install folder.");
    for (const std::string& name : targets) {
        std::string label = config_.get(name, "description", name) + "##" + name;
        if (ImGui::Selectable(label.c_str(), selected_ == name, ImGuiSelectableFlags_AllowDoubleClick)) {
            selected_ = name;
            if (!operationBusy && ImGui::IsMouseDoubleClicked(ImGuiMouseButton_Left))
                launch = configuredTarget(config_, name);
        }
        if (ImGui::IsItemHovered())
            ImGui::SetTooltip("%s", config_.get(name, "path").c_str());
    }
    ImGui::EndChild();

    // Buttons
    ImGui::SameLine();
    ImGui::BeginGroup();
    const ImVec2 bsize(-1, 0);
    const bool haveSelection = config_.hasSection(selected_) && selected_ != Config::kGlobalSection;

    const bool stafuSelection = haveSelection && config_.get(selected_, "engine") == "stafu";
    ImGui::BeginDisabled(!haveSelection || operationBusy);
    if (ImGui::Button(stafuSelection ? "Open Prototype" : "Start", bsize))
        launch = configuredTarget(config_, selected_);
    ImGui::EndDisabled();

    ImGui::BeginDisabled(!haveSelection || operationBusy || config_.get(selected_, "engine") != "stafu");
    if (ImGui::Button("Ship's Computer", bsize)) {
        if (const auto target = configuredTarget(config_, selected_))
            openComputer(*target);
    }
    ImGui::EndDisabled();

    ImGui::BeginDisabled(folderDialog_.busy() || installRunning_);
    if (ImGui::Button("Add Game...", bsize)) {
        requestFolder(FolderPurpose::AddGame);
    }
    ImGui::EndDisabled();

    ImGui::BeginDisabled(!haveSelection || folderDialog_.busy() || installRunning_ ||
                         config_.get(selected_, "engine") != "stafu");
    if (ImGui::Button("Set CD Folder...", bsize)) {
        requestFolder(FolderPurpose::SetCdFolder, selected_);
    }
    ImGui::EndDisabled();

    ImGui::BeginDisabled(folderDialog_.busy() || installRunning_);
    if (ImGui::Button("Install from Source...", bsize)) {
        requestFolder(FolderPurpose::InstallSource);
    }
    ImGui::EndDisabled();

    ImGui::BeginDisabled(!haveSelection || folderDialog_.busy() || installRunning_);
    if (ImGui::Button("Remove", bsize)) {
        config_.removeSection(selected_);
        if (Error err = config_.save())
            status_ = "Removed " + selected_ + " in memory, but could not save settings: " + err.message;
        else
            status_ = "Removed " + selected_;
        selected_.clear();
    }
    ImGui::EndDisabled();

    ImGui::Spacing();
    ImGui::BeginDisabled(folderDialog_.busy() || installRunning_);
    if (ImGui::Button("Run Testbed", bsize))
        launch = testbedTarget();
    ImGui::EndDisabled();

    ImGui::Spacing();
    if (ImGui::Button("Quit", bsize))
        quit = true;
    ImGui::EndGroup();

    // Status bar
    ImGui::Separator();
    ImGui::BeginChild("launcher-status", ImVec2(0, 0));
    ImGui::TextWrapped("%s", installRunning_ ? "Installing STAFU from CD folder; please wait..." :
                           (folderDialog_.busy() ? "Waiting for folder selection..." :
                            (status_.empty() ? "Ready." : status_.c_str())));
    if (stafuSelection)
        ImGui::TextWrapped("STAFU prototype: gameplay and save/load are not implemented.");
    ImGui::EndChild();

    // Several games matched one folder: let the user pick.
    if (!pendingChoices_.empty()) {
        ImGui::OpenPopup("Choose game");
        if (ImGui::BeginPopupModal("Choose game", nullptr, ImGuiWindowFlags_AlwaysAutoResize)) {
            ImGui::TextUnformatted("Several games match this folder:");
            for (const DetectedGame& g : pendingChoices_) {
                std::string label = g.description + " (" + g.language + ", " + g.platform + ")";
                if (ImGui::Selectable(label.c_str())) {
                    addGame(g, pendingPath_);
                    pendingChoices_.clear();
                    ImGui::CloseCurrentPopup();
                    break;
                }
            }
            if (ImGui::Button("Cancel")) {
                pendingChoices_.clear();
                ImGui::CloseCurrentPopup();
            }
            ImGui::EndPopup();
        }
    }

    if (showInstallConfirmation_) {
        ImGui::OpenPopup("Confirm installation");
        if (ImGui::BeginPopupModal("Confirm installation", nullptr,
                                  ImGuiWindowFlags_AlwaysAutoResize)) {
            ImGui::TextUnformatted("Detected: Star Trek: The Next Generation - A Final Unity");
            ImGui::Text("Source: %s", confirmedInstallSource_.c_str());
            ImGui::TextUnformatted("Destination: games/stafu");
            ImGui::TextWrapped("Candidate source only. Installation is limited to one reference release; "
                               "gameplay and save/load are not implemented.");
            if (!installBlockedReason_.empty()) {
                ImGui::Separator();
                ImGui::TextWrapped("%s", installBlockedReason_.c_str());
            }
            ImGui::BeginDisabled(!installBlockedReason_.empty() || installRunning_);
            if (ImGui::Button("Install")) {
                showInstallConfirmation_ = false;
                startStafuInstall(confirmedInstallSource_);
                ImGui::CloseCurrentPopup();
            }
            ImGui::EndDisabled();
            ImGui::SameLine();
            if (ImGui::Button("Cancel")) {
                showInstallConfirmation_ = false;
                ImGui::CloseCurrentPopup();
            }
            ImGui::EndPopup();
        }
    }

    ImGui::End();
}

void Launcher::requestFolder(FolderPurpose purpose, std::string target) {
    if (installRunning_) return;
    void* token = nullptr;
    try {
        token = folderDialog_.begin(purpose, std::move(target));
    } catch (...) {
        status_ = "Could not allocate folder dialog request.";
        return;
    }
    if (!token) {
        status_ = "Could not start folder dialog request.";
        return;
    }
    SDL_ShowOpenFolderDialog(pickFolderCallback, token, sys_.window(), nullptr, false);
}

void SDLCALL Launcher::pickFolderCallback(void* userdata, const char* const* files, int) {
    FolderDialog::complete(userdata, files, files ? nullptr : SDL_GetError());
}

void Launcher::handlePickedFolder() {
    auto result = folderDialog_.take();
    if (!result) return;
    if (result->outcome == FolderOutcome::Failed) {
        status_ = "Folder dialog failed: " + (result->text.empty() ? std::string("no detail") : result->text);
        return;
    }
    if (result->outcome == FolderOutcome::Cancelled) {
        status_ = "Folder selection cancelled.";
        return;
    }
    const auto& folder = result->text;
    if (result->purpose == FolderPurpose::InstallSource) {
        inspectInstallSource(folder);
        return;
    }

    if (result->purpose == FolderPurpose::SetCdFolder) {
        const auto& target = result->target;
        if (!config_.hasSection(target) || config_.get(target, "engine") != "stafu") {
            status_ = "Selected STAFU game no longer exists.";
            return;
        }
        const auto cd = stafu::detectSource(folder, stafu::DetectedSourceKind::CdContents);
        if (cd.status != stafu::DetectionStatus::Recognized) {
            status_ = stafu::sourceDiagnostic(cd);
            return;
        }
        config_.set(target, "cd_path", folder);
        if (Error err = config_.save()) status_ = "CD folder changed in memory, but could not save settings: " + err.message;
        else status_ = "STAFU CD candidate configured for " + target + "; content not validated.";
        return;
    }

    auto found = detectGames(folder);
    if (found.empty()) {
        const auto installed = stafu::detectSource(folder, stafu::DetectedSourceKind::InstalledGame);
        const auto cd = stafu::detectSource(folder, stafu::DetectedSourceKind::CdContents);
        if (cd.status == stafu::DetectionStatus::Recognized)
            status_ = stafu::sourceDiagnostic(cd) + " Use Install from Source... instead of Add Game.";
        else if (!installed.found.empty() || !installed.errors.empty())
            status_ = stafu::sourceDiagnostic(installed);
        else if (!cd.found.empty() || !cd.errors.empty())
            status_ = stafu::sourceDiagnostic(cd);
        else
            status_ = "No supported game found in " + folder;
    } else if (found.size() == 1) {
        addGame(found.front(), folder);
    } else {
        pendingPath_ = folder;
        pendingChoices_ = std::move(found);
    }
}


std::string Launcher::existingStafuInstallation() const {
    namespace fs = std::filesystem;
    const fs::path destination = fs::path("games") / "stafu";
    std::error_code ec;
    if (fs::exists(destination, ec) || ec)
        return "The managed destination games/stafu already exists. No files will be overwritten.";
    for (const auto& target : config_.targets()) {
        if (config_.get(target, "engine") != "stafu") continue;
        const fs::path path(config_.get(target, "path"));
        if (path.empty()) continue;
        ec.clear();
        if (fs::is_directory(path, ec) && !ec) {
            const auto detected = stafu::detectSource(
                path, stafu::DetectedSourceKind::InstalledGame);
            if (detected.status == stafu::DetectionStatus::Recognized)
                return "STAFU is already installed and registered as '" + target +
                       "' at " + path.string() + ".";
        }
    }
    return {};
}

void Launcher::inspectInstallSource(const std::string& folder) {
    // Source detection is separate from the installer: future engines can
    // register their own recognizers and installation handlers here.
    const auto cd = stafu::detectSource(folder, stafu::DetectedSourceKind::CdContents);
    if (cd.status != stafu::DetectionStatus::Recognized) {
        status_ = stafu::sourceDiagnostic(cd);
        return;
    }
    confirmedInstallSource_ = folder;
    installBlockedReason_ = existingStafuInstallation();
    showInstallConfirmation_ = true;
}

void Launcher::startStafuInstall(const std::string& cdFolder) {
    namespace fs = std::filesystem;
    if (installRunning_) return;
    const std::string duplicate = existingStafuInstallation();
    if (!duplicate.empty()) {
        status_ = duplicate;
        return;
    }
    const auto detection = stafu::detectSource(cdFolder, stafu::DetectedSourceKind::CdContents);
    if (detection.status != stafu::DetectionStatus::Recognized) {
        status_ = stafu::sourceDiagnostic(detection);
        return;
    }
    installDestination_ = fs::path("games") / "stafu";
    std::error_code ec;
    if (!fs::is_directory(installDestination_.parent_path(), ec) || ec) {
        status_ = "Missing games folder. Create games/ before installing.";
        return;
    }
    if (fs::exists(installDestination_, ec) || ec) {
        status_ = "games/stafu already exists; installation will not overwrite it.";
        return;
    }
    if (installThread_.joinable()) installThread_.join();
    installFinished_ = false;
    installResult_ = 1;
    installRunning_ = true;
    const std::string destination = installDestination_.string();
    try {
        installThread_ = std::thread([this, cdFolder, destination] {
            try {
                installResult_ = stafuInstallFromCd(cdFolder.c_str(), destination.c_str());
            } catch (...) {
                installResult_ = 1;
            }
            installFinished_ = true;
        });
    } catch (...) {
        installRunning_ = false;
        status_ = "Could not start STAFU installer thread.";
    }
}

void Launcher::finishStafuInstall() {
    if (!installFinished_) return;
    if (installThread_.joinable()) installThread_.join();
    installFinished_ = false;
    installRunning_ = false;
    if (installResult_ != 0) {
        status_ = "STAFU installation reported a failure. Check console output and the managed "
                  "destination or retained working paths before retrying. Do not delete uninspected files.";
        return;
    }
    const auto found = detectGames(installDestination_);
    for (const auto& game : found) {
        if (game.engineId == "stafu") {
            if (addGame(game, installDestination_.string()))
                status_ = "STAFU installed and registered. Gameplay is not yet implemented.";
            return;
        }
    }
    status_ = "STAFU installed, but launcher detection did not recognize it.";
}

bool Launcher::addGame(const DetectedGame& game, const std::string& path) {
    std::string name = game.gameId;
    for (int n = 2; config_.hasSection(name); ++n)
        name = game.gameId + "-" + std::to_string(n);

    config_.set(name, "engine", game.engineId);
    config_.set(name, "gameid", game.gameId);
    config_.set(name, "description", game.description);
    config_.set(name, "language", game.language);
    config_.set(name, "platform", game.platform);
    config_.set(name, "path", path);
    selected_ = name;
    if (Error err = config_.save()) {
        status_ = "Added in memory, but could not save settings: " + err.message;
        return false;
    }
    status_ = "Added " + game.description;
    if (game.engineId == "stafu")
        status_ += " (candidate only; gameplay not implemented).";
    return true;
}

} // namespace reluva

namespace reluva {
namespace {
std::string computerDisplay(const stafu::ComputerStringIndex::Field& field) {
    using Index=stafu::ComputerStringIndex;
    if(field.status==Index::Status::Empty)return {};
    if(field.status!=Index::Status::Text)
        return std::string("[")+Index::statusName(field.status)+"]";
    std::string result;
    result.reserve(field.text.size());
    for(size_t i=0;i<field.text.size();++i) {
        if(field.text[i]=='\\r') {
            result+='\\n';
            if(i+1<field.text.size()&&field.text[i+1]=='\\n')++i;
        } else result+=field.text[i];
    }
    return result;
}
}
void Launcher::openComputer(const GameTarget& target) {
    computerBrowser_.reset();
    computerOpen_=false;
    computerGraph_ = {};
    computerStrings_ = {};
    // The browser intentionally permits partial sources and only requires
    // the resource it consumes. It does not impose runtime recognition.
    const std::array required{stafu::RequiredResource{"computer.db"}};
    stafu::SourceSession session;
    std::string error;
    if (!stafu::preflightSourceSession(target.path, target.cdPath,
            stafu::RecognitionPolicy::ResourceAccessOnly, required, session, error)) {
        status_ = "Ship's computer: " + error;
        return;
    }
    stafu::ComputerNavigationIndex graph;
    stafu::ComputerStringIndex strings;
    const auto& bytes = session.verified[0].bytes;
    if (!graph.parse(bytes, error) || !strings.parse(bytes, error)) {
        status_ = "Ship's computer: " + error;
        return;
    }
    if (graph.nodes().empty() || graph.nodes().size() != strings.entries().size()) {
        status_ = "Ship's computer: inconsistent database entries.";
        return;
    }
    computerGraph_ = std::move(graph);
    computerStrings_ = std::move(strings);
    computerBrowser_=std::make_unique<stafu::ComputerBrowser>(computerGraph_);
    computerOpen_=true;
}
void Launcher::drawComputerUi() {
    const ImGuiViewport* vp=ImGui::GetMainViewport();
    ImGui::SetNextWindowPos(vp->WorkPos);
    ImGui::SetNextWindowSize(vp->WorkSize);
    ImGui::Begin("STAFU Ship's Computer",nullptr,
        ImGuiWindowFlags_NoDecoration|ImGuiWindowFlags_NoMove|
        ImGuiWindowFlags_NoSavedSettings);
    if(ImGui::Button("Return to Launcher")) {
        computerOpen_=false;
        computerBrowser_.reset();
        ImGui::End();
        return;
    }
    ImGui::SameLine();
    ImGui::BeginDisabled(computerBrowser_->depth()<2);
    if(ImGui::Button("Back"))computerBrowser_->back();
    ImGui::EndDisabled();
    ImGui::SameLine();
    if(ImGui::Button("Home"))computerBrowser_->home();
    ImGui::Separator();
    const size_t current=computerBrowser_->current();
    const auto& node=computerGraph_.nodes()[current];
    const auto& entry=computerStrings_.entries()[current];
    const float width=ImGui::GetContentRegionAvail().x;
    const float sidebar=width*0.32f;
    ImGui::BeginChild("STAFU topics",ImVec2(sidebar,0),ImGuiChildFlags_Borders);
    ImGui::TextUnformatted("Topics");
    ImGui::Separator();
    for(size_t i=0;i<node.children.size();++i) {
        const size_t child=node.children[i];
        const auto label=computerDisplay(computerStrings_.entries()[child].fields[0]);
        ImGui::PushID(static_cast<int>(i));
        if(ImGui::Selectable(label.empty()?"(untitled)":label.c_str())) {
            computerBrowser_->select(i+1);
        }
        ImGui::PopID();
    }
    ImGui::EndChild();
    ImGui::SameLine();
    ImGui::BeginChild("STAFU article",ImVec2(0,0),ImGuiChildFlags_Borders);
    const auto heading=computerDisplay(entry.fields[1]);
    const auto title=computerDisplay(entry.fields[0]);
    ImGui::TextWrapped("%s",heading.empty()?title.c_str():heading.c_str());
    ImGui::Separator();
    const auto article=computerDisplay(entry.fields[2]);
    if(article.empty())ImGui::TextDisabled("No article text.");
    else ImGui::TextUnformatted(article.c_str());
    ImGui::EndChild();
    ImGui::End();
}
} // namespace reluva
