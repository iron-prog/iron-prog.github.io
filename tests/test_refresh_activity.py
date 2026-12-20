"""Offline tests for the public snapshot generator."""
import datetime as dt
import unittest

from scripts.refresh_activity import build_snapshot, format_pr, format_repos, search


class ActivityTests(unittest.TestCase):
    def test_snapshot_and_public_queries(self):
        queries = []
        pr = {"title": "Improve parser", "html_url": "https://github.com/example/project/pull/12",
              "updated_at": "2026-12-15T12:01:00Z"}
        repo = {"name": "example", "html_url": "https://github.com/iron-prog/example",
                "language": "Python", "pushed_at": "2026-12-15T12:01:00Z",
                "private": False, "fork": False, "archived": False}
        def fetch(path, params):
            if path == "/search/issues":
                queries.append(params["q"])
                return {"total_count": len(queries), "items": [pr], "incomplete_results": False}
            self.assertEqual(path, "/users/iron-prog/repos")
            return [repo]
        result = build_snapshot(fetch, lambda: dt.datetime(2026, 12, 20, tzinfo=dt.timezone.utc))
        self.assertEqual(result["counts"], {"authored": 1, "merged": 2, "reviewed": 3})
        self.assertEqual(result["merged"][0]["repository"], "example/project")
        self.assertEqual(result["repositories"][0]["title"], "example")
        self.assertTrue(all("is:public" in q and "-user:iron-prog" in q for q in queries))
        self.assertIn("is:merged", queries[1])
        self.assertIn("reviewed-by:iron-prog", queries[2])
        self.assertIn("-author:iron-prog", queries[2])

    def test_reject_incomplete_search(self):
        with self.assertRaises(ValueError):
            search("test", lambda *_: {"incomplete_results": True, "total_count": 100, "items": []})

    def test_reject_untrusted_and_owned_pr_urls(self):
        for url in ("https://example.org/pull/1", "https://github.com/iron-prog/test/pull/1"):
            with self.assertRaises(ValueError):
                format_pr({"title": "Test", "html_url": url, "updated_at": "2026-12-20"})

    def test_repository_filter(self):
        def repo(name, **flags):
            return {"name": name, "html_url": f"https://github.com/iron-prog/{name}", "pushed_at": "2026-12-20", **flags}
        res = format_repos([repo("secret", private=True), repo("fork", fork=True),
                            repo("archived", archived=True), repo("iron-prog"),
                            repo("iron-prog.github.io"), repo("public")])
        self.assertEqual([r["title"] for r in res], ["public"])


if __name__ == "__main__":
    unittest.main()
