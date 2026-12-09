"""Graba el video de El Chavito recorriendo todas las escenas del juego.

Uso (desde la raíz del repo, con `python3 -m http.server 8765` corriendo):
    python3 video/grabar.py [limite_metros] [ancho] [alto] [carpeta_salida]

Abre juego-video.html (copia del juego con decoración) en modo piloto
automático (?auto=1), elige a El Chavito en la tienda y graba con Playwright.
Genera el video completo y un clip por escena (mp4, vía ffmpeg).
"""
import os
import subprocess
import sys
import time

from playwright.sync_api import sync_playwright

LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else 500
W = int(sys.argv[2]) if len(sys.argv) > 2 else 720
H = int(sys.argv[3]) if len(sys.argv) > 3 else 1280
OUT = sys.argv[4] if len(sys.argv) > 4 else "video/salida"
URL = f"http://localhost:8765/juego-video.html?auto=1&limit={LIMIT}"
TITLES = {
    "sube": ("ESCENA 1 · SUBIDA", "El Chavito corre montaña arriba"),
    "planea": ("ESCENA 2 · PLANEO", "¡Alas! Entre barriles y paletas"),
    "escala": ("ESCENA 3 · ESCALADA", "Pared a pared hasta la cumbre"),
}
os.makedirs(OUT, exist_ok=True)
raw_dir = os.path.join(OUT, "raw")
os.makedirs(raw_dir, exist_ok=True)


def click(pg, sel, pause=0.5):
    box = pg.locator(sel).first.bounding_box()
    pg.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=25)
    pg.wait_for_timeout(250)
    pg.mouse.down()
    pg.wait_for_timeout(120)
    pg.mouse.up()
    pg.wait_for_timeout(int(pause * 1000))


marks = {}
with sync_playwright() as p:
    br = p.chromium.launch(channel="chrome", args=["--no-sandbox", "--autoplay-policy=no-user-gesture-required"])
    ctx = br.new_context(viewport={"width": W, "height": H}, record_video_dir=raw_dir,
                         record_video_size={"width": W, "height": H})
    pg = ctx.new_page()
    t0 = time.time()
    pg.on("pageerror", lambda e: print("pageerror:", e))
    pg.goto(URL)
    pg.evaluate("document.fonts.ready")
    pg.wait_for_timeout(800)
    pg.evaluate("__card('El Chavito','en Sube la Montaña')")
    pg.wait_for_timeout(3200)
    pg.evaluate("__cardOff()")
    pg.wait_for_timeout(1200)
    marks["intro"] = time.time() - t0

    pg.evaluate("__cap('LA TIENDA','Elegimos a El Chavito',3500)")
    click(pg, "#shopb", 1.2)
    pg.wait_for_timeout(1200)
    click(pg, "#shopl .sc:nth-child(2)", 1.8)
    pg.evaluate("__cap('¡Listo!','Vamos a jugar',2200)")
    pg.wait_for_timeout(800)
    click(pg, "#go", 0.2)

    seen = []
    last = None
    deadline = time.time() + 20 * 60
    while time.time() < deadline:
        sc = pg.evaluate("__V.scene()")
        if sc != last:
            if sc == "sube" and "escala" in seen:
                marks["fin_escala"] = time.time() - t0
                break
            seen.append(sc)
            marks[sc] = time.time() - t0
            t, s = TITLES[sc]
            pg.evaluate("([t,s])=>__cap(t,s,3500)", [t, s])
            last = sc
        pg.wait_for_timeout(250)
    pg.wait_for_timeout(1500)
    pg.evaluate("document.getElementById('vcur').style.display='none'")
    pg.evaluate("__card('¡Cumbre!','El Chavito llegó hasta arriba')")
    pg.wait_for_timeout(3500)
    marks["fin"] = time.time() - t0
    video = pg.video.path()
    ctx.close()
    br.close()

print("marcas:", {k: round(v, 1) for k, v in marks.items()})
full = os.path.join(OUT, "el-chavito-sube-la-montana.mp4")


def cut(src, dst, ss=None, to=None):
    cmd = ["ffmpeg", "-loglevel", "error", "-y"]
    if ss is not None:
        cmd += ["-ss", f"{ss:.2f}"]
    if to is not None:
        cmd += ["-to", f"{to:.2f}"]
    cmd += ["-i", src, "-c:v", "libx264", "-preset", "medium", "-crf", "24", "-pix_fmt", "yuv420p",
            "-r", "30", "-movflags", "+faststart", dst]
    subprocess.run(cmd, check=True)


start = 0.4
cut(video, full, ss=start)
rel = lambda k: marks[k] - 0.3
cuts = [
    ("00-intro-y-tienda", start, rel("sube")),
    ("01-subida", rel("sube"), rel("planea")),
    ("02-planeo", rel("planea"), rel("escala")),
    ("03-escalada", rel("escala"), marks["fin"]),
]
for name, a, b in cuts:
    cut(video, os.path.join(OUT, f"{name}.mp4"), ss=a, to=b)
print("listo:", full)
