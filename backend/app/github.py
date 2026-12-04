"""Bounded, read-only retrieval for public GitHub repositories."""

from __future__ import annotations

import base64
import os
import re
from typing import Any
from urllib.parse import quote

import httpx


class GitHubError(RuntimeError):
    pass


REPO_URL = re.compile(r"^https?://(?:www\.)?github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$")
MAX_FILES = 24
MAX_FILE_BYTES = 80_000
MAX_TOTAL_BYTES = 800_000
TEXT_SUFFIXES = {".py", ".ts", ".tsx", ".js", ".jsx", ".go", ".rs", ".java", ".kt", ".cs", ".rb", ".php", ".vue", ".svelte", ".md", ".toml", ".yaml", ".yml", ".json", ".txt", ".sql", ".sh", ".html", ".css", ".ini", ".cfg", ".xml"}
MANIFESTS = ("pyproject.toml", "requirements.txt", "package.json", "cargo.toml", "go.mod", "pom.xml", "build.gradle", "build.gradle.kts", "gemfile", "composer.json")


def parse_repo_url(url: str) -> tuple[str, str]:
    match = REPO_URL.fullmatch(url.strip())
    if not match:
        raise ValueError("Enter a GitHub repository URL such as https://github.com/owner/repository.")
    owner, repo = match.group(1), match.group(2)
    if repo.lower() in {"", ".", ".."}:
        raise ValueError("The repository URL is invalid.")
    return owner, repo


class GitHubClient:
    def __init__(self, token: str | None = None) -> None:
        self.token = token if token is not None else os.getenv("GITHUB_TOKEN", "")
        self.headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "AI-Engineering-Lab-RepoMind"}
        if self.token:
            self.headers["Authorization"] = f"Bearer {self.token}"

    def _get(self, url: str, *, params: dict[str, str] | None = None) -> Any:
        try:
            response = httpx.get(url, headers=self.headers, params=params, timeout=20, follow_redirects=True)
        except httpx.HTTPError as exc:
            raise GitHubError("GitHub could not be reached. Check the connection and try again.") from exc
        if response.status_code == 404:
            raise GitHubError("Repository not found or not accessible with the configured token.")
        if response.status_code in {403, 429}:
            if response.headers.get("x-ratelimit-remaining") == "0" or response.status_code == 429:
                reset = response.headers.get("x-ratelimit-reset")
                suffix = f" Try again after Unix time {reset}." if reset else " Try again later."
                raise GitHubError("GitHub API rate limit reached." + suffix)
            raise GitHubError("GitHub denied the request. Check the token permissions or repository visibility.")
        if response.status_code >= 400:
            raise GitHubError(f"GitHub returned HTTP {response.status_code}.")
        try:
            return response.json()
        except ValueError as exc:
            raise GitHubError("GitHub returned an unreadable response.") from exc

    def retrieve(self, url: str) -> dict[str, Any]:
        owner, repo = parse_repo_url(url)
        base = f"https://api.github.com/repos/{quote(owner)}/{quote(repo)}"
        meta = self._get(base)
        if meta.get("private"):
            raise GitHubError("RepoMind currently analyzes public repositories only.")
        branch = meta.get("default_branch") or "main"
        languages = self._get(f"{base}/languages")
        tree = self._get(f"{base}/git/trees/{quote(branch, safe='')}?recursive=1")
        entries = [item for item in tree.get("tree", []) if item.get("type") == "blob"]
        paths = [item["path"] for item in entries if isinstance(item.get("path"), str)]
        chosen = [path for path in paths if path.rsplit("/", 1)[-1].lower() in MANIFESTS]
        chosen += [path for path in paths if path not in chosen and any(path.lower().endswith(ext) for ext in TEXT_SUFFIXES)]
        contents: dict[str, str] = {}
        total = 0
        for path in chosen[:MAX_FILES]:
            if total >= MAX_TOTAL_BYTES:
                break
            try:
                result = self._get(f"{base}/contents/{quote(path, safe='/')}", params={"ref": branch})
            except GitHubError as exc:
                if "not found" in str(exc).lower():
                    continue
                raise
            if result.get("encoding") != "base64" or not isinstance(result.get("content"), str):
                continue
            try:
                raw = base64.b64decode(result["content"])
                remaining = min(MAX_FILE_BYTES, MAX_TOTAL_BYTES - total)
                raw = raw[:remaining]
                text = raw.decode("utf-8", errors="replace")
            except (ValueError, TypeError):
                continue
            if "\x00" in text:
                continue
            contents[path] = text
            total += len(raw)
        return {
            "owner": owner, "name": meta.get("name", repo), "full_name": meta.get("full_name", f"{owner}/{repo}"),
            "html_url": meta.get("html_url", url), "description": meta.get("description"), "default_branch": branch,
            "stars": int(meta.get("stargazers_count", 0)), "languages": languages if isinstance(languages, dict) else {},
            "tree_paths": paths[:5000], "tree_truncated": bool(tree.get("truncated")), "files": contents,
            "retrieved_file_count": len(contents), "retrieval_truncated": len(chosen) > len(contents) or total >= MAX_TOTAL_BYTES,
        }

