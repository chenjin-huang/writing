# writing

CJ Huang's articles in one place. Each article is written once in Markdown and published to
dev.to and Hashnode with one command. The canonical copy (usually Medium) is posted by hand.

## Layout

```
articles/<yyyy-mm-slug>/
  article.md    body only (title lives in meta.yaml)
  meta.yaml     title, tags, canonical URL, platform ids
  media/        images, linked as media/<file>
publish.py      the publisher
out/            generated copies for checking (git-ignored)
```

## Setup (once)

```bash
pip install requests pyyaml
cp .env.example .env          # then fill in the keys
python publish.py hashnode-pubs   # gives HASHNODE_PUBLICATION_ID
```

## New article

1. Copy an existing folder in `articles/`, rename it, edit `article.md` and `meta.yaml`.
2. Commit and push (images must be on GitHub before publishing).
3. `python publish.py build <slug>` and read `out/<slug>/` to check.
4. Post `out/<slug>/medium.md` on Medium, put its link in `canonical_url`.
5. `python publish.py push <slug> --dry-run`, then `python publish.py push <slug>`.

Fixing a typo later: edit `article.md`, run `push` again. It updates the same posts, because their
ids are saved in `meta.yaml`.
