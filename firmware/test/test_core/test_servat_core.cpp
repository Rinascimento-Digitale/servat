#include <unity.h>

#include "door_burst.h"
#include "frame_ring.h"

using servat::DoorAction;
using servat::DoorBurstController;
using servat::DoorSensorConfig;
using servat::FrameRing;

void test_ldr_hysteresis_and_burst_cadence() {
  DoorSensorConfig cfg;
  cfg.ldr_open_threshold = 1800;
  cfg.ldr_close_threshold = 1100;
  cfg.burst_interval_ms = 1000;
  cfg.max_burst_frames = 3;
  cfg.camera_count = 2;

  DoorBurstController ctrl(cfg);

  // Dark -> closed
  TEST_ASSERT_EQUAL(DoorAction::None, ctrl.updateFromLdr(300, 100));
  TEST_ASSERT_FALSE(ctrl.isOpen());

  // Fridge light turns on -> immediate capture on cam 0
  TEST_ASSERT_EQUAL(DoorAction::CaptureBurstFrame, ctrl.updateFromLdr(2400, 1000));
  TEST_ASSERT_TRUE(ctrl.isOpen());
  TEST_ASSERT_EQUAL_UINT8(0, ctrl.activeCameraIndex());

  // Within burst interval -> no capture
  TEST_ASSERT_EQUAL(DoorAction::None, ctrl.updateFromLdr(2400, 1500));

  // Next burst tick -> alternates to cam 1 via FSUSB30 mux
  TEST_ASSERT_EQUAL(DoorAction::CaptureBurstFrame, ctrl.updateFromLdr(2400, 2000));
  TEST_ASSERT_EQUAL_UINT8(1, ctrl.activeCameraIndex());

  // Inside hysteresis band (1400 between 1100 and 1800) -> stays open
  TEST_ASSERT_EQUAL(DoorAction::CaptureBurstFrame, ctrl.updateFromLdr(1400, 3000));
  TEST_ASSERT_TRUE(ctrl.isOpen());

  // Max burst frames (3) reached -> no more captures while still open
  TEST_ASSERT_EQUAL(DoorAction::None, ctrl.updateFromLdr(2400, 4000));

  // Light drops below close threshold -> session closes
  TEST_ASSERT_EQUAL(DoorAction::SessionClosed, ctrl.updateFromLdr(400, 4500));
  TEST_ASSERT_FALSE(ctrl.isOpen());
  TEST_ASSERT_EQUAL_UINT32(1000, ctrl.sessionOpenedAtMs());
  TEST_ASSERT_EQUAL_UINT32(4500, ctrl.sessionClosedAtMs());
}

void test_frame_ring_psram_budget_and_commit() {
  FrameRing ring(3, 10);
  const uint8_t f1[4] = {0xFF, 0xD8, 0x01, 0xD9};
  const uint8_t f2[4] = {0xFF, 0xD8, 0x02, 0xD9};
  const uint8_t f3[4] = {0xFF, 0xD8, 0x03, 0xD9};

  TEST_ASSERT_TRUE(ring.pushBurstFrame(100, 0, f1, sizeof(f1)));
  TEST_ASSERT_TRUE(ring.pushBurstFrame(200, 1, f2, sizeof(f2)));
  TEST_ASSERT_EQUAL_UINT32(2, ring.burstCount());
  TEST_ASSERT_EQUAL_UINT32(8, ring.burstBytes());

  // Pushing 4 more bytes exceeds 10-byte cap -> evicts oldest (f1)
  TEST_ASSERT_TRUE(ring.pushBurstFrame(300, 0, f3, sizeof(f3)));
  TEST_ASSERT_EQUAL_UINT32(2, ring.burstCount());
  TEST_ASSERT_EQUAL_UINT32(8, ring.burstBytes());
  TEST_ASSERT_EQUAL_UINT8(0x02, ring.burstFrames()[0].jpeg[2]);
  TEST_ASSERT_EQUAL_UINT8(0x03, ring.burstFrames()[1].jpeg[2]);

  ring.commitLatestFromBurst();
  TEST_ASSERT_NOT_NULL(ring.latestSnapshot());
  TEST_ASSERT_EQUAL_UINT8(0x03, ring.latestSnapshot()->jpeg[2]);

  ring.clearBurst();
  TEST_ASSERT_EQUAL_UINT32(0, ring.burstCount());
  // Latest snapshot persists after burst buffer is cleared
  TEST_ASSERT_NOT_NULL(ring.latestSnapshot());
}

int main() {
  UNITY_BEGIN();
  RUN_TEST(test_ldr_hysteresis_and_burst_cadence);
  RUN_TEST(test_frame_ring_psram_budget_and_commit);
  return UNITY_END();
}
