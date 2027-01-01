"""Start the browser-test API with a synthetic model and no training data."""

from pathlib import Path

import uvicorn
from scripts.synthetic_model import make_model

if __name__ == "__main__":
    directory = Path("../.local/e2e-model")
    make_model(directory)
    from app.config import Settings
    from app.main import create_app

    uvicorn.run(
        create_app(Settings(model_directory=directory)),
        host="127.0.0.1",
        port=8000,
        proxy_headers=False,
        access_log=False,
    )
