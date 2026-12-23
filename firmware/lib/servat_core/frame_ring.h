#pragma once

#include <cstddef>
#include <cstdint>
#include <vector>

namespace servat {

struct FrameSlot {
  uint32_t timestamp_ms = 0;
  uint8_t camera_index = 0;
  std::vector<uint8_t> jpeg;
};

/**
 * Bounded frame ring buffer designed for ESP32-S3 8 MB PSRAM.
 * Holds burst keyframes during a door-open session without unbounded growth,
 * while retaining the latest complete snapshot for HTTP / Home Assistant polling.
 */
class FrameRing {
 public:
  FrameRing(size_t max_burst_frames, size_t max_total_bytes);

  bool pushBurstFrame(uint32_t timestamp_ms, uint8_t camera_index,
                      const uint8_t* data, size_t len);

  void commitLatestFromBurst();
  void setLatest(uint32_t timestamp_ms, uint8_t camera_index,
                 const uint8_t* data, size_t len);
  void clearBurst();

  size_t burstCount() const { return burst_.size(); }
  size_t burstBytes() const { return burst_bytes_; }
  const std::vector<FrameSlot>& burstFrames() const { return burst_; }
  const FrameSlot* latestSnapshot() const {
    return has_latest_ ? &latest_ : nullptr;
  }

 private:
  size_t max_burst_frames_;
  size_t max_total_bytes_;
  size_t burst_bytes_ = 0;
  std::vector<FrameSlot> burst_;
  FrameSlot latest_;
  bool has_latest_ = false;
};

}  // namespace servat
