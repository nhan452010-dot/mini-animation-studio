"""Join the full-size pieces of farm/final into the film, without encoding the pictures again. Usage: python assemble_final.py OUT.mp4 [folder] [SHOT:FIRST:LAST ...]
Without a list: the whole film with sound, black from timeline.BLACK on. Every piece is decoded once and compared with the joined film."""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); from shots import timeline as T
D = os.environ.get("DRAGON_WORK", "/home/user/work/dragon"); out = sys.argv[1]; X = sys.argv[2] if len(sys.argv) > 2 else "/mnt/project-files/dragon-raid/farm/final"; part = sys.argv[3:]
N = {s: round((min(b, T.BLACK) - a) * 30) for s, (a, b) in T.SHOTS.items()}; DARK = round((max(b for _, b in T.SHOTS.values()) - T.BLACK) * 30); run = lambda *a: subprocess.run(a, check=True, capture_output=True, text=True).stdout
def md5(p): return [l.split(",")[-1].strip() for l in run("ffmpeg", "-v", "error", "-i", p, "-map", "0:v", "-f", "framemd5", "-").splitlines() if l and l[0] != "#"]
def size(p): return tuple(int(v) for v in run("ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0", p).strip().split(","))
todo = [(s, int(a), int(b)) for s, a, b in (q.split(":") for q in part)] or [(s, 0, n) for s, n in N.items()]; files = []; sums = []
for s, a, b in todo:
    f = a
    while f < b:
        p = f"{X}/{s}_{f:04d}.mp4"
        if not os.path.exists(p): sys.exit(f"missing: {s} from picture {f}")
        m = md5(p); files.append(p); sums += m; f += len(m)
    if f != b: sys.exit(f"{s} ends at {f}, not {b}")
tmp = tempfile.mkdtemp()
if not part:
    w, h = size(files[0]); black = f"{tmp}/black.mp4"; run("ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=black:s={w}x{h}:r=30", "-frames:v", str(DARK), "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", black); files.append(black); sums += md5(black)
open(f"{tmp}/list.txt", "w").writelines(f"file '{os.path.abspath(p)}'\n" for p in files); sound = [] if part else ["-i", f"{D}/audio/mix.wav", "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "320k", "-shortest"]
run("ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", f"{tmp}/list.txt", *sound, "-c:v", "copy", "-movflags", "+faststart", out); m = md5(out)
print(len(files), "pieces,", len(m), "pictures,", "identical to the pieces" if m == sums else "DIFFERENT from the pieces", os.path.getsize(out) // 1000000, "MB", run("ffprobe", "-v", "error", "-show_entries", "stream=codec_name,width,height,avg_frame_rate,duration,nb_frames", "-of", "csv=p=0", out).replace("\n", " | "))
