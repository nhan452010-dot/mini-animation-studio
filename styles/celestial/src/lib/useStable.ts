import { useLayoutEffect, useMemo } from "react";

/**
 * Keeps one reference for a small array or plain object until its content changes.
 *
 * Default props and inline literals such as `colors={["#fff", "#000"]}` are new objects on every render, and a
 * video renders once per frame. Without this, every `useMemo` that depends on them rebuilds its geometry on every
 * frame. Only for values JSON can hold (numbers, strings, nested arrays); functions need `useMemo` at the call site.
 */
export const useStable = <T,>(value: T): T => {
  const key = JSON.stringify(value);
  return useMemo(() => value, [key]); // eslint-disable-line react-hooks/exhaustive-deps
};

type Disposable = { dispose: () => void };

/** Frees GPU resources when they are replaced or the component unmounts: R3F does not do it for `<primitive>`. */
export const useDispose = (...resources: Disposable[]) => {
  useLayoutEffect(() => () => resources.forEach((r) => r.dispose()), resources); // eslint-disable-line react-hooks/exhaustive-deps
};
