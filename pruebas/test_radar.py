"""1-ene-2027 (Andrés): Radar en vez de la pestaña del simulador."""
import os, re, subprocess, unittest
RAIZ = os.path.join(os.path.dirname(__file__), "..")
leer = lambda f: open(os.path.join(RAIZ, f), encoding="utf-8").read()


class Radar(unittest.TestCase):
    def test_pestana_en_las_dos_paginas(self):
        h, c, a = leer("index.html"), leer("centrobet.html"), leer("app.js")
        barra = re.search(r'pestanas.*?</nav>', h, re.S)[0]
        self.assertIn('data-tab="radar"', barra)
        self.assertNotIn("centrobet.html", barra)
        self.assertIn('<section id="radar" data-tab="radar">', h)
        self.assertIn('href="centrobet.html"', h)                       # el simulador sigue, desde la Guía
        self.assertIn('href="./#radar"', c)
        self.assertRegex(a, r"const PESTANAS = \[[^\]]*'radar'")

    def test_cuota_minima_ya_da_3_por_ciento(self):
        f = re.search(r"const amDesde = .*?;   //", leer("app.js"))[0][:-5]
        js = f + "let m=0;for(let p=0.24;p<0.6;p+=0.0007){const t=amDesde(1.03/p),n=+t.slice(1),d=t[0]==='+'?1+n/100:1+100/n;if(p*d<1.03-1e-9||p*d>1.0455)m++}console.log(m)"
        self.assertEqual(subprocess.run(["node", "-e", js], capture_output=True, text=True).stdout.strip(), "0")


if __name__ == "__main__":
    unittest.main()
