import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { App } from "./App";

describe("App", () => {
  it("shows the product name as the main page heading", () => {
    const html = renderToStaticMarkup(<App />);

    expect(html).toContain("<h1>TalentMatch</h1>");
  });
});
