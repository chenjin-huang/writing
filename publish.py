#!/usr/bin/env python3
"""Publish articles in articles/<slug>/ to dev.to and Hashnode, and prepare a Medium copy.

Each article folder holds:
  article.md   the body in plain Markdown (no front matter, no title line)
  meta.yaml    title, tags, canonical URL and the id of each platform copy
  media/       images, referenced in article.md as media/<file>

Relative media/ links are rewritten to public raw GitHub URLs (MEDIA_BASE_URL),
so this repo must be public for images to show.

Commands:
  python publish.py status                      list articles and where each is published
  python publish.py devto-list                  your dev.to posts and their ids
  python publish.py build <slug>                write out/<slug>/{devto,hashnode,medium}.md to check
  python publish.py push <slug> [devto|hashnode] [--dry-run]
"""
import os, re, sys, pathlib, requests, yaml

ROOT = pathlib.Path(__file__).resolve().parent
ARTICLES, OUT = ROOT / "articles", ROOT / "out"


def load_env():
    f = ROOT / ".env"
    if f.exists():
        for line in f.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def need(name):
    v = os.environ.get(name)
    if not v:
        sys.exit(f"Missing {name}: put it in .env (see .env.example)")
    return v


def load(slug):
    d = ARTICLES / slug
    if not d.is_dir():
        sys.exit(f"No article folder: {d}")
    return d, yaml.safe_load((d / "meta.yaml").read_text()), (d / "article.md").read_text()


def save_meta(d, meta):
    (d / "meta.yaml").write_text(yaml.safe_dump(meta, sort_keys=False, allow_unicode=True))


def render(slug, meta, body):
    base = need("MEDIA_BASE_URL").rstrip("/")
    body = re.sub(r"\]\((?:\./)?media/", f"]({base}/{slug}/media/", body).rstrip() + "\n"
    canon = meta.get("canonical_url")
    if canon:
        body += f"\n---\n\n*Originally published on [{meta.get('canonical_name', 'my blog')}]({canon}).*\n"
    return body


# ---------- dev.to ----------
DEVTO = "https://dev.to/api"


def devto_h():
    return {"api-key": need("DEVTO_API_KEY"), "Accept": "application/vnd.forem.api-v1+json"}


def devto_list():
    r = requests.get(f"{DEVTO}/articles/me/all", headers=devto_h(), timeout=30)
    r.raise_for_status()
    for a in r.json():
        print(f'{a["id"]:>10}  {"live " if a["published"] else "draft"}  {a["title"]}')


def push_devto(meta, body, dry):
    p = meta.setdefault("platforms", {}).setdefault("devto", {})
    art = {"title": meta["title"], "body_markdown": body, "published": bool(meta.get("publish")),
           "tags": meta.get("tags", [])[:4], "description": meta.get("description", "")}
    if meta.get("canonical_url"):
        art["canonical_url"] = meta["canonical_url"]
    action = f"update {p['id']}" if p.get("id") else "create"
    if dry:
        return print(f"[dry-run] dev.to {action}: {meta['title']}")
    if p.get("id"):
        r = requests.put(f"{DEVTO}/articles/{p['id']}", headers=devto_h(), json={"article": art}, timeout=30)
    else:
        r = requests.post(f"{DEVTO}/articles", headers=devto_h(), json={"article": art}, timeout=30)
    if not r.ok:
        sys.exit(f"dev.to {r.status_code}: {r.text}")
    a = r.json()
    p.update(id=a["id"], url=a.get("url"))
    print(f"dev.to {action}: {a.get('url')}  (canonical: {a.get('canonical_url')})")


# ---------- Hashnode ----------
def gql(query, variables):
    r = requests.post("https://gql.hashnode.com", headers={"Authorization": need("HASHNODE_TOKEN")},
                      json={"query": query, "variables": variables}, timeout=30)
    r.raise_for_status()
    data = r.json()
    if data.get("errors"):
        sys.exit(f"Hashnode: {data['errors']}")
    return data["data"]


def push_hashnode(meta, body, dry):
    p = meta.setdefault("platforms", {}).setdefault("hashnode", {})
    if not meta.get("publish") and not p.get("id"):
        return print("Hashnode: skipped (publish: false)")
    tags = [{"slug": re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-"), "name": t}
            for t in meta.get("hashnode_tags") or meta.get("tags", [])][:5]
    inp = {"title": meta["title"], "contentMarkdown": body, "tags": tags}
    if meta.get("canonical_url"):
        inp["originalArticleURL"] = meta["canonical_url"]
    action = f"update {p['id']}" if p.get("id") else "publish"
    if dry:
        return print(f"[dry-run] Hashnode {action}: {meta['title']}")
    if p.get("id"):
        inp["id"] = p["id"]
        d = gql("mutation($i: UpdatePostInput!){ updatePost(input:$i){ post{ id url } } }", {"i": inp})
        post = d["updatePost"]["post"]
    else:
        inp["publicationId"] = need("HASHNODE_PUBLICATION_ID")
        d = gql("mutation($i: PublishPostInput!){ publishPost(input:$i){ post{ id url } } }", {"i": inp})
        post = d["publishPost"]["post"]
    p.update(id=post["id"], url=post["url"])
    print(f"Hashnode {action}: {post['url']}")


def hashnode_pubs():
    d = gql("{ me { publications(first:10){ edges{ node{ id title url } } } } }", {})
    for e in d["me"]["publications"]["edges"]:
        n = e["node"]
        print(n["id"], n["title"], n["url"])


# ---------- commands ----------
def status():
    for d in sorted(p for p in ARTICLES.iterdir() if p.is_dir()):
        meta = yaml.safe_load((d / "meta.yaml").read_text())
        print(f"\n{d.name}\n  {meta['title']}")
        for name, p in (meta.get("platforms") or {}).items():
            print(f"  {name:<9}{(p or {}).get('url') or '-'}")


def build(slug):
    d, meta, body = load(slug)
    out = OUT / slug
    out.mkdir(parents=True, exist_ok=True)
    rendered = render(slug, meta, body)
    for name in ("devto", "hashnode", "medium"):
        (out / f"{name}.md").write_text(f"# {meta['title']}\n\n{rendered}" if name == "medium" else rendered)
    print(f"Wrote {out}/devto.md, hashnode.md, medium.md (Medium has no API: paste medium.md by hand)")


def push(slug, *rest):
    dry = "--dry-run" in rest
    only = [r for r in rest if r != "--dry-run"]
    d, meta, body = load(slug)
    body = render(slug, meta, body)
    for name, fn in (("devto", push_devto), ("hashnode", push_hashnode)):
        if not only or name in only:
            fn(meta, body, dry)
    if not dry:
        save_meta(d, meta)


if __name__ == "__main__":
    load_env()
    cmds = {"status": status, "devto-list": devto_list, "hashnode-pubs": hashnode_pubs,
            "build": build, "push": push}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    cmds[sys.argv[1]](*sys.argv[2:])
