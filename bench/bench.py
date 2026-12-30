"""Memory, start-up time and call latency of N sessions, native and through sharedvein.

python3 bench/bench.py build/sharedvein [--rounds 3] [--sessions 1,4,8,16] [--servers everything,filesystem] [--json FILE]

Memory is the physical footprint (what Activity Monitor shows; it counts compressed and swapped pages)
summed over every process an arm starts, the shims and the broker included.
"""
import argparse, ctypes, json, os, shutil, statistics as st, subprocess, tempfile, threading, time

HERE = os.path.dirname(os.path.abspath(__file__))
NM = os.path.join(HERE, "node_modules/@modelcontextprotocol")
NODE = shutil.which("node")
SERVERS = {
    "everything": ([NODE, f"{NM}/server-everything/dist/index.js"], "echo", {"message": "hi"}),
    "filesystem": ([NODE, f"{NM}/server-filesystem/dist/index.js", HERE], "list_allowed_directories", {}),
}
libproc = ctypes.CDLL("/usr/lib/libproc.dylib")


def footprint(pid):
    buf = (ctypes.c_uint64 * 64)()
    if libproc.proc_pid_rusage(pid, 0, ctypes.byref(buf)) != 0:
        raise RuntimeError(f"cannot measure {pid}")
    return buf[9]  # rusage_info_v0: uuid (2 words), user, system, 2 wakeups, pageins, wired, resident, footprint


def trees(roots):
    kids = {}
    for line in subprocess.run(["/bin/ps", "-Ao", "pid=,ppid="], capture_output=True, text=True).stdout.splitlines():
        p, pp = map(int, line.split())
        kids.setdefault(pp, []).append(p)
    seen, todo = set(), list(roots)
    while todo:
        p = todo.pop()
        if p not in seen:
            seen.add(p)
            todo += kids.get(p, [])
    return seen


class Session:
    def __init__(self, cmd, env):
        self.begin = time.perf_counter()
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
        self.n = 0

    def ask(self, method, params):
        self.n += 1
        self.p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params}).encode() + b"\n")
        self.p.stdin.flush()
        while True:
            line = self.p.stdout.readline()
            if not line:
                raise RuntimeError("the server ended")
            m = json.loads(line)
            if m.get("id") == self.n and "method" not in m:
                if "error" in m:
                    raise RuntimeError(m["error"])
                return m["result"]

    def ready(self):
        self.ask("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "bench", "version": "1"}})
        self.p.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        self.p.stdin.flush()
        self.ask("tools/list", {})
        self.took = time.perf_counter() - self.begin
        return self

    def calls(self, tool, args, count):
        took = []
        for _ in range(count):
            s = time.perf_counter()
            r = self.ask("tools/call", {"name": tool, "arguments": args})
            took.append(time.perf_counter() - s)
            assert not r.get("isError"), r
        return took

    def close(self):
        """A session ends by closing stdin; a server that ignores that is this script's own child."""
        self.p.stdin.close()
        try:
            self.p.wait(1)
        except subprocess.TimeoutExpired:
            self.p.terminate()
            self.p.wait(10)


def every(f, items):
    out, bad = [None] * len(items), []

    def one(i, x):
        try:
            out[i] = f(x)
        except Exception as e:
            bad.append(e)

    ts = [threading.Thread(target=one, args=(i, x)) for i, x in enumerate(items)]
    for t in ts: t.start()
    for t in ts: t.join()
    if bad: raise bad[0]
    return out


def p99(xs):
    return st.quantiles(xs, n=100)[98] * 1e6


def arm(name, server, n, binary):
    cmd, tool, args = SERVERS[server]
    home = tempfile.mkdtemp(prefix="svb", dir="/tmp")
    env = {"PATH": os.environ["PATH"], "HOME": home, "SHAREDVEIN_HOME": f"{home}/sv"}
    full = cmd if name == "native" else [binary, "--linger", "1", "--", *cmd]
    ss = []
    try:
        ss = every(lambda _: Session(full, env).ready(), range(n))
        late = Session(full, env).ready()
        late.close()
        info = [f for f in os.listdir(f"{home}/sv") if f.endswith(".info")] if name != "native" else []
        assert len(info) <= 1, "more than one broker"
        broker = [int(open(f"{home}/sv/{f}").read().split()[0]) for f in info]
        time.sleep(1)
        shims = [s.p.pid for s in ss]
        pids = trees(shims + broker)
        idle = sum(map(footprint, pids))
        own = sum(map(footprint, shims + broker)) if broker else 0
        one = ss[0].calls(tool, args, 300)
        load = sum(every(lambda s: s.calls(tool, args, 100), ss), [])
        return {"arm": name, "server": server, "n": n, "mb": idle / 1048576, "own_mb": own / 1048576, "procs": len(pids),
                "start_ms": max(s.took for s in ss) * 1e3, "late_ms": late.took * 1e3,
                "p50_us": st.median(one) * 1e6, "p99_us": p99(one), "load_p50_us": st.median(load) * 1e6, "load_p99_us": p99(load)}
    finally:
        every(lambda s: s.close(), ss)
        end = time.time() + 6
        while name != "native" and time.time() < end and any(f.endswith(".info") for f in os.listdir(f"{home}/sv")):
            time.sleep(0.05)
        shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("binary")
    a.add_argument("--rounds", type=int, default=3)
    a.add_argument("--sessions", default="1,4,8,16")
    a.add_argument("--servers", default=",".join(SERVERS))
    a.add_argument("--json")
    o = a.parse_args()
    arms, rows = ["native", "sharedvein"], []
    for r in range(o.rounds):
        for server in o.servers.split(","):
            for n in map(int, o.sessions.split(",")):
                for name in arms if r % 2 == 0 else arms[::-1]:
                    try:
                        rows.append(arm(name, server, n, os.path.abspath(o.binary)))
                    except Exception as e:
                        print("FAILED", name, server, n, repr(e)[:200], flush=True)
    if o.json:
        json.dump(rows, open(o.json, "w"), indent=1)
    keys = ["mb", "own_mb", "procs", "start_ms", "late_ms", "p50_us", "p99_us", "load_p50_us", "load_p99_us"]
    print(f"{'server':11}{'n':>3} {'arm':11}" + "".join(f"{k:>12}" for k in keys))
    for server in o.servers.split(","):
        for n in map(int, o.sessions.split(",")):
            for name in arms:
                g = [x for x in rows if (x["server"], x["n"], x["arm"]) == (server, n, name)]
                if g:
                    print(f"{server:11}{n:3} {name:11}" + "".join(f"{st.median(x[k] for x in g):12.1f}" for k in keys))
