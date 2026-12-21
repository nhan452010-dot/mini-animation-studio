import React, { createContext, useContext, useMemo } from "react";
import type { ResourceCategory } from "./manifest-schema";
import type { StyleRegistry } from "./registry";
import type { InstalledStylePack, ResolvedSelection } from "./types";

interface StyleContextValue {
  registry: StyleRegistry;
  pack: InstalledStylePack;
  selection?: ResolvedSelection;
}

const StyleContext = createContext<StyleContextValue | null>(null);

/** Makes one resolved Style Pack (and optionally the project's whole selection) available below. */
export const StyleProvider: React.FC<{
  registry: StyleRegistry;
  pack: InstalledStylePack;
  selection?: ResolvedSelection;
  children: React.ReactNode;
}> = ({ registry, pack, selection, children }) => {
  const value = useMemo(() => ({ registry, pack, selection }), [registry, pack, selection]);
  return <StyleContext.Provider value={value}>{children}</StyleContext.Provider>;
};

/**
 * Scene-level style override: switches to one of the project's declared secondary styles
 * (or back to the primary). Throws if the style is not part of the project's selection.
 */
export const StyleScope: React.FC<{ styleId?: string; children: React.ReactNode }> = ({ styleId, children }) => {
  const ctx = useStyleContext();
  if (!ctx.selection) {
    if (styleId && styleId !== ctx.pack.manifest.id) {
      throw new Error(`<StyleScope styleId="${styleId}"> needs a StyleProvider with a project selection.`);
    }
    return <>{children}</>;
  }
  const pack = ctx.registry.resolveSceneStyle(ctx.selection, styleId);
  return (
    <StyleProvider registry={ctx.registry} pack={pack} selection={ctx.selection}>
      {children}
    </StyleProvider>
  );
};

const useStyleContext = (): StyleContextValue => {
  const ctx = useContext(StyleContext);
  if (!ctx) throw new Error("useStyle() must be used inside <StyleProvider>.");
  return ctx;
};

/** Active Style Pack: manifest, merged tokens and a resource resolver. */
export const useStyle = <TTokens = unknown,>() => {
  const { registry, pack } = useStyleContext();
  return useMemo(
    () => ({
      pack,
      manifest: pack.manifest,
      tokens: registry.resolveTokens<TTokens>(pack),
      resource: <T,>(category: ResourceCategory, id: string): T =>
        registry.resolveResource<T>(pack, category, id).value,
    }),
    [registry, pack],
  );
};
