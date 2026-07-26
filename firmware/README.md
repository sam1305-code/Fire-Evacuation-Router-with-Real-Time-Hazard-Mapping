# ESP32 sensor-node firmware

This PlatformIO project sends typed node telemetry to the backend's public
`POST /api/telemetry` endpoint. The default `esp32dev` environment targets the
widely available Espressif ESP32 Dev Module. Change `board` in `platformio.ini`
for another compatible board and review every pin assignment before powering it.

The checked-in build defaults to deterministic mock sensors and contains no
credentials. Build and run host tests from the repository root:

```bash
make firmware-build
make firmware-test
```

For real-sensor mode, copy `include/config.example.h` to
`include/config.local.h`, set local credentials and pins, and set
`FIRMWARE_MOCK_MODE` to `0`. The local file is ignored by Git. Upload and monitor
with:

```bash
platformio run --project-dir firmware -t upload
platformio device monitor --project-dir firmware
```

See `docs/firmware.md` for architecture, wiring, calibration, limitations, and
backend integration. This is prototype firmware, not a certified alarm or
life-safety system. No physical sensor, Wi-Fi, upload, or fire testing is claimed.

