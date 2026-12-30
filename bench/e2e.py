"""End-to-end tests of the built binary: python3 bench/e2e.py build/sharedvein"""
import json, os, queue, random, shutil, subprocess, sys, tempfile, threading, time

BIN = os.path.abspath(sys.argv[1])
FAKE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fake_server.py")
HOME = tempfile.mkdtemp(prefix="sv", dir="/tmp")


class Client:
    def __init__(self, linger="1", env=None, cwd=None, options=()):
        e = dict(os.environ, SHAREDVEIN_HOME=HOME, **(env or {}))
        self.p = subprocess.Popen([BIN, "--linger", linger, *options, "--", sys.executable, FAKE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=e, cwd=cwd)
        self.n, self.answers, self.notes = 0, {}, queue.Queue()
        self.cv = threading.Condition()
        threading.Thread(target=self.read, daemon=True).start()

    def read(self):
        for line in self.p.stdout:
            m = json.loads(line)
            with self.cv:
                if "id" in m and "method" not in m:
                    assert m["id"] not in self.answers, "answered twice"
                    self.answers[m["id"]] = m
                    self.cv.notify_all()
                else:
                    self.notes.put(m)

    def send(self, m):
        self.p.stdin.write(json.dumps(m).encode() + b"\n")
        self.p.stdin.flush()

    def ask(self, method, params=None):
        self.n += 1
        self.send({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params or {}})
        return self.n

    def wait(self, i, seconds=10):
        with self.cv:
            assert self.cv.wait_for(lambda: i in self.answers, seconds), f"no answer to {i}"
            return self.answers.pop(i)

    def tool(self, name, token=None, **a):
        p = {"name": name, "arguments": a}
        if token is not None:
            p["_meta"] = {"progressToken": token}
        return self.ask("tools/call", p)

    def text(self, name, **a):
        return self.wait(self.tool(name, **a))["result"]["content"][0]["text"]

    def hello(self):
        r = self.wait(self.ask("initialize", {"protocolVersion": "2025-06-18", "capabilities": {"sampling": {}}, "clientInfo": {"name": "t", "version": "1"}}))
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        assert r["result"]["serverInfo"]["name"] == "fake", r
        return self

    def close(self):
        self.p.stdin.close()
        return self.p.wait(10)


def alive(pid):
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False


def gone_within(pid, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if not alive(pid):
            return True
        time.sleep(0.05)
    return False


def together_one_server():
    cs = [Client() for _ in range(20)]
    for c in cs: c.hello()
    assert len({c.text("pid") for c in cs}) == 1
    for c in cs: assert c.close() == 0


def answers_stay_apart():
    cs = [Client().hello() for _ in range(8)]
    asked = [(c, c.tool("echo", text=f"{k}-{n}"), f"{k}-{n}") for n in range(200) for k, c in enumerate(cs)]
    for c, i, want in asked:
        assert c.wait(i)["result"]["content"][0]["text"] == want
    for c in cs: c.close()


def progress_goes_home():
    a, b = Client().hello(), Client().hello()
    i, j = a.tool("slow", token="same", text="a"), b.tool("slow", token="same", text="b")
    a.wait(i), b.wait(j)
    for c in (a, b):
        got = [c.notes.get(timeout=1) for _ in range(3)]
        assert [g["params"]["progress"] for g in got] == [0, 1, 2] and {g["params"]["progressToken"] for g in got} == {"same"}, got
        assert c.notes.empty()
    a.close(), b.close()


def news_goes_to_all():
    a, b = Client().hello(), Client().hello()
    a.text("changed")
    for c in (a, b): assert c.notes.get(timeout=2)["method"] == "notifications/tools/list_changed"
    a.close(), b.close()


def subscriptions_go_home():
    """The protocol of 2026-07-28: no initialize, and every client may call its subscription the same."""
    key = "io.modelcontextprotocol/subscriptionId"
    cs = [Client(env={"FAKE_MODE": "modern"}) for _ in range(3)]
    for c in cs:
        assert c.wait(c.ask("server/discover"))["result"]["supportedVersions"] == ["2026-07-28"]
        c.send({"jsonrpc": "2.0", "id": "listen:0", "method": "subscriptions/listen", "params": {"notifications": {"toolsListChanged": True}}})
    def hears(c, method):
        m = c.notes.get(timeout=2)
        assert m["method"] == method and m["params"]["_meta"][key] == "listen:0", m
    for c in cs: hears(c, "notifications/subscriptions/acknowledged")
    assert len({c.text("pid") for c in cs}) == 1
    cs[0].text("changed")
    for c in cs: hears(c, "notifications/tools/list_changed")
    cs[0].send({"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": "listen:0"}})
    cs[1].text("changed")
    for c in cs[1:]: hears(c, "notifications/tools/list_changed")
    for c in cs: assert c.notes.empty()
    s = time.time()
    assert cs[1].close() == 0 and time.time() - s < 1, "an open subscription keeps a session that wants to leave"
    assert len(json.loads(cs[2].text("cancelled"))) == 2
    for c in (cs[0], cs[2]): c.close()


def killed_client():
    a, b = Client().hello(), Client().hello()
    a.tool("hang")
    time.sleep(0.1)
    a.p.kill()
    time.sleep(0.2)
    assert len(json.loads(b.text("cancelled"))) == 1
    b.close()


def big_message():
    a, b = Client().hello(), Client().hello()
    big = "x" * 20_000_000
    assert a.text("echo", text=big) == big
    assert b.text("echo", text="after") == "after"
    a.close(), b.close()


def eof_waits_for_answer():
    a = Client().hello()
    i = a.tool("slow", text="late")
    assert a.close() == 0
    assert a.wait(i)["result"]["content"][0]["text"] == "late"


def server_dies(how="die"):
    a, b = Client().hello(), Client().hello()
    old = a.text("pid")
    a.tool(how)
    assert a.p.wait(10) == 1 and b.p.wait(10) == 1
    c = Client().hello()
    assert c.text("pid") != old
    c.close()


def server_dies_slowly():
    """A session that starts while the old server is still on its way out gets a new one."""
    server_dies("hang_up")


def idle_exit():
    a = Client().hello()
    pid = a.text("pid")
    a.close()
    time.sleep(0.3)
    b = Client().hello()
    assert b.text("pid") == pid, "a session within the linger time gets the same server"
    b.close()
    assert gone_within(pid, 4), "the server is still there"


def others_do_not_share():
    a, b, c = Client().hello(), Client(env={"TOKEN": "other"}).hello(), Client(cwd="/").hello()
    assert len({x.text("pid") for x in (a, b, c)}) == 3
    d, e = Client(options=("--ignore-env", "TOKEN", "--any-folder"), env={"TOKEN": "1"}).hello(), Client(options=("--ignore-env", "TOKEN", "--any-folder"), env={"TOKEN": "2"}, cwd="/").hello()
    assert d.text("pid") == e.text("pid")
    f = Client(env={"SOME_CLIENT_SESSION_ID": "1"}).hello()
    assert f.text("pid") == a.text("pid")
    many = ("--ignore-env", "HOST_*")
    g, h, i = (Client(options=many, env=v).hello() for v in ({"HOST_NAME": "1"}, {"HOST_NAME": "2", "HOST_TOKEN": "2"}, {"HOST_NAME": "1", "HOSTS": "3"}))
    assert g.text("pid") == h.text("pid") != i.text("pid"), "only names that start with HOST_ are left out"
    for x in (a, b, c, d, e, f, g, h, i): x.close()


def failures_are_explained():
    for command, words, home in (((sys.executable, FAKE), "no key was given", HOME), (("/no/such/server",), "/no/such/server", HOME), ((sys.executable, FAKE), "File name too long", f"{HOME}/.lock-{'x' * 110}")):
        e = dict(os.environ, SHAREDVEIN_HOME=home, FAKE_MODE="broken")
        pipe, held = os.pipe()  # an open stdin, as a waiting session has
        p = subprocess.run([BIN, "--", *command], stdin=pipe, capture_output=True, text=True, env=e, timeout=15)
        os.close(pipe), os.close(held)
        assert p.returncode == 1 and words in p.stderr and ".log" in p.stderr, (p.returncode, p.stderr)
        assert not [f for f in os.listdir(HOME) if f.endswith(".sock") and f[:32] in p.stderr], "a socket is left"


def stubborn_server():
    a = Client(linger="0", env={"FAKE_MODE": "stubborn"}).hello()
    pid = a.text("pid")
    a.close()
    assert gone_within(pid, 7), "a server that ignores the end of stdin and SIGTERM still runs"


def status_says_why():
    a = Client(env={"HOST_KIND": "s3cret-1"}).hello()
    b = Client(env={"HOST_KIND": "s3cret-2"}).hello()
    c = Client(env={"HOST_KIND": "s3cret-2"}).hello()
    def status(): return subprocess.run([BIN, "status"], capture_output=True, text=True, env=dict(os.environ, SHAREDVEIN_HOME=HOME)).stdout
    out = status()
    for want in (f"sessions 1, server {a.text('pid')},", f"sessions 2, server {b.text('pid')},", "fake_server.py", "these differ: HOST_KIND\n"):
        assert want in out, (want, out)
    assert "s3cret" not in out
    for x in (a, b, c): x.close()


def churn():
    """Sessions come and go around the moment the server gives up."""
    pids = set()
    def one(k, bad):
        r = random.Random(k)
        try:
            for n in range(12):
                c = Client(linger="0", env={"CHURN": "1"}).hello()
                pids.add(c.text("pid"))
                assert c.text("echo", text=f"{k}.{n}") == f"{k}.{n}"
                assert c.close() == 0
                time.sleep(r.random() * 0.03)
        except BaseException as e:
            bad.append(repr(e))
    bad = []
    ts = [threading.Thread(target=one, args=(k, bad)) for k in range(3)]
    for t in ts: t.start()
    for t in ts: t.join()
    assert not bad, bad
    assert len(pids) > 3, f"only {len(pids)} servers: this did not test the end of one"
    print(f"  {len(pids)} servers for 36 sessions")


failed = 0
only = sys.argv[2:]
for t in (together_one_server, answers_stay_apart, progress_goes_home, news_goes_to_all, subscriptions_go_home, killed_client, big_message, eof_waits_for_answer, server_dies, server_dies_slowly, idle_exit, others_do_not_share, failures_are_explained, stubborn_server, status_says_why, churn):
    if only and t.__name__ not in only: continue
    s = time.time()
    try:
        t()
        print(f"pass {t.__name__} {time.time() - s:.2f}s", flush=True)
    except BaseException as e:
        failed += 1
        print(f"FAIL {t.__name__} {type(e).__name__}: {str(e)[:300]}", flush=True)
time.sleep(1.5)
for f in os.listdir(HOME):
    if f.endswith(".log") and os.path.getsize(os.path.join(HOME, f)): print(f, open(os.path.join(HOME, f)).read()[:600])
left = [f for f in os.listdir(HOME) if not f.startswith(".lock-") and not f.endswith(".log")]
print("left behind:", left)
failed += len(left)
shutil.rmtree(HOME)
sys.exit(failed > 0)
