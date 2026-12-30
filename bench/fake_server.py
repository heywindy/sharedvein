"""A small MCP server for the end-to-end tests. Each tool shows one thing that sharing could break."""
import json, os, signal, sys, threading, time

MODE = os.environ.get("FAKE_MODE")
if MODE == "broken":
    print("no key was given", file=sys.stderr)
    sys.exit(1)
if MODE == "stubborn":
    signal.signal(signal.SIGTERM, signal.SIG_IGN)

lock = threading.Lock()
cancelled = []
listening = []
SUBSCRIPTION = "io.modelcontextprotocol/subscriptionId"


def tell(listener, method, **params):
    send({"jsonrpc": "2.0", "method": method, "params": {"_meta": {SUBSCRIPTION: listener}, **params}})


def send(m):
    with lock:
        sys.stdout.write(json.dumps(m) + "\n")
        sys.stdout.flush()


def call(i, p):
    name, a = p["name"], p.get("arguments", {})
    token = p.get("_meta", {}).get("progressToken")
    if name == "echo":
        text = a["text"]
    elif name == "slow":
        for n in range(3):
            time.sleep(0.05)
            if token is not None:
                send({"jsonrpc": "2.0", "method": "notifications/progress", "params": {"progressToken": token, "progress": n}})
        text = a["text"]
    elif name == "pid":
        text = str(os.getpid())
    elif name == "cancelled":
        text = json.dumps(cancelled)
    elif name == "hang":
        return
    elif name == "changed":
        if MODE == "modern":
            for l in listening: tell(l, "notifications/tools/list_changed")
        else:
            send({"jsonrpc": "2.0", "method": "notifications/tools/list_changed"})
        text = "ok"
    elif name == "hang_up":  # ends the conversation, but takes a second to exit
        os.close(1), os.close(0)
        time.sleep(1)
        os._exit(3)
    elif name == "die":
        os._exit(3)
    send({"jsonrpc": "2.0", "id": i, "result": {"content": [{"type": "text", "text": text}]}})


for line in sys.stdin:
    m = json.loads(line)
    k = m.get("method")
    if k == "server/discover" and MODE == "modern":
        send({"jsonrpc": "2.0", "id": m["id"], "result": {"resultType": "complete", "supportedVersions": ["2026-07-28"], "capabilities": {"tools": {"listChanged": True}}}})
    elif k == "subscriptions/listen":
        listening.append(m["id"])
        tell(m["id"], "notifications/subscriptions/acknowledged", notifications=m["params"]["notifications"])
    elif k == "initialize":
        time.sleep(0.1)
        send({"jsonrpc": "2.0", "id": m["id"], "result": {"protocolVersion": m["params"]["protocolVersion"], "capabilities": {"tools": {}}, "serverInfo": {"name": "fake", "version": "1"}}})
    elif k == "notifications/cancelled":
        cancelled.append(m["params"]["requestId"])
        if cancelled[-1] in listening: listening.remove(cancelled[-1])
    elif k == "tools/call":
        threading.Thread(target=call, args=(m["id"], m["params"]), daemon=True).start()
    elif k == "ping":
        send({"jsonrpc": "2.0", "id": m["id"], "result": {}})

while MODE == "stubborn":
    time.sleep(1)
