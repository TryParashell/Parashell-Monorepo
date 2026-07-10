import sys

from camoufox.sync_api import Camoufox
from lxml import html as lxml_html


STEALTH = dict(headless=True, humanize=True, os="windows", block_images=True)


def text_of(node):
    if node is None:
        return ""
    return " ".join(node.text_content().split())


def dump_search(page_html):
    tree = lxml_html.fromstring(page_html)
    results = tree.cssselect("div.search.post")
    print("SEARCH RESULT COUNT:", len(results))
    for block in results[:3]:
        title_a = block.cssselect("div.postbody h3 a")
        content = block.cssselect("div.postbody div.content")
        topic_a = None
        forum_a = None
        author_a = block.cssselect("dl.postprofile dt.author a.username")
        replies = None
        views = None
        for dd in block.cssselect("dl.postprofile dd"):
            label = text_of(dd)
            if label.startswith("Topic:"):
                topic_a = dd.cssselect("a")
            elif label.startswith("Forum:"):
                forum_a = dd.cssselect("a")
            elif label.startswith("Replies:"):
                replies = label
            elif label.startswith("Views:"):
                views = label
        print("---")
        print("title:", text_of(title_a[0]) if title_a else None)
        print("href:", title_a[0].get("href") if title_a else None)
        print("topic_href:", topic_a[0].get("href") if topic_a else None)
        print("forum:", text_of(forum_a[0]) if forum_a else None)
        print("author:", text_of(author_a[0]) if author_a else None)
        print("replies:", replies, "views:", views)
        print("summary:", (text_of(content[0])[:120]) if content else None)
    page = tree.cssselect("div.pagination")
    print("PAGINATION PRESENT:", bool(page))
    if page:
        print("pagination text:", text_of(page[0])[:80])
        nexts = tree.cssselect("div.pagination li.arrow.next a, li.arrow.next a")
        print("next href:", nexts[0].get("href") if nexts else None)


def dump_topic(page_html):
    tree = lxml_html.fromstring(page_html)
    posts = tree.cssselect("div.post.has-profile")
    print("TOPIC POST COUNT:", len(posts))
    for post in posts[:3]:
        pid = post.get("id")
        author = post.cssselect("dl.postprofile a.username")
        title = post.cssselect("div.postbody h3 a")
        time_el = post.cssselect("p.author time")
        content = post.cssselect("div.postbody div.content")
        print("---")
        print("pid:", pid)
        print("author:", text_of(author[0]) if author else None)
        print("title:", text_of(title[0]) if title else None)
        print("time:", (time_el[0].get("datetime") if time_el else None))
        print("content:", (text_of(content[0])[:120]) if content else None)
    page = tree.cssselect("div.pagination")
    print("TOPIC PAGINATION:", text_of(page[0])[:80] if page else None)
    nexts = tree.cssselect("li.arrow.next a")
    print("topic next href:", nexts[0].get("href") if nexts else None)


def main():
    search_url = "https://forum.freecad.org/search.php?keywords=brep,failed,operation"
    topic_url = "https://forum.freecad.org/viewtopic.php?t=105933"
    with Camoufox(**STEALTH) as browser:
        page = browser.new_page()
        print("== SEARCH ==", search_url)
        page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2500)
        dump_search(page.content())
        print()
        print("== TOPIC ==", topic_url)
        page.goto(topic_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2500)
        dump_topic(page.content())


if __name__ == "__main__":
    sys.exit(main())
