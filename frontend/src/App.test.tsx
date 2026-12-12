import { render, screen } from "@testing-library/react";

import App from "./App.tsx";

describe("App smoke test", () => {
  it("renders the application heading", () => {
    render(<App />);
    expect(
      screen.getByRole("heading", { name: /event ticket booking/i }),
    ).toBeInTheDocument();
  });
});
