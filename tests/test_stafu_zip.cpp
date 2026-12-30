// SPDX-License-Identifier: GPL-3.0-or-later
#include "engines/stafu/zip_archive.h"
#include <zlib.h>
#include <cstdio>
#include <cstddef>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>

namespace {
int failures = 0;
unsigned checks = 0;
#define CHECK(x) do { ++checks; if (!(x)) { std::fprintf(stderr, "FAIL line %d: %s\n", __LINE__, #x); ++failures; } } while (0)
void w16(std::vector<uint8_t>& v, uint16_t x) { v.push_back(uint8_t(x)); v.push_back(uint8_t(x >> 8)); }
void w32(std::vector<uint8_t>& v, uint32_t x) { w16(v, uint16_t(x)); w16(v, uint16_t(x >> 16)); }
struct Fixture { std::string name, text; uint16_t method; };
std::vector<uint8_t> deflateRaw(const std::string& text) {
    z_stream z{};
    if (deflateInit2(&z, Z_DEFAULT_COMPRESSION, Z_DEFLATED, -MAX_WBITS, 8, Z_DEFAULT_STRATEGY) != Z_OK) return {};
    std::vector<uint8_t> out(compressBound(uLong(text.size())));
    z.next_in = reinterpret_cast<Bytef*>(const_cast<char*>(text.data()));
    z.avail_in = uInt(text.size());
    z.next_out = out.data(); z.avail_out = uInt(out.size());
    const int rc = deflate(&z, Z_FINISH);
    if (rc != Z_STREAM_END) out.clear();
    else out.resize(z.total_out);
    deflateEnd(&z);
    return out;
}
std::vector<uint8_t> makeZip(const std::vector<Fixture>& fixtures) {
    std::vector<uint8_t> file, directory;
    for (const auto& x : fixtures) {
        const uint32_t offset = uint32_t(file.size());
        const std::vector<uint8_t> packed = x.method == 8 ? deflateRaw(x.text) :
            std::vector<uint8_t>(x.text.begin(), x.text.end());
        const uint32_t crc = uint32_t(crc32(0, reinterpret_cast<const Bytef*>(x.text.data()), uInt(x.text.size())));
        w32(file, 0x04034b50); w16(file, 20); w16(file, 0); w16(file, x.method);
        w16(file, 0); w16(file, 0); w32(file, crc); w32(file, uint32_t(packed.size()));
        w32(file, uint32_t(x.text.size())); w16(file, uint16_t(x.name.size())); w16(file, 0);
        file.insert(file.end(), x.name.begin(), x.name.end());
        file.insert(file.end(), packed.begin(), packed.end());
        w32(directory, 0x02014b50); w16(directory, 20); w16(directory, 20);
        w16(directory, 0); w16(directory, x.method); w16(directory, 0); w16(directory, 0);
        w32(directory, crc); w32(directory, uint32_t(packed.size()));
        w32(directory, uint32_t(x.text.size())); w16(directory, uint16_t(x.name.size()));
        w16(directory, 0); w16(directory, 0); w16(directory, 0); w16(directory, 0);
        w32(directory, 0); w32(directory, offset);
        directory.insert(directory.end(), x.name.begin(), x.name.end());
    }
    const uint32_t offset = uint32_t(file.size()), size = uint32_t(directory.size());
    file.insert(file.end(), directory.begin(), directory.end());
    w32(file, 0x06054b50); w16(file, 0); w16(file, 0);
    w16(file, uint16_t(fixtures.size())); w16(file, uint16_t(fixtures.size()));
    w32(file, size); w32(file, offset); w16(file, 0);
    return file;
}
void patch16(std::vector<uint8_t>& v, size_t offset, uint16_t x) {
    v.at(offset) = uint8_t(x); v.at(offset + 1) = uint8_t(x >> 8);
}
void patch32(std::vector<uint8_t>& v, size_t offset, uint32_t x) {
    patch16(v, offset, uint16_t(x)); patch16(v, offset + 2, uint16_t(x >> 16));
}
uint32_t read32(const std::vector<uint8_t>& v, size_t offset) {
    return uint32_t(v.at(offset)) | uint32_t(v.at(offset + 1)) << 8 |
           uint32_t(v.at(offset + 2)) << 16 | uint32_t(v.at(offset + 3)) << 24;
}
void write(const std::filesystem::path& p, const std::vector<uint8_t>& bytes) {
    std::ofstream f(p, std::ios::binary);
    f.write(reinterpret_cast<const char*>(bytes.data()), std::streamsize(bytes.size()));
}
}
int main() {
    using reluva::stafu::ZipArchive;
    const auto path = std::filesystem::temp_directory_path() / "reluva_stafu_zip_test.zip";
    const auto original = makeZip({{"stored.txt", "hello", 0}, {"deflated.txt", std::string(100000, 'Z'), 8},
                                   {"empty.txt", "", 0}});
    write(path, original);
    ZipArchive zip;
    std::string error;
    std::vector<uint8_t> bytes;
    CHECK(zip.open(path, error));
    CHECK(zip.size() == 3);
    CHECK(zip.find("stored.txt") != nullptr);
    CHECK(zip.find("STORED.TXT") != nullptr);
    CHECK(zip.find("DEFLATED.TXT") != nullptr);
    CHECK(zip.read("STORED.TXT", bytes, error));
    CHECK(std::string(bytes.begin(), bytes.end()) == "hello");
    CHECK(zip.read("DEFLATED.TXT", bytes, error));
    CHECK(bytes.size() == 100000);
    CHECK(zip.find("missing") == nullptr);
    CHECK(zip.read("stored.txt", bytes, error));
    CHECK(std::string(bytes.begin(), bytes.end()) == "hello");
    CHECK(zip.read("deflated.txt", bytes, error));
    CHECK(bytes.size() == 100000);
    CHECK(zip.read("empty.txt", bytes, error));
    CHECK(bytes.empty());
    CHECK(!zip.read("missing", bytes, error));
    CHECK(!zip.read("deflated.txt", bytes, error, 1024));
    auto damaged = original;
    damaged[40] ^= 1; // stored payload byte -> CRC mismatch
    write(path, damaged);
    CHECK(!zip.read("stored.txt", bytes, error));
    damaged = original;
    damaged.resize(12); // invalid archive
    write(path, damaged);
    CHECK(!zip.open(path, error));
    CHECK(zip.size() == 0);
    // Ambiguous case-folded names must not resolve unpredictably.
    write(path, makeZip({{"standard.pal", "one", 0},
                         {"STANDARD.PAL", "two", 0}}));
    CHECK(!zip.open(path, error));
    CHECK(zip.size() == 0);
    // Check specific failure categories, cleared output, and recovery using
    // single-entry, independently authored archives.
    const auto one = makeZip({{"sample.txt", "hello", 0}});
    const size_t end = one.size() - 22;
    const size_t central = read32(one, end + 16);
    auto expectOpenFailure = [&](std::vector<uint8_t> broken, const char* reason) {
        write(path, one);
        CHECK(zip.open(path, error));
        write(path, broken);
        CHECK(!zip.open(path, error));
        CHECK(error == reason);
        CHECK(zip.size() == 0 && zip.find("sample.txt") == nullptr);
        bytes = {0xaa};
        CHECK(!zip.read("sample.txt", bytes, error));
        CHECK(bytes.empty() && error == "entry not found");
    };
    auto expectReadFailure = [&](std::vector<uint8_t> broken, const char* reason) {
        write(path, broken);
        CHECK(zip.open(path, error));
        bytes = {0xaa};
        CHECK(!zip.read("sample.txt", bytes, error));
        CHECK(bytes.empty() && error == reason);
        write(path, one);
        CHECK(zip.open(path, error));
        CHECK(zip.read("sample.txt", bytes, error, 5));
        CHECK(error.empty() && std::string(bytes.begin(), bytes.end()) == "hello");
    };
    damaged = one; damaged.pop_back();
    expectOpenFailure(damaged, "ZIP end record missing");
    damaged = one; patch16(damaged, end + 4, 1);
    expectOpenFailure(damaged, "multi-disk ZIP unsupported");
    damaged = one; patch16(damaged, end + 8, 0xffff); patch16(damaged, end + 10, 0xffff);
    expectOpenFailure(damaged, "ZIP64 unsupported");
    damaged = one; patch32(damaged, end + 12, 0x04000001);
    expectOpenFailure(damaged, "invalid central directory bounds");
    damaged = one; patch16(damaged, central + 28, 0xffff);
    expectOpenFailure(damaged, "truncated central directory record");
    damaged = one; patch16(damaged, end + 8, 0); patch16(damaged, end + 10, 0);
    expectOpenFailure(damaged, "trailing central directory bytes");
    damaged = one; patch32(damaged, central + 42, 0xffffffffu);
    expectReadFailure(damaged, "invalid local header");
    damaged = one; patch16(damaged, 8, 8);
    expectReadFailure(damaged, "local and central header mismatch");
    damaged = one; damaged[30] ^= 1;
    expectReadFailure(damaged, "local filename mismatch");
    damaged = one; patch16(damaged, 6, 1); patch16(damaged, central + 8, 1);
    expectReadFailure(damaged, "encrypted ZIP entry unsupported");
    damaged = one; patch16(damaged, 8, 99); patch16(damaged, central + 10, 99);
    expectReadFailure(damaged, "unsupported compression method");
    damaged = one; patch32(damaged, central + 20, 4);
    expectReadFailure(damaged, "stored entry sizes disagree");
    damaged = one; patch32(damaged, 14, 0);
    expectReadFailure(damaged, "local and central CRC or size mismatch");
    damaged = one; patch32(damaged, 18, 4);
    expectReadFailure(damaged, "local and central CRC or size mismatch");
    damaged = one; patch32(damaged, 22, 4);
    expectReadFailure(damaged, "local and central CRC or size mismatch");
    damaged = one; patch32(damaged, 18, 6); patch32(damaged, 22, 6);
    patch32(damaged, central + 20, 6); patch32(damaged, central + 24, 6);
    expectReadFailure(damaged, "compressed data outside ZIP data region");

    write(path, one);
    CHECK(zip.open(path, error));
    bytes = {0xaa};
    CHECK(!zip.read("sample.txt", bytes, error, 4));
    CHECK(bytes.empty() && error == "entry exceeds requested memory limit");
    CHECK(zip.read("sample.txt", bytes, error, 5) && bytes.size() == 5 && error.empty());
    // Archive removed after indexing must fail without exposing old output.
    std::filesystem::remove(path);
    CHECK(!zip.read("sample.txt", bytes, error));
    CHECK(bytes.empty() && error == "cannot reopen ZIP");
    write(path, one); CHECK(zip.open(path, error));
    damaged = one; damaged.resize(30 + 10 + 2); // cut inside the stored payload
    write(path, damaged); bytes = {0xaa};
    CHECK(!zip.read("sample.txt", bytes, error));
    CHECK(bytes.empty() && error == "compressed data read failed");
    const auto deflated = makeZip({{"sample.txt", std::string(65536, 'Q'), 8}});
    const size_t dc = read32(deflated, deflated.size() - 22 + 16);
    const uint32_t packed = read32(deflated, dc + 20);
    damaged = deflated; patch32(damaged, 18, packed - 1); patch32(damaged, dc + 20, packed - 1);
    expectReadFailure(damaged, "truncated DEFLATE stream");
    damaged = deflated; patch32(damaged, 22, 65535); patch32(damaged, dc + 24, 65535);
    expectReadFailure(damaged, "uncompressed size exceeded");
    damaged = deflated;
    // Add one byte after the complete raw DEFLATE stream, but inside the
    // declared compressed region, shifting directory and end record.
    damaged.insert(damaged.begin() + static_cast<std::ptrdiff_t>(dc), 0);
    patch32(damaged, 18, packed + 1); patch32(damaged, dc + 1 + 20, packed + 1);
    patch32(damaged, damaged.size() - 22 + 16, uint32_t(dc + 1));
    expectReadFailure(damaged, "trailing compressed data");
    write(path, deflated); CHECK(zip.open(path, error));
    CHECK(zip.read("sample.txt", bytes, error, 65536));
    CHECK(bytes == std::vector<uint8_t>(65536, 'Q') && error.empty());
    CHECK(!zip.read("sample.txt", bytes, error, 65535));
    CHECK(bytes.empty() && error == "entry exceeds requested memory limit");
    // Preserve valid bit-3 header placeholders: the central record defines
    // sizes/CRC when the local header defers them to a data descriptor.
    damaged = one;
    patch16(damaged, 6, 8); patch16(damaged, central + 8, 8);
    patch32(damaged, 14, 0); patch32(damaged, 18, 0); patch32(damaged, 22, 0);
    // Insert a signed standard data descriptor before the central directory.
    std::vector<uint8_t> descriptor;
    w32(descriptor, 0x08074b50); w32(descriptor, read32(one, central + 16));
    w32(descriptor, 5); w32(descriptor, 5);
    damaged.insert(damaged.begin() + static_cast<std::ptrdiff_t>(central), descriptor.begin(), descriptor.end());
    patch32(damaged, end + descriptor.size() + 16, uint32_t(central + descriptor.size()));
    write(path, damaged);
    CHECK(zip.open(path, error));
    CHECK(zip.read("sample.txt", bytes, error, 5) && std::string(bytes.begin(), bytes.end()) == "hello" && error.empty());
    write(path, makeZip({{"empty.txt", "", 0}, {"empty-deflate.txt", "", 8}}));
    CHECK(zip.open(path, error));
    CHECK(zip.read("empty.txt", bytes, error, 0) && bytes.empty() && error.empty());
    CHECK(zip.read("empty-deflate.txt", bytes, error, 0) && bytes.empty() && error.empty());
    std::filesystem::remove(path);
    std::printf("M508_SUMMARY suite=zip checks=%u failures=%d syntheticOnly=1\n", checks, failures);
    return failures ? 1 : 0;
}
