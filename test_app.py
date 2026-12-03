import unittest
import shutil
import tempfile
import secrets
from werkzeug.security import generate_password_hash
from pathlib import Path
from unittest.mock import patch
import database
import visualizer

# Imports initialize the application; isolate SQLite and chart outputs first.
_test_storage = tempfile.TemporaryDirectory(prefix="farma-tests-")
_original_db = database.DB_PATH
_test_db = str(Path(_test_storage.name) / "test.db")
shutil.copy2(_original_db, _test_db)
database.DB_PATH = _test_db
visualizer.CHARTS_DIR = _test_storage.name
from app import app
from database import get_connection
from analytics import calcular_estadisticas_numpy


class TestFarmaAhorro(unittest.TestCase):
    def setUp(self):
        shutil.copy2(_original_db, _test_db)
        self.admin_password = secrets.token_urlsafe(24)
        conn = get_connection()
        conn.execute("UPDATE administrador SET password_hash = ? WHERE usuario = ?",
                     (generate_password_hash(self.admin_password), "admin"))
        conn.commit()
        conn.close()
        app.config["TESTING"] = True
        self.client = app.test_client()

    def test_01_index(self):
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"FarmaAhorro", resp.data)
        self.assertIn(b"Compara precios.", resp.data)

    def test_02_catalogo(self):
        resp = self.client.get("/catalogo")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Cat\xc3\xa1logo de Medicamentos", resp.data)
        self.assertIn(b"Panadol", resp.data)

    def test_03_comparador(self):
        resp = self.client.get("/comparador?q=Panadol&modo=mismo")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Panadol", resp.data)
        self.assertIn(b"Inkafarma", resp.data)
        self.assertIn(b"Mifarma", resp.data)

    def test_04_ficha(self):
        resp = self.client.get("/medicamento/1")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Ficha T\xc3\xa9cnica", resp.data)
        self.assertIn(b"Evoluci\xc3\xb3n Hist\xc3\xb3rica", resp.data)

    def test_05_estadisticas(self):
        resp = self.client.get("/estadisticas")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Indicadores Vectoriales (NumPy)", resp.data)
        self.assertIn(b"grafico_barras", resp.data)
        self.assertIn(b"grafico_histograma", resp.data)
        self.assertIn(b"grafico_lineas", resp.data)

    def test_06_fuentes(self):
        resp = self.client.get("/fuentes")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Inkafarma", resp.data)
        self.assertIn(b"Mifarma", resp.data)
        self.assertIn(b"DIGEMID", resp.data)

    def test_07_exportar_csv(self):
        resp = self.client.get("/exportar/csv")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.headers["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn(b"medicamento_nombre", resp.data)

    def test_08_admin_flow(self):
        # 1. Acceso sin login debe denegarse / redirigir
        resp_unauth = self.client.get("/admin/dashboard", follow_redirects=True)
        self.assertIn(b"Acceso restringido", resp_unauth.data)

        # 2. Login con credenciales válidas
        resp_login = self.client.post("/admin/login", data={"usuario": "admin", "password": self.admin_password}, follow_redirects=True)
        self.assertEqual(resp_login.status_code, 200)
        self.assertIn(b"Panel de Control Administrativo", resp_login.data)

        # 3. Acceso a anomalías
        resp_anom = self.client.get("/admin/anomalias")
        self.assertEqual(resp_anom.status_code, 200)


    def test_09_filtered_and_empty_catalog(self):
        response = self.client.get("/catalogo?q=Panadol&cadena=Mifarma&orden=precio_asc")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Panadol", response.data)
        response = self.client.get("/catalogo?q=zz-no-existe-zz")
        self.assertIn("No se encontraron medicamentos".encode(), response.data)
        response = self.client.get("/comparador?q=zz-no-existe-zz&modo=comparable")
        self.assertEqual(response.status_code, 200)
        self.assertIn("No se encontraron ofertas".encode(), response.data)
        self.assertIn("no constituye".encode(), response.data)

    def test_10_insufficient_sample_display(self):
        import numpy as np
        for n in (0, 1, 2):
            with self.subTest(n=n), patch("app.calcular_estadisticas_numpy", return_value=calcular_estadisticas_numpy(np.arange(1, n + 1, dtype=float))), patch("app.generar_todos_los_graficos", return_value={"barras":"grafico_barras.png", "histograma":"grafico_histograma.png", "lineas":"grafico_lineas.png"}):
                response = self.client.get("/estadisticas")
                self.assertEqual(response.status_code, 200)
                from bs4 import BeautifulSoup
                values = [element.get_text(strip=True) for element in BeautifulSoup(response.data, "html.parser").select(".stat-card .value")]
                self.assertEqual(values[3], "—")
                if n < 2:
                    self.assertEqual(values[2], "—")
                if n == 0:
                    self.assertEqual(values[:2], ["—", "—"])

    def test_11_empty_home(self):
        with patch("app.resumen_general_catalogo", return_value={"total_medicamentos":0,"total_ofertas":0,"estadisticas":{}}):
            response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("El catálogo está por actualizarse".encode(), response.data)

    def login_admin(self):
        response = self.client.post("/admin/login", data={"usuario":"admin", "password":self.admin_password})
        self.assertEqual(response.status_code, 302)

    def test_12_admin_toggle_and_password(self):
        self.login_admin()
        conn = get_connection()
        before = conn.execute("SELECT habilitada FROM fuentes WHERE id=1").fetchone()[0]
        conn.close()
        self.assertEqual(self.client.post("/admin/fuentes/1/toggle").status_code, 302)
        conn = get_connection()
        self.assertEqual(conn.execute("SELECT habilitada FROM fuentes WHERE id=1").fetchone()[0], 1-before)
        conn.close()
        new_password = secrets.token_urlsafe(24)
        self.client.post("/admin/cambiar-password", data={"nueva_password":new_password})
        self.client.get("/admin/logout")
        response = self.client.post("/admin/login", data={"usuario":"admin", "password":new_password})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get("/admin/dashboard").status_code, 200)

    def test_13_admin_anomaly_decisions_preserve_price(self):
        self.login_admin()
        for decision in ("Aprobado", "Rechazado"):
            conn = get_connection()
            row = conn.execute("SELECT id,precio FROM observaciones LIMIT 1").fetchone()
            conn.execute("UPDATE observaciones SET estado='Pendiente de revisión' WHERE id=?", (row["id"],))
            conn.commit()
            conn.close()
            response = self.client.get("/admin/anomalias")
            self.assertIn(b'name="decision"', response.data)
            with patch("app.generar_todos_los_graficos"):
                response = self.client.post(f"/admin/anomalias/{row['id']}/resolver",data={"decision":decision,"motivo":"Verificación UI en copia temporal"})
            self.assertEqual(response.status_code,302)
            conn = get_connection()
            after = conn.execute("SELECT precio,estado FROM observaciones WHERE id=?",(row["id"],)).fetchone()
            self.assertEqual(after["precio"],row["precio"])
            self.assertEqual(after["estado"],decision)
            conn.close()

    def test_14_extraction_feedback_without_network(self):
        self.login_admin()
        with patch("app.ejecutar_extraccion_completa",return_value={"estado":"Parcial","resumen":"Fuente temporalmente no disponible"}) as extraction, patch("app.generar_todos_los_graficos"):
            response = self.client.post("/admin/actualizar",follow_redirects=True)
        extraction.assert_called_once()
        self.assertIn(b"Parcial",response.data)
        self.assertEqual(response.status_code,200)

    def test_15_invalid_login(self):
        response = self.client.post("/admin/login",data={"usuario":"admin","password":"incorrecta"},follow_redirects=True)
        self.assertIn(b'role="alert"',response.data)
        self.assertEqual(self.client.get("/admin/dashboard").status_code,302)

    def test_16_minimum_ties_are_equally_highlighted(self):
        from bs4 import BeautifulSoup
        response = self.client.get("/comparador?q=Panadol+500mg&modo=mismo")
        self.assertEqual(response.status_code, 200)
        document = BeautifulSoup(response.data, "html.parser")
        minima = document.select(".minimum-row")
        self.assertEqual(len(minima), 2)
        self.assertTrue(all("57.20" in row.get_text() for row in minima))

    def test_17_catalog_price_range(self):
        from bs4 import BeautifulSoup
        response = self.client.get('/catalogo?q=Panadol+500mg&precio_min=57.20&precio_max=57.20')
        self.assertEqual(response.status_code, 200)
        document = BeautifulSoup(response.data, 'html.parser')
        self.assertEqual(len(document.select('.catalog-product')), 1)
        self.assertIn('S/ 57.20', document.select_one('.catalog-product-price').get_text())
        response = self.client.get('/catalogo?q=Panadol+500mg&precio_min=57.21&precio_max=57.22')
        self.assertIn('No se encontraron medicamentos'.encode(), response.data)

    def test_18_catalog_brand_and_form(self):
        from bs4 import BeautifulSoup
        response = self.client.get('/catalogo?marca=BAYER&forma=Tableta')
        self.assertEqual(response.status_code, 200)
        document = BeautifulSoup(response.data, 'html.parser')
        cards = document.select('.catalog-product')
        self.assertTrue(cards)
        self.assertTrue(all('BAYER' in card.get_text() for card in cards))
        self.assertNotIn('Panadol', ''.join(card.get_text() for card in cards))
        self.assertNotIn('Apronax', ''.join(card.get_text() for card in cards))
        self.assertEqual(document.select_one('#field-marca option[selected]')['value'], 'BAYER')

    def test_19_accent_insensitive_and_multiword_search(self):
        # Búsqueda sin tildes ni ñ y multi-palabra entre columnas
        for query, esperado in [
            ("acido", "Aspirina 100mg Tableta"),
            ("sodico", "Naproxeno"),
            ("ninos", "Panadol Niños 160mg/5ml Jarabe"),
            ("paracetamol jarabe", "Panadol Niños 160mg/5ml Jarabe"),
        ]:
            with self.subTest(query=query):
                resp = self.client.get(f"/catalogo?q={query}")
                self.assertEqual(resp.status_code, 200)
                self.assertIn(esperado.encode(), resp.data)

        # En comparador debe aceptar búsquedas sin tilde y por marca
        resp_comp = self.client.get("/comparador?q=sodico&modo=mismo")
        self.assertEqual(resp_comp.status_code, 200)
        self.assertIn(b"Naproxeno", resp_comp.data)

        resp_marca = self.client.get("/comparador?q=BAYER&modo=mismo")
        self.assertEqual(resp_marca.status_code, 200)
        self.assertIn(b"Aspirina", resp_marca.data)

    def test_20_comparador_shows_registered_med_without_observations(self):
        # Insertar un medicamento sin observaciones y verificar que no diga "No se encontraron ofertas"
        conn = get_connection()
        conn.execute("""
            INSERT INTO medicamentos (
                sku, slug, nombre, principio_activo, marca, concentracion,
                forma_farmaceutica, via_administracion, cantidad, categoria, es_generico
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            "999001", "prueba-sin-precio/999001", "Prueba Sin Precio 500mg Tableta",
            "Principio Prueba", "LABTEST", "500mg", "Tableta", "Oral",
            "Caja x 10", "Pruebas", 0
        ))
        conn.commit()
        conn.close()

        resp = self.client.get("/comparador?q=Prueba+Sin+Precio&modo=mismo")
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Prueba Sin Precio 500mg Tableta", resp.data)
        self.assertIn("Sin observaciones capturadas aún".encode(), resp.data)

    def test_21_live_discovery_triggered_when_catalog_miss(self):
        def fake_discover(termino, limite=5):
            conn = get_connection()
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO medicamentos (
                    sku, slug, nombre, principio_activo, marca, concentracion,
                    forma_farmaceutica, via_administracion, cantidad, categoria, es_generico
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                "999002", "medicamento-vivo-demo/999002", "Medicamento Vivo Demo 500mg Tableta",
                "Principio Demo", "LABDEMO", "500mg", "Tableta", "Oral",
                "Presentación oficial", "Consulta en vivo", 0
            ))
            med_id = cur.lastrowid
            conn.commit()
            conn.close()
            return [med_id]

        app.config["TESTING"] = False
        try:
            with patch("app.buscar_y_registrar_medicamentos", side_effect=fake_discover) as mock_disc:
                resp = self.client.get("/catalogo?q=medicamentovivodemo")
        finally:
            app.config["TESTING"] = True

        mock_disc.assert_called_once_with("medicamentovivodemo", limite=5)
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Medicamento Vivo Demo 500mg Tableta", resp.data)

    def test_22_descargar_imagen_producto_validation_and_webp(self):
        import io
        from PIL import Image
        import scraper

        with tempfile.TemporaryDirectory() as tmp_img_dir:
            # 1. Rechazar SKU con path traversal
            self.assertFalse(scraper.descargar_imagen_producto("../evil", "https://dcuk1cxrnzjkh.cloudfront.net/x.jpg", dest_dir=tmp_img_dir))
            # 2. Rechazar host no permitido (protección SSRF)
            self.assertFalse(scraper.descargar_imagen_producto("123456", "https://evil.example.com/123456.jpg", dest_dir=tmp_img_dir))

            # 3. Guardar imagen válida en WebP desde host oficial mockeado
            buf = io.BytesIO()
            Image.new("RGB", (80, 60), color=(15, 118, 110)).save(buf, format="JPEG")
            fake_resp = type("Resp", (), {"status_code": 200, "content": buf.getvalue()})()
            with patch("scraper._get_con_reintento", return_value=fake_resp):
                ok = scraper.descargar_imagen_producto(
                    "108185",
                    imagen_url="https://dcuk1cxrnzjkh.cloudfront.net/imagesproducto/108185L.jpg",
                    dest_dir=tmp_img_dir,
                )
            self.assertTrue(ok)
            saved = Path(tmp_img_dir) / "108185.webp"
            self.assertTrue(saved.is_file())
            self.assertGreater(saved.stat().st_size, 0)

if __name__ == "__main__":
    unittest.main()
