"""Serve Source Relay on loopback with a small, same-origin API."""

import argparse
import json
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

from audit_page import render_audit_page
from relay import ROOT, Relay, saved_state

STATIC = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
          "/app.js": ("app.js", "text/javascript")}


class App(BaseHTTPRequestHandler):
    def respond(self, status, body, content_type, filename=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        if filename:
            self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.end_headers()
        self.wfile.write(body)

    def json(self, status, body):
        self.respond(status, json.dumps(body, ensure_ascii=False).encode(), "application/json; charset=utf-8")

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in STATIC:
            file, kind = STATIC[path]
            self.respond(200, (ROOT / "web" / file).read_bytes(), kind + "; charset=utf-8")
            return
        if path == "/api/examples":
            self.respond(200, (ROOT / "fixtures.json").read_bytes(), "application/json")
            return
        if path == "/api/state":
            state = saved_state()
            self.json(200, {"corrected": "birch-r2.md" in state["documents"],
                            "runs": [{"id": ident, "case_id": entry["case_id"]} for ident, entry in state["runs"].items()]})
            return
        self.dispatch(path, None)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if self.headers.get_content_type() != "application/json" or not 0 < length < 4096:
                raise ValueError("Send a small JSON request.")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Send a JSON object.")
        except ValueError as error:
            self.json(400, {"error": str(error)})
            return
        self.dispatch(urlsplit(self.path).path, data)

    def dispatch(self, path, data):
        saved_run = re.fullmatch(r"/api/run/([a-f0-9]{12})(\.audit\.(?:json|html)|\.json)?", path)
        try:
            if saved_run and data is None:
                if saved_run[2] == ".audit.html":
                    relay = Relay()
                    audit = relay.audit(saved_run[1])
                    original = relay.audit(audit["prior_run"]) if audit["prior_run"] else None
                    self.respond(200, render_audit_page(audit, original), "text/html; charset=utf-8",
                                 filename=f"relay-{saved_run[1]}-audit.html")
                    return
                if saved_run[2] == ".audit.json":
                    audit = Relay().audit(saved_run[1])
                    self.respond(200, json.dumps(audit, ensure_ascii=False, indent=2).encode(),
                                 "application/json", filename=f"relay-{saved_run[1]}-audit.json")
                    return
                if saved_run[2]:
                    self.respond(200, Relay().read_report(saved_run[1]), "application/json",
                                 filename=f"relay-{saved_run[1]}.json")
                    return
                result = Relay().get(saved_run[1])
            elif path == "/api/run" and data is not None:
                result = Relay().run(data)
            elif path == "/api/replay" and data is not None:
                result = Relay().replay(data.get("id"))
            elif path == "/api/correct" and data is not None:
                result = Relay().seed(correction=True)
            else:
                self.json(404, {"error": "Page not found."})
                return
            self.json(200, result)
        except KeyError:
            self.json(404, {"error": "This saved decision could not be found."})
        except ValueError as error:
            self.json(400, {"error": str(error)})
        except Exception as error:
            self.log_error("Source Relay could not complete the request: %s", error)
            self.json(502, {"error": "Source Relay could not complete the request. Check Meko and the local model."})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8897)
    args = parser.parse_args()
    print(f"Source Relay at http://127.0.0.1:{args.port}", flush=True)
    HTTPServer(("127.0.0.1", args.port), App).serve_forever()
