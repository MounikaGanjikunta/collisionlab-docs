import http from "node:http";

const SERVICE = "payment";
const SUPPORTED_PATHS = ["/v1", "/v2"];
const REQUEST_PATHS = ["/v2", "/v1"];

if (process.argv[2] === "serve") {
  const server = http.createServer((req, res) => {
    const supported = SUPPORTED_PATHS.includes(req.url);
    res.writeHead(supported ? 200 : 404, {
      "Content-Type": "application/json"
    });
    res.end(JSON.stringify({
      service: SERVICE,
      path: req.url,
      supported
    }));
  });

  server.listen(0, "127.0.0.1", () => {
    console.log(server.address().port);
  });
} else if (process.argv[2] === "probe") {
  const downstream = process.argv[3];
  let success = false;

  for (const path of REQUEST_PATHS) {
    const response = await fetch(downstream + path, {
      signal: AbortSignal.timeout(3000)
    });

    console.log(JSON.stringify({
      caller: SERVICE,
      path,
      status: response.status
    }));

    if (response.ok) {
      success = true;
      break;
    }

    if (response.status !== 404) break;
  }

  process.exit(success ? 0 : 1);
} else {
  process.exit(2);
}
