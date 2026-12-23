#include "door_burst.h"

namespace servat {

DoorBurstController::DoorBurstController(DoorSensorConfig cfg) : cfg_(cfg) {
  if (cfg_.camera_count == 0) {
    cfg_.camera_count = 1;
  }
}

DoorAction DoorBurstController::updateFromLdr(uint16_t adc_value,
                                              uint32_t now_ms) {
  bool detected_open = is_open_ ? (adc_value > cfg_.ldr_close_threshold)
                                : (adc_value >= cfg_.ldr_open_threshold);
  return advanceState(detected_open, now_ms);
}

DoorAction DoorBurstController::updateFromSwitch(bool switch_open,
                                                 uint32_t now_ms) {
  return advanceState(switch_open, now_ms);
}

DoorAction DoorBurstController::advanceState(bool detected_open,
                                             uint32_t now_ms) {
  if (!is_open_ && detected_open) {
    is_open_ = true;
    opened_at_ms_ = now_ms;
    last_capture_ms_ = now_ms;
    frames_requested_ = 1;
    active_camera_ = 0;
    return DoorAction::CaptureBurstFrame;
  }

  if (is_open_ && detected_open) {
    if (frames_requested_ < cfg_.max_burst_frames &&
        (now_ms - last_capture_ms_) >= cfg_.burst_interval_ms) {
      last_capture_ms_ = now_ms;
      if (cfg_.camera_count > 1) {
        active_camera_ = (active_camera_ + 1) % cfg_.camera_count;
      }
      frames_requested_++;
      return DoorAction::CaptureBurstFrame;
    }
    return DoorAction::None;
  }

  if (is_open_ && !detected_open) {
    is_open_ = false;
    closed_at_ms_ = now_ms;
    return DoorAction::SessionClosed;
  }

  return DoorAction::None;
}

}  // namespace servat
