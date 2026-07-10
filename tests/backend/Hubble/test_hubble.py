from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

HUBBLE_DIR = Path(__file__).resolve().parents[3] / "backend" / "Hubble"
sys.path.insert(0, str(HUBBLE_DIR))

import core  # noqa: E402
import docs as docs_module  # noqa: E402
import forum as forum_module  # noqa: E402
import wiki as wiki_module  # noqa: E402
import main  # noqa: E402


WIKI_SEARCH_HTML = """
<div id="mw-content-text"><ul class="mw-search-results"><li class="mw-search-result mw-search-result-ns-0"><div class="mw-search-result-heading"><a href="/Manual:Traditional_modeling,_the_CSG_way" title="Manual:Traditional modeling, the CSG way">Manual:Traditional modeling, the CSG way</a></div><div class="searchresult">solid <span class="searchmatch">BREP</span> geometry, primarily handled by the Part Workbench.</div><div class="mw-search-result-data">17 KB (2,693 words) - 14:16, 9 December 2025</div></li><li class="mw-search-result mw-search-result-ns-0"><div class="mw-search-result-heading"><a href="/Part_Workbench" title="Part Workbench">Part Workbench</a></div><div class="searchresult">The Part Workbench handles <span class="searchmatch">BREP</span> operations.</div><div class="mw-search-result-data">9 KB (1,000 words) - 10:00, 1 January 2026</div></li></ul><a href="/index.php?title=Special:Search&amp;limit=20&amp;offset=20&amp;search=brep+failed" rel="next" title="Next 20 results" class="mw-nextlink">next 20</a></div>
"""

WIKI_ARTICLE_HTML = """
<h1 id="firstHeading" class="firstHeading">Manual:Traditional modeling, the CSG way</h1>
<div id="mw-content-text"><div class="mw-parser-output"><div class="mw-pt-languages noprint navigation-not-searchable"><ul class="mw-pt-languages-list"><li><a href="/x/de">Deutsch</a></li></ul></div><div id="toc" class="manualtoc"><ul><li><a href="/Manual:Introduction">Introduction</a></li></ul></div><div class="docnav"><a href="/Manual:All_workbenches_at_a_glance">All workbenches</a></div><p>CSG stands for Constructive Solid Geometry and describes the fundamental way to work with solid 3D geometry.</p><p>BREP defines 3D objects by specifying their spatial boundaries.</p><ul><li>Vertices: points on which the rest is built.</li><li>Edges: lines where two faces meet.</li></ul><div class="docnav"><a href="/Manual:Traditional_2D_drafting">Traditional 2D drafting</a></div></div></div>
"""


SEARCH_HTML = """
<div class="search post bg2"><div class="inner"><dl class="postprofile"><dt class="author">by <a href="./memberlist.php?mode=viewprofile&amp;u=2867" class="username">drmacro</a></dt><dd class="search-result-date">Sun Apr 27, 2025 11:20 am</dd><dd>Forum: <a href="./viewforum.php?f=8">Open Discussions</a></dd><dd>Topic: <a href="./viewtopic.php?t=96658&amp;hilit=brep%2Cfailed%2Coperation">PartDesign : Failed to make thick solid: BRep_API: command not done</a></dd><dd>Replies: <strong>2</strong></dd><dd>Views: <strong>3527</strong></dd></dl><div class="postbody"><div class="postbody-inner"><h3><a href="./viewtopic.php?p=824079&amp;hilit=brep%2Cfailed%2Coperation#p824079">Re: PartDesign : Failed to make thick solid: BRep_API: command not done</a></h3><div class="content">Not sure how much more informative the error could be.</div></div></div><ul class="searchresults"><li><a href="./viewtopic.php?p=824079#p824079" class="arrow-right"><span>Jump to post</span></a></li></ul></div></div>
<div class="search post bg1"><div class="inner"><dl class="postprofile"><dt class="author">by <a href="./memberlist.php?mode=viewprofile&amp;u=77678" class="username">IInatas</a></dt><dd class="search-result-date">Sun Apr 27, 2025 10:05 am</dd><dd>Forum: <a href="./viewforum.php?f=8">Open Discussions</a></dd><dd>Topic: <a href="./viewtopic.php?t=96658&amp;hilit=brep">PartDesign : Failed to make thick solid</a></dd><dd>Replies: <strong>2</strong></dd><dd>Views: <strong>3527</strong></dd></dl><div class="postbody"><div class="postbody-inner"><h3><a href="./viewtopic.php?p=824070&amp;hilit=brep#p824070">PartDesign : Failed to make thick solid</a></h3><div class="content">Hello, I'm encountering an issue with a simple part.</div></div></div><ul class="searchresults"><li><a href="./viewtopic.php?p=824070#p824070" class="arrow-right"><span>Jump to post</span></a></li></ul></div></div>
<div class="pagination">Search found 32 matches<ul><li class="active"><span>1</span></li><li><a class="button" href="./search.php?keywords=brep&amp;start=10">2</a></li><li class="arrow next"><a class="button" href="./search.php?keywords=brep&amp;start=10" rel="next"><span>Next</span></a></li></ul></div>
"""

TOPIC_HTML = """
<div id="p824070" class="post has-profile bg2"><div class="inner"><dl class="postprofile resized" id="profile824070"><dt class="no-profile-rank no-avatar"><a href="./memberlist.php?mode=viewprofile&amp;u=77678" class="username">IInatas</a></dt><dd class="profile-posts"><strong>Posts:</strong> <a href="#">6</a></dd></dl><div class="postbody"><div id="post_content824070"><h3 class="first"><a href="./viewtopic.php?p=824070#p824070">PartDesign : Failed to make thick solid: BRep_API: command not done</a></h3><p class="author"><span class="responsive-hide">by <strong><a href="#" class="username">IInatas</a></strong> &raquo; </span><time datetime="2025-04-27T10:05:24+00:00">Sun Apr 27, 2025 10:05 am</time></p><div class="content">Hello, I'm encountering an issue with a simple part modeled in FreeCAD.<div class="codebox"><pre><code>FeatureThickness.cpp(150): Exception on making thick solid</code></pre></div>Is there a specific setting?</div></div></div></div></div>
<div id="p824079" class="post has-profile bg1"><div class="inner"><dl class="postprofile resized" id="profile824079"><dt class="has-profile-rank no-avatar"><a href="./memberlist.php?mode=viewprofile&amp;u=2867" class="username">drmacro</a></dt><dd class="profile-rank">FreeCAD Guru</dd></dl><div class="postbody"><div id="post_content824079"><h3><a href="./viewtopic.php?p=824079#p824079">Re: PartDesign : Failed to make thick solid</a></h3><p class="author"><span class="responsive-hide">by <strong><a href="#" class="username">drmacro</a></strong> &raquo; </span><time datetime="2025-04-27T11:20:28+00:00">Sun Apr 27, 2025 11:20 am</time></p><div class="content">The Thickness tool is not very robust.</div><div id="sig824079" class="signature">Star Trek II signature text</div></div></div></div></div>
<div class="pagination">28 posts<ul><li class="active"><span>1</span></li><li><a class="button" href="./viewtopic.php?t=105933&amp;start=10">2</a></li><li class="arrow next"><a class="button" href="./viewtopic.php?t=105933&amp;start=10" rel="next"><span>Next</span></a></li></ul></div>
"""

DOCS_INDEX = """
# Parashell Documentation

## Agent Reference

- [Operating Model](https://parashell.cloud/docs/agent/operating-model): How the agent drives FreeCAD.
- [Schemas](https://parashell.cloud/docs/agent/schemas): Object schemas and property maps.
- [Python Quirks](https://parashell.cloud/docs/agent/python-quirks): FreeCAD Python gotchas and BRep failures.
"""


def test_parse_forum_search_extracts_results_and_total():
    items, total = core.parse_forum_search(SEARCH_HTML)
    assert total == 32
    assert len(items) == 2
    first = items[0]
    assert first.id == "topic:96658"
    assert first.title.startswith("Re: PartDesign")
    assert "informative" in first.summary
    assert (
        first.url
        == "https://forum.freecad.org/viewtopic.php?p=824079&hilit=brep%2Cfailed%2Coperation#p824079"
    )
    assert first.metadata["forum"] == "Open Discussions"
    assert first.metadata["author"] == "drmacro"
    assert first.metadata["replies"] == "2"
    assert first.metadata["views"] == "3527"
    assert first.metadata["post_id"] == "824079"
    assert first.metadata["topic_id"] == "96658"


def test_parse_forum_topic_extracts_posts_and_pagination():
    title, posts, total_posts, has_next = core.parse_forum_topic(TOPIC_HTML)
    assert total_posts == 28
    assert has_next is True
    assert title.startswith("PartDesign")
    assert len(posts) == 2
    assert posts[0]["post_id"] == "824070"
    assert posts[0]["author"] == "IInatas"
    assert posts[0]["posted_at"] == "2025-04-27T10:05:24+00:00"
    assert "FeatureThickness.cpp(150)" in posts[0]["content"]
    assert "Star Trek" not in posts[1]["content"]


def test_render_forum_posts_includes_author_and_time():
    _, posts, _, _ = core.parse_forum_topic(TOPIC_HTML)
    rendered = core.render_forum_posts(posts)
    assert "### IInatas — 2025-04-27T10:05:24+00:00" in rendered
    assert "The Thickness tool is not very robust." in rendered


@pytest.mark.parametrize(
    "article,expected",
    [
        ("topic:96658", ("topic", "96658")),
        ("post:824079", ("post", "824079")),
        ("t=96658", ("topic", "96658")),
        ("p=824079", ("post", "824079")),
        ("96658", ("topic", "96658")),
        (
            "https://forum.freecad.org/viewtopic.php?t=105933&start=10",
            ("topic", "105933"),
        ),
        ("./viewtopic.php?p=824079#p824079", ("post", "824079")),
    ],
)
def test_normalize_forum_article(article, expected):
    assert core.normalize_forum_article(article) == expected


def test_normalize_forum_article_rejects_garbage():
    with pytest.raises(core.HubbleError):
        core.normalize_forum_article("not-an-id")


def test_parse_wiki_search():
    items, total, has_next = core.parse_wiki_search(WIKI_SEARCH_HTML)
    assert has_next is True
    assert len(items) == 2
    first = items[0]
    assert first.id == "Manual:Traditional_modeling,_the_CSG_way"
    assert first.title == "Manual:Traditional modeling, the CSG way"
    assert "BREP" in first.summary
    assert (
        first.url == "https://wiki.freecad.org/Manual:Traditional_modeling,_the_CSG_way"
    )
    assert "17 KB" in first.metadata["info"]


def test_parse_wiki_article_strips_nav_and_toc():
    title, text = core.parse_wiki_article(WIKI_ARTICLE_HTML)
    assert title == "Manual:Traditional modeling, the CSG way"
    assert "CSG stands for Constructive Solid Geometry" in text
    assert "- Vertices: points on which the rest is built." in text
    assert "Deutsch" not in text
    assert "Traditional 2D drafting" not in text
    assert "Introduction" not in text


def test_wiki_search_url_and_article_url():
    assert core.wiki_search_url(["brep", "failed"], 0).endswith(
        "search=brep+failed&limit=20"
    )
    assert "offset=20" in core.wiki_search_url(["brep"], 20)
    assert (
        core.wiki_article_url("Manual:Introduction")
        == "https://wiki.freecad.org/Manual:Introduction"
    )


def test_truncate_marker_reports_full_length():
    text = "z" * 20000
    body, truncated, limit, full = core.truncate_text(text, False)
    assert truncated is True
    assert "20000 total characters" in body
    assert "char_limit_overide=true" in body


def test_truncate_default_and_override():
    text = "x" * 20000
    body, truncated, limit, full = core.truncate_text(text, False)
    assert truncated is True
    assert limit == core.TRUNCATE_DEFAULT
    assert full == 20000
    assert body.startswith("x" * 100)
    assert "char_limit_overide=true" in body

    body2, truncated2, limit2, full2 = core.truncate_text(text, True)
    assert truncated2 is False
    assert limit2 == core.TRUNCATE_MAX
    assert body2 == text


def test_truncate_override_caps_at_200k():
    text = "y" * 250000
    body, truncated, limit, full = core.truncate_text(text, True)
    assert truncated is True
    assert limit == core.TRUNCATE_MAX
    assert full == 250000
    assert len(body) > core.TRUNCATE_MAX


def test_parse_docs_index_and_rank():
    summaries = core.parse_docs_index(DOCS_INDEX)
    assert len(summaries) == 3
    ranked = core.rank_summaries(summaries, ["brep"], 5)
    assert ranked[0].title == "Python Quirks"


def test_docs_base_is_required(monkeypatch):
    monkeypatch.delenv("HUBBLE_PARASHELL_DOCS_BASE", raising=False)
    with pytest.raises(core.HubbleError):
        docs_module.docs_base()
    monkeypatch.setenv("HUBBLE_PARASHELL_DOCS_BASE", "https://docs.parashell.cloud/")
    assert docs_module.docs_base() == "https://docs.parashell.cloud"


def test_docs_markdown_url_builds_md_suffix():
    assert (
        core.docs_markdown_url(
            "https://parashell.cloud/docs/agent/schemas", "https://parashell.cloud/docs"
        )
        == "https://parashell.cloud/docs/agent/schemas.md"
    )
    assert (
        core.docs_markdown_url("agent/schemas", "https://parashell.cloud/docs")
        == "https://parashell.cloud/docs/agent/schemas.md"
    )


def test_gather_request_source_validation():
    good = core.GatherContextRequest(
        source="freecad-forum, parashell-docs", keywords="brep"
    )
    assert good.parsed_sources() == [
        core.Source.freecad_forum,
        core.Source.parashell_docs,
    ]

    with pytest.raises(core.HubbleError):
        core.GatherContextRequest(source="nope", keywords="brep").parsed_sources()

    with pytest.raises(core.HubbleError):
        core.GatherContextRequest(
            source=",".join(["freecad-forum"] * 26), keywords="brep"
        ).parsed_sources()


def test_gather_request_limit_bounds():
    with pytest.raises(ValidationError):
        core.GatherContextRequest(source="freecad-forum", keywords="brep", limit=0)
    with pytest.raises(ValidationError):
        core.GatherContextRequest(source="freecad-forum", keywords="brep", limit=101)


def test_gather_request_keywords_required():
    with pytest.raises(ValidationError):
        core.GatherContextRequest(source="freecad-forum", keywords="")


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(
        main,
        "_hostcontrol_document",
        lambda: {
            "schema": 1,
            "services": {"wos": {"extra_data": {"client_id": "client_test"}}},
        },
    )
    monkeypatch.setattr(
        main, "_verify_workos_token", lambda request, settings: {"sub": "user_1"}
    )
    with TestClient(main.app) as test_client:
        yield test_client


def test_gather_context_requires_auth():
    with TestClient(main.app) as anon:
        response = anon.post(
            "/gather-context",
            json={"source": "freecad-forum", "keywords": "brep"},
        )
    assert response.status_code == 401


def test_gather_context_combines_sources(client, monkeypatch):
    def fake_search(keywords, limit):
        item = core.ArticleSummary(
            id="topic:1",
            title="BRep failure",
            summary="fix",
            url="https://forum.freecad.org/viewtopic.php?t=1",
        )
        return [item], 5, 1

    monkeypatch.setattr(forum_module, "search_forum", fake_search)
    monkeypatch.setattr(
        docs_module,
        "search_docs",
        lambda keywords, limit: [
            core.ArticleSummary(
                id="d1",
                title="Docs",
                summary="s",
                url="https://parashell.cloud/docs/d1",
            )
        ],
    )

    monkeypatch.setattr(
        wiki_module,
        "search_wiki",
        lambda keywords, limit: (
            [
                core.ArticleSummary(
                    id="Manual:Intro",
                    title="Manual:Intro",
                    summary="wiki hit",
                    url="https://wiki.freecad.org/Manual:Intro",
                )
            ],
            42,
            1,
        ),
    )

    response = client.post(
        "/gather-context",
        json={
            "source": "freecad-forum, parashell-docs, existing-freecad-docs",
            "keywords": "brep,failed",
            "limit": 10,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["keywords"] == ["brep", "failed"]
    by_source = {entry["source"]: entry for entry in body["results"]}
    assert by_source["freecad-forum"]["available"] is True
    assert by_source["freecad-forum"]["total_found"] == 5
    assert by_source["parashell-docs"]["returned"] == 1
    assert by_source["existing-freecad-docs"]["available"] is True
    assert by_source["existing-freecad-docs"]["total_found"] == 42


def test_gather_context_source_failure_returns_error_status(client, monkeypatch):
    def boom(keywords, limit):
        raise core.HubbleError(502, "couldn't reach the FreeCAD forum")

    monkeypatch.setattr(forum_module, "search_forum", boom)

    response = client.post(
        "/gather-context",
        json={"source": "freecad-forum", "keywords": "brep", "limit": 5},
    )
    assert response.status_code == 502
    assert "stealth" not in response.text.lower()
    assert "camoufox" not in response.text.lower()


def test_get_article_forum(client, monkeypatch):
    def fake_fetch(kind, article_id, limit, page):
        posts = [
            {
                "post_id": "824070",
                "author": "IInatas",
                "posted_at": "2025-04-27T10:05:24+00:00",
                "title": "T",
                "content": "Hello world",
            }
        ]
        return (
            "Topic Title",
            posts,
            28,
            True,
            "https://forum.freecad.org/viewtopic.php?t=96658",
        )

    monkeypatch.setattr(forum_module, "fetch_topic", fake_fetch)

    response = client.post(
        "/get-article",
        json={"source": "freecad-forum", "article": "96658", "page": 1, "limit": 5},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["article"] == "topic:96658"
    assert body["title"] == "Topic Title"
    assert "Hello world" in body["content"]
    assert body["pagination"]["total_posts"] == 28
    assert body["pagination"]["has_next"] is True
    assert body["pagination"]["next_page"] == 2


def test_get_article_docs_truncation(client, monkeypatch):
    monkeypatch.setattr(
        docs_module,
        "fetch_doc",
        lambda article: (
            "Schemas",
            "https://parashell.cloud/docs/agent/schemas.md",
            "z" * 20000,
        ),
    )
    response = client.post(
        "/get-article",
        json={"source": "parashell-docs", "article": "agent/schemas"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["truncated"] is True
    assert body["char_limit"] == core.TRUNCATE_DEFAULT
    assert body["full_length"] == 20000


def test_get_article_existing_freecad_docs(client, monkeypatch):
    monkeypatch.setattr(
        wiki_module,
        "fetch_article",
        lambda article: (
            "Manual:Intro",
            "https://wiki.freecad.org/Manual:Intro",
            "w" * 12000,
        ),
    )
    response = client.post(
        "/get-article",
        json={"source": "existing-freecad-docs", "article": "Manual:Intro"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert body["title"] == "Manual:Intro"
    assert body["truncated"] is True
    assert body["full_length"] == 12000
