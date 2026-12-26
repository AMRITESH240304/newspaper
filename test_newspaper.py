from bs4 import BeautifulSoup

import newspaper as n


def art(i, platform="techgig", **kw):
    return n.Article(id=i, platform=platform, title=f"T{i}", url=f"https://dev.to/a/{i}", **kw)


def item(**kw):
    return n.Item(**{"id": "a", "summary": "ok", "key_points": [], "category": "news"} | kw)


def test_article_url_strips_tokens_and_rejects_other_pages():
    assert n.article_url("devto", "https://dev.to/bob/my-post-2p00?t=SECRET#x") == "https://dev.to/bob/my-post-2p00"
    assert n.article_url("medium", "https://medium.com/@x/a-b-2b5cdf5990f2?source=e") == "https://medium.com/@x/a-b-2b5cdf5990f2"
    assert n.article_url("medium", "https://medium.com/plans?x=1") is None
    assert n.article_url("techgig", "https://evil.com/techgig.com/news/1234567") is None
    assert n.article_url("techgig", "https://techgig.com/l.php?email=me@x.com") is None


def test_resolve_never_opens_foreign_or_unsubscribe_links(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("opened a link")
    monkeypatch.setattr(n.httpx.Client, "stream", boom)
    assert n.resolve("techgig", "https://eviltechgig.com/l.php") is None
    assert n.resolve("techgig", "http://techgig.com/l.php") is None
    assert n.resolve("techgig", "https://techgig.com/l.php?url=https://x/unsubscribe.php") is None


def test_snippet_does_not_borrow_from_neighbours():
    soup = BeautifulSoup(
        "<div><p><a href=1>one two three four five</a></p>"
        "<p><a href=2>six seven eight nine ten</a> neighbour teaser that is long enough to match</p></div>",
        "html.parser")
    assert n.snippet_near(soup.a, "one two three four five") == ""


def test_invented_numbers_are_dropped():
    out = n.check_summary(item(summary="Up 1,800 MW", key_points=["grew 5x", "since 2020"]), "1800 MW since 2020")
    assert out.key_points == ["since 2020"]
    assert n.check_summary(item(summary="Up 99%"), "no figures") is None


def test_layout_survives_bad_editor_output():
    arts = [art("a"), art("b"), art("c")]
    assert [a.id for a in n.apply_layout(arts, None)[0]] == ["a", "b", "c"]
    layout = n.Layout(ranked_ids=["c", "zzz", "c"], duplicates=[
        n.Duplicate(duplicate_id="b", kept_id="a"), n.Duplicate(duplicate_id="a", kept_id="b")])
    stories, also = n.apply_layout(arts, layout)
    assert [a.id for a in stories] == ["c", "a"] and also["a"][0].id == "b"


def test_article_text_is_inert_in_the_paper():
    bad = "```sh rm -rf /``` <script>x</script> [click](https://evil.com) ![i](http://e.co/p.png)"
    page = n.render([art("a", summary=item(summary=bad))], {}, [])
    assert "<script>" not in page and "evil.com" not in page and "\n```" not in page and "](http" not in page
