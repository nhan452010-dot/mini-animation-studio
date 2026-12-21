/**
 * Deterministic fixed-step simulation with checkpoint caching, for behaviour that
 * has no closed form (flocking, collisions, coupled springs...).
 *
 * The state at time t is always obtained by integrating from t = 0 with the same
 * fixed dt, so it does not depend on the render frame rate or the order in which
 * frames are requested. Checkpoints keep random access cheap.
 */
export interface FixedStepSimulationOptions<S> {
  initial: S;
  /** Pure step function: must not mutate `state`; returns the next state. */
  step: (state: S, dt: number, time: number) => S;
  /** Fixed time step in seconds (default 1/120). */
  dt?: number;
  /** Store a checkpoint every N steps (default 60). */
  checkpointEvery?: number;
  /** Optional interpolation between the two steps surrounding t. */
  interpolate?: (a: S, b: S, alpha: number) => S;
  /** Hard limit on simulated time in seconds (default 600). */
  maxTime?: number;
}

export interface FixedStepSimulation<S> {
  stateAt(time: number): S;
  stateAtFrame(frame: number, fps: number): S;
  readonly dt: number;
}

export const createFixedStepSimulation = <S>(opts: FixedStepSimulationOptions<S>): FixedStepSimulation<S> => {
  const dt = opts.dt ?? 1 / 120;
  const every = Math.max(1, opts.checkpointEvery ?? 60);
  const maxSteps = Math.ceil((opts.maxTime ?? 600) / dt);
  const checkpoints: S[] = [opts.initial]; // checkpoints[k] = state after k * every steps

  const stateAtStep = (n: number): S => {
    const target = Math.min(Math.max(0, n), maxSteps);
    const k = Math.floor(target / every);
    while (checkpoints.length <= k) {
      const base = checkpoints.length - 1;
      let s = checkpoints[base];
      for (let i = 0; i < every; i++) s = opts.step(s, dt, (base * every + i) * dt);
      checkpoints.push(s);
    }
    let s = checkpoints[k];
    for (let i = k * every; i < target; i++) s = opts.step(s, dt, i * dt);
    return s;
  };

  const stateAt = (time: number): S => {
    const exact = Math.max(0, time) / dt;
    // Round tiny floating-point error (e.g. 0.1 / (1/120) = 11.999999) to the nearest step.
    const near = Math.round(exact);
    const steps = Math.abs(exact - near) < 1e-6 ? near : exact;
    const n = Math.floor(steps);
    if (!opts.interpolate || steps === n) return stateAtStep(n);
    return opts.interpolate(stateAtStep(n), stateAtStep(n + 1), steps - n);
  };

  return { dt, stateAt, stateAtFrame: (frame, fps) => stateAt(frame / fps) };
};
