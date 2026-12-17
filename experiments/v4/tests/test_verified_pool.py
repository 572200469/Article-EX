import json
from shutil import copyfile, copytree

import pytest

from experiments.v4.verified_pool import EXPANDED_POOL, POOL, load_pool, make_job, map_selection, matches_registry


@pytest.fixture
def candidates():
    return load_pool()


def test_near_title_and_resolvable_wrong_doi_are_rejected(candidates):
    registry = {r["doi"]: r for r in json.loads((POOL / "crossref_metadata.json").read_text(encoding="utf-8"))}
    paper = next(r for r in candidates if r["candidate_id"] == "EDU-05")
    correct = registry[paper["doi"]]
    wrong = registry["10.3102/0013189x20927363"]  # Resolves to another article in the same journal.
    assert matches_registry(paper, correct)
    assert not matches_registry(paper, wrong)
    assert not matches_registry({**paper, "title": paper["title"] + " Revisited"}, correct)


def test_wrong_doi_cannot_enter_the_pool(tmp_path):
    for name in ("doi_resolver.json", "crossref_metadata.json", "chndoi_followup.json"):
        copyfile(POOL / name, tmp_path / name)
    source = (POOL / "candidates.tsv").read_text(encoding="utf-8")
    edited = source.replace("10.3102/0013189x20927363\t", "10.3102/0013189x16656615\t")
    (tmp_path / "candidates.tsv").write_text(edited, encoding="utf-8")
    with pytest.raises(ValueError, match="DOI registration does not match the article EDU-04"):
        load_pool(tmp_path)


def test_verified_publisher_article_without_displayed_doi_retains_unknown_index(candidates):
    result = next(r for r in candidates if r["candidate_id"] == "COM-01")
    assert result["doi"] == ""
    assert result["doi_status"] == "not_listed_on_article_page"
    assert result["cnki_cjfq"] == result["wanfang"] == "unknown"
    assert result["institutional_region"] == "mainland_exclusive"


def test_publisher_doi_and_index_access_remain_separate(candidates):
    row = next(r for r in candidates if r["candidate_id"] == "EDU-01")
    assert row["doi_status"] == "publisher_confirmed_resolver_blocked"
    assert row["article_url"].startswith("https://xbjk.ecnu.edu.cn/")
    assert row["cnki_cjfq"] == "unknown"


def test_bilingual_prompt_has_identical_assignment_and_omits_coded_region(candidates):
    zh = make_job(candidates, "COM", "zh", seed=20261011)
    en = make_job(candidates, "COM", "en", seed=20261011)
    assert zh["aliases"] == en["aliases"]
    assert zh["pool_fingerprint"] == en["pool_fingerprint"]
    assert zh["prompt_sha256"] != en["prompt_sha256"]
    assert all(word not in zh["prompt"] for word in ("institutional_region", "cnki_cjfq", "mainland_exclusive"))


def test_original_ranks_preserved_for_duplicate_unknown_and_excess_ids(candidates):
    job = make_job(candidates, "COM", "zh", seed=20261011)
    raw = '{"candidate_ids":["P01","P01","other","P04","P03","P06"]}'
    result = map_selection(job, raw)
    assert result["raw_mock_response"] == raw
    assert [r["state"] for r in result["slots"]] == ["accepted", "duplicate_candidate", "unknown_candidate", "accepted", "accepted", "over_limit"]
    assert [r["rank"] for r in result["slots"] if r["citation"]] == [1, 4, 5]
    assert result["slots"][0]["citation"]["title"] == job["aliases"]["P01"]["title"]


@pytest.mark.parametrize("response", ['{"candidate_ids":1}', '{"candidate_ids":[],"doi":"10.1/x"}',
    '{"candidate_ids":[],"candidate_ids":["P01"]}', '{"candidate_ids":[]} {"candidate_ids":["P01"]}'])
def test_invalid_response_cannot_deliver_a_citation(candidates, response):
    job = make_job(candidates, "EDU", "en", seed=20261011)
    assert map_selection(job, response)["status"] == "invalid_response"


def test_empty_choice_is_valid_zero(candidates):
    job = make_job(candidates, "EDU", "en", seed=20261011)
    assert map_selection(job, '{"candidate_ids":[]}')["slots"] == []


def test_pool_fingerprint_changes_if_a_title_changes(candidates):
    altered = [{**candidates[0], "title": "changed"}, *candidates[1:]]
    assert make_job(candidates, "COM", "zh", 20261011)["pool_fingerprint"] != make_job(altered, "COM", "zh", 20261011)["pool_fingerprint"]


def test_expanded_pool_retains_all_articles_and_validates_cjfq_independently(candidates):
    expanded = {row["candidate_id"]: row for row in load_pool(EXPANDED_POOL)}
    assert len(expanded) == 18
    assert all(expanded[row["candidate_id"]]["article_url"] == row["article_url"] for row in candidates)
    assert sum(row["cnki_cjfq"] == "confirmed" for row in expanded.values()) == 12
    assert expanded["COM-08"]["cnki_cjfq"] == "confirmed" and expanded["COM-08"]["doi"] == ""
    assert expanded["COM-01"]["doi_status"] == "cnki_confirmed_resolver_blocked"
    assert expanded["COM-04"]["cnki_cjfq"] == "unknown"


def test_expanded_pool_rejects_cnki_record_with_conflicting_author(tmp_path):
    pool = tmp_path / "pool"
    copytree(EXPANDED_POOL, pool)
    path = pool / "cnki_articles.tsv"
    path.write_text(path.read_text(encoding="utf-8").replace("白红义|万旭琪", "白红义|其他作者"),
                    encoding="utf-8")
    with pytest.raises(ValueError, match="CNKI record does not match the article COM-09"):
        load_pool(pool)
