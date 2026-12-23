import collections
import contextlib
import http.server
import io
import re
import threading
from unittest import mock

from helpers import RepositoryTest

PAGES = {
    "/ok": "<title>Fine</title>",
    "/gone-title": "<title>Page not found</title>",
    "/old": "<title>Deprecated: something</title>",
    "/empty": '<meta name="robots" content="noindex">',
    "/new": "<title>New address</title>",
    "/raw/file.txt": "text",
}


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.requests.append((self.path, self.headers["User-Agent"]))
        seen = sum(path == self.path for path, _ in self.server.requests)
        if self.path == "/moved":
            status, headers = 301, {"Location": "/new"}
        elif match := re.fullmatch(r"/(\d{3})(-once)?", self.path):
            status = 200 if match[2] and seen > 1 else int(match[1])
            headers = {"Retry-After": "7"}
        else:
            status, headers = (200 if self.path in PAGES else 404), {}
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(PAGES.get(self.path, "<title>Page</title>").encode())

    def log_message(self, *args):
        pass


class SourcesTest(RepositoryTest):
    def setUp(self):
        super().setUp()
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.requests = []
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.site = f"http://127.0.0.1:{self.server.server_port}"

    def check(self, *paths, settings="", links=""):
        """Check the paths on the test site. Returns (exit code, {path: verdict}, {path: requests}, waits)."""
        self.write("guidelines.toml", settings)
        self.write("lychee.toml", links)
        self.write("sources.csv", "score,title,url,verified\n"
                   + "".join(f"5,T,{self.site}{path},2026-01-01\n" for path in paths))
        self.server.requests.clear()
        script = self.load("verify_sources")
        with mock.patch.object(script.time, "sleep") as sleep, contextlib.redirect_stdout(io.StringIO()) as output:
            code = script.check_links(verbose=False)
        self.output = output.getvalue()
        verdicts = {url.removeprefix(self.site): verdict.lower()
                    for verdict, url in re.findall(r"^([A-Z]+) +(\S+)", self.output, re.MULTILINE)}
        requests = collections.Counter(path for path, _ in self.server.requests)
        return code, verdicts, requests, [call.args[0] for call in sleep.call_args_list]

    def test_verdicts(self):
        code, verdicts, _, _ = self.check("/ok", "/missing", "/gone-title", "/old", "/empty", "/moved", "/403")
        self.assertEqual(code, 1)
        self.assertEqual(verdicts, {"/missing": "broken", "/gone-title": "retired", "/empty": "retired",
                                    "/old": "suspect", "/moved": "moved", "/403": "blocked"})

    def test_moved_blocked_and_suspect_sources_do_not_fail(self):
        self.assertEqual(self.check("/ok", "/moved", "/403", "/old")[0], 0)

    def test_outages_are_retried_and_other_server_errors_fail(self):
        code, verdicts, requests, waits = self.check("/503", "/502-once", "/408")
        self.assertEqual((code, verdicts), (1, {"/503": "unreachable", "/408": "broken"}))
        self.assertEqual(requests, {"/503": 3, "/502-once": 2, "/408": 1})
        self.assertEqual(sorted(waits), [5, 5, 10, 15])

    def test_outage_statuses_do_not_fail(self):
        code, verdicts, requests, _ = self.check(
            "/503", "/408", settings="[sources]\noutage_statuses = [408, 503]\nretry_statuses = [408, 503]\n")
        self.assertEqual((code, verdicts), (0, {"/503": "unreachable", "/408": "unreachable"}))
        self.assertEqual(requests, {"/503": 3, "/408": 3})

    def test_rate_limits_are_waited_out_only_when_asked(self):
        code, verdicts, requests, waits = self.check("/429-once")
        self.assertEqual((code, verdicts, requests, waits), (0, {"/429-once": "blocked"}, {"/429-once": 1}, []))
        code, verdicts, requests, waits = self.check("/429-once", settings="[sources]\nwait_when_rate_limited = true\n")
        self.assertEqual((code, verdicts, requests, waits), (0, {}, {"/429-once": 2}, [7]))

    def test_excluded_sources_are_skipped_unless_still_checked(self):
        links = f"exclude = ['^{re.escape(self.site)}/']\n"
        self.assertEqual(self.check("/missing", links=links)[:3], (0, {}, {}))
        self.assertIn("(1 excluded by lychee.toml)", self.output)
        settings = f'[sources]\nstill_checked = ["{self.site}/"]\n'
        self.assertEqual(self.check("/missing", settings=settings, links=links)[:2], (1, {"/missing": "broken"}))

    def test_client_names_come_from_the_link_settings(self):
        self.check("/ok", links='user_agent = "everywhere"\n')
        self.assertEqual(self.server.requests, [("/ok", "everywhere")])
        host = self.site.removeprefix("http://")
        self.check("/ok", links=f'user_agent = "everywhere"\n[hosts."{host}"]\nheaders = {{ "User-Agent" = "here" }}\n')
        self.assertEqual(self.server.requests, [("/ok", "here")])

    def test_remapped_addresses_are_requested_instead(self):
        links = f"remap = ['^{self.site}/blob/(.+)$ {self.site}/raw/$1']\n"
        self.assertEqual(self.check("/blob/file.txt", links=links)[:3], (0, {}, {"/raw/file.txt": 1}))

    def test_slow_hosts_get_a_pause(self):
        settings = '[sources.slow_hosts]\n"HOST" = { requests = 1, pause = 1.5 }\n'.replace("HOST", self.site.removeprefix("http://"))
        self.assertEqual(self.check("/ok", "/new", settings=settings)[3], [1.5, 1.5])

    def test_stale_sources(self):
        self.write("sources.csv", "score,title,url,verified\n5,Old,https://example.com/old,2001-01-01\n5,New,https://example.com/new,2999-01-01\n")
        code, output = self.run_script("verify_sources.py", "--stale")
        self.assertEqual(code, 0)
        self.assertEqual(output, "2001-01-01  Old  https://example.com/old\n\n1 of 2 sources were last verified more than 365 days ago.\n")
        self.assertEqual(self.run_script("verify_sources.py", "--stale", "--strict")[0], 1)
