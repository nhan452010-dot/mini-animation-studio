import React, { useMemo } from "react";
import { AbsoluteFill, Sequence, useVideoConfig } from "remotion";
import { FrameCodeStrip } from "../../render/components/FrameCodeStrip";
import { healthyFixtures, type NeutralTokens } from "../__fixtures__/packs";
import { RESOURCE_CATEGORIES } from "../manifest-schema";
import { StyleProvider, StyleScope, useStyle } from "../react";
import { StyleRegistry } from "../registry";

/**
 * Neutral demonstration of the Style Registry inside a real render: a project selection with a
 * primary and a secondary style, and a scene-level switch to the secondary style halfway through.
 * Uses test fixtures only; no artistic Style Pack is involved.
 */
export const RegistryDemo: React.FC = () => {
  const { durationInFrames } = useVideoConfig();
  const { registry, selection } = useMemo(() => {
    const r = StyleRegistry.from(healthyFixtures);
    return {
      registry: r,
      selection: r.resolveSelection({
        primaryStyle: "test-neutral-variant",
        styleVersion: "1.0.0",
        secondaryStyles: ["test-neutral-base@~1.0.0"],
      }),
    };
  }, []);
  const half = Math.floor(durationInFrames / 2);
  return (
    <StyleProvider registry={registry} pack={selection.primary} selection={selection}>
      <Sequence durationInFrames={half} layout="none">
        <StyleScope>
          <Panel scene="Scene 1 · primary style" registry={registry} />
        </StyleScope>
      </Sequence>
      <Sequence from={half} layout="none">
        <StyleScope styleId="test-neutral-base">
          <Panel scene="Scene 2 · scene-level override" registry={registry} />
        </StyleScope>
      </Sequence>
      <FrameCodeStrip />
    </StyleProvider>
  );
};

const Panel: React.FC<{ scene: string; registry: StyleRegistry }> = ({ scene, registry }) => {
  const { width } = useVideoConfig();
  const u = width / 1440;
  const style = useStyle<NeutralTokens>();
  const { color } = style.tokens;
  const rows = RESOURCE_CATEGORIES.flatMap((c) =>
    registry.listResources(style.pack, c).map((r) => `${c}/${r.id}  ←  ${r.from}${r.implemented ? "" : "  (declared only)"}`),
  );
  return (
    <AbsoluteFill style={{ background: color.background, color: color.foreground, padding: 110 * u, fontFamily: "DejaVu Sans, sans-serif" }}>
      <div style={{ fontSize: 40 * u, color: color.accent }}>{scene}</div>
      <div style={{ fontSize: 76 * u, fontWeight: 700, marginTop: 20 * u }}>{style.manifest.displayName}</div>
      <div style={{ fontSize: 40 * u, marginTop: 10 * u }}>
        {style.pack.key} · status {style.manifest.status} · tokens “{style.tokens.label}”
      </div>
      <div style={{ display: "flex", gap: 24 * u, marginTop: 60 * u }}>
        {Object.entries(color).map(([k, v]) => (
          <div key={k} style={{ flex: 1 }}>
            <div style={{ height: 220 * u, background: v, border: `${3 * u}px solid ${color.foreground}` }} />
            <div style={{ fontSize: 30 * u, marginTop: 12 * u }}>{k}</div>
            <div style={{ fontSize: 28 * u, opacity: 0.7, fontFamily: "DejaVu Sans Mono, monospace" }}>{v}</div>
          </div>
        ))}
      </div>
      <div style={{ fontSize: 40 * u, marginTop: 80 * u, color: color.accent }}>Resolved resources</div>
      <div style={{ fontSize: 32 * u, lineHeight: 1.7, marginTop: 16 * u, fontFamily: "DejaVu Sans Mono, monospace" }}>
        {rows.map((r) => (
          <div key={r}>{r}</div>
        ))}
      </div>
    </AbsoluteFill>
  );
};
