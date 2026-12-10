/**
 * The note must not reflow the panel it sits in. That is the whole reason it
 * exists, so it is what these tests pin: the card is absent until asked for,
 * and when it appears it is `fixed`, outside the flow.
 */
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { InfoNote } from "./InfoNote";

function renderNote() {
  render(<InfoNote label="What this does">The explanation.</InfoNote>);
  return screen.getByRole("button", { name: "What this does" });
}

describe("InfoNote", () => {
  it("shows nothing until the marker is pointed at", () => {
    renderNote();
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("opens on hover and closes again on leaving", () => {
    const marker = renderNote();

    fireEvent.mouseEnter(marker);
    expect(screen.getByRole("tooltip")).toHaveTextContent("The explanation.");

    fireEvent.mouseLeave(marker);
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("opens on keyboard focus, so it is not hover-only", () => {
    const marker = renderNote();

    fireEvent.focus(marker);
    expect(screen.getByRole("tooltip")).toBeInTheDocument();

    fireEvent.blur(marker);
    expect(screen.queryByRole("tooltip")).toBeNull();
  });

  it("is placed by coordinates rather than in the flow", () => {
    const marker = renderNote();
    fireEvent.mouseEnter(marker);

    // jsdom does not load the stylesheet, so `position: fixed` itself is not
    // observable here. What is: the card carries the class the stylesheet
    // fixes, and it is placed from the marker's rect instead of flowing
    // after it.
    const card = screen.getByRole("tooltip");
    expect(card).toHaveClass("info-note-card");
    expect(card.style.left).not.toBe("");
    expect(card.style.top).not.toBe("");
    expect(marker.contains(card)).toBe(false);
  });

  it("names the card as the marker's description while it is open", () => {
    const marker = renderNote();
    fireEvent.mouseEnter(marker);

    expect(marker).toHaveAttribute("aria-describedby", screen.getByRole("tooltip").id);
    expect(marker).toHaveAttribute("aria-expanded", "true");
  });
});
