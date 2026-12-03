"""Inicialização por dois cliques, com abertura do navegador após a resposta web."""

import http.client
import sys
import threading
import time
import webbrowser

HOST = "127.0.0.1"
PORT = 5000
TITULO_LOGIN = "<title>BLK Higienização - Login</title>".encode("utf-8")


def app_respondendo(host, port):
    """Reconhece a página de login, sem confundir outra aplicação na mesma porta."""
    connection = http.client.HTTPConnection(host, port, timeout=1)
    try:
        connection.request("GET", "/")
        response = connection.getresponse()
        return response.status == 200 and TITULO_LOGIN in response.read(65536)
    except (OSError, http.client.HTTPException):
        return False
    finally:
        connection.close()


def abrir_navegador(url):
    try:
        if webbrowser.open(url, new=2):
            return
    except (webbrowser.Error, OSError):
        pass
    print(f"Abra este endereço no navegador: {url}")


def main(port=PORT):
    url = f"http://{HOST}:{port}/"
    if app_respondendo(HOST, port):
        print(f"A BLK já está em execução: {url}")
        abrir_navegador(url)
        return 0

    try:
        from werkzeug.serving import make_server
        from tcc.blk_app import create_app

        app = create_app()
        server = make_server(HOST, port, app, threaded=True)
    except (Exception, SystemExit) as exc:
        print("Não foi possível iniciar a aplicação.")
        print("Confira o arquivo .env, as dependências e se a porta está livre.")
        if isinstance(exc, ModuleNotFoundError):
            print("Instale as dependências conforme as instruções do README.md.")
        elif isinstance(exc, RuntimeError):
            print(str(exc))
        return 1

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not app_respondendo(HOST, port):
            if time.monotonic() >= deadline or not thread.is_alive():
                print("A página não respondeu. Não foi possível abrir a aplicação.")
                return 1
            time.sleep(0.1)
        print(f"BLK disponível em {url}")
        print("Mantenha esta janela aberta enquanto usa o sistema.")
        print("Para encerrar, feche esta janela ou pressione Ctrl+C.")
        abrir_navegador(url)
        thread.join()
    except KeyboardInterrupt:
        print("\nEncerrando a BLK...")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
    return 0


if __name__ == "__main__":
    sys.exit(main())
