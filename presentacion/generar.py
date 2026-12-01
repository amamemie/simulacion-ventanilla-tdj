"""Genera presentacion.html (y el PDF con Chrome) a partir de fuente/.

Uso, desde la carpeta presentacion/:
    python generar.py
    google-chrome --headless=new --no-pdf-header-footer --virtual-time-budget=8000 \
        --print-to-pdf=Presentacion_Simulacion_Ventanilla_TDJ.pdf "file://$PWD/presentacion.html"
"""
import json
import pathlib
import re

BASE = pathlib.Path(__file__).resolve().parent

# Imágenes subidas a la presentación en línea -> copia local en img/
IMAGENES = {
    "822a6b88091b1d52a978f1977d81385c": "img/escudo_umsa.png",
    "229c4e83698def0e719fdf53235e03d2": "img/escudo_umsa.png",
    "b30a27f9cf0bdd11390eb6990a22e71e": "img/02_layout.png",
    "1713ca622d3addac76376b37d91e0250": "img/espera_media_ic95.png",
    "1a4963f6ee797c8d0d731c3b9140d5d1": "img/utilizacion.png",
    "bf15b1a2eec8cfa545fbfce25868f6d6": "img/errores_datos_prueba.png",
}

EXTRA_CSS = """
* { margin: 0; }
html, body { background: #2B2F36; }
body { display: flex; flex-direction: column; align-items: center; gap: 24px; padding: 24px 0; }
body > section { width: 1920px; height: 1080px; overflow: hidden; position: relative; flex: none; }
aside { display: none; }
x-shape, x-icon { display: block; flex: none; }
x-shape[kind="arrow-right"] { clip-path: polygon(0 30%, 60% 30%, 60% 0, 100% 50%, 60% 100%, 60% 70%, 0 70%); }
x-icon[name="CheckCircle"] { border-radius: 50%; background: currentColor; }
@page { size: 1920px 1080px; margin: 0; }
@media print {
  html, body { background: none; padding: 0; gap: 0; display: block; }
  body > section { break-after: page; }
  * { animation: none !important; }
}
"""


def main():
    deck = json.loads((BASE / "fuente/deck.json").read_text(encoding="utf-8"))
    css = (BASE / "fuente/deck.css").read_text(encoding="utf-8")
    slides = []
    for sid in deck["order"]:
        html = (BASE / f"fuente/slides/{sid}.html").read_text(encoding="utf-8")
        html = re.sub(r"/_blob/([0-9a-f]{32})", lambda m: IMAGENES[m.group(1)], html)
        slides.append(html)
    href = next(iter(deck["faces"].values()))["href"]
    pagina = (
        '<!doctype html>\n<html lang="es"><head><meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{deck['title']}</title>\n"
        f'<link rel="stylesheet" href="{href}">\n'
        f"<style>{css}{EXTRA_CSS}</style></head>\n<body>\n"
        + "\n".join(slides)
        + "\n</body></html>\n"
    )
    (BASE / "presentacion.html").write_text(pagina, encoding="utf-8")
    print(f"presentacion.html generado con {len(slides)} diapositivas")


if __name__ == "__main__":
    main()
