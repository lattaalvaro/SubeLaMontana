/* Piloto automático del escenario Volcán (solo para grabar el video).
   Simula la física del juego unos instantes hacia adelante y decide cuándo
   saltar y cuándo hacer doble salto. Requiere window.__vol (ver grabar_volcan.py). */
(function () {
  var DT = 1 / 60, HORIZON = 1.0, MARGIN = 5, flairN = 0;

  function sim(s, j1, j2) {
    var dist = s.dist, fy = s.fy, vy = s.vy, onG = s.onG, jumps = s.jumps, coy = s.coy, m = s.m;
    var obs = s.obs.map(function (o) { return Object.assign({}, o); });
    var d1 = false, d2 = false;
    function jump() {
      if (onG || (jumps === 0 && coy < .12)) { vy = -s.JV; onG = false; jumps = 1; coy = 1 }
      else if (jumps < 2) { vy = -s.JV2; jumps = 2 }
    }
    for (var t = 0; t < HORIZON; t += DT) {
      if (!d1 && t >= j1) { d1 = true; jump() }
      if (!d2 && t >= j2) { d2 = true; jump() }
      var v = Math.min(300 + m * .26, 560), i, g;
      dist += v * DT; m += v * DT / s.PXM;
      var prev = fy, top = null;
      vy += s.GRAV * DT; fy += vy * DT;
      for (i = 0; i < s.segs.length; i++) {
        g = s.segs[i];
        if (g.x1 > dist - s.HW + 5 && g.x0 < dist + s.HW - 5 && prev <= g.top + 8 && (top === null || g.top < top)) top = g.top
      }
      if (top !== null && vy >= 0 && fy >= top) { fy = top; vy = 0; onG = true; jumps = 0; coy = 0 }
      else { if (onG) { onG = false; coy = 0 } else coy += DT }
      for (i = 0; i < s.segs.length; i++) {
        g = s.segs[i];
        if (g.x0 > dist - 2 && g.x0 < dist + s.HW && fy > g.top + 10 && fy < g.top + 90) return t
      }
      if (fy > s.LY + 6) return t;
      var camX = dist - s.hx;
      var rx0 = dist - s.HW + 4 - MARGIN, rx1 = dist + s.HW - 4 + MARGIN, ry0 = fy - s.HH + 18, ry1 = fy - 2;
      for (i = 0; i < obs.length; i++) {
        var o = obs[i];
        if (o.k === 'boulder') {
          if (!o.roll && o.x - camX < s.W + 40) o.roll = true;
          if (o.roll) o.x -= (110 + m * .07) * DT
        } else if (o.k === 'fire') o.x -= o.vx * DT;
        var hit;
        if (o.k === 'rock') hit = o.x + o.w * .36 > rx0 && o.x - o.w * .36 < rx1 && o.y - o.h * .8 < ry1 && o.y > ry0;
        else {
          var bo = o.k === 'boulder', cx = o.x, cy = bo ? o.y - o.r : o.y, r = bo ? o.r * .85 : o.r;
          var qx = Math.max(rx0, Math.min(rx1, cx)), qy = Math.max(ry0, Math.min(ry1, cy));
          hit = (cx - qx) * (cx - qx) + (cy - qy) * (cy - qy) < r * r
        }
        if (hit) return t
      }
    }
    return HORIZON;
  }

  window.__auto = function () {
    var s = window.__vol.dbg();
    if (s.st !== 'run' || s.G.dead) return;
    if (s.G.lives < 3) { s.G.lives = 3; window.__golpes = (window.__golpes || 0) + 1 }
    s.G.inv = 0;
    var air = !(s.onG || (s.jumps === 0 && s.coy < .12));
    if (!air) {
      var snapshot = Object.assign({}, s);
      var any = sim(snapshot, Infinity, Infinity) >= HORIZON;
      if (any) return;
      var later = false, k;
      for (k = 1; k <= 8 && !later; k++) {
        if (sim(snapshot, k * DT, Infinity) >= HORIZON || sim(snapshot, k * DT, k * DT + .3) >= HORIZON) later = true
      }
      if (later) return;
      window.__vol.press(); flairN++;
    } else if (s.jumps < 2) {
      if (sim(s, Infinity, Infinity) >= HORIZON) {
        // salto vistoso: voltereta extra en el punto más alto cuando es seguro
        if (flairN % 2 === 0 && s.vy > -150 && s.vy < 150 && sim(s, 0, Infinity) >= HORIZON) window.__vol.press();
        return
      }
      var wait = false, k2;
      for (k2 = 1; k2 <= 40 && !wait; k2++) if (sim(s, Infinity, k2 * DT) >= HORIZON) wait = true;
      if (wait) return;
      window.__vol.press();
    }
  };
})();
