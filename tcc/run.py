"""Ponto de entrada para execução local da aplicação Flask."""

import os

try:
    from tcc.blk_app import create_app
except ModuleNotFoundError:
    from blk_app import create_app

app = create_app()

if __name__ == "__main__":
    # Depuração só é ativada quando solicitada explicitamente no ambiente.
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
    
