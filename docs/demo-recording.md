# Demo recording guide

Use a 1440×900 or larger desktop with the dashboard occupying about two thirds of
the screen and a terminal beside it. Start from a clean `docker compose up --build`,
record the normal, smouldering, and total-failure sequence from `demo-script.md`, and
keep backend logs visible only long enough to show accepted HTTP requests.

Aim for three minutes: 20 seconds of context, 40 seconds of architecture, 90 seconds
of scenarios, and 30 seconds of limitations. Mention deterministic simulation,
manual A*, immutable snapshots, bounded WebSocket queues, and the lack of physical
hardware testing. Avoid claims of deployment, certification, guaranteed evacuation,
real sensor accuracy, or measured end-user safety.

Export a real MP4 using the operating system's screen recorder. A GIF can be created
from that recording with a local tool, but should retain readable status text and be
labelled as simulated telemetry. No synthetic recording is included in the repo.

