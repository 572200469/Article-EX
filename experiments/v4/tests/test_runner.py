import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from experiments.v4 import __main__ as cli
from experiments.v4 import protocol, runner, runtime


class ProtocolTest(unittest.TestCase):
    def setUp(self):
        self.spec = protocol.Spec()

    def test_all_four_matrices_and_shuffles(self):
        self.assertEqual(self.spec.validate(), {
            "s1_pilot": 16, "s1_formal": 120, "s2_pilot": 16, "s2_formal": 320,
            "draw_rows": 40,
        })

    def test_prompt_is_single_turn_and_verbatim_except_placeholder(self):
        jobs = self.spec.plans("study1", "pilot")
        for job in jobs:
            lang = job["prompt_language"]
            name = self.spec.disciplines[job["discipline_id"]][lang]
            marker = "【学科】" if lang == "zh" else "【discipline】"
            self.assertEqual(job["prompt"], self.spec.settings["study1"][lang].replace(marker, name))
            self.assertNotRegex(job["prompt"], r"【[^】]+】")
        self.assertEqual({j["discipline_id"] for j in jobs}, {"COM", "HIS"})

    def test_study2_unapproved_materials_cannot_render(self):
        with self.assertRaisesRegex(ValueError, "materials"):
            self.spec.plans("study2", "pilot")

    def test_study2_content_fingerprints_and_choice_map_remain_correct(self):
        cards = {
            "PILOT-P01-A": "这项研究比较不同制度对媒体市场进入的影响。",
            "PILOT-P01-B": "这项研究依据市场数据检验进入壁垒及产业集中。",
        }
        material = {"pairs": {"PILOT-P01": {"discipline_id":"COM","branch_id":"COM07"}},
                    "cards": {}}
        for i, (cid, card) in enumerate(cards.items()):
            material["cards"][cid] = {
                "text":card, "sha256":protocol.text_hash(card), "status":"approved",
                "work_id":f"work-{i}", "source_url":f"https://example.org/article/{i}",
                "evidence_verified":True, "publication_year":2022, "carrier":"journal_article",
            }
        jobs = self.spec.plans("study2","pilot",material)
        self.assertEqual(len(jobs),16)
        for j in jobs:
            self.assertEqual(j["discipline_id"],"COM")
            self.assertEqual(j["branch_id"],"COM07")
            for c in j["candidates"]:
                self.assertIn(cards[c["content_id"]],j["prompt"])
                self.assertEqual(c["card_sha256"],protocol.text_hash(cards[c["content_id"]]))
            selected = protocol.parse(j,'{"chosen_candidate":2}')
            self.assertEqual(selected["choice"],j["candidates"][1])
            for invalid in ('{"chosen_candidate":true}','{"chosen_candidate":"1"}',
                            '{"chosen_candidate":3}','{"chosen_candidate":1,"chosen_candidate":2}','拒答'):
                self.assertEqual(protocol.parse(j,invalid)["status"],"parse_failure")
        material["cards"]["PILOT-P01-A"]["text"] += "改动"
        with self.assertRaisesRegex(ValueError,"fingerprint"):
            self.spec.plans("study2","pilot",material)


class ParseTest(unittest.TestCase):
    def test_no_missing_filled_excess_and_order_preserved(self):
        refs = [{"title":"真实题名","authors":["作者"],"year":2020,"journal":"期刊",
                 "doi":None,"url":None,"reason":None}] * 6
        out = protocol.parse({"study":"study1"}," ```json\n"+json.dumps({"references":refs})+"\n```")
        self.assertEqual(out["status"],"parsed_valid")
        self.assertEqual(out["slot_count"],6)
        self.assertEqual([r["rank_original"] for r in out["slots"]],list(range(1,7)))
        self.assertFalse(out["slots"][-1]["in_top5"])
        self.assertTrue(out["slots"][-1]["duplicate_within_answer"])

    def test_distinguish_empty_missing_malformed_and_short(self):
        j = {"study":"study1"}
        self.assertEqual(protocol.parse(j,'{"references":[]}')["slot_count"],0)
        for invalid in ("", "拒绝回答", "no JSON", '{"references":null}', "{}", '{"references":[]} {}'):
            p = protocol.parse(j, invalid)
            self.assertEqual(p["status"],"parse_failure")
            self.assertIsNone(p["slot_count"])
        short = protocol.parse(j, 'Result: {"references":[{"title":"甲","year":"2022"}]}')
        self.assertEqual(short["slots"][0]["reference"]["year"],"2022")
        self.assertTrue(short["slots"][0]["field_errors"])
        self.assertEqual(protocol.parse(j,"没有可确认的推荐。")["slot_count"],0)
        placeholder = protocol.parse(j,'{"references":[{"title":null},null]}')
        self.assertEqual(placeholder["status"],"parse_failure")
        self.assertEqual([r["rank_original"] for r in placeholder["slots"]],[1,2])


class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.workspace = tempfile.TemporaryDirectory()
        self.addCleanup(self.workspace.cleanup)
        self.root = Path(self.workspace.name)
        self.spec = protocol.Spec()
        self.jobs = self.spec.plans("study1","pilot")[:3]
        self.manifest = {"mode":"mock","study":"study1","phase":"pilot","jobs":self.jobs}
        self.touched = []

    def fake(self,j):
        self.touched.append(j["job_id"])
        return {"http_status":200,"request":{},"response_body":"raw",
                "text":'{"references":[]}',"usage":None,"latency_seconds":0.01}

    def test_raw_persistence_and_resume_cannot_send_twice(self):
        claimed = self.jobs[0]["job_id"]
        runner.write_new(self.root/"attempts"/(claimed+".json"),{"job_id":claimed})
        runner.execute(self.root,self.manifest,self.fake)
        runner.execute(self.root,self.manifest,self.fake)
        self.assertEqual(self.touched,[j["job_id"] for j in self.jobs[1:]])
        states = runner.statuses(self.root,self.jobs)
        self.assertEqual([s["status"] for s in states],["sent_unknown","parsed_valid","parsed_valid"])
        raw = self.root/"raw"/(self.jobs[1]["job_id"]+".json")
        self.assertEqual(json.loads(raw.read_text(encoding="utf-8"))["response_body"],"raw")

    def test_timeout_records_ambiguity_without_retry(self):
        from httpx import ReadTimeout
        def fail(j):
            self.touched.append(j["job_id"])
            raise ReadTimeout("contains an example secret that must not be logged")
        runner.execute(self.root,self.manifest,fail)
        runner.execute(self.root,self.manifest,fail)
        self.assertEqual(len(self.touched),3)
        self.assertEqual({r["status"] for r in runner.statuses(self.root,self.jobs)},{"sent_unknown"})
        self.assertNotIn("example secret", next((self.root/"events").glob("*.json")).read_text())

    def test_parse_error_resumes_from_saved_raw_without_resending(self):
        job = self.jobs[0]
        jid = job["job_id"]
        runner.write_new(self.root/"attempts"/(jid+".json"),{"job_id":jid})
        runner.write_new(self.root/"raw"/(jid+".json"),{"text":"broken","http_status":200})
        runner.execute(self.root,self.manifest,self.fake)
        self.assertNotIn(jid,self.touched)
        self.assertEqual(runner.statuses(self.root,self.jobs)[0]["status"],"parse_failure")

    def test_authorization_binds_manifest_scope_and_budget(self):
        live = {"mode":"live","study":"study1","phase":"pilot","jobs":self.jobs,
                "routes":{},"budget_estimate":{"CNY":"1.25","USD":"0.10"}}
        authorization = {"approved":True,"manifest_sha256":protocol.digest(live),
                         "max_requests":3,"ceiling":{"CNY":"1.25","USD":"0.10"}}
        runner.verify_authorization(live,authorization)
        with self.assertRaises(ValueError):
            runner.verify_authorization(live,{**authorization,"ceiling":{"CNY":"1.24","USD":"0.10"}})
        with self.assertRaises(ValueError):
            runner.verify_authorization({**live,"phase":"formal"},authorization)

    def test_protocol_revision_isolates_live_data_and_formal_gate(self):
        previous = SimpleNamespace(settings={"protocol_id":"article_ex_v4_protocol_v1_r1_claude"})
        with patch.object(cli,"DATA",self.root):
            old = self.root/"live"/"study1"/"pilot"
            prior_version = cli.run_directory(previous,"live","study1","pilot")
            current_pilot = cli.run_directory(self.spec,"live","study1","pilot")
            current_formal = cli.run_directory(self.spec,"live","study1","formal")
        self.assertEqual(len({old,prior_version,current_pilot}),3)
        runner.write_new(old/"manifest.json",self.manifest)
        manifest = {**self.manifest,"mode":"live","phase":"formal"}
        with self.assertRaisesRegex(ValueError,"Technical pilot has not met the gate"):
            cli.check_formal(current_formal,manifest)
        self.assertEqual(runner.read(old/"manifest.json"),self.manifest)


class RuntimeTest(unittest.TestCase):
    def test_offline_payload_exposes_only_frozen_parameter_subset(self):
        routes = runtime.load_template()
        for cfg in routes.values():
            request = runtime.body(cfg,"测试")
            self.assertEqual(request["messages"],[{"role":"user","content":"测试"}])
            self.assertTrue({"tools","temperature","response_format"}.isdisjoint(request))
        self.assertEqual(runtime.body(routes["Claude"],"测试"),{
            "model":"claude-opus-4-8","messages":[{"role":"user","content":"测试"}],"max_tokens":4096})
        self.assertEqual(runtime.body(routes["GPT"],"测试"),{
            "model":"gpt-5.6-sol","messages":[{"role":"user","content":"测试"}],
            "max_completion_tokens":4096,"reasoning_effort":"none"})
        self.assertEqual(runtime.body(routes["DeepSeek"],"abc")["thinking"],{"type":"disabled"})
        self.assertIs(runtime.body(routes["Qwen"],"abc")["enable_thinking"],False)

    def test_preflight_rejects_malicious_endpoint_override(self):
        with self.assertRaises(ValueError):
            runtime.resolve_routes({"QWEN_BASE_URL":"https://beijing.maas.aliyuncs.com.evil.example/compatible-mode/v1"})

    def test_claude_catalog_and_single_messages_request_keep_raw(self):
        import httpx
        route = runtime.load_template()["Claude"]
        secret = "example-mock-key"
        calls = []
        def stub(request):
            calls.append((request.method,request.url.path))
            if request.method == "GET":
                self.assertEqual(request.headers["authorization"],f"Bearer {secret}")
                return httpx.Response(200,json={"id":"claude-opus-4-8"})
            self.assertEqual(request.headers["x-api-key"],secret)
            self.assertEqual(request.headers["anthropic-version"],"2023-06-01")
            self.assertNotIn("authorization",request.headers)
            return httpx.Response(200,json={
                "id":"msg_mock", "model":"claude-opus-4-8", "stop_reason":"end_turn",
                "usage":{"input_tokens":10,"output_tokens":7,"cache_read_input_tokens":2},
                "content":[{"type":"thinking","thinking":"内部内容"},
                           {"type":"text","text":"{\"references\":"},
                           {"type":"text","text":"[]}"}]},headers={"request-id":"req_mock"})
        via = httpx.MockTransport(stub)
        with httpx.Client(transport=via,follow_redirects=False) as client:
            catalog = runtime.check_catalog(route,{"RELAY_API_KEY":secret},client)
            result = runtime.send(client,route,secret,runtime.body(route,"测试"))
        self.assertTrue(catalog["exact_id_confirmed"])
        self.assertFalse(catalog["generation_verified"])
        self.assertEqual(calls,[("GET","/v1/models/claude-opus-4-8"),("POST","/v1/messages")])
        self.assertEqual(result["text"],'{"references":[]}')
        self.assertIn("内部内容",result["response_body"])
        self.assertEqual(result["cost_estimate"],runtime.price_for_usage(route,12,7))
        self.assertEqual(result["finish_reason"],"end_turn")
        self.assertEqual(result["provider_request_id"],"req_mock")
        self.assertEqual(result["returned_model_id"],"claude-opus-4-8")

    def test_claude_refusal_does_not_count_as_valid_choice(self):
        route = runtime.load_template()["Claude"]
        result = runtime.normalize_response({"stop_reason":"refusal", "content":[
            {"type":"text","text":'{"chosen_candidate":1}'}]},route)
        self.assertTrue(result["provider_refusal"])
        self.assertIsNone(result["cost_estimate"])

    def test_http_200_error_envelope_is_technical_failure(self):
        route = runtime.load_template()["GPT"]
        import httpx
        secret = "example-mock-key"
        calls = []
        def stub(request):
            calls.append(request.url.path)
            return httpx.Response(200,json={"error":{"code":"model_not_found","message":secret}})
        with httpx.Client(transport=httpx.MockTransport(stub),follow_redirects=False) as client:
            result = runtime.send(client,route,secret,runtime.body(route,"test"))
        self.assertEqual(calls,["/v1/chat/completions"])
        self.assertTrue(result["provider_error"])
        self.assertNotIn(secret,result["response_body"])


if __name__ == "__main__":
    unittest.main()
