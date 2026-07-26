# Dashboard WebSocket

`WS /ws/dashboard` immediately sends the current complete `SystemSnapshot`, then a
new completed snapshot after accepted telemetry, reset, or a meaningful freshness
transition. Reconnecting clients should treat the first snapshot as authoritative.

Each connection has an independent queue of capacity one. A lagging client drops its
stale queued snapshot in favor of the newest state. Network sends never hold the
state lock, and a failed client cannot interrupt peers. Shutdown cancels sender tasks
and closes live sockets.

```javascript
const socket = new WebSocket("ws://localhost:8000/ws/dashboard");
socket.addEventListener("message", (event) => {
  const snapshot = JSON.parse(event.data);
  console.log(snapshot.snapshot_version, snapshot.system_mode);
});
```

This prototype stream is not a certified life-safety notification channel.
