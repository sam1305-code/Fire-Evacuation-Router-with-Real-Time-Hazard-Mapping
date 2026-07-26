import { useCallback, useEffect, useRef, useState } from "react";

import { api, websocketUrl } from "../api";
import type { ConnectionState, Facility, SystemSnapshot } from "../types";

export interface DashboardData {
  facility: Facility | null;
  snapshot: SystemSnapshot | null;
  connection: ConnectionState;
  error: string | null;
  updateCount: number;
  reset: () => Promise<void>;
}

export function useDashboardData(): DashboardData {
  const [facility, setFacility] = useState<Facility | null>(null);
  const [snapshot, setSnapshot] = useState<SystemSnapshot | null>(null);
  const [connection, setConnection] = useState<ConnectionState>("connecting");
  const [error, setError] = useState<string | null>(null);
  const [updateCount, setUpdateCount] = useState(0);
  const latestVersion = useRef(-1);

  useEffect(() => {
    let active = true;
    let socket: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let retry = 0;

    const acceptSnapshot = (incoming: SystemSnapshot) => {
      if (!active || incoming.snapshot_version <= latestVersion.current) return;
      latestVersion.current = incoming.snapshot_version;
      setSnapshot(incoming);
      setUpdateCount((count) => count + 1);
    };

    const connect = () => {
      if (
        !active ||
        socket?.readyState === WebSocket.OPEN ||
        socket?.readyState === WebSocket.CONNECTING
      )
        return;
      setConnection("connecting");
      socket = new WebSocket(websocketUrl());
      socket.onopen = () => {
        retry = 0;
        setConnection("connected");
        setError(null);
      };
      socket.onmessage = (event) => {
        try {
          acceptSnapshot(JSON.parse(String(event.data)) as SystemSnapshot);
        } catch {
          setError("A malformed dashboard update was ignored.");
        }
      };
      socket.onerror = () => setConnection("disconnected");
      socket.onclose = () => {
        socket = null;
        if (!active) return;
        setConnection("disconnected");
        const delay = Math.min(10_000, 500 * 2 ** retry);
        retry += 1;
        reconnectTimer = window.setTimeout(connect, delay);
      };
    };

    void Promise.all([api.facility(), api.state()])
      .then(([loadedFacility, initial]) => {
        if (!active) return;
        setFacility(loadedFacility);
        acceptSnapshot(initial);
        connect();
      })
      .catch((reason: unknown) => {
        if (!active) return;
        setError(
          reason instanceof Error
            ? reason.message
            : "Dashboard initialization failed.",
        );
        setConnection("disconnected");
        connect();
      });

    return () => {
      active = false;
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer);
      socket?.close();
    };
  }, []);

  const reset = useCallback(async () => {
    const fresh = await api.reset();
    latestVersion.current = fresh.snapshot_version;
    setSnapshot(fresh);
  }, []);

  return { facility, snapshot, connection, error, updateCount, reset };
}
