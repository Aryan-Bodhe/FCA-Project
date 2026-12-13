/**
 * The export has to produce a file that still looks right away from the page,
 * which means the styling has to travel with it.
 */
import { beforeEach, describe, expect, it, vi } from "vitest";

import { exportJson, exportName, exportSvg } from "./exportImage";

function makeSvg(): SVGSVGElement {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 1000 680");
  svg.setAttribute("class", "lattice panning");

  const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
  line.setAttribute("class", "edge");
  svg.appendChild(line);

  const circle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
  circle.setAttribute("class", "node");
  circle.setAttribute("tabindex", "0");
  svg.appendChild(circle);

  document.body.appendChild(svg);
  return svg;
}

/** Captures what would have been downloaded instead of downloading it. */
function captureDownload() {
  const captured: { name: string; type: string; text: Promise<string> }[] = [];
  vi.stubGlobal("URL", {
    ...URL,
    createObjectURL: () => "blob:fake",
    revokeObjectURL: () => {},
  });
  const click = vi
    .spyOn(HTMLAnchorElement.prototype, "click")
    .mockImplementation(function (this: HTMLAnchorElement) {
      captured.push({ name: this.download, type: last!.type, text: last!.text() });
    });
  let last: Blob | undefined;
  const RealBlob = globalThis.Blob;
  vi.stubGlobal(
    "Blob",
    class extends RealBlob {
      constructor(parts: BlobPart[], options?: BlobPropertyBag) {
        super(parts, options);
        last = this as unknown as Blob;
      }
    },
  );
  return { captured, click };
}

beforeEach(() => {
  document.body.innerHTML = "";
  document.head.innerHTML = "";
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("exportName", () => {
  it("says what the file is without opening it", () => {
    expect(exportName("fca_airlines", "next_closure", 4)).toBe(
      "fca-airlines-next-closure-step-4",
    );
    expect(exportName("Benchmark 20x12", "In-Close", 0)).toBe("benchmark-20x12-in-close-step-0");
  });
});

describe("exportSvg", () => {
  it("inlines the page's custom properties so colours survive", async () => {
    const style = document.createElement("style");
    style.textContent = ":root { --node: #51607a; --edge: #aab3c2; }";
    document.head.appendChild(style);

    const svg = makeSvg();
    const { captured } = captureDownload();
    exportSvg(svg, "diagram");

    expect(captured).toHaveLength(1);
    expect(captured[0]!.name).toBe("diagram.svg");
    expect(captured[0]!.type).toBe("image/svg+xml");

    const text = await captured[0]!.text;
    expect(text).toContain("--node: #51607a");
    expect(text).toContain("--edge: #aab3c2");
  });

  it("copies the page's own rules for the diagram rather than a stale duplicate", async () => {
    const style = document.createElement("style");
    style.textContent = ".node { fill: var(--node); } .sidebar { color: red; }";
    document.head.appendChild(style);

    const svg = makeSvg();
    const { captured } = captureDownload();
    exportSvg(svg, "diagram");

    const text = await captured[0]!.text;
    expect(text).toContain(".node");
    expect(text).toContain("fill: var(--node)");
    expect(text, "unrelated page rules do not belong in the file").not.toContain(".sidebar");
  });

  it("is a standalone document and drops interaction-only state", async () => {
    const svg = makeSvg();
    const { captured } = captureDownload();
    exportSvg(svg, "diagram");

    const text = await captured[0]!.text;
    expect(text).toContain('xmlns="http://www.w3.org/2000/svg"');
    expect(text).toContain('width="1000"');
    expect(text, "a half-finished drag should not be saved").not.toContain("panning");
    expect(text, "focus order means nothing in a picture").not.toContain("tabindex");
  });

  it("leaves the diagram on the page untouched", () => {
    const svg = makeSvg();
    const { captured } = captureDownload();
    exportSvg(svg, "diagram");

    expect(captured).toHaveLength(1);
    expect(svg.getAttribute("class")).toBe("lattice panning");
    expect(svg.querySelector("circle")!.getAttribute("tabindex")).toBe("0");
    expect(svg.querySelector("style")).toBeNull();
  });
});

describe("exportJson", () => {
  it("writes the value as readable JSON", async () => {
    const { captured } = captureDownload();
    exportJson({ meta: { conceptCount: 6 } }, "trace");

    expect(captured[0]!.name).toBe("trace.json");
    expect(captured[0]!.type).toBe("application/json");
    expect(JSON.parse(await captured[0]!.text)).toEqual({ meta: { conceptCount: 6 } });
  });
});
