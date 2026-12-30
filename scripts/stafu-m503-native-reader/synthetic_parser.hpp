#pragma once

// M505 parser contract for SYN1, an invented test format only.
#include "bit_reader.hpp"
#include <array>
#include <limits>
#include <string_view>
#include <utility>

namespace m505 {
using Bytes = std::vector<std::uint8_t>;
using Record = std::pair<std::uint32_t, std::uint32_t>;
inline constexpr std::size_t max_records = 32;
inline constexpr std::size_t max_payload_bits = 576;
inline constexpr unsigned max_prefix = 7;
inline constexpr std::size_t no_record = std::numeric_limits<std::size_t>::max();

struct Limits {
    std::size_t input_bytes = m503::BitReader::max_storage_bytes;
    std::size_t records = max_records;
    std::size_t payload_bits = max_payload_bits;
    unsigned code_prefix = max_prefix;
};

enum class Error {
    none, invalid_limits, input_limit, short_header, magic, flags,
    record_limit, payload_limit, short_payload, trailing_bytes,
    count_bit_bounds, padding, prefix_limit, truncated_field, unconsumed_bits
};
enum class Location { none, policy, container_byte, payload_bit };

inline const char* error_name(Error code) noexcept {
    switch (code) {
    case Error::none: return "none";
    case Error::invalid_limits: return "invalid_limits";
    case Error::input_limit: return "input_limit";
    case Error::short_header: return "short_header";
    case Error::magic: return "magic";
    case Error::flags: return "flags";
    case Error::record_limit: return "record_limit";
    case Error::payload_limit: return "payload_limit";
    case Error::short_payload: return "short_payload";
    case Error::trailing_bytes: return "trailing_bytes";
    case Error::count_bit_bounds: return "count_bit_bounds";
    case Error::padding: return "padding";
    case Error::prefix_limit: return "prefix_limit";
    case Error::truncated_field: return "truncated_field";
    case Error::unconsumed_bits: return "unconsumed_bits";
    }
    return "unknown";
}

struct Failure {
    Error code = Error::none;
    Location location = Location::none;
    std::size_t offset = 0;
    std::size_t record = no_record;
};

struct Result {
    std::array<Record, max_records> records{};
    std::size_t count = 0;
    Failure failure{};
    bool ok() const noexcept { return failure.code == Error::none; }
};

inline Result reject(Error code, Location where, std::size_t offset = 0,
                     std::size_t record = no_record) noexcept {
    // New value, not a partially populated result. No output allocation.
    Result result{};
    result.failure = {code, where, offset, record};
    return result;
}

// No exception for invalid SYN1 content or invalid configured limits.
// Allocation failures/programming errors are deliberately not disguised as
// malformed data. Caller ownership of input (and its allocation) is separate.
inline Result parse(const Bytes& blob, const Limits& limits = {}) {
    if (limits.input_bytes > m503::BitReader::max_storage_bytes ||
        limits.records > max_records || limits.payload_bits > max_payload_bits ||
        limits.code_prefix > max_prefix)
        return reject(Error::invalid_limits, Location::policy);
    if (blob.size() > limits.input_bytes)
        return reject(Error::input_limit, Location::policy);
    constexpr std::size_t header_size = 8;
    if (blob.size() < header_size)
        return reject(Error::short_header, Location::container_byte, blob.size());
    constexpr std::array<std::uint8_t, 4> magic{{'S', 'Y', 'N', '1'}};
    for (std::size_t i = 0; i < magic.size(); ++i)
        if (blob[i] != magic[i]) return reject(Error::magic, Location::container_byte, i);
    const unsigned flag = blob[4], count = blob[5];
    if (flag > 1) return reject(Error::flags, Location::container_byte, 4);
    if (count > limits.records) return reject(Error::record_limit, Location::container_byte, 5);
    const unsigned bits = (static_cast<unsigned>(blob[6]) << 8U) | blob[7];
    if (bits > limits.payload_bits) return reject(Error::payload_limit, Location::container_byte, 6);
    const auto capacity = (bits + 7U) / 8U;
    const auto available = blob.size() - header_size;
    if (available < capacity) return reject(Error::short_payload, Location::container_byte, blob.size());
    if (available > capacity) return reject(Error::trailing_bytes, Location::container_byte, header_size + capacity);
    if (bits < 4U * count || bits > 18U * count)
        return reject(Error::count_bit_bounds, Location::container_byte, 6);
    if (bits % 8 != 0) {
        const unsigned used = bits % 8;
        const unsigned mask = flag == 0 ? (1U << (8U - used)) - 1U : (0xffU << used) & 0xffU;
        if (blob.back() & mask) return reject(Error::padding, Location::container_byte, blob.size() - 1);
    }
    // Validation precedes construction: the only payload data copied is
    // at most 72 bytes. Result storage is fixed at 32 records.
    m503::BitReader reader(Bytes(blob.begin() + header_size, blob.end()), bits,
                          flag == 0 ? m503::Order::msb : m503::Order::lsb);
    Result draft{};
    for (std::size_t i = 0; i < count; ++i) {
        auto field_start = reader.position();
        try {
            const auto label = reader.read(3);
            field_start = reader.position();
            const auto value = reader.read_code(limits.code_prefix);
            draft.records[i] = {label, value};
        } catch (const m503::FormatError& error) {
            const std::string_view code(error.what());
            if (code == "prefix_limit") return reject(Error::prefix_limit, Location::payload_bit, field_start, i);
            if (code == "truncated_field") return reject(Error::truncated_field, Location::payload_bit, field_start, i);
            throw; // an unexpected reader contract violation is not input rejection
        }
    }
    if (reader.remaining() != 0)
        return reject(Error::unconsumed_bits, Location::payload_bit, reader.position());
    draft.count = count;
    return draft;
}
} // namespace m505
