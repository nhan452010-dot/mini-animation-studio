"""The cut: 150 beats a minute, so one beat is 0.4 s and every cut lies on a beat."""

BEAT = 0.4
SHOTS = [("0", 0.0), ("2", 4.8), ("3a", 10.4), ("3b", 12.0), ("3c", 15.2), ("4", 18.4), ("5", 23.2), ("6", 28.0), ("8", 36.8), ("9", 41.6), ("10", 46.4), ("11", 51.2), ("12", 57.6)]  # fmt: skip
END = 63.2
HOOK = 0.6  # shot 0 opens the film with the flight around the boat: shot 6 from this second on, up to the blow on the water
START = dict(SHOTS)


def length(shot):
    names = [n for n, _ in SHOTS]
    i = names.index(shot) if shot in names else 0
    return ([a for _, a in SHOTS] + [END])[i + 1] - SHOTS[i][1]


def at(shot, dt):
    """Film second of a moment in a shot."""
    return START[shot] + dt


# shot and second in it, who, what, the pieces cut from the recording (from, to), silence between them. The recordings are not in the repository.
SAID = [
    ("0", 0.10, "MC", "Khứa này xin quá giang. Quá giang thôi đó.", [(0.12, 2.13), (2.53, 3.70)], 0.26),
    ("2", 0.45, "Tâm", "Chậm thôi nghen ngoại, con yếu tim.", [(0.04, 2.05)], 0),
    ("2", 2.70, "Ngoại", "Ờ. Ngoại già rồi, chạy chậm lắm.", [(0.13, 0.62), (0.92, 1.90), (2.20, 3.08)], 0.24),
    ("3a", 0.15, "Ngoại", "Chết cha. Nồi cơm!", [(4.50, 5.29), (5.55, 6.18)], 0.16),
    ("4", 0.40, "Bảy", "Ngoại đi đâu đây ngoại?", [(0.0, 1.23)], 0),
    ("4", 1.95, "Ngoại", "Dìa nấu cơm. Tụi bây cũng dìa hả?", [(7.16, 7.96), (8.22, 9.23)], 0.24),
    ("5", 0.30, "Ngoại", "Bảy! Má con khỏe hôn?", [(10.22, 10.68), (10.99, 11.98)], 0.28),
    ("5", 2.15, "Tâm", "Ngoại ơi, chậm lại!", [(2.80, 4.24)], 0),
    ("5", 3.65, "Ngoại", "Ờ, ngoại cũng thấy chậm.", [(12.70, 13.29), (13.46, 14.57)], 0.12),
    ("6", 6.60, "Tâm", "Ngoại ơi, cua kìa!", [(4.88, 6.45)], 0),
    ("8", 1.30, "Chú Ba", "Ngoại mới đi chợ dìa hả?", [(0.0, 1.40)], 0),
    ("9", 1.80, "Tâm", "Thơm mùi nắng…", [(7.07, 8.37)], 0),
    ("9", 3.45, "Chú Ba", "Quần tao!", [(2.89, 3.76)], 0),
    ("10", 0.35, "Loa", "Hạng nhất! Ngoại ơi, dừng!", [(0.12, 0.83), (1.0, 2.30)], 0.17),
    ("10", 2.95, "Ngoại", "Nhà ngoại đâu có ở đây.", [(15.48, 16.79)], 0),
    ("11", 1.70, "Ngoại", "Ủa. Chưa cắm điện.", [(17.66, 17.98), (18.43, 19.18)], 0.55),
    ("11", 4.05, "MC", "Cả giải đua thua một cái phích cắm.", [(5.18, 7.10)], 0),
    ("12", 0.80, "Ngoại", "Chết cha. Gạo để quên ngoài chợ.", [(20.17, 20.77), (21.08, 22.30)], 0.40),
]
SCREAM = ("9", 0.15, "Tâm", (8.99, 10.32))  # his scream before the shorts land on his face
SLOW_SCREAM = ("6", 3.15, "Tâm", (8.99, 10.10), 1.55)  # while the boat flies
HOOK_SCREAM = ("0", 3.50, "Tâm", (8.99, 9.85), 1.30)  # the same in the opening, after the narrator
FREEZE = 0.10, 0.50, 4.40, 4.78  # shot 8: time brakes from .. to, and runs again from .. to
LINES = []  # from, to, who, what
for shot, dt, who, text, parts, gap in SAID:
    LINES.append((at(shot, dt), at(shot, dt) + sum(b - a for a, b in parts) + gap * (len(parts) - 1), who, text))
