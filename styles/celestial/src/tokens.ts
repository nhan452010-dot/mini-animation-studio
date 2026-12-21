import tokensJson from "../tokens/DESIGN_TOKENS.json";

export const tokens = tokensJson;
export type WorldKey = keyof typeof tokensJson.worlds;
export type LightingKey = keyof typeof tokensJson.lighting;
export type WorldTokens = (typeof tokensJson.worlds)[WorldKey];
export type LightingTokens = (typeof tokensJson.lighting)[LightingKey];

export const worldKeys = Object.keys(tokensJson.worlds) as WorldKey[];
export const lightingKeys = Object.keys(tokensJson.lighting) as LightingKey[];

export const getWorld = (k: WorldKey): WorldTokens => tokensJson.worlds[k];
export const getLighting = (k: LightingKey): LightingTokens => tokensJson.lighting[k];
