/**
 * A short explanation kept out of the way until it is wanted.
 *
 * The left panel is a column of controls; paragraphs of prose between them
 * push everything below out of view. An earlier version used `<details>`,
 * which solved that but introduced a worse problem: opening one reflowed the
 * whole column, so the control you were reading about moved under your
 * pointer. This floats the note instead, so nothing on the panel shifts.
 *
 * It is positioned `fixed` from the marker's own rect rather than absolutely
 * inside the panel, because `.left` scrolls (`overflow-y: auto`), and an
 * absolutely positioned card would be clipped at the panel's edges.
 */
import { useCallback, useEffect, useId, useRef, useState, type ReactNode } from "react";

/** Card geometry, needed here to keep the card inside the window. */
const WIDTH = 252;
const GAP = 9;
const MARGIN = 10;

interface Placement {
  left: number;
  /** The marker's own vertical centre. Kept so that resolving `top` against
   *  the measured height is idempotent -- recomputing from `top` instead
   *  would shift the card up by half its height on every pass. */
  anchorY: number;
  top: number;
}

export function InfoNote({ label, children }: { label: string; children: ReactNode }) {
  const trigger = useRef<HTMLButtonElement>(null);
  const card = useRef<HTMLDivElement>(null);
  const [placement, setPlacement] = useState<Placement | null>(null);
  const id = useId();

  const open = useCallback(() => {
    const anchor = trigger.current?.getBoundingClientRect();
    if (!anchor) return;
    // Prefer the right of the marker; flip to the left when there is no room.
    const right = anchor.right + GAP;
    const left = right + WIDTH + MARGIN > window.innerWidth ? anchor.left - GAP - WIDTH : right;
    const anchorY = anchor.top + anchor.height / 2;
    setPlacement({ left: Math.max(MARGIN, left), anchorY, top: anchorY });
  }, []);

  const close = useCallback(() => setPlacement(null), []);

  // Measured after paint: the height is only known once the text has wrapped,
  // and a card near the bottom of the window has to be pulled back up.
  useEffect(() => {
    if (!placement || !card.current) return;
    const height = card.current.offsetHeight;
    const top = Math.min(
      Math.max(MARGIN, placement.anchorY - height / 2),
      window.innerHeight - height - MARGIN,
    );
    if (Math.abs(top - placement.top) > 0.5) {
      setPlacement({ ...placement, top });
    }
  }, [placement]);

  // Scrolling the panel moves the marker out from under its own card.
  useEffect(() => {
    if (!placement) return;
    window.addEventListener("scroll", close, true);
    return () => window.removeEventListener("scroll", close, true);
  }, [placement, close]);

  return (
    <span className="info-note">
      <button
        ref={trigger}
        type="button"
        className="info-note-marker"
        aria-label={label}
        aria-expanded={placement !== null}
        aria-describedby={placement ? id : undefined}
        onMouseEnter={open}
        onMouseLeave={close}
        onFocus={open}
        onBlur={close}
        onClick={() => (placement ? close() : open())}
        onKeyDown={(event) => {
          if (event.key === "Escape") close();
        }}
      />
      {placement && (
        <div
          ref={card}
          id={id}
          role="tooltip"
          className="info-note-card"
          style={{ left: placement.left, top: placement.top }}
        >
          <strong>{label}</strong>
          <p>{children}</p>
        </div>
      )}
    </span>
  );
}
