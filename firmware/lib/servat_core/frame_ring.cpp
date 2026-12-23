#include "frame_ring.h"

namespace servat {

FrameRing::FrameRing(size_t max_burst_frames, size_t max_total_bytes)
    : max_burst_frames_(max_burst_frames), max_total_bytes_(max_total_bytes) {}

bool FrameRing::pushBurstFrame(uint32_t timestamp_ms, uint8_t camera_index,
                               const uint8_t* data, size_t len) {
  if (data == nullptr || len == 0 || len > max_total_bytes_) {
    return false;
  }
  while (!burst_.empty() &&
         (burst_.size() >= max_burst_frames_ ||
          (burst_bytes_ + len) > max_total_bytes_)) {
    burst_bytes_ -= burst_.front().jpeg.size();
    burst_.erase(burst_.begin());
  }

  FrameSlot slot;
  slot.timestamp_ms = timestamp_ms;
  slot.camera_index = camera_index;
  slot.jpeg.assign(data, data + len);
  burst_bytes_ += len;
  burst_.push_back(std::move(slot));
  return true;
}

void FrameRing::commitLatestFromBurst() {
  if (burst_.empty()) {
    return;
  }
  latest_ = burst_.back();
  has_latest_ = true;
}

void FrameRing::setLatest(uint32_t timestamp_ms, uint8_t camera_index,
                          const uint8_t* data, size_t len) {
  if (data == nullptr || len == 0) {
    return;
  }
  latest_.timestamp_ms = timestamp_ms;
  latest_.camera_index = camera_index;
  latest_.jpeg.assign(data, data + len);
  has_latest_ = true;
}

void FrameRing::clearBurst() {
  burst_.clear();
  burst_bytes_ = 0;
}

}  // namespace servat
