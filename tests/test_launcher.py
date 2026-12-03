"""Verifica abertura somente após a resposta web e reutilização da aplicação."""

import contextlib
import io
import socket
import unittest
from unittest.mock import patch

from tcc import launcher
from support import DatabaseTestCase


def porta_livre():
    with socket.socket() as connection:
        connection.bind((launcher.HOST, 0))
        return connection.getsockname()[1]


class LauncherTest(DatabaseTestCase):
    def test_browser_failure_displays_the_address(self):
        for failure in (False, OSError("Navegador indisponível")):
            options = (
                {"side_effect": failure}
                if isinstance(failure, Exception)
                else {"return_value": failure}
            )
            with (
                self.subTest(failure=failure),
                patch("webbrowser.open", **options),
                contextlib.redirect_stdout(io.StringIO()) as output,
            ):
                launcher.abrir_navegador("http://127.0.0.1:5000/")
                self.assertIn("http://127.0.0.1:5000/", output.getvalue())

    def test_starts_app_before_opening_browser_and_closes_server(self):
        port = porta_livre()

        def check_page(url):
            self.assertEqual(url, f"http://127.0.0.1:{port}/")
            self.assertTrue(launcher.app_respondendo(launcher.HOST, port))
            # Simula o usuário encerrando a execução depois da abertura.
            raise KeyboardInterrupt

        with (
            patch("tcc.blk_app.create_app", return_value=self.app),
            patch.object(
                launcher, "abrir_navegador", side_effect=check_page
            ) as browser,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(launcher.main(port), 0)
            browser.assert_called_once()
        self.assertFalse(launcher.app_respondendo(launcher.HOST, port))

    def test_reuses_existing_app_without_starting_another_server(self):
        with (
            patch.object(launcher, "app_respondendo", return_value=True),
            patch.object(launcher, "abrir_navegador") as browser,
            patch("werkzeug.serving.make_server") as server,
            contextlib.redirect_stdout(io.StringIO()),
        ):
            self.assertEqual(launcher.main(), 0)
            server.assert_not_called()
            browser.assert_called_once_with("http://127.0.0.1:5000/")

    def test_startup_failure_does_not_open_browser(self):
        with (
            patch.object(launcher, "app_respondendo", return_value=False),
            patch(
                "tcc.blk_app.create_app",
                side_effect=RuntimeError("Configuração ausente"),
            ),
            patch.object(launcher, "abrir_navegador") as browser,
            contextlib.redirect_stdout(io.StringIO()) as output,
        ):
            self.assertEqual(launcher.main(), 1)
            browser.assert_not_called()
            self.assertIn("Configuração ausente", output.getvalue())

    def test_another_site_is_not_mistaken_for_blk(self):
        response = unittest.mock.MagicMock()
        response.status = 200
        response.read.return_value = b"<title>Outro sistema</title>"
        with patch("http.client.HTTPConnection") as connection:
            connection.return_value.getresponse.return_value = response
            self.assertFalse(launcher.app_respondendo(launcher.HOST, 5000))
            connection.return_value.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
