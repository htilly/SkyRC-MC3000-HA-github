# esp32_camera (patched copy)

Copy of ESPHome 2026.12.3's `esp32_camera` component with one change in
`esp32_camera.cpp`: `set_contrast` is only called when the camera driver has it.
The OV7670 driver does not, so the original jumps to address 0 and the board
restarts in a loop.

Source: https://github.com/esphome/esphome/tree/2026.12.3/esphome/components/esp32_camera

These files keep ESPHome's own license, not this repository's: GPLv3 for the
C++ files and MIT for the Python file, see
https://github.com/esphome/esphome/blob/2026.12.3/LICENSE

Remove this copy once ESPHome has the check itself.
