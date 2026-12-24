/**
 * Audio configuration: narration.json and audio.json of a video project, and the sound identity of a
 * Style Pack. No Node or React imports, so workflow tools can validate files with these schemas.
 *
 * All times are seconds, all gains are dB, all loudness values are LUFS (EBU R128). File paths are
 * relative to the owner's assets folder; whoever plays them turns them into URLs. A video project may also
 * write "@shared/<asset>/<file>", "@style/<pack>/<asset>/<file>" and "@cue/<name>" (core/workflow/sound.ts).
 */
import { z } from "zod";

const seconds = z.number().finite().min(0);
const db = z.number().finite().min(-96).max(24);
const lufs = z.number().finite().min(-70).max(0);
/** Relative, forward slashes, no "..": a config can never point outside its assets folder. */
const file = z
  .string()
  .regex(/^[^\\/:][^\\:]*$/, "expected a relative path with forward slashes")
  .refine((p) => p.split("/").every((s) => s !== "" && s !== "." && s !== ".."), "path may not contain empty, '.' or '..' parts");
const id = z.string().regex(/^[a-z0-9]+(?:-[a-z0-9]+)*$/, "expected kebab-case");

/** Facts about a source file, filled in by `npm run audio -- measure <config.json>`. */
export const SourceFactsSchema = z
  .object({ duration: seconds, lufs: z.number().nullable(), truePeakDb: z.number().nullable() })
  .strict();
export type SourceFacts = z.output<typeof SourceFactsSchema>;

// Narration -----------------------------------------------------------------------------------------

/**
 * Where word timings come from: a guess from the script, the script fitted to the pauses of the
 * recording, speech recognition, or the speech synthesizer itself. The first two are for drafts.
 */
export const TIMING_SOURCES = ["estimated", "silence-alignment", "recognition", "tts-alignment"] as const;
export type TimingSource = (typeof TIMING_SOURCES)[number];

const TimedWordSchema = z.object({ text: z.string().min(1), start: seconds, end: seconds }).strict();

export const NarrationLineSchema = z
  .object({
    /** The id of the line in the script. */
    id,
    /** Absent while timings are estimated and nothing is recorded: the line is then silent. */
    file: file.optional(),
    /** Start in the video. Leave it out to let the project timeline place the line. */
    start: seconds.optional(),
    /** Where the line begins inside `file`, for one recording that holds several lines. */
    trim: seconds.default(0),
    duration: z.number().positive(),
    /** One entry per token of the displayed text, relative to the start of the line. */
    words: z.array(TimedWordSchema).default([]),
    timing: z.enum(TIMING_SOURCES),
    source: SourceFactsSchema.optional(),
  })
  .strict()
  .superRefine((line, ctx) => {
    line.words.forEach((w, i) => {
      const bad = (message: string) => ctx.addIssue({ code: "custom", path: ["words", i], message: `"${w.text}" ${message}` });
      if (w.end < w.start) bad("ends before it starts");
      if (i && w.start < line.words[i - 1]!.start) bad("starts before the previous word");
      if (w.end > line.duration + 0.05) bad(`ends at ${w.end} s, after the line (${line.duration} s)`);
    });
    if (line.source && line.trim + line.duration > line.source.duration + 0.05)
      ctx.addIssue({ code: "custom", path: ["duration"], message: `line "${line.id}" runs past the end of its file (${line.source.duration} s)` });
  });
export type NarrationLine = z.output<typeof NarrationLineSchema>;

export const NarrationSchema = z
  .object({
    version: z.literal(1),
    language: z.string().min(2),
    /** Who speaks, and under which terms the recording may be used. */
    voice: z
      .object({
        provider: z.string(),
        name: z.string(),
        voiceId: z.string().optional(),
        model: z.string().optional(),
        /** For example "ElevenLabs free plan: non-commercial, attribution required". */
        usage: z.string(),
      })
      .strict()
      .optional(),
    lines: z.array(NarrationLineSchema),
  })
  .strict()
  .superRefine((n, ctx) => uniqueIds(n.lines, "lines", ctx));
export type Narration = z.output<typeof NarrationSchema>;
export type NarrationInput = z.input<typeof NarrationSchema>;

// Mix -----------------------------------------------------------------------------------------------

export const TRACK_KINDS = ["music", "ambience", "sfx"] as const;
export type TrackKind = (typeof TRACK_KINDS)[number];
export const FADE_CURVES = ["linear", "equal-power", "exponential"] as const;
export type FadeCurve = (typeof FADE_CURVES)[number];

const FadeSchema = z.object({ seconds, curve: z.enum(FADE_CURVES).default("equal-power") }).strict();
export type Fade = z.output<typeof FadeSchema>;

export const AudioTrackSchema = z
  .object({
    id,
    kind: z.enum(TRACK_KINDS),
    file,
    /** Start in the video. */
    start: seconds.default(0),
    /** Skips this much of the file. */
    trim: seconds.default(0),
    /** How long the track plays. Default: to the end of the file, or of the video when looped. */
    duration: z.number().positive().optional(),
    /** Repeats the file; repetitions overlap by `crossfade`. Needs `source.duration`. */
    loop: z.object({ crossfade: seconds.default(0) }).strict().optional(),
    /** Loudness the track is brought to. Default: the sound identity's level for its kind. */
    level: lufs.optional(),
    /** Added on top of the level. */
    gain: db.default(0),
    fadeIn: FadeSchema.optional(),
    fadeOut: FadeSchema.optional(),
    /** Lowered while the narrator speaks. A number overrides the amount in dB. */
    duck: z.union([z.boolean(), z.number().min(0).max(60)]).optional(),
    /** Extra gain over time (seconds in the video), linear in dB between points. */
    automation: z.array(z.object({ at: seconds, gain: db }).strict()).default([]),
    source: SourceFactsSchema.optional(),
  })
  .strict()
  .superRefine((t, ctx) => {
    const bad = (path: string, message: string) => ctx.addIssue({ code: "custom", path: [path], message: `track "${t.id}": ${message}` });
    const length = t.source && t.source.duration - t.trim;
    if (length !== undefined && length <= 0) bad("trim", "skips the whole file");
    if (t.loop && length !== undefined && t.loop.crossfade * 2 > length) bad("loop", "the crossfade is longer than half the loop");
    if (t.automation.some((p, i) => i && p.at <= t.automation[i - 1]!.at)) bad("automation", "points must be in time order");
  });
export type AudioTrack = z.output<typeof AudioTrackSchema>;

export const DuckingSchema = z
  .object({
    /** dB the track is lowered by. */
    amount: z.number().min(0).max(60),
    /** The track is fully lowered when speech starts, after moving for this long. */
    attack: seconds,
    /** Stays lowered this long after the last word, so short pauses do not pump. */
    hold: seconds,
    release: seconds,
  })
  .strict();
export type Ducking = z.output<typeof DuckingSchema>;

/** Delivery loudness, applied by the mixdown (core/audio/node/mixdown.ts). */
export const MasterSchema = z.object({ targetLufs: lufs, maxTruePeakDb: z.number().min(-20).max(0) }).strict();
export type Master = z.output<typeof MasterSchema>;

export const AudioMixSchema = z
  .object({
    version: z.literal(1),
    narration: z.object({ level: lufs.optional(), gain: db.default(0) }).strict().prefault({}),
    tracks: z.array(AudioTrackSchema).default([]),
    ducking: DuckingSchema.partial().optional(),
    master: MasterSchema.partial().optional(),
  })
  .strict()
  .superRefine((m, ctx) => uniqueIds(m.tracks, "tracks", ctx));
export type AudioMixConfig = z.output<typeof AudioMixSchema>;
export type AudioMixInput = z.input<typeof AudioMixSchema>;

// Sound identity ------------------------------------------------------------------------------------

/**
 * What a Style Pack decides about sound: the field "sound" of its style.json. A project's audio.json overrides
 * it.
 */
export const SoundIdentitySchema = z
  .object({
    /** Loudness per kind, before `gain`. */
    levels: z.object({ narration: lufs, music: lufs, ambience: lufs, sfx: lufs }).strict(),
    duckedKinds: z.array(z.enum(TRACK_KINDS)),
    ducking: DuckingSchema,
    master: MasterSchema,
    /**
     * Named sounds of the style, as "<asset id>/<file>" in its assets folder, e.g.
     * { "transition": "whoosh/whoosh.wav" }. A project plays one with the file "@cue/transition".
     */
    cues: z.record(id, file).default({}),
  })
  .strict();
export type SoundIdentity = z.output<typeof SoundIdentitySchema>;

/**
 * Starting point without artistic intent. The levels put music 12 LU under the voice before ducking.
 * They are studio defaults to be judged by ear for each style, not a standard.
 */
export const NEUTRAL_SOUND: SoundIdentity = {
  levels: { narration: -16, music: -28, ambience: -34, sfx: -24 },
  duckedKinds: ["music", "ambience"],
  ducking: { amount: 6, attack: 0.25, hold: 0.35, release: 0.7 },
  master: { targetLufs: -14, maxTruePeakDb: -1 },
  cues: {},
};

// Music analysis ------------------------------------------------------------------------------------

/** Written by `npm run audio -- analyze`; times are positions in the source file. */
export const MusicAnalysisSchema = z
  .object({
    version: z.literal(1),
    duration: seconds,
    bpm: z.number().positive().nullable(),
    /** 0-1: how well the music repeats from beat to beat. Below about 0.4, do not drive motion with it. */
    confidence: z.number().min(0).max(1),
    beats: z.array(seconds),
    /** Loudness per frequency band, 0-1, `rate` values per second. */
    levels: z.object({ rate: z.number().positive(), low: z.array(z.number()), mid: z.array(z.number()), high: z.array(z.number()) }).strict(),
  })
  .strict();
export type MusicAnalysis = z.output<typeof MusicAnalysisSchema>;

function uniqueIds(items: { id: string }[], path: string, ctx: z.RefinementCtx) {
  const seen = new Set<string>();
  items.forEach((item, i) => {
    if (seen.has(item.id)) ctx.addIssue({ code: "custom", path: [path, i, "id"], message: `id "${item.id}" is used twice` });
    seen.add(item.id);
  });
}
