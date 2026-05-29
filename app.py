#!/usr/bin/env python3
"""Small WSGI API for ChatGPT Actions to query TWSE stock metrics."""

from __future__ import annotations

import json
import os
from urllib.parse import unquote
from wsgiref.simple_server import make_server

from stock_volume import analyze, to_api_response


def json_response(start_response, status: str, payload: dict):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("Access-Control-Allow-Origin", "*"),
    ]
    start_response(status, headers)
    return [body]


def handle_stock(stock_no: str, start_response):
    clean_stock_no = unquote(stock_no).strip()
    if not clean_stock_no.isdigit() or len(clean_stock_no) > 8:
        return json_response(
            start_response,
            "400 Bad Request",
            {"error": "stock_no must be a numeric Taiwan stock code"},
        )

    try:
        return json_response(start_response, "200 OK", to_api_response(analyze(clean_stock_no)))
    except LookupError as exc:
        return json_response(start_response, "404 Not Found", {"error": str(exc)})
    except Exception as exc:
        return json_response(start_response, "502 Bad Gateway", {"error": str(exc)})


def application(environ, start_response):
    method = environ.get("REQUEST_METHOD", "GET")
    path = environ.get("PATH_INFO", "/")

    if method != "GET":
        return json_response(start_response, "405 Method Not Allowed", {"error": "GET only"})
    if path == "/":
        return json_response(
            start_response,
            "200 OK",
            {
                "name": "TWSE Stock Volume API",
                "usage": "/stock/<stock_no>",
                "example": "/stock/2330",
            },
        )
    if path == "/health":
        return json_response(start_response, "200 OK", {"status": "ok"})
    if path.startswith("/stock/"):
        return handle_stock(path.removeprefix("/stock/"), start_response)
    return json_response(start_response, "404 Not Found", {"error": "not found"})


app = application


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    with make_server("0.0.0.0", port, application) as server:
        print(f"Serving on http://localhost:{port}")
        server.serve_forever()
