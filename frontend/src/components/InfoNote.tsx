/**
 * A short explanation kept out of the way until it is wanted.
 *
 * The left panel is a column of controls; paragraphs of prose between them
 * push everything below out of view. `<details>` carries the open/closed
 * state and the keyboard and screen-reader behaviour already, so this is a
 * marker and a stylesheet rather than a component with its own state.
 */
import type { ReactNode } from "react";

export function InfoNote({ label, children }: { label: string; children: ReactNode }) {
  return (
    <details className="info">
      <summary title={label} aria-label={label} />
      <div className="hint">{children}</div>
    </details>
  );
}
