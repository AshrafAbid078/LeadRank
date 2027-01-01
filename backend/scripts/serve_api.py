"""Safe local/release entry point: no raw URL logs or untrusted forwarded IPs."""

import argparse

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--allow-no-model", action="store_true")
    args = parser.parse_args()
    from app.main import app

    app.state.settings.require_model = not args.allow_no_model
    uvicorn.run(app, host=args.host, port=args.port, proxy_headers=False, access_log=False)


if __name__ == "__main__":
    main()
