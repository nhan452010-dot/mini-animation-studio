# Audio verification

All checks passed. Speech: 3 spans, 39 words, eSpeak NG test voice.

| | Check | Result | Limit |
|---|---|---|---|
| PASS | Word starts from Whisper alignment | mean 26 ms, worst 67 ms | mean < 40 ms, worst < 100 ms |
| PASS | Word starts from pauses only | mean 130 ms, worst 436 ms | mean < 200 ms |
| – | For comparison: estimated from the script | mean 126 ms, worst 379 ms | no limit |
| PASS | Beats of the 100 BPM test loop | 99.97 BPM, 16 beats, worst 5 ms | 16 beats, worst < 15 ms |
| PASS | Mix loudness | -14.1 LUFS | -14 ± 0.3 |
| PASS | Mix true peak | -1.5 dBTP | ≤ -1 |
| PASS | The same after AAC encoding | -14.1 LUFS, -1.4 dBTP | -14 ± 0.3, ≤ -1 |
| PASS | Ducking under speech | 5.90 dB lower | 6 ± 0.5 dB |
| PASS | Beat distance across the loop point | 597 ms to 603 ms | 600 ± 10 ms |
| PASS | Loop of 1000 samples, 96 times | largest step 0.00041 | < 0.001 of full scale |
| PASS | Crossfade longer than an unmeasured loop | refused | refused |
| PASS | Sound against picture, mixdown | 0.0, 0.0, 0.0, 0.0 ms | within 10 ms |
| PASS | Sound against picture, Studio playback | 0.0, 0.0, 0.0, 0.0 ms | within 10 ms |
| PASS | Sound of a partial render (frames 45-74) | tick at 0.5000 s | 0.5 s ± 10 ms |
