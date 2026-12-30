// SPDX-License-Identifier: GPL-3.0-or-later
// Synthetic filesystem fixtures only; no original game files.
#include "tools/managed_import_stage.h"
#include <chrono>
#include <fstream>
#include <iostream>
#include <iterator>
#include <map>
#include <stdexcept>
#include <string>
#include <utility>

namespace {
namespace fs = std::filesystem;
namespace mi = reluva::managed_import;
using mi::Status;
std::size_t cases = 0, skipped = 0;

void require(bool ok, const char* message) {
    if (!ok) throw std::runtime_error(message);
}
void write(const fs::path& path, const std::string& bytes) {
    fs::create_directories(path.parent_path());
    std::ofstream file(path, std::ios::binary);
    file.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
    file.close();
    require(static_cast<bool>(file), "write fixture");
}
std::string read(const fs::path& path) {
    std::ifstream file(path, std::ios::binary);
    require(static_cast<bool>(file), "read fixture");
    return {std::istreambuf_iterator<char>(file), std::istreambuf_iterator<char>()};
}
using Snapshot = std::map<std::string, std::string>;
Snapshot snapshot(const fs::path& root) {
    Snapshot result;
    for (const auto& entry : fs::recursive_directory_iterator(root)) {
        auto path = entry.path().lexically_relative(root).generic_string();
        if (entry.is_symlink()) result.emplace(path, "L:" + fs::read_symlink(entry.path()).generic_string());
        else if (entry.is_directory()) result.emplace(path, "D");
        else result.emplace(path, "F:" + read(entry.path()));
    }
    return result;
}

struct TempRoot {
    fs::path path;
    TempRoot() {
        const auto now = std::chrono::steady_clock::now().time_since_epoch().count();
        // Resolve the platform-provided temp directory before testing, since
        // production rejects any symlink ancestor supplied by the caller.
        const auto temp = fs::canonical(fs::temp_directory_path());
        for (unsigned i = 0; i < 100; ++i) {
            const auto candidate = temp / ("reluva-m507-" + std::to_string(now) + "-" + std::to_string(i));
            std::error_code ec;
            if (fs::create_directory(candidate, ec)) { path = candidate; return; }
        }
        throw std::runtime_error("cannot create temporary test directory");
    }
    ~TempRoot() { std::error_code ec; fs::remove_all(path, ec); }
    TempRoot(const TempRoot&) = delete;
    TempRoot& operator=(const TempRoot&) = delete;
};

struct Fixture {
    TempRoot root;
    mi::Request request{root.path / "primary", root.path / "secondary", root.path / "destination", "attachments"};
    Snapshot primary, secondary;
    Fixture() {
        write(request.primary / "file.txt", "primary");
        write(request.primary / "nested" / "chunk.bin", std::string(65536, 'A') + std::string("\0B", 2));
        write(request.primary / "empty.dat", "");
        fs::create_directory(request.primary / "empty-directory");
        write(request.secondary / "file.txt", "secondary");
        write(request.secondary / "nested" / "extra.txt", "another");
        primary = snapshot(request.primary);
        secondary = snapshot(request.secondary);
    }
    mi::Callbacks callbacks() {
        mi::Callbacks cb;
        cb.validate_sources = [](const auto&, const auto&, std::string&) { return true; };
        cb.validate_staged = [this](const fs::path& staged, std::string&) {
            require(snapshot(staged / request.secondary_child) == secondary, "secondary staged snapshot");
            auto tree = snapshot(staged);
            tree.erase(request.secondary_child.generic_string());
            for (const auto& item : secondary)
                tree.erase(request.secondary_child.generic_string() + "/" + item.first);
            require(tree == primary, "primary staged snapshot");
            return true;
        };
        return cb;
    }
    void preserved() const {
        require(snapshot(request.primary) == primary, "primary source changed");
        require(snapshot(request.secondary) == secondary, "secondary source changed");
    }
    mi::Result expect(Status status, const mi::Callbacks& cb) {
        auto result = mi::stage(request, cb);
        if (result.status != status) throw std::runtime_error("unexpected status " + std::to_string(static_cast<int>(result.status)) + ": " + result.message);
        require(result.ok() == (status == Status::success), "result success contract");
        if (!result.ok()) require(!result.message.empty(), "missing error message");
        preserved();
        ++cases;
        return result;
    }
    void no_publication() const {
        require(!fs::exists(fs::symlink_status(request.destination)), "destination unexpectedly published");
    }
    void rejected_destination(const fs::path& destination) {
        // Do not probe invalid or aliased path spellings (e.g. Win32 NUL.txt)
        // through the filesystem. Check the entire legal fixture root instead.
        const auto before = snapshot(root.path);
        request.destination = destination;
        bool validator_called = false;
        auto cb = callbacks();
        cb.validate_sources = [&validator_called](const auto&, const auto&, std::string&) {
            validator_called = true;
            return true;
        };
        const auto result = expect(Status::invalid_path, cb);
        require(!validator_called, "invalid destination reached source validation");
        require(!result.staging_created && result.staging.empty(), "invalid destination reached staging");
        require(result.primary_count == 0 && result.secondary_count == 0, "invalid destination copied files");
        require(snapshot(root.path) == before, "invalid destination changed fixture tree");
    }
};

void success_retry() {
    Fixture f;
    const auto result = f.expect(Status::success, f.callbacks());
    require(result.primary_count == 3 && result.secondary_count == 2, "copied file counts");
    require(result.staging_created && !fs::exists(result.staging), "staging not moved");
    std::string ignored;
    require(f.callbacks().validate_staged(f.request.destination, ignored), "published tree verification");
    const auto destination = snapshot(f.request.destination);
    f.expect(Status::destination_exists, f.callbacks());
    require(snapshot(f.request.destination) == destination, "retry altered existing installation");
}

void preflight() {
    { Fixture f; fs::create_directory(f.request.destination); f.expect(Status::destination_exists, f.callbacks());
      require(fs::is_empty(f.request.destination), "existing empty destination changed"); }
    { Fixture f; write(f.request.destination, "sentinel"); f.expect(Status::destination_exists, f.callbacks());
      require(read(f.request.destination) == "sentinel", "existing file changed"); }
    { Fixture f; const auto staged = mi::staging_path(f.request.destination); write(staged / "sentinel", "keep");
      const auto result = f.expect(Status::staging_exists, f.callbacks()); require(!result.staging_created, "claimed existing stage");
      require(read(staged / "sentinel") == "keep", "existing stage changed"); f.no_publication(); }
    { Fixture f; f.request.destination = f.request.primary / "nested" / "dest"; f.expect(Status::overlap, f.callbacks()); f.no_publication(); }
    { Fixture f; f.request.secondary = f.request.primary / "nested"; f.secondary = snapshot(f.request.secondary);
      f.expect(Status::overlap, f.callbacks()); f.no_publication(); }
    { Fixture f; f.request.destination = f.request.secondary; f.expect(Status::overlap, f.callbacks()); }
    { Fixture f; f.request.destination = f.root.path / "secondary.stafu-staging";
      f.request.secondary = mi::staging_path(f.request.destination); fs::create_directory(f.request.secondary);
      f.secondary = snapshot(f.request.secondary); f.expect(Status::overlap, f.callbacks()); }
    { Fixture f; f.request.destination = f.root.path / "missing" / "dest"; f.expect(Status::source_missing, f.callbacks()); f.no_publication(); }
    { Fixture f; const auto old = f.request.secondary; f.request.secondary = f.root.path / "absent";
      const auto result = mi::stage(f.request, f.callbacks()); require(result.status == Status::source_missing, "absent source accepted");
      f.request.secondary = old; f.preserved(); f.no_publication(); ++cases; }
    { Fixture f; f.rejected_destination(f.root.path / "primary" / ".." / "dest"); }
    { Fixture f; f.request.secondary_child = "../escape"; f.expect(Status::invalid_path, f.callbacks()); f.no_publication(); }
    { Fixture f; f.request.secondary_child = f.root.path / "escape"; f.expect(Status::invalid_path, f.callbacks()); f.no_publication(); }
    { Fixture f; f.request.secondary_child = std::string("bad\0name", 8); f.expect(Status::invalid_path, f.callbacks()); f.no_publication(); }
    { Fixture f; f.request.secondary_child = "."; f.expect(Status::invalid_path, f.callbacks()); f.no_publication(); }
    { Fixture f; write(f.request.primary / f.request.secondary_child / "existing", "keep"); f.primary = snapshot(f.request.primary);
      f.expect(Status::reserved_child, f.callbacks()); f.no_publication(); }
#ifdef _WIN32
    { Fixture f; f.request.destination = f.root.path / "PRIMARY" / "dest"; f.expect(Status::overlap, f.callbacks()); }
    { Fixture f; f.request.secondary_child = "data:stream"; f.expect(Status::invalid_path, f.callbacks()); f.no_publication(); }
    { Fixture f; f.rejected_destination(f.root.path / "dest."); }
    { Fixture f; f.rejected_destination(f.root.path / "NUL.txt"); }
#endif
}

void failures() {
    { Fixture f; auto cb = f.callbacks(); cb.validate_sources = [](const auto&, const auto&, std::string& message) {
          message = "synthetic source rejection"; return false; };
      auto result = f.expect(Status::source_validation, cb); require(!result.staging_created, "invalid source staged"); f.no_publication(); }
    { Fixture f; auto cb = f.callbacks(); cb.validate_sources = [](const auto&, const auto&, std::string&) -> bool {
          throw std::runtime_error("synthetic source validator exception"); };
      const auto result = f.expect(Status::source_validation, cb); require(!result.staging_created, "exception staged source"); f.no_publication(); }
    { Fixture f; auto cb = f.callbacks(); cb.before_copy = [](const auto&, std::string&) -> bool {
          throw std::runtime_error("synthetic copy callback exception"); };
      const auto result = f.expect(Status::copy_failure, cb); require(result.staging_created && result.primary_count == 0, "copy exception state"); f.no_publication(); }
    { Fixture f; auto cb = f.callbacks(); cb.validate_staged = [](const auto&, std::string&) -> bool {
          throw std::runtime_error("synthetic staged validator exception"); };
      const auto result = f.expect(Status::staged_validation, cb); require(result.staging_created && result.primary_count == 3 && result.secondary_count == 2, "validation exception state"); f.no_publication(); }
    { Fixture f; auto cb = f.callbacks(); cb.validate_staged = {};
      auto result = f.expect(Status::source_validation, cb); require(!result.staging_created, "missing validator staged"); f.no_publication(); }
    { Fixture f; auto cb = f.callbacks(); std::size_t calls = 0; cb.before_copy = [&calls](const auto&, std::string& message) {
          if (++calls == 2) { message = "synthetic copy interruption"; return false; } return true; };
      auto result = f.expect(Status::copy_failure, cb); require(result.staging_created && fs::is_directory(result.staging), "partial stage missing");
      require(result.primary_count == 1, "partial copy count"); f.no_publication();
      auto retained = snapshot(result.staging); f.expect(Status::staging_exists, f.callbacks());
      require(snapshot(result.staging) == retained, "blocked retry modified partial stage");
      // Operator explicitly moves retained data aside; the service never deletes it.
      const auto saved = f.root.path / "saved-stage"; fs::rename(result.staging, saved);
      f.expect(Status::success, f.callbacks()); require(snapshot(saved) == retained, "recovery modified retained stage"); }
    { Fixture f; auto cb = f.callbacks(); cb.validate_staged = [](const auto&, std::string& message) {
          message = "synthetic validation failure"; return false; };
      auto result = f.expect(Status::staged_validation, cb); require(result.staging_created && fs::is_directory(result.staging), "failed validation stage missing");
      require(result.primary_count == 3 && result.secondary_count == 2, "validated copy counts"); f.no_publication(); }
    { Fixture f; auto cb = f.callbacks(); cb.validate_staged = [&f](const auto&, std::string&) {
          fs::create_directory(f.request.destination); return true; };
      auto result = f.expect(Status::publication_failure, cb); require(fs::is_empty(f.request.destination), "atomic publish replaced empty collision");
      require(result.staging_created && fs::is_directory(result.staging), "publication failure stage missing"); }
    { Fixture f; auto cb = f.callbacks(); cb.validate_staged = [&f](const auto&, std::string&) {
          write(f.request.destination / "sentinel", "external"); return true; };
      auto result = f.expect(Status::publication_failure, cb); require(read(f.request.destination / "sentinel") == "external", "collision sentinel modified");
      require(fs::is_directory(result.staging), "collision stage missing"); }
}

void links() {
    // Creating symbolic links on Windows can require privileges; explicit
    // skip counts avoid pretending that an unexercised case passed.
    { Fixture f; std::error_code ec; fs::create_symlink(f.request.secondary / "file.txt", f.request.primary / "link", ec);
      if (ec) ++skipped; else { f.primary = snapshot(f.request.primary); auto cb = f.callbacks(); cb.validate_sources = [](const auto&, const auto&, std::string&) -> bool { throw std::runtime_error("linked tree reached validation"); }; const auto result = f.expect(Status::link_or_unsupported, cb); require(!result.staging_created, "linked tree staged"); f.no_publication(); } }
    { Fixture f; std::error_code ec; fs::create_directory_symlink(f.request.primary, f.root.path / "alias", ec);
      if (ec) ++skipped; else { const auto old = f.request.primary; f.request.primary = f.root.path / "alias";
          auto result = mi::stage(f.request, f.callbacks()); require(result.status == Status::link_or_unsupported, "root link accepted");
          f.request.primary = old; f.preserved(); f.no_publication(); ++cases; } }
    { Fixture f; std::error_code ec; fs::create_directory_symlink(f.root.path, f.root.path / "alias", ec);
      if (ec) ++skipped; else { f.request.destination = f.root.path / "alias" / "dest";
          f.expect(Status::link_or_unsupported, f.callbacks()); f.no_publication(); } }
    { Fixture f; std::error_code ec; fs::create_symlink(f.root.path / "absent", f.request.destination, ec);
      if (ec) ++skipped; else { f.expect(Status::destination_exists, f.callbacks()); require(fs::is_symlink(fs::symlink_status(f.request.destination)), "dangling destination link replaced"); } }
    { Fixture f; std::error_code ec; const auto staged = mi::staging_path(f.request.destination);
      fs::create_symlink(f.root.path / "absent", staged, ec);
      if (ec) ++skipped; else { f.expect(Status::staging_exists, f.callbacks()); require(fs::is_symlink(fs::symlink_status(staged)), "dangling stage link replaced"); } }
}
} // namespace

int main() {
    try {
        success_retry(); preflight(); failures(); links();
        std::cout << "M507_SUMMARY cases=" << cases << " skippedLinkCases=" << skipped << " checks=PASS syntheticOnly=1\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "M507_ERROR cases=" << cases << " reason=" << error.what() << '\n';
        return 1;
    }
}
