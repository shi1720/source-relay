"""Minimal JSON-RPC client for a loopback or HTTPS Meko MCP endpoint."""

import json
import os
import time
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen


class Meko:
    def __init__(self, endpoint, token):
        self.endpoint = endpoint
        self.token = token
        parsed = urlparse(endpoint)
        if parsed.scheme != "https" and (parsed.scheme != "http" or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}):
            raise ValueError("Meko must use HTTPS or a loopback HTTP address")
        self.protocol = "2025-03-26"
        self.session = None
        self.serial = 0
        reply = self.request("initialize", {
            "protocolVersion": self.protocol,
            "capabilities": {},
            "clientInfo": {"name": "source-relay", "version": "0.1.0"},
        })
        self.protocol = reply.get("protocolVersion", self.protocol)
        self.request("notifications/initialized", {}, notification=True)

    @classmethod
    def from_environment(cls):
        return cls(os.environ.get("RELAY_MEKO_URL", "http://127.0.0.1:7792/mcp"),
                   os.environ.get("RELAY_MEKO_TOKEN", ""))

    def wait_for_local_context(self):
        if urlparse(self.endpoint).hostname not in {"localhost", "127.0.0.1", "::1"}:
            return
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        status_url = urljoin(self.endpoint, "api/v1/server")
        deadline = time.monotonic() + 90
        while True:
            with urlopen(Request(status_url, headers=headers), timeout=5) as response:
                state = json.load(response)["data"]["context_engine"]["state"]
            if state == "ready":
                return
            if time.monotonic() >= deadline:
                raise RuntimeError(f"Meko context engine did not become ready: {state}")
            time.sleep(0.4)

    def request(self, method, params, notification=False):
        self.serial += 1
        body = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notification:
            body["id"] = self.serial
        headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
                   "MCP-Protocol-Version": self.protocol}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if self.session:
            headers["Mcp-Session-Id"] = self.session
        request = Request(self.endpoint, data=json.dumps(body).encode(), headers=headers, method="POST")
        with urlopen(request, timeout=45) as response:
            if response.headers.get("Mcp-Session-Id"):
                self.session = response.headers["Mcp-Session-Id"]
            if notification:
                return {}
            if response.headers.get_content_type() == "text/event-stream":
                reply = None
                event = []
                for line in response:
                    line = line.decode().rstrip("\r\n")
                    if line.startswith("data:"):
                        event.append(line[5:].lstrip())
                    elif not line and event:
                        message = json.loads("\n".join(event))
                        event.clear()
                        if isinstance(message, dict) and message.get("id") == self.serial:
                            reply = message
                            break
                if reply is None:
                    raise RuntimeError(f"Meko returned no response to {method}")
            else:
                reply = json.load(response)
        if "error" in reply:
            raise RuntimeError(f"Meko {method}: {reply['error'].get('message', 'RPC error')}")
        return reply["result"]

    def tool(self, name, **arguments):
        result = self.request("tools/call", {"name": name, "arguments": arguments})
        texts = [item["text"] for item in result.get("content", []) if item["type"] == "text"]
        if result.get("isError"):
            raise RuntimeError(f"Meko {name}: {' '.join(texts)}")
        if "structuredContent" in result:
            return result["structuredContent"]
        if len(texts) == 1:
            try:
                return json.loads(texts[0])
            except json.JSONDecodeError:
                return texts[0]
        return texts
