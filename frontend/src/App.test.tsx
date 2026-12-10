/**
 * Driving the whole app the way a person does: pick, step, hover, read.
 *
 * The backend is stubbed with the committed golden traces, so what is exercised
 * here is exactly the data the real API returns.
 */
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "./App";
import { clearQueryCache } from "./api/useQuery";
import { AppProvider, type AppState } from "./state/store";
import { traces } from "./test/fixtures";

const DATASETS = [
  {
    id: "fca_airlines",
    name: "Airlines",
    fileName: "fca_airlines.csv",
    objectCount: 5,
    attributeCount: 9,
    density: 0.467,
  },
];

const ALGORITHMS = [
  { id: "next_closure", name: "NextClosure", description: "Ganter's algorithm.", supportsDetailed: true },
  { id: "close_by_one", name: "Close-by-One", description: "Kuznetsov's algorithm.", supportsDetailed: true },
  { id: "in_close", name: "In-Close", description: "Andrews' algorithm.", supportsDetailed: true },
];

const LIMITS = {
  maxObjects: 200,
  maxAttributes: 50,
  maxUploadBytes: 1000000,
  defaultMaxConcepts: 500,
  hardMaxConcepts: 2000,
  defaultMaxSteps: 20000,
  hardMaxSteps: 200000,
};

const DETAIL = {
  id: "fca_airlines",
  kind: "dataset",
  name: "Airlines",
  objects: traces.nextClosure.meta.objects,
  attributes: traces.nextClosure.meta.attributes,
  matrix: traces.nextClosure.meta.objects.map(() =>
    traces.nextClosure.meta.attributes.map(() => 1),
  ),
};

let served = traces.nextClosure;

function stubFetch() {
  return vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    const json = (body: unknown) =>
      new Response(JSON.stringify(body), {
        status: 200,
        headers: { "content-type": "application/json" },
      });

    if (url.endsWith("/api/limits")) return json(LIMITS);
    if (url.endsWith("/api/datasets")) return json(DATASETS);
    if (url.endsWith("/api/algorithms")) return json(ALGORITHMS);
    if (url.includes("/api/datasets/")) return json(DETAIL);
    if (url.endsWith("/api/estimate")) {
      return json({
        conceptCount: served.meta.conceptCount,
        hitCap: false,
        exact: true,
        cap: 2000,
        objectCount: 5,
        attributeCount: 9,
        withinDefaultLimit: true,
      });
    }
    if (url.endsWith("/api/trace")) return json(served);
    throw new Error(`unexpected request: ${url}`);
  });
}

/**
 * Most tests here are about stepping, so they start at the beginning. The app
 * itself starts at the *end* -- see "opening a lattice" below, which is the
 * test for that.
 */
const renderApp = (initial?: Partial<AppState>) =>
  render(
    <AppProvider initial={{ stepIndex: 0, ...initial }}>
      <App />
    </AppProvider>,
  );

const nodes = (container: HTMLElement) => container.querySelectorAll("circle.node");
const edges = (container: HTMLElement) => container.querySelectorAll("line.edge:not(.ghost)");

const click = (name: RegExp) => fireEvent.click(screen.getByRole("button", { name }));

beforeEach(() => {
  served = traces.nextClosure;
  clearQueryCache();
  vi.stubGlobal("fetch", stubFetch());
  window.history.replaceState(null, "", "/");
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("loading", () => {
  it("shows the lattice once the trace arrives", async () => {
    const { container } = renderApp();
    await waitFor(() => expect(container.querySelector("svg.lattice")).toBeTruthy());
    expect(await screen.findByText(/Concept Lattice Visualiser/)).toBeInTheDocument();
  });

  it("starts at step 0 with nothing drawn", async () => {
    const { container } = renderApp();
    await screen.findByText(/The lattice starts empty/);
    expect(nodes(container)).toHaveLength(0);
  });
});

describe("opening a lattice", () => {
  it("shows the finished lattice, not an empty canvas", async () => {
    const { container } = render(
      <AppProvider>
        <App />
      </AppProvider>,
    );

    await waitFor(() => expect(nodes(container)).toHaveLength(6));
    expect(screen.getByText(/Done: 6 concepts/)).toBeInTheDocument();
  });

  it("rewinds and builds from nothing when play is pressed", async () => {
    const { container } = render(
      <AppProvider>
        <App />
      </AppProvider>,
    );
    await waitFor(() => expect(nodes(container)).toHaveLength(6));

    click(/^Play$/);
    await waitFor(() => expect(nodes(container)).toHaveLength(0));
    expect(screen.getByText(/The lattice starts empty/)).toBeInTheDocument();
  });

  it("stays at the end when the selection changes", async () => {
    const { container } = render(
      <AppProvider>
        <App />
      </AppProvider>,
    );
    await waitFor(() => expect(nodes(container)).toHaveLength(6));

    // Changing what is drawn must not blank the canvas and make someone
    // replay the animation to see the lattice they just asked for.
    fireEvent.click(screen.getByRole("button", { name: /^Last step$/ }));
    await waitFor(() => expect(nodes(container)).toHaveLength(6));
  });
});

describe("stepping", () => {
  it("grows the lattice one concept at a time and shrinks it back", async () => {
    const { container } = renderApp();
    await screen.findByText(/The lattice starts empty/);

    const counts: number[] = [];
    for (let i = 0; i < traces.nextClosure.meta.conceptCount; i++) {
      click(/^Next step$/);
      await waitFor(() => expect(nodes(container)).toHaveLength(i + 1));
      counts.push(nodes(container).length);
    }
    expect(counts).toEqual([1, 2, 3, 4, 5, 6]);

    for (let i = traces.nextClosure.meta.conceptCount - 1; i >= 0; i--) {
      click(/^Previous step$/);
      await waitFor(() => expect(nodes(container)).toHaveLength(i));
    }
  });

  it("Last jumps to the finished lattice and First rewinds", async () => {
    const { container } = renderApp();
    await screen.findByText(/The lattice starts empty/);

    click(/^Last step$/);
    await waitFor(() => expect(nodes(container)).toHaveLength(6));
    expect(edges(container).length).toBe(6);
    expect(screen.getByText(/Done: 6 concepts, 6 edges/)).toBeInTheDocument();

    click(/^First step$/);
    await waitFor(() => expect(nodes(container)).toHaveLength(0));
  });

  it("disables the controls at the ends", async () => {
    renderApp();
    await screen.findByText(/The lattice starts empty/);

    expect(screen.getByRole("button", { name: /^Previous step$/ })).toBeDisabled();
    click(/^Last step$/);
    await waitFor(() =>
      expect(screen.getByRole("button", { name: /^Next step$/ })).toBeDisabled(),
    );
  });

  it("steps with the arrow keys", async () => {
    const { container } = renderApp();
    await screen.findByText(/The lattice starts empty/);

    fireEvent.keyDown(window, { key: "ArrowRight" });
    await waitFor(() => expect(nodes(container)).toHaveLength(1));
    fireEvent.keyDown(window, { key: "End" });
    await waitFor(() => expect(nodes(container)).toHaveLength(6));
    fireEvent.keyDown(window, { key: "Home" });
    await waitFor(() => expect(nodes(container)).toHaveLength(0));
  });

  it("ignores arrow keys while a form control has focus", async () => {
    const { container } = renderApp();
    await screen.findByText(/The lattice starts empty/);

    const select = screen.getByLabelText("Algorithm");
    select.focus();
    fireEvent.keyDown(select, { key: "ArrowRight" });
    expect(nodes(container)).toHaveLength(0);
  });

  it("reports progress in the counter", async () => {
    renderApp();
    await screen.findByText(/The lattice starts empty/);
    expect(screen.getByText(/0\/6 concepts/)).toBeInTheDocument();

    click(/^Last step$/);
    await waitFor(() => expect(screen.getByText(/6\/6 concepts/)).toBeInTheDocument());
  });
});

describe("the removed edge", () => {
  it("shows a ghost on the step where a concept lands between two others", async () => {
    served = traces.closeByOne;
    const { container } = renderApp({ algorithm: "close_by_one" });
    await screen.findByText(/The lattice starts empty/);

    const removes = (step: (typeof traces.closeByOne.steps)[number]) =>
      (step.ops ?? []).filter((op) => op.op === "remove_edge").length;

    // Close-by-One finds concepts out of order, so some arrive between two
    // already-linked ones and the edge that skipped past them has to go.
    const ghostStep = traces.closeByOne.steps.find((step) => removes(step) > 0);
    expect(ghostStep).toBeDefined();

    for (let i = 0; i < ghostStep!.index; i++) click(/^Next step$/);
    await waitFor(() =>
      expect(container.querySelectorAll("line.edge.ghost")).toHaveLength(
        removes(ghostStep!),
      ),
    );

    // The ghost belongs to its own step: on the next step that removes nothing
    // it is gone again.
    const quiet = traces.closeByOne.steps.find(
      (step) => step.index > ghostStep!.index && removes(step) === 0,
    );
    expect(quiet).toBeDefined();
    for (let i = ghostStep!.index; i < quiet!.index; i++) click(/^Next step$/);
    await waitFor(() => expect(container.querySelectorAll("line.edge.ghost")).toHaveLength(0));
  });
});

describe("reading the diagram", () => {
  it("writes reduced labels in Labels mode", async () => {
    const { container } = renderApp({ nodeDisplay: "labels" });
    await screen.findByText(/The lattice starts empty/);
    click(/^Last step$/);

    await waitFor(() => expect(nodes(container)).toHaveLength(6));
    const labels = [...container.querySelectorAll("text.label")].map((t) => t.textContent);
    expect(labels).toContain("Asia_Pacific");
    expect(labels).toContain("Ansett_Australia");
    expect(labels.join(" ")).toContain("Europe");
  });

  it("has no labels in Off mode", async () => {
    const { container } = renderApp({ nodeDisplay: "off" });
    await screen.findByText(/The lattice starts empty/);
    click(/^Last step$/);

    await waitFor(() => expect(nodes(container)).toHaveLength(6));
    expect(container.querySelectorAll("text.label")).toHaveLength(0);
  });

  it("pins a concept on click and shows its details", async () => {
    const { container } = renderApp();
    await screen.findByText(/The lattice starts empty/);
    click(/^Last step$/);
    await waitFor(() => expect(nodes(container)).toHaveLength(6));

    fireEvent.click(nodes(container)[0]!);

    const panel = await screen.findByText(/Concept #0 \(pinned\)/);
    expect(panel).toBeInTheDocument();
    // The top concept of the airlines lattice holds every airline.
    expect(screen.getAllByText("Air_Canada").length).toBeGreaterThan(0);
  });

  it("unpins with Escape", async () => {
    const { container } = renderApp();
    await screen.findByText(/The lattice starts empty/);
    click(/^Last step$/);
    await waitFor(() => expect(nodes(container)).toHaveLength(6));

    fireEvent.click(nodes(container)[0]!);
    await screen.findByText(/Concept #0 \(pinned\)/);

    fireEvent.keyDown(window, { key: "Escape" });
    await waitFor(() => expect(screen.queryByText(/\(pinned\)/)).toBeNull());
  });
});

describe("detailed mode", () => {
  it("explains why a candidate was rejected", async () => {
    served = traces.nextClosureDetailed;
    renderApp({ granularity: "detailed" });
    await screen.findByText(/The lattice starts empty/);

    const reject = traces.nextClosureDetailed.steps.find((step) => step.kind === "reject");
    expect(reject).toBeDefined();

    for (let i = 0; i < reject!.index; i++) click(/^Next step$/);
    await waitFor(() => expect(screen.getByText(/not canonical/)).toBeInTheDocument());
    expect(screen.getAllByText(/Rejected/).length).toBeGreaterThan(0);
  });

  it("skips to the next concept", async () => {
    served = traces.nextClosureDetailed;
    const { container } = renderApp({ granularity: "detailed" });
    await screen.findByText(/The lattice starts empty/);

    click(/Concept ▶/);
    await waitFor(() => expect(nodes(container)).toHaveLength(1));
    click(/Concept ▶/);
    await waitFor(() => expect(nodes(container)).toHaveLength(2));
    click(/◀ Concept/);
    await waitFor(() => expect(nodes(container)).toHaveLength(1));
  });

  it("labels In-Close's absorbed attributes as absorbed, not rejected", async () => {
    served = traces.inCloseDetailed;
    renderApp({ algorithm: "in_close", granularity: "detailed" });
    await screen.findByText(/The lattice starts empty/);

    const absorbed = traces.inCloseDetailed.steps.find(
      (step) => step.algo?.outcome === "absorbed",
    );
    expect(absorbed).toBeDefined();

    for (let i = 0; i < absorbed!.index; i++) click(/^Next step$/);
    await waitFor(() =>
      expect(screen.getByText(/Absorbed into the closure/)).toBeInTheDocument(),
    );
  });
});

describe("the cross-table", () => {
  it("opens and marks the pinned concept's rows and columns", async () => {
    const { container } = renderApp();
    await screen.findByText(/The lattice starts empty/);
    click(/^Last step$/);
    await waitFor(() => expect(nodes(container)).toHaveLength(6));

    fireEvent.click(screen.getByRole("button", { name: "show" }));
    const table = await screen.findByRole("table");
    expect(within(table).getAllByRole("row")).toHaveLength(6); // header + 5 airlines

    fireEvent.click(nodes(container)[0]!);
    await waitFor(() => expect(table.querySelectorAll(".in-extent").length).toBeGreaterThan(0));
  });
});

describe("the address bar", () => {
  it("records the step so a link reopens it there", async () => {
    renderApp({ algorithm: "in_close" });
    await screen.findByText(/The lattice starts empty/);
    click(/^Next step$/);
    click(/^Next step$/);

    await waitFor(() => {
      expect(window.location.search).toContain("algorithm=in_close");
      expect(window.location.search).toContain("step=2");
    });
  });

  it("writes no step once you are at the end, so a bare link opens there", async () => {
    renderApp({ algorithm: "in_close" });
    await screen.findByText(/The lattice starts empty/);
    click(/^Last step$/);

    await waitFor(() => expect(window.location.search).not.toContain("step="));
  });
});
