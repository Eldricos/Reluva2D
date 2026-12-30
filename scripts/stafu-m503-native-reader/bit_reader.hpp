#pragma once

// M503 generic bounded bit reader. Independent synthetic SYN1 exercise;
// not an implementation of an external resource format.
#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <stdexcept>
#include <vector>

namespace m503 {

enum class Order { msb, lsb };

class FormatError : public std::runtime_error {
public:
    explicit FormatError(const char* code) : std::runtime_error(code) {}
};

class BitReader {
public:
    // Deliberate research-reader cap: validate before allocating/copying
    // owned storage. Callers remain responsible for their own input buffer.
    static constexpr std::size_t max_storage_bytes = 1024;
    BitReader(const std::vector<std::uint8_t>& data, std::size_t logical, Order order)
        : limit_(logical), order_(order) {
        if (order != Order::msb && order != Order::lsb) throw FormatError("order");
        if (data.size() > max_storage_bytes) throw FormatError("storage_limit");
        // Avoid multiplying the input byte count by eight, which can overflow.
        if (logical / 8 > data.size() ||
            (logical / 8 == data.size() && logical % 8 != 0))
            throw FormatError("bit_limit");
        data_ = data;
    }

    std::size_t position() const noexcept { return position_; }
    std::size_t remaining() const noexcept { return limit_ - position_; }

    std::uint32_t read(int width) {
        if (width < 0 || width > 32) throw FormatError("width");
        auto cursor = position_;
        const auto result = extract(cursor, static_cast<unsigned>(width));
        position_ = cursor;
        return result;
    }

    // Generic bounded unary-length integer exercise. Local cursor commits
    // only after the delimiter and entire suffix have been consumed.
    std::uint32_t read_code(unsigned max_prefix = 7) {
        if (max_prefix > 7) throw FormatError("prefix_limit_config");
        auto cursor = position_;
        unsigned zeros = 0;
        while (extract(cursor, 1) == 0) {
            if (++zeros > max_prefix) throw FormatError("prefix_limit");
        }
        const auto suffix = extract(cursor, zeros);
        position_ = cursor;
        return (std::uint32_t{1} << zeros) - 1 + suffix;
    }

private:
    static unsigned reverse_byte(unsigned n) noexcept {
        n = ((n & 0x55U) << 1U) | ((n >> 1U) & 0x55U);
        n = ((n & 0x33U) << 2U) | ((n >> 2U) & 0x33U);
        return ((n & 0x0fU) << 4U) | (n >> 4U);
    }

    // Process at most one physical-byte fragment per iteration. Each
    // intermediate shift is 1..8, including for a full 32-bit field.
    // Preconditions: cursor <= limit_, width <= 32.
    std::uint32_t extract(std::size_t& cursor, unsigned width) const {
        if (width > limit_ - cursor) throw FormatError("truncated_field");
        std::uint32_t result = 0;
        while (width != 0) {
            const auto offset = static_cast<unsigned>(cursor % 8);
            const auto take = std::min(width, 8U - offset);
            unsigned byte = data_[cursor / 8];
            if (order_ == Order::lsb) byte = reverse_byte(byte);
            const auto piece = (byte >> (8U - offset - take)) & ((1U << take) - 1U);
            result = (result << take) | piece;
            cursor += take;  // bounded by the subtraction check above
            width -= take;
        }
        return result;
    }

    std::vector<std::uint8_t> data_;
    std::size_t limit_;
    Order order_;
    std::size_t position_ = 0;
};

} // namespace m503
