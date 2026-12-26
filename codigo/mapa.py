"""Dibuja imagenes/mapa.png, el fondo del mapa de Power BI: longitud y latitud en línea recta, para que las burbujas caigan en su lugar.

Necesita playwright y Edge o Chrome. Solo hace falta correrlo si se cambia el dibujo.
"""
from playwright.sync_api import sync_playwright

from calculo import RAIZ

DIBUJO = """() => {
  const c = document.createElement('canvas'); c.width = 1640; c.height = 860; c.style.cssText = 'position:fixed;inset:0;z-index:99'; document.body.append(c);
  const x = c.getContext('2d'), X = (l) => (l + 180) / 360 * 1640, Y = (l) => (85 - l) / 145 * 860;
  x.fillStyle = '#0C1524'; x.fillRect(0, 0, 1640, 860); x.fillStyle = '#22365A'; x.strokeStyle = '#0C1524'; x.lineWidth = 1.2;
  for (const f of Lugares.geojson(MUNDO).features) for (const p of f.geometry.type === 'Polygon' ? [f.geometry.coordinates] : f.geometry.coordinates) for (const d of [0, -360]) {
    x.beginPath(); for (const a of p) { a.forEach((q, i) => x[i ? 'lineTo' : 'moveTo'](X(q[0] + d), Y(q[1]))); x.closePath(); } x.fill('evenodd'); x.stroke(); }
}"""

if __name__ == "__main__":
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True)
        g = b.new_page(viewport={"width": 1640, "height": 860})
        g.goto((RAIZ / "index.html").as_uri())
        g.wait_for_timeout(500)
        g.evaluate(DIBUJO)
        g.screenshot(path=RAIZ / "imagenes" / "mapa.png")
        b.close()
