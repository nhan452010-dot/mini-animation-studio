"""Puts the pictures of duet.py together: the test with the sound of the source, and the same beside the source.

    python join.py frames/ source.mp4 out.mp4 [--fps 15]      # out.mp4 and out-so-sanh.mp4 (source above, ours below)

ffmpeg lays the source, an upright screen recording, on its side; CROP stands it up and takes the picture of the clip out of it."""

import argparse
import subprocess

CROP = "transpose=1,crop=520:332:0:418"


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("frames")
    a.add_argument("source")
    a.add_argument("out")
    a.add_argument("--fps", type=int, default=30, help="15: only every second picture is there")
    a = a.parse_args()
    step = 30 // a.fps
    pictures = ["-framerate", "30", "-i", f"{a.frames}/%05d.png"] if step == 1 else ["-framerate", str(a.fps), "-pattern_type", "glob"]
    if step > 1:
        pictures += ["-i", f"{a.frames}/*[02468].png"]
    code = "-c:v libx264 -crf 17 -preset slow -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart -shortest".split()
    base = ["ffmpeg", "-y", "-loglevel", "error", *pictures, "-i", a.source]
    subprocess.run([*base, "-map", "0:v", "-map", "1:a", *code, a.out], check=True)
    size = "scale=1040:664:flags=lanczos"
    both = f"[1:v]{CROP},fps={a.fps},{size}[s];[0:v]{size}[o];[s][o]vstack[v]"
    name = a.out.rsplit(".", 1)[0] + "-so-sanh.mp4"
    subprocess.run([*base, "-filter_complex", both, "-map", "[v]", "-map", "1:a", *code, name], check=True)


if __name__ == "__main__":
    main()
