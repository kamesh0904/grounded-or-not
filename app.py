"""The CLI and HTTP endpoints share the same checker and document parser."""
import argparse
import json
import os
from pathlib import Path
import sys

from flask import Flask, request
from werkzeug.exceptions import HTTPException

from checker import check
from documents import extract_document, MAX_BYTES
from model import load

ROOT = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = MAX_BYTES
PUBLIC = {"index.html", "app.mjs", "examples.mjs", "examples.json", "style.css", "mark.svg"}


@app.after_request
def headers(response):
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
    )
    response.headers["X-Content-Type-Options"] = "nosniff"
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
@app.get("/<name>")
def asset(name="index.html"):
    from flask import send_from_directory, abort

    if name not in PUBLIC:
        abort(404)
    mime = "text/javascript" if name.endswith(".mjs") else None
    return send_from_directory(ROOT / "web", name, mimetype=mime)


@app.errorhandler(HTTPException)
def http_error(exc):
    return {"error": "File exceeds 5 MiB." if exc.code == 413 else exc.description}, exc.code


@app.post("/api/extract")
def extract():
    if request.mimetype != "application/octet-stream":
        return {"error": "Send the file as raw bytes."}, 415
    try:
        return {"text": extract_document(request.args.get("name", ""), request.get_data())}
    except ValueError as exc:
        return {"error": str(exc)}, 400


@app.post("/api/check")
def api_check():
    data = request.get_json()
    if not isinstance(data, dict):
        return {"error": "Send an object with reference and answer."}, 400
    try:
        return check(data.get("reference"), data.get("answer"))
    except ValueError as exc:
        return {"error": str(exc)}, 400


def serve():
    from waitress import serve as start

    load()
    port = int(os.getenv("PORT", 5173))
    host = "0.0.0.0" if os.getenv("PORT") else "127.0.0.1"
    print(f"Serving on http://{host}:{port}", flush=True)
    start(app, host=host, port=port, threads=2, inbuf_overflow=MAX_BYTES + 1,
          max_request_body_size=MAX_BYTES + 1)


def read_file(path):
    with Path(path).open("rb") as f:
        return extract_document(path, f.read(MAX_BYTES + 1))


def main():
    parser = argparse.ArgumentParser(description="Run examples, check two files or start the web demo.")
    parser.add_argument("--text", nargs=2, metavar=("POLICY", "ANSWER"))
    parser.add_argument("files", nargs="*", help="Policy and answer files, or 'serve' for the web demo")
    args = parser.parse_args()
    if args.text and args.files:
        parser.error("Use either --text or file paths.")
    if args.files == ["serve"]:
        serve()
    elif args.text or len(args.files) == 2:
        inputs = args.text or [read_file(path) for path in args.files]
        print(json.dumps(check(*inputs), indent=2))
    elif args.files:
        parser.error("Pass both a reference and an answer.")
    else:
        examples = json.loads((ROOT / "web/examples.json").read_text(encoding="utf-8"))
        for example in examples:
            policy, answer = example["reference"], example["answer"]
            print(f"\n# {example['name']}\nPolicy  {policy}\nAnswer  {answer}")
            report = check(policy, answer)
            for r in report["results"]:
                print(f"  [{r['verdict']}] {r['claim']}")
                if r["evidence"]:
                    print(f"    Evidence  {r['evidence']}")
            for text in report["missing"]:
                print(f"  [missing] {text}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except (OSError, ValueError) as error:
        sys.exit(str(error))
