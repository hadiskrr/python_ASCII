import math
import time

# Deux mains qui essaient de se toucher, et le logo Python en 3D qui tourne entre elles.
# Les mains sont celles de "La Creation d'Adam" de Michel-Ange (1512).
# En ASCII, uniquement avec la bibliotheque standard.
#
#   python mains_ASCI.py            ouvre la fenetre (echap pour quitter)
#
# Comment ca marche :
#   1. les mains sont dessinees plus bas dans ce fichier : un chiffre par point, de 1 (sombre) a f (clair)
#   2. le logo est un nuage de points qu'on tourne, qu'on eclaire et qu'on projette (z-buffer)
#   3. chaque groupe de 2x4 points devient un caractere, avec sa couleur

COLS, ROWS = 260, 36     # taille de l'image en caracteres
SX, SY = 2, 4            # points par caractere (largeur, hauteur)
SW, SH = COLS * SX, ROWS * SY
DIST = 5.0               # distance de la camera
RAMP = " .'`:;-~=+*xo%#&8@"
LIGHT = (0.62, 0.30, -0.72)       # la lumiere vient de la droite, devant
AMBIENT = 0.34
TURNS = 96               # images pour un tour du logo, calculees une seule fois
TURN_TIME = 4.7          # duree d'un tour en secondes
TICK = 1                 # ms entre deux images (le plus vite possible)


# ---------- petits outils ----------
def normalize(v):
    m = math.sqrt(sum(c * c for c in v)) or 1.0
    return tuple(c / m for c in v)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def rgb(*c):
    return (c[0] / 255, c[1] / 255, c[2] / 255)


# ---------- couleurs ----------
BLUE, YELLOW = rgb(56, 124, 184), rgb(255, 206, 40)
# teintes des mains, du plus sombre au plus clair : doree a gauche, plus pale a droite
TAN = [rgb(62, 44, 26), rgb(108, 82, 46), rgb(168, 138, 92), rgb(222, 192, 144), rgb(255, 230, 190)]
PALE = [rgb(58, 48, 40), rgb(106, 88, 66), rgb(166, 146, 118), rgb(218, 202, 180), rgb(255, 244, 228)]


def skin(tones, digit):
    # couleur d'un point de main : digit va de 1 a 15
    k = ((digit - 1) / 14) ** 0.72 * (len(tones) - 1)               # les ombres un peu eclaircies
    i = min(int(k), len(tones) - 2)
    return mix(tones[i], tones[i + 1], k - i)


# les seules couleurs affichees : chaque matiere en quelques nuances
PALETTE = [tuple(min(255, int(255 * v)) for v in c) for c in
           [skin(tones, d) for tones in (TAN, PALE) for d in (1, 3, 5, 7, 9, 11, 13, 15)]
           + [tuple(v * k for v in c) for c in (BLUE, YELLOW) for k in (0.30, 0.45, 0.62, 0.80, 1.00, 1.18)]]
NEAREST = {}


def nearest(c):
    # la couleur de la palette la plus proche (calculee une seule fois)
    key = tuple(min(255, int(v * 255)) // 8 for v in c)
    if key not in NEAREST:
        NEAREST[key] = min(PALETTE, key=lambda p: sum((a - 8 * b - 4) ** 2 for a, b in zip(p, key)))
    return NEAREST[key]


# ---------- le logo ----------
# contour du serpent bleu ; le jaune est le meme, tourne d'un demi-tour
SNAKE = [(0.188, 0.985), (0.323, 0.947), (0.410, 0.895), (0.459, 0.838), (0.485, 0.737), (0.485, 0.292), (0.470, 0.193),
         (0.431, 0.123), (0.378, 0.077), (0.267, 0.035), (-0.269, 0.030), (-0.376, 0.014), (-0.452, -0.027), (-0.502, -0.083),
         (-0.539, -0.173), (-0.550, -0.260), (-0.550, -0.494), (-0.736, -0.494), (-0.833, -0.461), (-0.893, -0.409),
         (-0.948, -0.322), (-0.989, -0.187), (-1.005, 0.003), (-0.987, 0.191), (-0.940, 0.323), (-0.877, 0.407),
         (-0.807, 0.454), (-0.717, 0.480), (0.002, 0.480), (0.002, 0.549), (-0.485, 0.549), (-0.486, 0.778), (-0.460, 0.887),
         (-0.382, 0.944), (-0.254, 0.982), (-0.142, 0.995), (-0.007, 1.000), (0.098, 0.996)]
SNAKE_EYE = (-0.285, 0.770, 0.080)       # x, y, rayon
LOGO_SIZE = 53                           # rayon du logo, en points
LOGO_THICK = 0.30
LOGO_ROUND = 0.045                       # largeur du bord arrondi
LOGO = []                                # points : (x, y, z, nx, ny, nz, couleur)


def edge(x, y):
    # distance au bord du serpent, et direction vers ce bord ; None dehors ou dans l'oeil
    inside, best, way = False, 9.0, (0.0, 0.0)
    for (ax, ay), (bx, by) in zip(SNAKE, SNAKE[1:] + SNAKE[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) / (by - ay) * (bx - ax):
            inside = not inside
        dx, dy = bx - ax, by - ay
        t = min(max(((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy), 0.0), 1.0)
        px, py = ax + t * dx - x, ay + t * dy - y
        d = math.hypot(px, py)
        if d < best:
            best, way = d, (px, py)
    ex, ey = SNAKE_EYE[0] - x, SNAKE_EYE[1] - y
    hole = math.hypot(ex, ey) - SNAKE_EYE[2]
    if not inside or hole < 0:
        return None
    if hole < best:
        best, way = hole, (ex, ey)
    size = math.hypot(*way) or 1.0
    return best, way[0] / size, way[1] / size


def build_logo():
    def add(x, y, z, nx, ny, nz):
        for side, color in ((1, BLUE), (-1, YELLOW)):
            LOGO.append((side * x, side * y, z, side * nx, side * ny, nz, color))

    # les deux faces, avec un bord a peine arrondi
    step = 0.026
    for j in range(-20, 40):
        for i in range(-40, 20):
            x, y = i * step, j * step
            found = edge(x, y)
            if found:
                d, wx, wy = found
                k = 1 - min(1.0, d / LOGO_ROUND)
                z = LOGO_THICK - LOGO_ROUND * (1 - math.sqrt(1 - k * k))
                for face in (-1, 1):
                    add(x, y, face * z, wx * k, wy * k, face * math.sqrt(1 - k * k))
    # la tranche, tout autour du serpent et de son oeil
    ex, ey, er = SNAKE_EYE
    hole = [(ex + er * math.cos(math.tau * i / 20), ey - er * math.sin(math.tau * i / 20)) for i in range(20)]
    deep = LOGO_THICK - LOGO_ROUND
    for line, sign in ((SNAKE, 1), (hole, -1)):
        for (ax, ay), (bx, by) in zip(line, line[1:] + line[:1]):
            size = math.hypot(bx - ax, by - ay)
            nx, ny = -(by - ay) / size * sign, (bx - ax) / size * sign
            count = max(1, round(size / 0.026))
            for i in range(count):
                x, y = ax + (bx - ax) * i / count, ay + (by - ay) * i / count
                for k in range(16):
                    add(x, y, deep * (k / 7.5 - 1), nx, ny, 0.0)


# ---------- dessin ----------
ZB = []
CB = []
OFFS = (0, 1, 2, SW, SW + 1, SW + 2, 2 * SW, 2 * SW + 1, 2 * SW + 2)
LAMP = normalize(LIGHT)


def clear():
    global ZB, CB
    ZB = [1e9] * (SW * SH)
    CB = [None] * (SW * SH)


def draw_logo(turn):
    ca, sa = math.cos(math.tau * turn), -math.sin(math.tau * turn)
    lx, ly, lz = LAMP
    for x, y, z, nx, ny, nz, (r, g, b) in LOGO:
        fz = nz * ca - nx * sa
        if fz > 0.15:                                              # la face cachee ne sert a rien
            continue
        far = z * ca - x * sa
        near = DIST / (DIST + far) * LOGO_SIZE
        px, py = int(SW / 2 + (x * ca + z * sa) * near), int(SH / 2 - y * near * 1.034)
        k = AMBIENT + 0.80 * max(0.0, (nx * ca + nz * sa) * lx + ny * ly + fz * lz)
        c = (r * k, g * k, b * k)
        # un point = petit carre 3x3, le plus proche gagne
        i = (py - 1) * SW + px - 1
        for o in OFFS:
            if far < ZB[i + o]:
                ZB[i + o] = far
                CB[i + o] = c


def draw_hand(art, left, top, tones):
    for j, line in enumerate(art):
        for i, digit in enumerate(line):
            if digit != " " and left + i < SW:
                k = (SH // 2 + top + j) * SW + left + i
                ZB[k] = 0.0
                CB[k] = skin(tones, int(digit, 16))


# ---------- points -> caracteres ----------
def to_texts():
    """Transforme les points en caracteres : un seul texte par couleur, {couleur: texte}."""
    cells = {}
    for cy in range(ROWS):
        for cx in range(COLS):
            base = cy * SY * SW + cx * SX
            spots = [base + j * SW + i for j in range(SY) for i in range(SX)]
            found = [CB[k] for k in spots if CB[k]]
            if found:
                n = len(found)
                r, g, b = (sum(c[i] for c in found) / n for i in range(3))
                k = n / (SX * SY)
                value = min(1.0, (0.65 * max(r, g, b) + 0.35 * (0.3 * r + 0.59 * g + 0.11 * b)) * k * 1.1)
                cells[cx, cy] = ((r, g, b), value, k, min(ZB[k] for k in spots))
    empty = (None, 0.0, 0.0, 1e9)
    texts = {}
    for (cx, cy), (col, value, cover, far) in cells.items():
        left, right = cells.get((cx - 1, cy), empty), cells.get((cx + 1, cy), empty)
        above, below = cells.get((cx, cy - 1), empty), cells.get((cx, cy + 1), empty)
        gx, gy = right[1] - left[1], (below[1] - above[1]) * 0.5
        if math.hypot(gx, gy) > 0.45 and cover > 0.15:
            a = math.atan2(gy, gx) % math.pi                      # contour : caractere dans le sens du bord
            ch = "|" if a < 0.39 or a > 2.75 else "/" if a < 1.18 else "-" if a < 1.96 else "\\"
        else:
            idx = int(value ** 1.1 * (len(RAMP) - 0.01) + 0.3 * ((cx * 7 + cy * 13) % 5 / 5 - 0.5))
            ch = RAMP[max(min(idx, len(RAMP) - 1), 4 if cover > 0.85 else 1)]
        # contour sombre sur ce qui est derriere un voisin plus proche
        dark = 0.55 if far - min(left[3], right[3], above[3], below[3]) > 0.20 else 1.0
        fg = nearest([v * dark for v in col])
        texts.setdefault(fg, [[" "] * COLS for _ in range(ROWS)])[cy][cx] = ch
    return {fg: "\n".join("".join(line).rstrip() for line in lines).rstrip() for fg, lines in sorted(texts.items())}


def logo_image(i):
    if not LOGO:
        build_logo()
    clear()
    draw_logo(i / TURNS)
    return to_texts()


def hand_image(side):
    clear()
    if side == "left":
        draw_hand(LEFT_HAND, 0, -30, TAN)
    else:
        draw_hand(RIGHT_HAND, 341, -36, PALE)
    return to_texts()


# ---------- la fenetre ----------
def hexa(c):
    return "#%02x%02x%02x" % c


def reach(t):
    # recul des mains, de 0 (au plus pres) a 1 : elles s'approchent, hesitent, puis reculent
    return (0.5 - 0.5 * math.cos(math.tau * t / 6.0)) ** 1.5 + 0.03 * math.sin(9 * t)


def play():
    import tkinter as tk
    from tkinter import font as tkfont

    root = tk.Tk()
    root.title("Python")
    root.geometry("1420x740")
    root.configure(bg="black")
    canvas = tk.Canvas(root, bg="black", highlightthickness=0)
    canvas.pack(fill="both", expand=True)
    logos = []                                                     # un tour du logo : une image de plus a chaque passage
    hands = {side: hand_image(side) for side in ("left", "right")}
    start = time.perf_counter()
    state = {"size": None, "ready": None}

    def build(w, h):
        # une seule fois par taille de fenetre
        name = next((f for f in ("Consolas", "Menlo") if f in tkfont.families()), "Courier New")
        size = 5
        font = tkfont.Font(family=name, size=-size, weight="bold")
        while font.measure("0" * COLS) <= w and font.metrics("linespace") * ROWS <= h:
            size += 1
            font.configure(size=-size)
        font.configure(size=-max(4, size - 1))
        cell = font.measure("0" * COLS) / COLS
        x, y = (w - cell * COLS) / 2, (h - font.metrics("linespace") * ROWS) / 2
        canvas.delete("all")
        for side, image in hands.items():
            for fg, text in image.items():
                canvas.create_text(x, y, text=text, fill=hexa(fg), font=font, anchor="nw", tags=side)
        state.update(size=(w, h), font=font, cell=cell, corner=(x, y), layers=[], shown=-1, back=0.0)

    def show(index):
        # une seule commande par couleur, et rien si l'image n'a pas change
        if index == state["shown"]:
            return
        state["shown"] = index
        layers, image = state["layers"], logos[index]
        while len(layers) < len(image):
            layers.append(canvas.create_text(*state["corner"], font=state["font"], anchor="nw"))
        for item, (fg, text) in zip(layers, image.items()):
            canvas.itemconfigure(item, text=text, fill=hexa(fg))
        for item in layers[len(image):]:
            canvas.itemconfigure(item, text="")

    def move_hands(t):
        # les deux mains glissent ensemble, de quelques caracteres seulement
        back = 4.0 * state["cell"] * reach(t)
        if abs(back - state["back"]) > 0.2:
            canvas.move("left", state["back"] - back, 0)
            canvas.move("right", back - state["back"], 0)
            state["back"] = back

    def tick():
        w, h = canvas.winfo_width(), canvas.winfo_height()
        if w > 50 and h > 50:
            if state["size"] != (w, h):
                build(w, h)
            t = time.perf_counter() - start
            if len(logos) < TURNS:
                # premier tour : chaque image est calculee puis gardee
                logos.append(logo_image(len(logos)))
                show(len(logos) - 1)
                state["ready"] = t
            else:
                show(int((t - state["ready"]) / TURN_TIME * TURNS) % TURNS)
            move_hands(t)
        root.after(TICK, tick)

    root.bind("<Escape>", lambda event: root.destroy())
    root.after(50, tick)
    root.mainloop()


# ---------- les mains : un caractere par point, " " = vide ----------
LEFT_HAND = """\
                                11234566666666555554432222111111
                              24679aabcccbbbbbaaaa9999888777777665443211
                        2346789bcddddddddddcccccccbbbbbbbbbbbbbbaaaaa99876544321
                    2468abcddeeeeeeeeddddddccccccccbbbbbbbbbbbbbbbbbcccccbbbaa986553211
                 2569bdeeeeeefeeeeeeeeeddddddccccccbbbbbbbbbbbbbbbbbbbccccccccccbbba865444333332222222211111
               269bceefffffffffffffeeeeeeeddddccccccbbbbbbbbbbbbbbbbbbbccccccccccccbbaa99999888888887777665555544444433221
            1369bddeefffffffffffffffffeeeeeeddccccccccbbbbbbbbbbbbbbbbbbcccccccccccccccbbbbbbaaaaaaaaaaaa99999999999988887531
      1113589bcddeeeeeeffffffffffffffffeeeeeddcccccccccccccccbbbbbbbbbcccccddddddddddddddccccbbbbbbbbbbbaa999999999aaaaaaaa9741
556678999acddddddddddeeeeeeeeeeeeeeeeeeeeddddccccccccdddddddcccccbbcbcccccdddeeeeffeeeeeeedddcccccccccccbbaaaaaa999aaaaaaaaaa8652
dddddedeeddddddddddcccdcdddddddddddddddddcccccccccccddddddddddccccccccccccdddeeefffffffeeeeeeddcdccccccccccccbbbbbbbbbbbbaa9998863
fffffeeeedddddccccccbbbbbbbccccccccccccccccccbbcccccdddeeeeeedddddddcccccddddeeefffffffffeeeeedddccccccdddccccccccccccbbbbba9987652
eeeeeedddddccccbbbbbaaaaaaaaabbbaaabbbaaaaaaaabccccddeeeeeeeeeedddddddcccdddddeeffffffffffeeeeddddccccddddddddddddddcccccbbbba9976531
ddddddcccccbbbbaa99999888888888888888888888889abcccddeeeeefffeeeeeeedddcccccdddeeefffffffffffeeddddccdddddddeeeeeeeedddccccbbbba98876322211
ddcccccbbbaaaa998877776666666666666666666666689abccddeeeeffffffffffeeedddccccccdeeefffffffffffedddddccddddddeeeeefffeeeddddccbbbaaaa97766543322111
cccbbbbaa9988887766666666666666666666555555556799bcddeeeefffffffffffffedddccccccddeeffffffffffeddddccccccccddddeeefffffeeeedccbbbaaaa998887655444332211
bbbaaaa9987776666555556666666666666666655555555679bcddeeeeeeffffffffffffeedddccccdddeeeeeeeeeedccccbcbbbbbbcccdddeeffffffeeeddccbbbbbaaaa99888766555443331
aa9998887766666555555566666666666666666665555555579bcddddeeeeeeffffffffffeeddddcccdddddddddddccbaaaaaaaaaaabbbcccddeeeeeeeeeedddccccccbbbbaaaaa9887776655542221
9888877766666655555566666666666666666666655555544568accdddddeeeffffffffffffeedddcccccccccccccba988888888888899abbcccccddddddddddddccccccccccbbbbbbaaa988776666432
88877776666655555556666666665555555555555555555444568acccccdddeeffffffffffffeedddcccccccccccba9766666666666678abcccbaaabcddddddddcccccccccccccccccccccbaa98888876421
888776666665555555666665555555555555555555555554444469bcccccdddeeffffffffffffeedddcccccccccbba876555556655567abcca98889abdddddddccbaabbcdddddddddddddddcbbaaaaa987542
887766666666655655666555555555555555566555555544444458bcccccccdddeeeffffffffffeeedddcccccccbba97655555666679abb98655579abcccccccba97788acccddcdddddddddddcbbaaba8776531
877666666666655555555554455555555555555555544444444347abcccccccccddeeeeffffffffeeeeddddddcccbba8655555566788876554333467777888887665444679abbcccccdddddddccbbbbb9877763
77666666655555555555555555555555555555544444333333221368bccccbbbcccdddeeeeeeeeffffffeeeeeeddddba865555555555433333333333333333444333222234556777789aaaaaabccbbbcba9888641
666555555555555444455555566555555555444444322111       16adccbbbbbbbccdddddddeeefffffffffeeeeedca7755444332222233333333222222233322222222223333334444444469bbbbbbbbaaa98521
6655555555555444445555555555555444444443321             14bdccbbbbbbbbcccccccddeeefffffffffeeeedca86554322    11123333322222222222222222222222223333333333479abbbcccccba8652
5555555555544444445555555555444444444211                  49ccccbbbbbbabbbbbbbcddeefffffffffeeeddba8665422        123322222222222222222222223333333333333334589abccccccca9853
5555555555544444445555444444444444331                      38bcccbbbba9aabbbaaabddeeeffffffeeeedcba98765432         12233333333222222222222223333333333333333468abbbcccbbba963
55555555444444444444444333334443221                         157accbbaa9989abb98abddeeeffffeeedddcba9988765431        1333333333322222222222222222333333333322334579aaaaaaaaa9641
55555555444444444444333333334331                              1368aaaaa9989aaa99abdeeeeeeeeeedddcbbaaaa99875431       23333333332211122222332222223333333333332112457899999aa97411
5555555544444444443333333333321                                  1467899a99999999acdeeeeedddddddcbbcccbbbb9865432     123333333331   12233333322223333333333332    135777889aa9742
55555444444444443333333333321                                       1234566666666679abcddddddddddcccccccccca98766421   23333333331     1344443322233344443333321     1356789aaa8652
4444444444444433333333333221                                                      1124568abbcccdddccccccccccbaa9976533333333333332      123333322233344444333332       2467899a987531
4444444433333333333333321                                                                13345789abcccccccccccbbaaa9777654333333321        1222222233444443333221        24689aa987531
44444333333333333333331                                                                        123468abccccccccbbaaa999997644333221           2222233344444333211          24789a997642
4433333333333333333321                                                                              1369bbcccbbbbaaaaaaaaa976433321            222223344444332111            35688888631
43333333333333333321                                                                                   1468abbbbbaaaaaaaaaaa9755431            1222223344443321111            112233321
333333333333333221                                                                                       12589bbbbbbbaaaa99999876421            2222223344443222211
3333333333333321                                                                                            1369abbbbaa98877777766541           12222223344443332211
33333333333321                                                                                                1347abbba888766666666641            12222233444443321
33333333332                                                                                                      2579aa9875568888776532            2232223444444321
3333333321                                                                                                         246787654688999976541           12332223444443211
33333211                                                                                                           344566644688899996553            2332222334444211
33321                                                                                                             1566555544567789997652            13432222344443221
21                                                                                                                257766663222345787632             134322211234444321
                                                                                                                  146777751    123442                1333321  123455431
                                                                                                                   1367762                            11111     1223331
                                                                                                                     2332
""".split("\n")

RIGHT_HAND = """\
                                                                                                                                                                                 11
                                                                                                                                                                           1134579b
                                                                                                                                                           11233344555666679abccdef
                                                                                                                                                     1346678accccdddddddeeeefffffff
                                                                                                                                                123579bcdeeeffffffffffffffffffffeef
                                                                                                                                            113579bccddeeeffeeffffffffeeeeeeeeeeeee
                                                                                                                          11123333333333456679bcdddddddddeeeeeeeeeeeeeeeeedeeeeeeee
                                                                                                                   11134678aabbbbbbbbbbbbbbccdddddddddddddeeeeeeeeeeddddddddddddddd
                                                                                                             1124578aacdeefffffffeeeeedddddddddddddddddddddeeeeeeedcccccbbbbbbccccc
                                                                                                      11235689abdeeffffffffffffeeeeedddddddddddddddddddddddddddddccbbbaaaaaaaaaaaab
                                                                                                   13578abcdeffffffffffffffffeeeeeedddddddddddddddddddddddddcccccbbbaaa999999999999
                                                                                              113579cddeeeeeeffffffffffffffeeeeeeedddddddddddddddddddddddddcccbbbbaaaa9998888888888
                                                                                           13689bcdeeeeeeedeeeeffffffffffeeeeeeeedddddddcccccccddddddddddcccbbbaaaaaa99998888888888
                                                                                     112358acdeffffeeeeeeddeeeeeefffeeeeeeeeeeeddddddddcccccccccddddddccbba999999999999988888888888
                                                                       111111113334679abcdeffffffeeeeeedddddeeeeeeeeeeeeeedddddddddddddccbbbaabbccccba98888889999999999888888888888
                                                                113455667777789abbbddeeeeeeeeeeeeeeeddddddddeeeeeeeeeeedddddddddddddddccbbaa9999aaa99765566789999999999888877777777
                               1134544444455555665566665555555567abccdddddddddddeeeeeeddddddddddddddddddddddeeeeeeeeeeddddddddddddddddccba99877777776544456789999999998877777777777
                          1245789abbbbbbbbbbbbbbbbbbbbbbbbbbbbbcdefffffffffeddddddddddccccddddddddcccdddddddeeeeeeeeeddddddddddddddddccca998765555544433445678888888887777777788888
                   12334589acddeeddccccccdddddddddddddddddddddeffffffffffffedddcccccccbbbbbccbbbbbbbcccddddddeeeeeeedddddddddddddddddccba987654444333333344556666677666677788899999
           123466789abccceeeeeeeedccba99acdddddddddddcccccccddefffffffffffffddccbbbbaaaaaaaaaa9989aabcdddddddddddedddddddddddddddddddcba9877654333333333333444455556666778888899999
       123579bcdeeeeeeeeeeeedddddcbba8768abcbccccccccbcbbcbbcdefffffffeeffffedcbaa99988888888765579cddedddedddddddddddddddddddddddddcbba8876543333333333333333445556677788888887777
   13578aceefffeeeddcdddddccccbbaa9975545789aaaaaaaaaaaaaaaaaceffffffeeeefffeedcba876555555555557adeeeeeeeeddddddddddddddddddddddddccba98765443333333333333333455667777777666666666
146abceeffffffeddccbaaaaaaaa998887665444456777777777777777778adffffffeeddddefeedbb96544444445689bdffffeeeeeddcccccccddddddddddddddccca987655443333333333333333445555555555555555555
4bceffeeeeeddccbba87666666666655444433332223333444444444444457befffffedcaaabdeeedca7543333458bdeefffffeeeeddcbbbabbcccdcccdccccccccbb9876544443333333333333333344444444444444444555
4abccccbbbaa9887664444444333332221111111       1112222222223347bdeeeedcba8889bdeedca75444469deffffffeeeeeddcba9999abbcdcccccccccccba98765444443333333333333333333333333444444444444
1457877777766554433332221111                                 1258bcccbbaa876568acccb986567adefffffeeeeeeddcba887789abcccccccbbbbbba987654444443333333333333333333333333333333333333
   11111222222111111                                            2578888876554445788988889bdffffffeeeeddddcba97766678aabcbbbaaaaaa98765544444433333333333333333333333333333333333333
                                                                  124444544444444455679bcdefffffeedddccccba98665555689aaaaa99888876654444333333333333333333333333333333333333333333
                                                                      124444444433457acdeeeeeeeedddccbbaa87654433344678888766666654443333333333333333333333333333333333333333333333
                                                                      1355544556678acdeeeeeedddccbaaa988765433333333455555433444444333333333333333333333333333333333333322222222222
                                                                     134544678abcddeeeeedddccbba987776655433333333333344433333333333333333333333333333333333333333333211
                                                                    1455557acdeeffffeddddccbaa87655554443333333333333333332223333333333333333333333333333333333333321
                                                                  1368999abcdeeeeefeddcccba987654444333333333333333333333323333333333333333333333333333333333332211
                                                               13579cdddddccccddddddcbaa98654433333333333333333333333333322333333333333333333333333333333333321
                                                            13689abcdddddddcbbbbbbaa8765554433333444455544333333333333322333333333333333333333333333333332211
                                                         1457abbbbbbccddddcba99998754433333333446788899986433333333333323333333333333333333333333333333111
                                                      14679abccbbbbbbccccccba8777643333333334689bcccccccba754333345544333333333333333333333333333333321
                                                   1368aabbcccccbbbbbbbbbaa9876655333333333469bcddddddcccba864433588886544433333333333333333333333321
                                                  279bcccddddcdcbbbcccbaa98776543333344554334578bcddddcccbba9875446799a9877777665555433333333334321
                                                  39bbbcddddcccbbccddccba8876543323578998643333468bcdddcccbbbaa97545678aaaaaaa9988776544444444431
                                                  39bccbcccccbbabcdddcba877654323369abba97543333347acdccccbbbbba986544579aaabaa9988776544444421
                                                   46abcccbbbbbcddccba876543333467abbba98644333222358999aaaaaabbaa97654567799a999876654322111
                                                    147abbbbbbaaaa98765433223579aabbaa97754333221113467776677889aaa98755444567777654311
                                                      135788987555444433222468abbbba987554433211  157898753334567876554332223333311
                                                         27887765433333335699aaaaa987654433321   159bccb9754333332111
                                                         29baa9875443333479b98877665443333211   15abcccba86443321
                                                         4abcba98654433348aba8755443333332      49bcccbb97544332
                                                         6bccbba8654433359aba987664333321      17aaaaa986544322
                                                        18cccba97654433459bbaaa977543321      1498876655443331
                                                        2accba98654443346abbaaa98754331       379755443333331
                                                        2accb976544433347abbaaa8764431        478654333333331
                                                        2acca754444433359bcbaa9755431         368654333333331
                                                        29cca86443443348bcca987544431         24765444443332
                                                        17ccbb975334446acbb865544431          13877788875432
                                                         4bcccca7434446abba75444442            28aabbbbb9752
                                                         18bdccb9644445acbb96544431            17bccccccba73
                                                          59cccba644445acccb964432              5bcccccccb83
                                                          37cccca754445accccb85432              29cccccccb61
                                                          15bcccb855445accccba7532               38bcccba72
                                                          14acccb865445accccb9641                 26888741
                                                           29ccba8544348bbbb9742                    1111
                                                            49a9975422246666531
                                                             2444311    11111
""".split("\n")


if __name__ == "__main__":
    play()
