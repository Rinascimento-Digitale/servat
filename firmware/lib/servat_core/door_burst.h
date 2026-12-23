#pragma once

#include <cstdint>

namespace servat {

enum class DoorAction : uint8_t {
  None = 0,
  CaptureBurstFrame = 1,
  SessionClosed = 2,
};

struct DoorSensorConfig {
  uint16_t ldr_open_threshold = 1800;   // 12-bit ADC (0..4095)
  uint16_t ldr_close_threshold = 1100;  // hysteresis band
  uint32_t burst_interval_ms = 1000;
  uint8_t max_burst_frames = 12;
  uint8_t camera_count = 1;  // 1 or 2 (alternated via FSUSB30 mux)
};

/**
 * Hardware-triggered door state machine for ESP32-S3.
 * Supports either an analog LDR/photodiode (fridge bulb detection) or a digital
 * Hall/reed switch, scheduling bounded 1 fps burst captures while the door is open.
 */
class DoorBurstController {
 public:
  explicit DoorBurstController(DoorSensorConfig cfg = {});

  DoorAction updateFromLdr(uint16_t adc_value, uint32_t now_ms);
  DoorAction updateFromSwitch(bool switch_open, uint32_t now_ms);

  bool isOpen() const { return is_open_; }
  uint32_t sessionOpenedAtMs() const { return opened_at_ms_; }
  uint32_t sessionClosedAtMs() const { return closed_at_ms_; }
  uint8_t framesRequested() const { return frames_requested_; }
  uint8_t activeCameraIndex() const { return active_camera_; }

 private:
  DoorAction advanceState(bool detected_open, uint32_t now_ms);

  DoorSensorConfig cfg_;
  bool is_open_ = false;
  uint32_t opened_at_ms_ = 0;
  uint32_t closed_at_ms_ = 0;
  uint32_t last_capture_ms_ = 0;
  uint8_t frames_requested_ = 0;
  uint8_t active_camera_ = 0;
};

}  // namespace servat
