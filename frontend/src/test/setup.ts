import { configure } from "@testing-library/react";

import "@testing-library/jest-dom/vitest";

// The app test drives a whole render tree; 1 s of slack is not always enough on
// a loaded machine, and a timeout there looks like a bug rather than a slow box.
configure({ asyncUtilTimeout: 5000 });
