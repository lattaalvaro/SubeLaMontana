"""Graba 30 s del escenario Volcán sin lag (solo el juego, sin marcos ni carteles).

Uso (desde la raíz del repo):
    python3 video/grabar_volcan.py [salida.mp4] [segundos] [fps] [ancho] [alto]

No graba en tiempo real: reemplaza requestAnimationFrame/performance.now por un
reloj virtual y avanza el juego un cuadro por captura, así el video sale fluido
sin importar la velocidad del PC. Usa a Rombo y un piloto automático
(video/piloto_volcan.js) que salta y hace doble salto. No modifica el juego:
el `dbg()` que necesita el piloto se inyecta solo en memoria.
"""
import http.server
import json
import os
import socketserver
import subprocess
import sys
import threading

from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "video", "volcan-rombo.mp4")
SECS = float(sys.argv[2]) if len(sys.argv) > 2 else 30
FPS = int(sys.argv[3]) if len(sys.argv) > 3 else 60
W = int(sys.argv[4]) if len(sys.argv) > 4 else 720
H = int(sys.argv[5]) if len(sys.argv) > 5 else 1280
PORT = 8766

ROMBO = {"skin": "#c98f63", "hair": "#17100c", "style": 1, "shirt": "#c98f63",
         "pants": "#3d4a2c", "bag": False, "fx": "rb"}

CLOCK = """
(() => {
  let now = 0, cbs = [], seed = 20260;
  window.requestAnimationFrame = cb => { cbs.push(cb); return cbs.length };
  performance.now = () => now;
  Math.random = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296 };
  window.__tick = ms => { now += ms; const c = cbs; cbs = []; c.forEach(f => f(now)) };
  localStorage.setItem('sm_char', JSON.stringify(%s));
  localStorage.setItem('vo_bestm', '0');
})();
""" % json.dumps(ROMBO)

DBG = ("startArrive:startArrive,dbg:function(){return{st:st,G:G,dist:dist,fy:fy,vy:vy,onG:onG,jumps:jumps,"
       "coy:coy,segs:segs,obs:obs,m:G.m,LY:LY,HW:HW,HH:HH,GRAV:GRAV,JV:JV,JV2:JV2,PXM:PXM,hx:hx(),W:W}},")


class Quiet(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def log_message(self, *a):
        pass


socketserver.ThreadingTCPServer.allow_reuse_address = True
srv = socketserver.ThreadingTCPServer(("127.0.0.1", PORT), Quiet)
threading.Thread(target=srv.serve_forever, daemon=True).start()

frames = int(SECS * FPS)
ff = subprocess.Popen(
    ["ffmpeg", "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(FPS), "-i", "-",
     "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", OUT],
    stdin=subprocess.PIPE)

with sync_playwright() as p:
    br = p.chromium.launch(channel="chrome", args=["--no-sandbox", "--mute-audio"])
    ctx = br.new_context(viewport={"width": W, "height": H}, device_scale_factor=1)
    ctx.add_init_script(CLOCK)
    pg = ctx.new_page()
    pg.on("pageerror", lambda e: print("pageerror:", e))

    def patch(route):
        r = route.fetch()
        body = r.text()
        for old, new in (("startArrive:startArrive,", DBG), ("vol=makeVol(esc.kit),", "vol=(window.__vol=makeVol(esc.kit)),")):
            assert old in body
            body = body.replace(old, new, 1)
        route.fulfill(response=r, body=body)

    pg.route("**/juego.html", patch)
    pg.goto(f"http://127.0.0.1:{PORT}/juego.html")
    pg.evaluate("document.fonts.ready")
    pg.add_script_tag(path=os.path.join(ROOT, "video", "piloto_volcan.js"))
    pg.evaluate("for(let i=0;i<5;i++)__tick(1000/60)")
    # Entra directo al Volcán (el mismo botón del panel LattaDEV)
    pg.evaluate("document.querySelector('[data-lv=volcan]').click()")
    pg.evaluate("for(let i=0;i<3;i++)__tick(1000/60)")
    step = f"() => {{ __auto(); __tick(1000/{FPS}) }}"
    for i in range(frames):
        pg.evaluate(step)
        ff.stdin.write(pg.screenshot(type="png"))
    ctx.close()
    br.close()

ff.stdin.close()
ff.wait()
srv.shutdown()
print("listo:", OUT)
