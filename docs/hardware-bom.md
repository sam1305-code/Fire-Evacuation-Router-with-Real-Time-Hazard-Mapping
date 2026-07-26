# Prototype hardware bill of materials

| Component | Quantity | Purpose | Substitution notes |
|---|---:|---|---|
| ESP32 development board | 1 per node | Processing and Wi-Fi | Use a PlatformIO-supported ESP32 board with adequate ADC-capable pins. |
| DHT22 temperature/humidity module | 1 | Prototype temperature input | A DS18B20 may be substituted with a different driver and wiring adapter. |
| MQ-2 gas sensor module | 1 | Prototype analogue smoke/gas signal | Requires warm-up and calibration; it is not a certified smoke detector. |
| Flame sensor module | 1 | Prototype digital flame indication | Active level and voltage compatibility must be verified. |
| LED and current-limiting resistor | 1 each | Local status indication | The board's built-in LED may be used when its polarity and pin are known. |
| Active buzzer | 0–1 | Optional local critical-reading alert | Disabled by default; use a transistor driver if board current limits require it. |
| Breadboard and jumper wires | 1 set | Prototype interconnection | Use secure, rated connections for any demonstration outside a bench setup. |
| Regulated USB power supply and cable | 1 | Development power | Match the development board manufacturer's requirements. |

These quantities describe a low-cost demonstration node, not a deployable or
certified fire-detection assembly. Component substitutions require corresponding
driver, electrical, calibration, and configuration review.

