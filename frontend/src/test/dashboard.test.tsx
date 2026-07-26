import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import App from "../App";
import { FacilityMap } from "../components/FacilityMap";
import { NodeDetails } from "../components/NodeDetails";
import { RoutePanel } from "../components/RoutePanel";
import { SystemOverview } from "../components/SystemOverview";
import { Timeline } from "../components/Timeline";
import { WarningsAndSimulator } from "../components/WarningsAndSimulator";
import { facility, makeSnapshot } from "./fixtures";

class MockWebSocket {
  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  static instances: MockWebSocket[] = [];
  readyState = MockWebSocket.CONNECTING;
  onopen: (() => void) | null = null;
  onmessage: ((event: MessageEvent) => void) | null = null;
  onerror: (() => void) | null = null;
  onclose: (() => void) | null = null;
  constructor(public readonly url: string) {
    MockWebSocket.instances.push(this);
  }
  open() {
    this.readyState = MockWebSocket.OPEN;
    this.onopen?.();
  }
  message(value: unknown) {
    this.onmessage?.(
      new MessageEvent("message", { data: JSON.stringify(value) }),
    );
  }
  close() {
    this.onclose?.();
  }
}

function jsonResponse(value: unknown): Response {
  return new Response(JSON.stringify(value), {
    status: 200,
    headers: { "Content-Type": "application/json" },
  });
}

beforeEach(() => {
  MockWebSocket.instances = [];
  Object.defineProperty(globalThis, "WebSocket", {
    configurable: true,
    value: MockWebSocket,
  });
});

describe("dashboard components", () => {
  it("renders facility nodes, UNKNOWN and stale states, blocked and one-way edges", () => {
    const snapshot = makeSnapshot();
    const { container } = render(
      <FacilityMap
        facility={facility}
        snapshot={snapshot}
        route={snapshot.routes[0]}
        activeFloor={1}
        selectedNodeId="room-a"
        onSelectNode={() => undefined}
        onFloorChange={() => undefined}
      />,
    );
    expect(
      screen.getByLabelText("Room Alpha, Unknown hazard"),
    ).toBeInTheDocument();
    expect(container.querySelector("[data-node-id='room-a']")).toHaveClass(
      "map-node--stale",
    );
    expect(container.querySelector("[data-edge-id='e1']")).toHaveClass(
      "map-edge--blocked",
    );
    expect(container.querySelector("[data-edge-id='e2']")).toHaveAttribute(
      "marker-end",
      "url(#arrow)",
    );
  });

  it("supports keyboard node selection and floor selection", async () => {
    const selectNode = vi.fn();
    const selectFloor = vi.fn();
    const snapshot = makeSnapshot();
    render(
      <FacilityMap
        facility={facility}
        snapshot={snapshot}
        route={snapshot.routes[0]}
        activeFloor={1}
        selectedNodeId="room-a"
        onSelectNode={selectNode}
        onFloorChange={selectFloor}
      />,
    );
    fireEvent.keyDown(screen.getByLabelText("Room Alpha, Unknown hazard"), {
      key: "Enter",
    });
    await userEvent.selectOptions(screen.getByLabelText("Active floor"), "2");
    expect(selectNode).toHaveBeenCalledWith("room-a");
    expect(selectFloor).toHaveBeenCalledWith(2);
  });

  it("renders detailed telemetry and missing telemetry safely", () => {
    const snapshot = makeSnapshot();
    const { rerender } = render(
      <NodeDetails node={facility.nodes[0]} state={snapshot.node_states[0]} />,
    );
    expect(screen.getByText("42.00 °C")).toBeInTheDocument();
    expect(screen.getByText("Stale")).toBeInTheDocument();
    rerender(
      <NodeDetails node={facility.nodes[1]} state={snapshot.node_states[1]} />,
    );
    expect(screen.getByText("No telemetry — uncertain")).toBeInTheDocument();
  });

  it("renders route styles and unmistakable no-safe-route state", () => {
    const degraded = makeSnapshot().routes[0];
    const noSafe = {
      ...degraded,
      status: "NO_SAFE_ROUTE" as const,
      selected_exit: null,
      path: [],
      traversed_edge_ids: [],
    };
    const { rerender, container } = render(
      <RoutePanel
        routes={[degraded]}
        route={degraded}
        origin="room-a"
        onOriginChange={() => undefined}
      />,
    );
    expect(container.firstChild).toHaveClass("route-panel--degraded_route");
    rerender(
      <RoutePanel
        routes={[noSafe]}
        route={noSafe}
        origin="room-a"
        onOriginChange={() => undefined}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent(
      "NO SAFE ROUTE AVAILABLE",
    );
  });

  it("renders system mode, warnings, activity and readable history", () => {
    const snapshot = makeSnapshot({ system_mode: "EMERGENCY" });
    render(
      <>
        <SystemOverview snapshot={snapshot} />
        <Timeline
          events={snapshot.route_change_history}
          onSelectNode={() => undefined}
        />
        <WarningsAndSimulator
          snapshot={snapshot}
          connection="connected"
          updateCount={9}
          onReset={async () => undefined}
        />
      </>,
    );
    expect(screen.getByText("Emergency")).toBeInTheDocument();
    expect(screen.getByText(/room-a: None/i)).toBeInTheDocument();
    expect(screen.getByText(/stale telemetry/i)).toBeInTheDocument();
    expect(
      screen.getByText(
        (_content, element) =>
          element?.tagName === "P" &&
          element.textContent?.includes("9 live snapshot updates") === true,
      ),
    ).toBeInTheDocument();
  });
});

describe("dashboard data boundaries", () => {
  it("shows loading then facility, accepts newer WebSocket snapshots and ignores stale ones", async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) =>
      Promise.resolve(
        jsonResponse(
          String(input).includes("facility") ? facility : makeSnapshot(),
        ),
      ),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(<App />);
    expect(
      screen.getByText("Loading facility command view"),
    ).toBeInTheDocument();
    await screen.findByText("Live evacuation map");
    const socket = MockWebSocket.instances[0];
    socket.open();
    socket.message(makeSnapshot({ snapshot_version: 3 }));
    socket.message(
      makeSnapshot({ snapshot_version: 2, system_mode: "EMERGENCY" }),
    );
    await waitFor(() =>
      expect(screen.getByText("Snapshot").parentElement).toHaveTextContent("3"),
    );
    expect(screen.queryByText("Emergency")).not.toBeInTheDocument();
  });

  it("retains state and shows disconnected status when the socket closes", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL) =>
        Promise.resolve(
          jsonResponse(
            String(input).includes("facility") ? facility : makeSnapshot(),
          ),
        ),
      ),
    );
    render(<App />);
    await screen.findByText("Live evacuation map");
    MockWebSocket.instances[0].open();
    MockWebSocket.instances[0].close();
    expect(
      await screen.findByText(/Retained data may be stale/i),
    ).toBeInTheDocument();
    expect(screen.getAllByText("Room Alpha")).toHaveLength(2);
  });

  it("reports backend unavailable during initial loading", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(() => Promise.reject(new Error("offline"))),
    );
    render(<App />);
    expect(
      await screen.findByText(/Backend unavailable: offline/i),
    ).toBeInTheDocument();
  });

  it("posts reset through the public API", async () => {
    const fetchMock = vi.fn((input: RequestInfo | URL) =>
      Promise.resolve(
        jsonResponse(
          String(input).includes("facility") ? facility : makeSnapshot(),
        ),
      ),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(<App />);
    await userEvent.click(
      await screen.findByRole("button", { name: "Reset backend state" }),
    );
    expect(fetchMock).toHaveBeenCalledWith("/api/reset", { method: "POST" });
  });
});
