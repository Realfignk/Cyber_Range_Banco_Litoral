"""Comprueba el login HTTPS de BankSec con una cuenta de prueba autorizada."""

import argparse
from getpass import getpass
from html.parser import HTMLParser
from pathlib import Path
from http.cookiejar import CookieJar
import ssl
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import (
    HTTPSHandler,
    HTTPCookieProcessor,
    HTTPRedirectHandler,
    ProxyHandler,
    Request,
    build_opener,
)


class SinRedirecciones(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Formulario(HTMLParser):
    token = None

    def handle_starttag(self, tag, attrs):
        campos = dict(attrs)
        if tag == "input" and campos.get("name") == "csrf_token":
            self.token = campos.get("value")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("--ca", required=True)
    parser.add_argument("--rol", default="cliente", choices=("cliente", "empleado", "auditor"))
    parser.add_argument("--usuario")
    parser.add_argument("--archivo-contrasena", type=Path)
    args = parser.parse_args()
    base = args.url.rstrip("/")
    origen = urlsplit(base)
    if origen.scheme != "https" or not origen.hostname or origen.username or origen.path or origen.query or origen.fragment:
        parser.error("Indica el origen HTTPS del portal, sin ruta ni credenciales.")
    sesion = build_opener(ProxyHandler({}), HTTPSHandler(context=ssl.create_default_context(cafile=args.ca)),
                          HTTPCookieProcessor(CookieJar()), SinRedirecciones())

    def consultar(ruta, datos=None):
        req = Request(base + ruta, data=datos, headers={"Referer": base + "/login"})
        try:
            respuesta = sesion.open(req, timeout=10)
        except HTTPError as exc:
            respuesta = exc
        except URLError as exc:
            raise SystemExit(f"Falló la conexión HTTPS: {exc.reason}") from exc
        with respuesta:
            return respuesta.status, urlsplit(respuesta.headers.get("Location", "")).path, respuesta.read()

    panel = f"/{args.rol}/dashboard"
    estado, destino, _ = consultar(panel)
    if estado not in (401, 403) and (estado not in (302, 303) or destino != "/login"):
        raise SystemExit(f"El panel no exige sesión como se esperaba (HTTP {estado}).")

    estado, _, contenido = consultar("/login")
    formulario = Formulario()
    formulario.feed(contenido.decode("utf-8", errors="replace"))
    if estado != 200 or not formulario.token:
        raise SystemExit(f"El formulario con CSRF no está disponible (GET /login HTTP {estado}).")

    usuario = args.usuario or input("Usuario de prueba: ")
    contrasena = (args.archivo_contrasena.read_text().rstrip("\n") if args.archivo_contrasena
                  else getpass("Contraseña: "))
    datos = urlencode({"username": usuario, "password": contrasena,
                       "csrf_token": formulario.token}).encode()
    estado, destino, _ = consultar("/login", datos)
    if estado not in (302, 303) or destino not in ("/dashboard", panel):
        raise SystemExit(f"El inicio de sesión no redirigió al panel esperado (HTTP {estado}).")
    if consultar(panel)[0] != 200:
        raise SystemExit("El panel no devolvió HTTP 200 con la sesión autenticada.")
    print(f"OK: TLS verificado, formulario con CSRF, sesión válida y {panel} HTTP 200.")


if __name__ == "__main__":
    main()
