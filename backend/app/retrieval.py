"""Evidence retrieval and deterministic repository summaries."""

from __future__ import annotations

import json
import math
import re
import tomllib
from collections import Counter
from typing import Any


def chunks(files: dict[str, str], size: int = 1800, overlap: int = 180) -> list[dict[str, str]]:
    result: list[dict[str, str]] = []
    for path, content in files.items():
        for start in range(0, max(1, len(content)), size - overlap):
            part = content[start:start + size]
            if part.strip():
                result.append({"path": path, "text": part})
    return result


def lexical_scores(question: str, documents: list[dict[str, str]]) -> list[tuple[float, dict[str, str]]]:
    terms = {term.lower() for term in re.findall(r"[A-Za-z_][A-Za-z0-9_]{1,}", question)}
    scored = []
    for document in documents:
        words = re.findall(r"[A-Za-z_][A-Za-z0-9_]{1,}", document["text"].lower())
        counts = Counter(words)
        score = sum(math.log1p(counts[term]) for term in terms)
        if score:
            scored.append((score, document))
    return sorted(scored, key=lambda pair: pair[0], reverse=True)


def cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    return dot / (left_norm * right_norm) if left_norm and right_norm else 0.0


def architecture_summary(repo: dict[str, Any], files: dict[str, str]) -> dict[str, Any]:
    langs = repo.get("languages", {})
    ranked = sorted(langs.items(), key=lambda pair: pair[1], reverse=True)
    top_folders = sorted({path.split("/", 1)[0] for path in repo.get("tree_paths", []) if "/" in path})[:12]
    manifests = [path for path in files if path.rsplit("/", 1)[-1].lower() in {"pyproject.toml", "requirements.txt", "package.json", "cargo.toml", "go.mod", "pom.xml", "gemfile", "composer.json", "build.gradle", "build.gradle.kts"}]
    dependencies = extract_dependencies(files)
    overview = f"{repo.get('full_name')} contains {len(repo.get('tree_paths', []))} paths; RepoMind retrieved {len(files)} text files for inspection."
    return {"overview": overview, "primary_languages": [name for name, _ in ranked[:5]], "top_level_directories": top_folders,
            "dependency_manifests": manifests, "dependencies": dependencies[:80], "sources": manifests[:8], "mode": "deterministic metadata and retrieved files"}


def extract_dependencies(files: dict[str, str]) -> list[dict[str, str]]:
    """Extract declared names from manifest text that RepoMind actually retrieved."""
    found: list[dict[str, str]] = []
    for path, content in files.items():
        basename = path.rsplit("/", 1)[-1].lower()
        names: set[str] = set()
        try:
            if basename == "package.json":
                manifest = json.loads(content)
                for section in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
                    names.update(manifest.get(section, {}).keys())
            elif basename == "composer.json":
                names.update(json.loads(content).get("require", {}).keys())
            elif basename == "pyproject.toml":
                manifest = tomllib.loads(content)
                project = manifest.get("project", {})
                for requirements in [project.get("dependencies", []), *project.get("optional-dependencies", {}).values()]:
                    for requirement in requirements:
                        match = re.match(r"\s*([A-Za-z0-9_.-]+)", requirement)
                        if match:
                            names.add(match.group(1))
                poetry = manifest.get("tool", {}).get("poetry", {}).get("dependencies", {})
                names.update(name for name in poetry if name.lower() != "python")
            elif basename.startswith("requirements") and basename.endswith(".txt"):
                for line in content.splitlines():
                    match = re.match(r"\s*([A-Za-z0-9_.-]+)\s*(?:[<>=!~;\[]|$)", line)
                    if match and not line.lstrip().startswith(("#", "-")):
                        names.add(match.group(1))
            elif basename == "cargo.toml":
                match = re.search(r"(?ms)^\[(?:workspace\.)?dependencies\]\s*(.*?)(?=^\[|\Z)", content)
                if match:
                    names.update(re.findall(r"^([A-Za-z0-9_-]+)\s*=", match.group(1), re.M))
            elif basename == "go.mod":
                names.update(re.findall(r"(?m)^\s*([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+)\s+v[0-9]", content))
            elif basename == "pom.xml":
                names.update(re.findall(r"(?s)<dependency>.*?<artifactId>\s*([^<]+)\s*</artifactId>.*?</dependency>", content))
            elif basename in {"build.gradle", "build.gradle.kts"}:
                names.update(re.findall(r"(?m)(?:implementation|api|testImplementation)\s*\(?\s*[\"']([^\"']+)[\"']", content))
            elif basename == "gemfile":
                names.update(re.findall(r"(?m)^\s*gem\s+[\"']([^\"']+)", content))
        except (ValueError, TypeError, KeyError, AttributeError):
            names = set()
        found.extend({"name": name, "manifest": path} for name in sorted(names) if name and len(name) <= 120)
    return found


def make_mermaid(repo: dict[str, Any], files: dict[str, str]) -> str:
    name = re.sub(r"[^A-Za-z0-9_ -]", "", repo.get("name", "repository"))[:48]
    dirs = sorted({p.split("/", 1)[0] for p in repo.get("tree_paths", []) if "/" in p})[:10]
    lines = ["flowchart TD", f'    root["{name}"]']
    for index, directory in enumerate(dirs):
        safe = re.sub(r"[^A-Za-z0-9_]", "_", directory)
        lines.append(f'    root --> d{index}["{safe}"]')
    if not dirs:
        lines.append('    root --> retrieved["No nested directories in retrieved tree"]')
    return "\n".join(lines)


def onboarding_doc(repo: dict[str, Any], architecture: dict[str, Any], files: dict[str, str]) -> str:
    lines = [f"# Getting started with {repo.get('full_name')}", "", "## What RepoMind retrieved", architecture["overview"], "",
             f"Default branch: `{repo.get('default_branch')}`", "", "## Languages"]
    langs = repo.get("languages", {})
    lines.extend([f"- {name}: {count} bytes reported by GitHub" for name, count in sorted(langs.items(), key=lambda x: x[1], reverse=True)[:10]] or ["- GitHub did not report language totals."])
    lines.extend(["", "## Dependency manifests retrieved"])
    lines.extend([f"- `{path}`" for path in architecture["dependency_manifests"]] or ["- No recognized manifest was retrieved."])
    lines.extend(["", "## Declared dependencies (retrieved manifests only)"])
    lines.extend([f"- `{dep['name']}` (`{dep['manifest']}`)" for dep in architecture["dependencies"][:30]] or ["- No package declarations were extracted."])
    lines.extend(["", "## Repository folders (GitHub tree)"])
    lines.extend([f"- `{folder}/`" for folder in architecture["top_level_directories"]] or ["- No nested folders were returned."])
    lines.extend(["", "## Source coverage", f"RepoMind read {len(files)} text files within configured size limits. This guide only describes those retrieved facts; inspect the repository for the complete picture."])
    return "\n".join(lines)


def diff_impact(diff_text: str, files: dict[str, str]) -> dict[str, Any]:
    changed: list[str] = []
    for line in diff_text.splitlines():
        match = re.match(r"^(?:\+\+\+|---) [ab]/(.+)$", line)
        if match and match.group(1) != "/dev/null":
            path = match.group(1)
            if path not in changed:
                changed.append(path)
    affected = sorted({candidate for candidate in files for changed_path in changed
                       if candidate == changed_path or candidate.startswith(changed_path.rsplit("/", 1)[0] + "/")})
    return {"changed_files": changed, "possibly_affected_retrieved_files": affected,
            "basis": "Path overlap only; no code execution or dependency graph inference was performed."}

