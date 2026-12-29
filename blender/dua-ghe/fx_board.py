"""The storyboard stills with their hand-drawn effects: python fx_board.py FOLDER_WITH_STILLS [SHOT...] -> fx_SHOT.png beside them.
Run it from a copy of styles/realistic/blender. The places are read off the stills by eye; in motion they will come from the scene."""

import os
import sys

sys.path[:0] = [os.path.dirname(os.path.abspath(__file__)), os.getcwd()]
from PIL import Image
from fx import CYAN, PINK, PURPLE, RED, WHITE, YELLOW, Sheet, impact


def s1a(s):
    s.rush((290, 340), 30, (330, 470), (WHITE, WHITE, YELLOW), (4, 15))
    s.inked([(20, 800), (130, 640), (232, 470)], 15, CYAN, 4, taper=(0.1, 0.95)).inked([(530, 760), (420, 600), (345, 460)], 15, PINK, 4, taper=(0.1, 0.95))
    s.at(0.4).word("VÚÚÚT!", (275, 205), 100, YELLOW, -8, grow=0.06, plate=RED)


def s1b(s):
    s.rush((270, 440), 26, (400, 500), (WHITE, YELLOW, PURPLE), (5, 18), (180, 360))
    s.flame((360, 200), 84, 165, 34)
    s.shock((385, 545), 62, 96, (-50, 60), 5, CYAN)
    s.at(0.4).word("BRỪM BRỪM", (175, 268), 62, YELLOW, -9, plate=RED)
    s.at(0.8).crown((250, 402), 21, YELLOW)


def s3a(s):
    s.at(0.0).shock((272, 400), 105, 160, (185, 300), 7, WHITE, 11)
    s.at(0.0).word("!!!", (105, 330), 120, RED, -14, second=YELLOW)


EYES = (432, 618), (336, 596), 44  # Tam's, on their strings


def s3b(s):
    s.at(0.8).eyes(*EYES)
    s.at(0.8).rush((235, 290), 34, (270, 400), (WHITE, YELLOW, YELLOW), (5, 22), (150, 390))
    s.at(1.2).shock((235, 290), 175, 235, (175, 365), 13, PURPLE, 13)
    s.at(1.6).bolt((70, 250), 72, 16).at(2.0).bolt((455, 235), 76, -14, CYAN).at(1.2).embers((240, 330), 250, 22)
    s.at(1.2).word("HÂY DA!", (282, 98), 94, YELLOW, -6, plate=RED)
    s.at(0.8).drops((222, 475), 6, (190, 350), (62, 100), (6, 11))


def s3c(s):
    s.at(0.0).inked([(268, 575), (190, 520), (120, 470), (70, 380), (95, 290)], 17, RED, 5, taper=(0.1, 0.9))
    s.at(0.0, 0.8).shock((165, 395), 72, 112, (180, 300), 6, WHITE, 10)
    s.at(1.6).flame((482, 250), 72, 235, 42)
    s.at(0.4).puff((60, 700), 56).at(0.8).puff((118, 760), 40)
    s.at(1.6).shock((330, 500), 150, 200, (20, 100), 6, YELLOW, 12)
    s.at(0.4, 1.6).word("PẠCH PẠCH", (200, 175), 66, WHITE, -8, second=(120, 120, 130)) if s.t is not None else None
    s.at(1.6).word("BRỪMMM!", (228, 160), 88, YELLOW, -10, grow=0.05, plate=RED)


def s4(s):
    s.at(1.2).word("?", (452, 335), 120, YELLOW, 10)
    s.at(1.2).shock((385, 470), 72, 102, (195, 300), 5, WHITE, 8)


def s5(s):
    s.dashes((600, 900), n=12, slope=0.24)
    s.at(0.4).word("VÚT!", (150, 190), 120, YELLOW, -10, grow=0.08, plate=RED)
    s.at(0.0).inked([(560, 720), (430, 665), (250, 610), (20, 560)], 22, CYAN, 5, taper=(0.05, 0.95))


def s6a(s):
    s.rush((400, 560), 22, (330, 460), (WHITE, WHITE, YELLOW), (5, 18), (180, 300))
    s.flame((440, 482), 66, 190, 32)
    s.splash([(400, 645), (470, 655), (560, 640)], 125, WHITE, 6, 0.10)
    s.at(0.0).inked([(400, 660), (260, 700), (110, 735), (-20, 720)], 20, CYAN, 5, taper=(0.2, 0.6))
    s.at(0.4).word("RỒ RỒ RỒ!", (235, 225), 74, YELLOW, -11, grow=0.05, plate=RED)
    s.at(0.8).shock((112, 520), 52, 82, (190, 330), 6, WHITE, 8)


def s6b(s):
    s.splash([(232, 665), (330, 710), (440, 740), (560, 745)], 92, CYAN, 8, 0.10)
    s.at(0.0).inked([(236, 640), (285, 440), (390, 250), (548, 120)], 17, WHITE, 5, taper=(0.1, 0.8))
    s.at(0.4).drops((330, 300), 9, (180, 300), (40, 150), (9, 20))
    s.dashes((560, 660), (-60, 40), 6, 0.0, (WHITE, YELLOW), (4, 9), (120, 220))
    s.at(0.0).word("ÀOOO!", (175, 190), 108, CYAN, -14, second=PURPLE, grow=0.10, plate=PURPLE)


def s7a(s):
    s.splash([(265, 640), (350, 650), (450, 610)], 92, WHITE, 6, 0.20)
    s.at(0.0).inked([(20, 830), (170, 800), (330, 730), (500, 610), (560, 470)], 30, YELLOW, 6, taper=(0.5, 0.15))
    s.at(0.2).inked([(60, 870), (210, 838), (370, 765), (540, 640)], 14, RED, 5, taper=(0.5, 0.15))
    s.flame((383, 372), 82, 150, 26)
    s.at(0.4).word("KÉÉÉT!", (335, 160), 112, YELLOW, 10, grow=0.06, plate=RED)
    s.at(0.8).drops((190, 445), 7, (185, 350), (56, 100), (7, 13))


def s7b(s):
    s.rush((252, 385), 32, (290, 430), (WHITE, WHITE, YELLOW), (4, 16))
    s.at(0.4).word("Á Á Á!", (150, 275), 86, WHITE, -12, second=RED)
    s.at(0.4).shock((262, 372), 56, 84, (255, 365), 6, YELLOW, 9)


def s8(s):
    s.at(1.6).shock((290, 420), 92, 130, (20, 160), 6, WHITE, 9)
    s.at(1.6).word("HÚ HỒN", (168, 218), 66, YELLOW, -10)


def s9(s):
    s.rush((180, 400), 34, (270, 400), (WHITE, YELLOW, PINK), (6, 22))
    s.at(1.6).word("BỘP!", (300, 640), 140, YELLOW, -9, plate=RED)
    s.at(1.6).star((455, 520), 34, WHITE, 0.2).star((60, 600), 26, PINK, 0.5)


def s10(s):
    s.rush((280, 480), 26, (400, 520), (WHITE, YELLOW, CYAN), (4, 14))
    s.at(0.4).star((70, 170), 38, YELLOW).at(0.8).star((478, 330), 30, PINK, 0.4).at(1.2).star((60, 420), 22, CYAN, 0.2)
    s.at(0.4).word("HẠNG NHẤT!", (275, 385), 78, YELLOW, -4, plate=RED)


def s11(s):
    s.at(0.8, 1.6).word(".", (225, 120), 90, WHITE, 0, second=(120, 120, 130)) if s.t is not None else None
    s.at(1.6).word(". . .", (290, 130), 90, WHITE, 0, second=(120, 120, 130))


def s12(s):
    s.at(0.8).shock((408, 420), 78, 108, (200, 330), 6, WHITE, 8)
    s.at(2.4).drops((160, 330), 1, (330, 340), (84, 90), (20, 22))


FX = {k[1:]: v for k, v in globals().items() if k[0] == "s" and k[1:2].isdigit()}

if __name__ == "__main__":
    folder, *shots = sys.argv[1:]
    for k in shots or FX:
        sheet = Sheet(Image.open(f"{folder}/st_{k}.png"), int(os.environ.get("BOIL", 0)))
        FX[k](sheet)
        sheet.finish().save(f"{folder}/fx_{k}.png")
        print(k, flush=True)
    if not shots or "3b" in shots:
        impact(Image.open(f"{folder}/st_3b.png"), (235, 290)).save(f"{folder}/fx_impact.png")
