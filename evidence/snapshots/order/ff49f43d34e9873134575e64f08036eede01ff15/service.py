import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.request import urlopen
from urllib.error import HTTPError

SERVICE = "order"
SUPPORTED_PATHS = ["/v1", "/v2"]
REQUEST_PATHS = ["/v2"]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        supported = self.path in SUPPORTED_PATHS
        self.send_response(200 if supported else 404)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps({
            "service": SERVICE,
            "path": self.path,
            "supported": supported
        }).encode())

    def log_message(self, *args):
        pass


if sys.argv[1] == "serve":
    server = HTTPServer(("127.0.0.1", 0), Handler)
    print(server.server_port, flush=True)
    server.serve_forever()

elif sys.argv[1] == "probe":
    downstream = sys.argv[2]

    for path in REQUEST_PATHS:
        try:
            with urlopen(downstream + path, timeout=3) as response:
                status = response.status
        except HTTPError as error:
            status = error.code

        print(json.dumps({
            "caller": SERVICE,
            "path": path,
            "status": status
        }))

        if status == 200:
            sys.exit(0)

        if status != 404:
            break

    sys.exit(1)
