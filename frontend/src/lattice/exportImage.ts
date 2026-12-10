/**
 * Saving the diagram, for a report or a slide.
 *
 * SVG is the useful format -- it stays sharp at any size and its text is still
 * text -- but an `<svg>` lifted out of the page is not a valid standalone file.
 * Its colours come from CSS custom properties defined on the document and its
 * rules from the page's stylesheet, neither of which travels with the element.
 *
 * So rather than keeping a hand-written copy of the canvas's styling here --
 * which would quietly drift out of step with styles.css -- the export reads the
 * rules back out of the live document and inlines them. Custom properties are
 * resolved to their current computed values, so an export made in dark mode
 * looks like dark mode.
 *
 * PNG goes through the same serialised SVG drawn onto a canvas, so the two
 * formats always agree.
 */

/** Selectors whose rules the diagram depends on. */
const RELEVANT = /(^|[\s,])(svg\.lattice|\.lattice|\.node|\.edge|\.label)\b/;

/** Every `--x` custom property currently in force on the document. */
function customProperties(): string {
  const computed = getComputedStyle(document.documentElement);
  const lines: string[] = [];
  for (let i = 0; i < computed.length; i++) {
    const name = computed.item(i);
    if (name.startsWith("--")) {
      lines.push(`  ${name}: ${computed.getPropertyValue(name).trim()};`);
    }
  }
  return lines.join("\n");
}

/** The page's own rules for the canvas, copied verbatim. */
function canvasRules(): string {
  const out: string[] = [];
  for (const sheet of Array.from(document.styleSheets)) {
    let rules: CSSRuleList;
    try {
      rules = sheet.cssRules;
    } catch {
      continue; // cross-origin stylesheet; nothing of ours lives there
    }
    for (const rule of Array.from(rules)) {
      // Media-query blocks are skipped on purpose: the properties they switch
      // (colour scheme, reduced motion) are already baked into the resolved
      // custom property values above, and re-applying them would undo that.
      if (rule instanceof CSSStyleRule && RELEVANT.test(rule.selectorText)) {
        out.push(rule.cssText);
      }
    }
  }
  return out.join("\n");
}

function serialise(svg: SVGSVGElement): string {
  const clone = svg.cloneNode(true) as SVGSVGElement;

  // Interactive-only state does not belong in a saved picture.
  clone.querySelectorAll("[tabindex]").forEach((node) => node.removeAttribute("tabindex"));
  clone.classList.remove("panning");

  const style = document.createElementNS("http://www.w3.org/2000/svg", "style");
  style.textContent = `:root {\n${customProperties()}\n}\n${canvasRules()}`;
  clone.insertBefore(style, clone.firstChild);

  clone.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  const box = svg.viewBox.baseVal;
  if (box?.width) {
    clone.setAttribute("width", String(box.width));
    clone.setAttribute("height", String(box.height));
  }
  return new XMLSerializer().serializeToString(clone);
}

function download(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  // Revoking at once can cancel the download in some browsers; a moment is
  // enough for the click to have been acted on.
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function exportSvg(svg: SVGSVGElement, filename: string): void {
  download(new Blob([serialise(svg)], { type: "image/svg+xml" }), `${filename}.svg`);
}

export async function exportPng(svg: SVGSVGElement, filename: string, scale = 2): Promise<void> {
  const source = serialise(svg);
  const box = svg.viewBox.baseVal;
  const width = (box?.width || svg.clientWidth || 1000) * scale;
  const height = (box?.height || svg.clientHeight || 680) * scale;

  const url = URL.createObjectURL(new Blob([source], { type: "image/svg+xml" }));
  try {
    const image = new Image();
    await new Promise<void>((resolve, reject) => {
      image.onload = () => resolve();
      image.onerror = () => reject(new Error("could not render the diagram"));
      image.src = url;
    });

    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("could not render the diagram");
    context.drawImage(image, 0, 0, width, height);

    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/png"));
    if (blob) download(blob, `${filename}.png`);
  } finally {
    URL.revokeObjectURL(url);
  }
}

export function exportJson(value: unknown, filename: string): void {
  download(
    new Blob([JSON.stringify(value, null, 2)], { type: "application/json" }),
    `${filename}.json`,
  );
}

/** `airlines-next-closure-step-4`: says what it is without being opened. */
export function exportName(dataset: string, algorithm: string, step: number): string {
  const slug = (text: string) =>
    text
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-|-$/g, "");
  return `${slug(dataset)}-${slug(algorithm)}-step-${step}`;
}
