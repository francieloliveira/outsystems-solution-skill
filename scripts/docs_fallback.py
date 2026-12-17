#!/usr/bin/env python3
"""Read-only fallback search for the official OutSystems docs repositories.

This is a lexical fallback for when the OutSystems RAG MCP/index is unavailable.
It searches the official OutSystems GitHub documentation repositories with the
authenticated GitHub CLI (`gh search code`), then opens the matching Markdown
file at the returned commit to enrich the citation with heading and line.

Examples:
    python3 docs_fallback.py "outdated dependencies refresh publish" --edition 11
    python3 docs_fallback.py "server action timeout" --edition odc --limit 3 --json

Requires: Python 3.9+, `gh` on PATH, `gh auth login`, and network access.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from typing import Any, NoReturn


REPOS_BY_EDITION = {
    "11": ["OutSystems/docs-product"],
    "odc": ["OutSystems/docs-odc"],
    "all": ["OutSystems/docs-product", "OutSystems/docs-odc"],
}
SUPPORT_REPO = "OutSystems/docs-support"
REQUEST_TIMEOUT = 30
SNIPPET_RADIUS_BEFORE = 220
SNIPPET_RADIUS_AFTER = 380


def fail(message: str, code: int = 1) -> NoReturn:
    print(f"docs_fallback: {message}", file=sys.stderr)
    raise SystemExit(code)


def run_code_search(query: str, repo: str, limit: int) -> list[dict[str, Any]]:
    if shutil.which("gh") is None:
        fail(
            "GitHub CLI (`gh`) não encontrado. Use a busca web oficial como "
            "segundo fallback (ver SKILL.md).",
            3,
        )

    cmd = [
        "gh",
        "search",
        "code",
        query,
        "--repo",
        repo,
        "--limit",
        str(limit),
        "--json",
        "path,url,textMatches",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip()
        fail(
            f"busca oficial falhou em {repo}: {detail or 'sem detalhe'}. "
            "Verifique autenticação/rede do `gh` ou use a busca web oficial.",
            4,
        )
    try:
        data = json.loads(proc.stdout or "[]")
    except json.JSONDecodeError as exc:
        fail(f"resposta inesperada do gh search code: {exc}", 4)
    if not isinstance(data, list):
        fail("resposta inesperada do gh search code: JSON não é uma lista", 4)
    return data


def parse_blob_url(url: str) -> tuple[str, str, str, str] | None:
    match = re.match(
        r"^https://github\.com/([^/]+)/([^/]+)/blob/([0-9a-fA-F]+)/(.+)$", url
    )
    if not match:
        return None
    owner, repo, sha, path = match.groups()
    return owner, repo, sha, urllib.parse.unquote(path)


def fetch_markdown(owner: str, repo: str, sha: str, path: str) -> str | None:
    encoded_path = urllib.parse.quote(path, safe="/")
    raw_url = (
        f"https://raw.githubusercontent.com/{owner}/{repo}/{sha}/{encoded_path}"
    )
    request = urllib.request.Request(
        raw_url, headers={"User-Agent": "out-systems-docs-fallback/1.0"}
    )
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return response.read().decode("utf-8", errors="replace")
    except Exception:
        return None


def body_offset(content: str) -> int:
    """Return the character offset after a leading YAML front matter, if any."""
    if content.startswith("---\n"):
        closing = content.find("\n---\n", 4)
        if closing >= 0:
            return closing + len("\n---\n")
    return 0


def find_line(content: str, match_texts: list[str]) -> int | None:
    """Find the first body line containing the longest useful matched term."""
    candidates = sorted(
        {text.strip() for text in match_texts if text and len(text.strip()) >= 3},
        key=len,
        reverse=True,
    )
    offset = body_offset(content)
    body = content[offset:]
    for text in candidates:
        index = body.casefold().find(text.casefold())
        if index >= 0:
            return content.count("\n", 0, offset + index) + 1
    return None


def nearest_heading(content: str, line: int | None) -> str | None:
    if line is None:
        return None
    heading: str | None = None
    in_fence = False
    for number, raw_line in enumerate(content.splitlines(), start=1):
        if number > line:
            break
        if raw_line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = re.match(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$", raw_line)
        if match:
            heading = match.group(2).strip()
    return heading


def body_snippet(content: str, line: int | None) -> str:
    """Build a compact excerpt around a body line, independent of YAML metadata."""
    if line is None:
        return ""
    lines = content.splitlines()
    start = max(0, line - 1)
    end = min(len(lines), line + 4)
    snippet = " ".join(" ".join(lines[start:end]).split())
    if line - 1 > 0:
        snippet = "…" + snippet
    if end < len(lines):
        snippet += "…"
    return snippet


def snippet_from(fragment: str, matches: list[dict[str, Any]]) -> str:
    if not fragment:
        return ""
    indices = matches[0].get("indices") if matches else None
    index = indices[0] if indices and len(indices) >= 2 else 0
    start = max(0, index - SNIPPET_RADIUS_BEFORE)
    end = min(len(fragment), index + SNIPPET_RADIUS_AFTER)
    snippet = " ".join(fragment[start:end].split())
    if start > 0:
        snippet = "…" + snippet
    if end < len(fragment):
        snippet += "…"
    return snippet


def enrich_hit(repo: str, item: dict[str, Any]) -> dict[str, Any] | None:
    parsed = parse_blob_url(item.get("url", ""))
    if parsed is None:
        return None

    owner, repo_name, sha, path = parsed
    matches = item.get("textMatches") or []
    match_texts: list[str] = []
    snippets: list[str] = []
    for text_match in matches:
        fragment = text_match.get("fragment") or ""
        inner_matches = text_match.get("matches") or []
        for inner in inner_matches:
            text = inner.get("text")
            if text:
                match_texts.append(text)
        snippet = snippet_from(fragment, inner_matches)
        if snippet and not snippet.lstrip().startswith("![") and snippet not in snippets:
            snippets.append(snippet)
    content = fetch_markdown(owner, repo_name, sha, path)
    line = find_line(content, match_texts) if content else None
    heading = nearest_heading(content, line) if content else None
    body_excerpt = body_snippet(content, line) if content else ""
    if body_excerpt:
        snippets = [body_excerpt]
    permalink = f"https://github.com/{owner}/{repo_name}/blob/{sha}/{urllib.parse.quote(path, safe='/')}"
    if line is not None:
        permalink += f"#L{line}"
    return {
        "repo": f"{owner}/{repo_name}",
        "path": path,
        "commit": sha,
        "line": line,
        "heading": heading,
        "url": permalink,
        "snippets": snippets[:2],
        "search_url": item.get("url"),
    }


def print_markdown(query: str, edition: str, results: list[dict[str, Any]]) -> None:
    print("docs_fallback — busca lexical nos repositórios oficiais da OutSystems")
    print(f"consulta: {query}")
    print(f"edição: {edition}")
    print("fonte: GitHub code search (busca lexical, não vetorial)")
    print()
    for number, result in enumerate(results, start=1):
        print(f"[{number}] {result['repo']} — {result['path']}")
        if result.get("heading"):
            print(f"  heading: {result['heading']}")
        if result.get("line"):
            print(f"  linha: {result['line']}")
        print(f"  {result['url']}")
        for snippet in result.get("snippets", []):
            print(f"  > {snippet}")
        print()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="docs_fallback.py",
        description=(
            "Fallback lexical nos repositórios oficiais de documentação OutSystems "
            "quando o RAG/MCP outsystems-docs não está disponível."
        ),
    )
    parser.add_argument("query", nargs="+", help="termos de busca (prefira inglês)")
    parser.add_argument(
        "--edition",
        choices=("11", "odc", "all"),
        default="11",
        help="versão da documentação: 11 (docs-product), odc (docs-odc) ou all",
    )
    parser.add_argument(
        "--include-support",
        action="store_true",
        help="inclui também OutSystems/docs-support",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=5,
        choices=range(1, 21),
        metavar="1..20",
        help="máximo de resultados por repositório (padrão: 5)",
    )
    parser.add_argument("--json", action="store_true", help="saída JSON")
    args = parser.parse_args(argv)

    query = " ".join(args.query).strip()
    if not query:
        fail("informe os termos de busca", 2)

    repos = list(REPOS_BY_EDITION[args.edition])
    if args.include_support and SUPPORT_REPO not in repos:
        repos.append(SUPPORT_REPO)

    results: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()
    for repo in repos:
        for item in run_code_search(query, repo, args.limit):
            hit = enrich_hit(repo, item)
            if hit is None:
                continue
            key = (hit["repo"], hit["path"])
            if key in seen:
                continue
            seen.add(key)
            results.append(hit)
            # --limit is per repository so --edition all cannot hide one edition.
            if sum(1 for r in results if r["repo"] == repo) >= args.limit:
                break

    if not results:
        fail(
            'nenhum resultado nos repositórios oficiais para esta consulta. '
            'Tente outros termos em inglês, a busca web oficial ou diga '
            '"não encontrado na documentação oficial".',
            1,
        )

    if args.json:
        print(
            json.dumps(
                {
                    "query": query,
                    "edition": args.edition,
                    "repos": repos,
                    "backend": "github-code-search",
                    "results": results,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        print_markdown(query, args.edition, results)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
