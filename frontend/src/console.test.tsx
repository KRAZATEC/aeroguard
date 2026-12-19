// @vitest-environment jsdom
import { it, expect, vi } from "vitest";
import { render, fireEvent } from "@testing-library/react";
import { Evidence, Tag } from "./components/Common";
import { count, time } from "./api";
it("opens the full frame ID from a short evidence label", () => {
  const open = vi.fn();
  const view = render(<Evidence ids={["abcdef12345678"]} open={open} />);
  fireEvent.click(view.getByText("abcdef1"));
  expect(open).toHaveBeenCalledWith("abcdef12345678");
});
it("keeps severity readable without color", () =>
  expect(render(<Tag value="critical" />).getByText("critical")).toBeTruthy());
it("handles missing readings and empty counts", () => {
  expect(time()).toBe("—");
  expect(count({})).toBe(0);
  expect(count({ person: 2, vehicle: 1 })).toBe(3);
});
