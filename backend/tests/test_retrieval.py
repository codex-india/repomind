from app.github import parse_repo_url
from app.retrieval import chunks, diff_impact, extract_dependencies, lexical_scores


def test_parse_github_repository_urls():
    assert parse_repo_url("https://github.com/psf/requests.git") == ("psf", "requests")


def test_rejects_non_repository_urls():
    try:
        parse_repo_url("https://github.com/psf/requests/issues")
    except ValueError:
        return
    raise AssertionError("issue URL should not parse as a repository")


def test_retrieval_and_diff_impact_use_only_supplied_files():
    files = {"src/api.py": "def create_user(): return user", "README.md": "Install with pip"}
    docs = chunks(files)
    assert lexical_scores("create user", docs)[0][1]["path"] == "src/api.py"
    impact = diff_impact("--- a/src/api.py\n+++ b/src/api.py\n", files)
    assert impact["changed_files"] == ["src/api.py"]
    assert impact["possibly_affected_retrieved_files"] == ["src/api.py"]


def test_dependencies_come_only_from_retrieved_manifest_text():
    deps = extract_dependencies({"package.json": '{"dependencies":{"react":"^18","zod":"^3"}}'})
    assert {item["name"] for item in deps} == {"react", "zod"}

