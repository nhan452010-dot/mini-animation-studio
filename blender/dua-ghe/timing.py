"""The cut of the moving storyboard: 150 beats a minute, so one beat is 0.4 s and every cut lies on a beat."""

BEAT = 0.4
SHOTS = [("1a", 0.0), ("1b", 1.6), ("2", 3.2), ("3a", 8.0), ("3b", 9.6), ("3c", 12.8), ("4", 16.0), ("5", 20.8), ("6a", 25.6), ("6b", 27.2), ("7a", 28.8),
         ("7b", 31.2), ("8", 33.6), ("9", 38.4), ("10", 43.2), ("11", 48.0), ("12", 54.4)]  # fmt: skip
END = 60.0
START = dict(SHOTS)
LINES = [  # from, to, who, what
    (0.3, 3.1, "MC", "Khứa này xin quá giang. Quá giang thôi đó."),
    (3.4, 5.4, "Tâm", "Chậm thôi nghen ngoại, con yếu tim."),
    (5.6, 7.9, "Ngoại", "Ờ. Ngoại già rồi, chạy chậm lắm."),
    (8.2, 9.6, "Ngoại", "Chết cha. Nồi cơm!"),
    (16.3, 18.2, "Bảy", "Ngoại đi đâu đây ngoại?"),
    (18.4, 20.6, "Ngoại", "Dìa nấu cơm. Tụi bây cũng dìa hả?"),
    (21.2, 23.0, "Ngoại", "Bảy! Má con khỏe hôn?"),
    (23.2, 24.3, "Tâm", "Ngoại ơi, chậm lại!"),
    (24.3, 25.6, "Ngoại", "Ờ, ngoại cũng thấy chậm."),
    (31.4, 33.4, "Tâm", "Ngoại ơi, cua kìa!"),
    (34.4, 37.6, "Chú Ba", "Ngoại mới đi chợ dìa hả?"),
    (40.3, 41.7, "Tâm", "Thơm mùi nắng…"),
    (41.8, 43.0, "Chú Ba", "Quần tao!"),
    (43.6, 45.6, "Loa", "Hạng nhất! Ngoại ơi, dừng!"),
    (45.8, 47.8, "Ngoại", "Nhà ngoại đâu có ở đây."),
    (49.6, 51.4, "Ngoại", "Ủa. Chưa cắm điện."),
    (51.6, 54.2, "MC", "Cả giải đua thua một cái phích cắm."),
    (55.2, 58.2, "Ngoại", "Chết cha. Gạo để quên ngoài chợ."),
]
