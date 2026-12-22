import { createElement, useState } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";
import { useStable } from "./useStable";

/** Renders one component several times in a row and returns what `useStable` gave for each value. */
const renderWith = <T,>(values: T[]): T[] => {
  const seen: T[] = [];
  const Probe = () => {
    const [pass, setPass] = useState(0);
    seen.push(useStable(values[pass]));
    if (pass < values.length - 1) setPass(pass + 1);
    return null;
  };
  renderToStaticMarkup(createElement(Probe));
  return seen;
};

describe("useStable", () => {
  it("keeps the first reference while the content is equal", () => {
    const seen = renderWith([["#111", "#222"], ["#111", "#222"], ["#111", "#222"]]);
    expect(seen).toHaveLength(3);
    expect(seen[1]).toBe(seen[0]);
    expect(seen[2]).toBe(seen[0]);
  });

  it("follows a change of content", () => {
    const seen = renderWith([{ origin: [0, 1], far: 10 }, { origin: [0, 1], far: 20 }]);
    expect(seen[1]).not.toBe(seen[0]);
    expect(seen[1]).toEqual({ origin: [0, 1], far: 20 });
  });

  it("passes undefined through", () => {
    expect(renderWith([undefined, undefined])).toEqual([undefined, undefined]);
  });
});
