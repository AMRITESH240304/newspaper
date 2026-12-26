from bs4 import BeautifulSoup

from agent import agents, models
from agent.tools import links, writer


def art(i, platform="techgig", **kw):
    return models.Article(id=i, platform=platform, title=f"T{i}", url=f"https://dev.to/a/{i}", **kw)


def item(**kw):
    return models.Item(**{"id": "a", "summary": "ok", "key_points": [], "category": "news", "topic": "ai"} | kw)


def test_article_url_strips_tokens_and_rejects_other_pages():
    assert links.article_url("devto", "https://dev.to/bob/my-post-2p00?t=SECRET#x") == "https://dev.to/bob/my-post-2p00"
    assert links.article_url("medium", "https://medium.com/@x/a-b-2b5cdf5990f2?source=e") == "https://medium.com/@x/a-b-2b5cdf5990f2"
    assert links.article_url("medium", "https://medium.com/plans?x=1") is None
    assert links.article_url("techgig", "https://evil.com/techgig.com/news/1234567") is None
    assert links.article_url("techgig", "https://techgig.com/l.php?email=me@x.com") is None


def test_resolve_never_opens_foreign_or_unsubscribe_links(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("opened a link")
    monkeypatch.setattr(links.httpx.Client, "stream", boom)
    assert links.resolve("techgig", "https://eviltechgig.com/l.php") is None
    assert links.resolve("techgig", "http://techgig.com/l.php") is None
    assert links.resolve("techgig", "https://techgig.com/l.php?url=https://x/unsubscribe.php") is None


def test_snippet_does_not_borrow_from_neighbours():
    soup = BeautifulSoup(
        "<div><p><a href=1>one two three four five</a></p>"
        "<p><a href=2>six seven eight nine ten</a> neighbour teaser that is long enough to match</p></div>",
        "html.parser")
    assert links.snippet_near(soup.a, "one two three four five") == ""


def test_invented_numbers_are_dropped():
    out = agents.check_summary(item(summary="Up 1,800 MW", key_points=["grew 5x", "since 2020"]), "1800 MW since 2020")
    assert out.key_points == ["since 2020"]
    assert agents.check_summary(item(summary="Up 99%"), "no figures") is None


def test_layout_survives_bad_editor_output():
    arts = [art("a"), art("b"), art("c")]
    assert [a.id for a in agents.apply_layout(arts, None)[0]] == ["a", "b", "c"]
    layout = models.Layout(ranked_ids=["c", "zzz", "c"], duplicates=[
        models.Duplicate(duplicate_id="b", kept_id="a"), models.Duplicate(duplicate_id="a", kept_id="b")], figures=[])
    stories, also = agents.apply_layout(arts, layout)
    assert [a.id for a in stories] == ["c", "a"] and also["a"][0].id == "b"


def test_figures_must_come_from_their_story():
    stories = [art("a", summary=item(summary="Capacity hit 1,800 MW"))]
    fig = lambda v, s="a": models.Figure(value=v, label="capacity", story_id=s)
    layout = models.Layout(ranked_ids=[], duplicates=[], figures=[fig("1,800 MW"), fig("99%"), fig("1,800 MW", "zz"), fig("huge")])
    assert agents.check_figures(layout, stories) == [fig("1,800 MW")]


def test_second_run_adds_to_the_day_without_repeats():
    build = lambda *ids: writer.build_edition([art(i, summary=item()) for i in ids], {}, [], [])
    merged = writer.merge(build("a", "b"), build("b", "c"))
    assert [s.id for s in merged.stories] == ["a", "b", "c"]


def test_image_skips_tracking_pixels_and_icons():
    cdn = "https://substackcdn.com/"
    soup = BeautifulSoup(
        f'<img width=1 height=1 src="{cdn}p.gif"><img width=18 height=18 src="{cdn}i.png">'
        f'<img width=600 height=400 src="https://tracker.example/x.png"><img width=600 height=400 src="{cdn}ok.png">',
        "html.parser")
    assert links.image_in(soup) == cdn + "ok.png"
