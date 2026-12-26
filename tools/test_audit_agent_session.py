import json
import unittest
from audit_agent_session import audit, category, markdown, union_seconds


class AuditTests(unittest.TestCase):
    def test_intervals(self):
        self.assertEqual(union_seconds([(1000, 3000), (2000, 4000)]), 3)

    def test_nested_calls(self):
        def call(name, status="completed", args=None):
            return {"tool": "unreal-mcp.call_tool", "status": status,
                    "input": {"tool_name": name, "arguments": args or {}}}
        calls = [call("GetGraphSchema"), call("GetGraphSchema"),
                 call("AddNode", "error"), call("AddNode"),
                 call("GetGraphSchema"),
                 call("execute_python", args={"script": {"content":
                     "graph.generate()\naudit_mesh_collision()"}})]
        data = {"messages": [{"type": "assistant", "model": {"id": "test"},
                "tokens": {"input": 10, "cache": {"read": 90}},
                "content": [{"type": "tool", "name": "execute",
                    "state": {"metadata": {"toolCalls": calls},
                              "content": [{"type": "text", "text": "secret"},
                                          {"type": "file", "mime": "image/jpeg", "uri": "data"}]}}]}]}
        report = audit(data)
        g = next(iter(report["models"].values()))
        self.assertEqual(g["mcp_total"], 6)
        self.assertEqual(g["repeated_reads"], 1)
        self.assertEqual(g["retries"], 1)
        self.assertEqual(g["graph_edit_calls"], 2)
        self.assertEqual(g["python_batches"], 1)
        self.assertEqual(g["generation_calls"], 1)
        self.assertEqual(g["validation_call_sites"], 1)
        self.assertEqual(g["cache_read_fraction"], .9)
        self.assertGreater(g["content_bytes"]["image"], 0)
        self.assertNotIn("secret", markdown(report))

    def test_explicit_reference_reads_without_compliance_guess(self):
        def read(path, status="completed", continuation=""):
            return {"type": "tool", "name": "read", "state": {
                "status": status, "input": {"filePath": path,
                "continuationCursor": continuation}, "content": []}}
        path = r"C:\\shared\\skills\\unreal\\visual-review\\references\\image-transport.md"
        other = r"C:\\shared\\skills\\pcg-playability\\references\\collision-source-diagnostics.md"
        nested = {"tool": "unreal-mcp.call_tool", "status": "completed",
                  "input": {"tool_name": "ReadTextFile", "arguments": {"path": other}}}
        report = audit({"messages": [{"type": "assistant", "model": {"id": "test"},
                    "content": [read(path), read(path), read(path, "error"),
                        {"type": "tool", "name": "execute",
                         "state": {"metadata": {"toolCalls": [nested]}, "content": []}}]}]})
        refs = report["optimization"]["reference_reads"]
        self.assertEqual((refs["distinct"], refs["total"], refs["repeated"]), (2, 3, 1))
        self.assertEqual(refs["by_skill"]["visual-review"]["image-transport.md"], 2)
        self.assertIn("no mandatory-reference compliance", " ".join(report["limitations"]))
        self.assertNotIn("C:\\shared", markdown(report))

    def test_missing_metadata(self):
        report = audit({"messages": [{"type": "assistant", "content": [
            {"type": "tool", "name": "execute", "state": {}}]}]})
        self.assertEqual(next(iter(report["models"].values()))["missing_nested_metadata"], 1)

    def test_embedded_shell_nonzero_exit_counted_separately(self):
        def shell(text):
            return {"type": "tool", "name": "shell", "state": {
                "status": "completed", "content": [{"type": "text", "text": text}]}}
        data = {"messages": [{"type": "assistant", "model": {"id": "test"}, "content": [
            shell("ok\nExit code: 0"), shell("failed\nExit code: 1"), shell("no exit line"),
            {"type": "tool", "name": "read", "state": {
                "status": "completed", "content": [{"type": "text", "text": "Exit code: 2"}]}}]}]}
        report = audit(data)
        self.assertEqual(report["optimization"]["shell_nonzero_exits"], 1)
        self.assertEqual(next(iter(report["models"].values()))["shell_nonzero_exits"], 1)
        self.assertEqual(report["optimization"]["shell_nonzero_exit_candidates"], 1)
        self.assertIn("non-zero exit code", markdown(report))
        self.assertEqual(report["failure_diagnostics"]["failure_counts"]["direct"], 0)

    def test_shell_exit_metadata_precedence_and_conservative_fallback(self):
        def shell(text, metadata=None, status="completed", name="shell"):
            return {"type": "tool", "name": name, "state": {
                "status": status, "metadata": metadata,
                "content": [{"type": "text", "text": text}]}}
        data = {"messages": [{"type": "assistant", "model": {"id": "test"}, "content": [
            shell("Exit code: 9", {"exit": 0}),
            shell("Exit code: 0", {"exit": 2}, name="bash"),
            shell("no footer", {"exit": -1}, name="pwsh"),
            shell("old log: Exit code: 6"),
            shell("Exit code: 6\nmore output"),
            shell("Exit code: 9", status="running"),
            shell("Exit code: 9", {"exit": 9}, status="error"),
            shell("Exit code: 9", {"exit": 9}, name="read"),
            shell("failed\nExit code: 3\n", name="powershell"),
            shell("Exit code: 0"),
            shell("Exit code: 4", {"exit": True}),
        ]}]}
        report = audit(data)
        for group in (report["optimization"], next(iter(report["models"].values()))):
            self.assertEqual(group["shell_nonzero_exits"], 4)
            self.assertEqual(group["shell_nonzero_exit_candidates"], 2)
        self.assertEqual(report["failure_diagnostics"]["failure_counts"]["direct"], 1)
        self.assertIn("text-only candidates: 2", markdown(report))
        self.assertIn("not necessarily failures", markdown(report))

    def test_json_embedded_runtime_marker_and_ignored_documentation(self):
        marker = ('UE_AUDIT_V1 {"counts":{"native_calls":3,"graph_edits":1,'
                  '"generations_completed":0,"validations_completed":2,"saves_completed":0}}')
        payload = json.dumps({"returnValue": json.dumps({"audit_marker": marker, "copy": marker})})
        docs = ('print("UE_AUDIT_V1 " + json.dumps({"counts": counts}))\n'
                'UE_AUDIT_V1 {"counts": counts}')
        report = audit({"messages": [{"type": "assistant", "model": {"id": "test"}, "content": [
            {"type": "tool", "name": "execute", "state": {"metadata": {"toolCalls": []},
             "content": [{"type": "text", "text": payload}, {"type": "text", "text": docs}]}}]}]})
        opt = report["optimization"]
        self.assertEqual(opt["runtime_records"], 1)
        self.assertEqual(opt["runtime_counts"]["native_calls"], 3)
        self.assertEqual(opt["runtime_counts"]["validations_completed"], 2)

    def test_plain_runtime_marker_line(self):
        text = ('noise\nUE_AUDIT_V1 {"counts":{"saves_completed":2}}\n')
        report = audit({"messages": [{"type": "assistant", "model": {"id": "test"}, "content": [
            {"type": "tool", "name": "execute", "state": {"metadata": {"toolCalls": []},
             "content": [{"type": "text", "text": text}]}}]}]})
        self.assertEqual(report["optimization"]["runtime_records"], 1)
        self.assertEqual(report["optimization"]["runtime_counts"]["saves_completed"], 2)

    def test_identified_batches_deduplicate_by_batch_id_not_counts(self):
        def marker(batch_id):
            return "UE_AUDIT_V1 " + json.dumps(
                {"batch_id": batch_id, "counts": {"native_calls": 1, "saves_completed": 0}},
                separators=(",", ":"))
        first, second = marker("batch-a"), marker("batch-b")
        result = {"first": first, "first_copy": first, "second": second}
        payload = json.dumps({"returnValue": json.dumps(result)})
        report = audit({"messages": [{"type": "assistant", "model": {"id": "test"}, "content": [
            {"type": "tool", "name": "execute", "state": {"metadata": {"toolCalls": []},
             "content": [{"type": "text", "text": payload}]}}]}]})
        opt = report["optimization"]
        self.assertEqual(opt["runtime_records"], 2)
        self.assertEqual(opt["runtime_counts"]["native_calls"], 2)
        limitations = " ".join(report["limitations"]).lower()
        self.assertIn("legacy markers", limitations)
        self.assertIn("batch_id", limitations)

    def test_duplicate_batch_serialization_across_parts_counted_once(self):
        marker = "UE_AUDIT_V1 " + json.dumps(
            {"batch_id": "batch-one", "counts": {"validations_completed": 1}},
            separators=(",", ":"))
        report = audit({"messages": [{"type": "assistant", "model": {"id": "test"}, "content": [
            {"type": "tool", "name": "execute", "state": {"metadata": {"toolCalls": []},
             "content": [{"type": "text", "text": marker}]}},
            {"type": "tool", "name": "shell", "state": {"metadata": {"toolCalls": []},
             "content": [{"type": "text", "text": marker}]}}]}]})
        opt = report["optimization"]
        self.assertEqual(opt["runtime_records"], 1)
        self.assertEqual(opt["runtime_counts"]["validations_completed"], 1)

    def test_read_tool_valid_looking_marker_not_runtime_evidence(self):
        marker = ("UE_AUDIT_V1 " + json.dumps(
            {"batch_id": "doc-example",
             "counts": {"native_calls": 5, "validations_completed": 2}},
            separators=(",", ":")))
        docs = "Example output:\n" + marker + "\n"
        report = audit({"messages": [{"type": "assistant", "model": {"id": "test"}, "content": [
            {"type": "tool", "name": "read", "state": {"metadata": {"toolCalls": []},
             "content": [{"type": "text", "text": docs}]}}]}]})
        opt = report["optimization"]
        self.assertEqual(opt["runtime_records"], 0)
        self.assertEqual(dict(opt["runtime_counts"]), {})

    def test_non_pcg_classification_and_failed_probes(self):
        self.assertEqual(category("BlueprintToolsets.BlueprintDslToolset.Read"), "inspection")
        self.assertEqual(category("BlueprintToolsets.BlueprintDslToolset.Write"), "construction")
        self.assertEqual(category("Docs"), "discovery")
        self.assertEqual(category("Schema"), "discovery")
        self.assertEqual(category("BlueprintToolsets.BlueprintToolset.CompileBlueprint"), "validation")
        self.assertEqual(category("state_tree_toolset.state_tree.StateTreeToolset.add_task"), "construction")

        def call(name, status):
            return {"tool": "unreal-mcp.call_tool", "status": status,
                    "input": {"toolset_name": "BlueprintToolsets.BlueprintDslToolset",
                              "tool_name": name, "arguments": {}}}
        report = audit({"messages": [{"type": "assistant", "model": {"id": "test"}, "content": [
            {"type": "tool", "name": "execute", "state": {"metadata": {"toolCalls": [
                call("Schema", "error"), call("Read", "error"),
                call("Write", "error"), call("Docs", "completed"),
            ]}, "content": []}}]}]})
        g = next(iter(report["models"].values()))
        self.assertEqual(g["categories"]["discovery"], 2)
        self.assertEqual(g["categories"]["inspection"], 1)
        self.assertEqual(g["categories"]["construction"], 1)
        self.assertEqual(g["failed_contract_probes"], 2)
        self.assertEqual(report["optimization"]["failed_contract_probes"], 2)


    def test_explicit_error_layers_are_not_summed(self):
        nested = [
            {"tool": "unreal-mcp.call_tool", "status": "error",
             "input": {"tool_name": "Read", "arguments": {"assetPath": "private"}},
             "error": "Tool 'BlueprintToolsets.BlueprintDslToolset.Read' not found"},
            {"tool": "unreal-mcp.call_tool", "status": "completed",
             "input": {"tool_name": "Read", "arguments": {"assetPath": "private"}}},
        ]
        data = {"messages": [{"type": "assistant", "model": {"id": "test"},
            "content": [{"type": "tool", "name": "execute",
                "state": {"status": "error", "error": "Timeout on private host",
                          "metadata": {"toolCalls": nested}, "content": []}}]}]}
        from audit_agent_session import failure_diagnostics
        diag = failure_diagnostics(data)
        self.assertEqual(diag["attempts"], {"direct": 1, "nested_mcp": 2})
        self.assertEqual(diag["failure_counts"], {"direct": 1, "nested_mcp": 1})
        self.assertEqual(diag["failure_cause_categories"]["direct"]["transport_timeout_or_contention"], 1)
        self.assertEqual(diag["failure_cause_categories"]["nested_mcp"]["missing_tool_or_api"], 1)
        self.assertEqual(diag["identical_request_retry_candidates"]["Read"], 1)
        rendered = markdown(audit(data))
        self.assertNotIn("private", rendered)
        self.assertNotIn("Timeout on", rendered)
        self.assertNotIn("assetPath", json.dumps(diag))

    def test_status_completed_with_error_text_not_classified(self):
        from audit_agent_session import failure_diagnostics
        data = {"messages": [{"type": "assistant", "content": [
            {"type": "tool", "name": "execute", "state": {
                "status": "completed", "content": [
                    {"type": "text", "text": "Traceback TypeError: invalid arguments"}]}}]}]}
        diag = failure_diagnostics(data)
        self.assertEqual(diag["failure_counts"]["direct"], 0)
        self.assertEqual(diag["missing_nested_metadata"], 1)

    def test_retry_identity_includes_toolset_and_outer_tool(self):
        from audit_agent_session import failure_diagnostics

        def call(toolset, args, status, tool="unreal-mcp.call_tool"):
            return {"tool": tool, "status": status,
                    "input": {"toolset_name": toolset, "tool_name": "Read",
                              "arguments": args}}
        calls = [
            call("ToolsetA", {"assetPath": "x"}, "error"),
            call("ToolsetB", {"assetPath": "x"}, "completed"),
            call("ToolsetA", {"assetPath": "x"}, "error", "unreal-mcp.describe_tools"),
            call("ToolsetA", {"assetPath": "x"}, "completed"),
        ]
        data = {"messages": [{"type": "assistant", "content": [
            {"type": "tool", "name": "execute",
             "state": {"metadata": {"toolCalls": calls}, "content": []}}]}]}
        diag = failure_diagnostics(data)
        self.assertEqual(diag["identical_request_retry_candidates"], {"Read": 1})
        self.assertEqual(next(iter(audit(data)["models"].values()))["retries"], 1)

    def test_observed_dsl_failure_signatures_and_parent_text_fallback(self):
        from audit_agent_session import failure_diagnostics
        messages = [
            "Error: Bad arguments: [unknown-node-type] secret-symbol",
            "Error: Bad arguments: [else-not-last] secret-branch",
            "Error: Parse error: [parse-failed] secret-syntax",
        ]
        data = {"messages": [{"type": "assistant", "content": [
            {"type": "tool", "name": "execute", "state": {
                "status": "completed", "content": [{"type": "text", "text": text}],
                "metadata": {"toolCalls": [{
                    "tool": "unreal-mcp.call_tool", "status": "error",
                    "input": {"toolset_name": "Dsl", "tool_name": "Write",
                              "arguments": {"private": "data"}}}]}}}
            for text in messages]}]}
        diag = failure_diagnostics(data)
        causes = diag["failure_cause_categories"]["nested_mcp"]
        self.assertEqual(causes, {"dsl_unknown_node_type": 1,
                                  "dsl_else_not_last": 1, "dsl_parse_failed": 1})
        rendered = markdown(audit(data))
        for secret in ("secret-symbol", "secret-branch", "secret-syntax", "assetPath"):
            self.assertNotIn(secret, rendered)
            self.assertNotIn(secret, json.dumps(diag))

    def test_completed_structured_marker_errors_and_deduplicated_payload(self):
        marker = "UE_AUDIT_V1 " + json.dumps({
            "batch_id": "batch-err", "counts": {"native_reads": 2},
            "errors": ["FindNodeReferences: unrecognized parameter [private]",
                       "GetNodeTypePins: input param graph is required [private]"]})
        duplicated = json.dumps({"first": marker, "nested": {"copy": marker}})
        calls = [{"tool": "unreal-mcp.call_tool", "status": "completed",
                  "input": {"tool_name": "execute_python", "arguments": {"script": "x = 1"}}}]
        data = {"messages": [{"type": "assistant", "model": {"id": "test"}, "content": [
            {"type": "tool", "name": "execute", "state": {
                "status": "completed", "metadata": {"toolCalls": calls},
                "content": [{"type": "text", "text": duplicated}]}}]}]}
        report = audit(data)
        diag = report["failure_diagnostics"]
        internal = diag["internal_errors"]
        self.assertEqual(diag["failure_counts"]["nested_mcp"], 0)
        self.assertEqual(internal["entries"], 2)
        self.assertEqual(internal["affected_marker_payloads"], 1)
        self.assertEqual(internal["affected_observed_calls"], 1)
        self.assertEqual(internal["by_operation_hint"],
                         {"GetNodeTypePins": 1, "FindNodeReferences": 1})
        marker_diag = report["optimization"]["runtime_marker_diagnostics"]
        self.assertEqual(marker_diag["payloads_total"], 1)
        self.assertEqual(marker_diag["conforming_payloads"], 0)
        self.assertEqual(marker_diag["nonconforming_payloads"], 1)
        self.assertEqual(marker_diag["rejection_reasons"], {"unknown_count_fields": 1})
        self.assertEqual(marker_diag["rejected_count_fields"], {"native_reads": 1})
        self.assertEqual(report["optimization"]["runtime_records"], 0)
        rendered = markdown(report)
        self.assertIn("Structured internal errors", rendered)
        self.assertNotIn("private", rendered)
        self.assertNotIn("FindNodeReferences: unrecognized", rendered)

    def test_explicit_error_plus_duplicate_payload_stays_separate(self):
        marker = "UE_AUDIT_V1 " + json.dumps({
            "batch_id": "batch-both", "counts": {"native_calls": 1},
            "errors": ["CompileBlueprint: pending kill or garbage"]})
        duplicated = json.dumps({"marker": marker, "copy": marker})
        calls = [
            {"tool": "unreal-mcp.call_tool", "status": "error",
             "input": {"tool_name": "execute_python", "arguments": {}},
             "error": "Tool 'X' not found"},
            {"tool": "unreal-mcp.call_tool", "status": "completed",
             "input": {"tool_name": "execute_python", "arguments": {"script": "x = 1"}}},
        ]
        data = {"messages": [{"type": "assistant", "model": {"id": "test"}, "content": [
            {"type": "tool", "name": "execute", "state": {
                "status": "completed", "metadata": {"toolCalls": calls},
                "content": [{"type": "text", "text": duplicated}]}}]}]}
        report = audit(data)
        diag = report["failure_diagnostics"]
        self.assertEqual(diag["attempts"], {"direct": 1, "nested_mcp": 2})
        self.assertEqual(diag["failure_counts"], {"direct": 0, "nested_mcp": 1})
        self.assertEqual(diag["internal_errors"]["entries"], 1)
        self.assertEqual(diag["internal_errors"]["affected_marker_payloads"], 1)
        self.assertEqual(diag["internal_errors"]["affected_observed_calls"], 1)
        self.assertEqual(report["optimization"]["runtime_records"], 1)
        self.assertEqual(report["optimization"]["runtime_counts"]["native_calls"], 1)

    def test_multiple_distinct_errors_conforming_and_empty_success_text(self):
        def part(marker, calls):
            return {"type": "tool", "name": "execute", "state": {
                "status": "completed", "metadata": {"toolCalls": calls},
                "content": [{"type": "text", "text": marker}]}}
        calls = [{"tool": "unreal-mcp.call_tool", "status": "completed",
                  "input": {"tool_name": "execute_python", "arguments": {"script": "ok"}}}]
        first = "UE_AUDIT_V1 " + json.dumps({
            "batch_id": "b1", "counts": {"native_calls": 3},
            "errors": ["Apply failed: [parse-failed] bad", "Edit: not a reference",
                       "Edit: unexpected keyword argument"]})
        second = "UE_AUDIT_V1 " + json.dumps({
            "batch_id": "b2", "counts": {"native_calls": 1}, "errors": []})
        success_text = "errors: []\nError: none, success=true"
        data = {"messages": [{"type": "assistant", "model": {"id": "test"}, "content": [
            part(first, calls), part(second, calls),
            {"type": "tool", "name": "execute", "state": {
                "status": "completed", "metadata": {"toolCalls": calls},
                "content": [{"type": "text", "text": success_text}]}}]}]}
        report = audit(data)
        internal = report["failure_diagnostics"]["internal_errors"]
        self.assertEqual(internal["entries"], 3)
        self.assertEqual(internal["affected_marker_payloads"], 1)
        self.assertEqual(internal["by_operation_hint"]["Edit"], 2)
        self.assertEqual(internal["cause_categories"]["dsl_parse_failed"], 1)
        self.assertEqual(internal["entries_by_marker_conformity"],
                         {"conforming_marker": 3, "nonconforming_marker": 0})
        marker_diag = report["optimization"]["runtime_marker_diagnostics"]
        self.assertEqual(marker_diag["payloads_total"], 2)
        self.assertEqual(marker_diag["conforming_payloads"], 2)
        self.assertEqual(marker_diag["python_batches_with_marker_payload"], 2)
        self.assertEqual(marker_diag["python_batches_without_marker_payload"], 1)

    def test_malformed_nonconforming_absent_and_unsupported_marker_shapes(self):
        def execute(text, calls=None):
            return {"type": "tool", "name": "execute", "state": {
                "status": "completed", "metadata": {"toolCalls": calls or []},
                "content": [{"type": "text", "text": text}]}}
        call = [{"tool": "unreal-mcp.call_tool", "status": "completed",
                 "input": {"tool_name": "execute_python", "arguments": {"script": "x=1"}}}]
        texts = [
            "UE_AUDIT_V1 {broken json",
            "UE_AUDIT_V1 " + json.dumps({"batch_id": "bad-fields",
                                          "counts": {"native_reads": 2}}),
            "UE_AUDIT_V1 " + json.dumps({"batch_id": "bad-values",
                                          "counts": {"native_calls": True, "saves_completed": -1}}),
            "UE_AUDIT_V1 " + json.dumps({"batch_id": "bad-shape",
                                          "counts": {"native_calls": 1}, "errors": "boom"}),
            "no marker in completed payload",
        ]
        data = {"messages": [{"type": "assistant", "model": {"id": "test"}, "content": [
            execute(t, call) for t in texts]}]}
        report = audit(data)
        marker = report["optimization"]["runtime_marker_diagnostics"]
        self.assertEqual(marker["malformed_candidates"], 1)
        self.assertEqual(marker["payloads_total"], 3)
        self.assertEqual(marker["nonconforming_payloads"], 2)
        self.assertEqual(marker["conforming_payloads"], 1)
        self.assertEqual(marker["rejection_reasons"],
                         {"unknown_count_fields": 1, "invalid_count_values": 1})
        self.assertEqual(marker["rejected_count_fields"], {"native_reads": 1})
        self.assertEqual(marker["unsupported_errors_shapes"], 1)
        self.assertEqual(marker["python_batches_observed"], 5)
        self.assertEqual(marker["python_batches_without_marker_payload"], 2)
        self.assertEqual(report["failure_diagnostics"]["internal_errors"]["entries"], 0)
        self.assertEqual(report["optimization"]["runtime_records"], 1)

    def test_multi_python_call_part_batches_vs_parts_partition(self):
        marker = "UE_AUDIT_V1 " + json.dumps({
            "batch_id": "m1", "counts": {"native_calls": 1},
            "errors": [{"operation": "BatchOperation", "error": "verification_failed"}]})
        call = {"tool": "unreal-mcp.call_tool", "status": "completed",
                "input": {"tool_name": "execute_python", "arguments": {"script": "x=1"}}}
        data = {"messages": [{"type": "assistant", "model": {"id": "test"}, "content": [
            {"type": "tool", "name": "execute", "state": {
                "status": "completed", "metadata": {"toolCalls": [call, call]},
                "content": [{"type": "text", "text": marker}]}},
            {"type": "tool", "name": "execute", "state": {
                "status": "completed", "metadata": {"toolCalls": [call]},
                "content": [{"type": "text", "text": "no marker"}]}},
            {"type": "tool", "name": "execute", "state": {
                "status": "completed", "metadata": {"toolCalls": [call]},
                "content": [{"type": "text", "text": "UE_AUDIT_V1 " + json.dumps(
                    {"batch_id": "m2", "counts": {"native_calls": 2}})}]}},
        ]}]}
        report = audit(data)
        marker_diag = report["optimization"]["runtime_marker_diagnostics"]
        self.assertEqual(marker_diag["python_batches_observed"], 4)
        self.assertEqual(marker_diag["payloads_total"], 2)
        self.assertEqual(marker_diag["conforming_payloads"], 2)
        self.assertEqual(marker_diag["python_batches_with_marker_payload"], 1)
        self.assertEqual(marker_diag["python_batches_without_marker_payload"], 1)
        self.assertEqual(marker_diag["python_batches_ambiguous_marker_attribution"], 2)
        self.assertEqual(marker_diag["python_parts_ambiguous_marker_attribution"], 1)
        self.assertEqual(marker_diag["python_batches_partition"], {
            "observed": 4, "with_marker_payload": 1,
            "without_marker_payload": 1, "ambiguous": 2, "sums_to_observed": True})
        internal = report["failure_diagnostics"]["internal_errors"]
        self.assertEqual(internal["entries"], 1)
        self.assertEqual(internal["by_operation_hint"], {"BatchOperation": 1})

    def test_unknown_transcript_shapes_do_not_crash_or_invent_markers(self):
        data = {"messages": [
            {"type": "assistant", "content": [{"type": "tool", "name": "read", "state": {
                "status": "completed", "content": [{"type": "text", "text":
                    'UE_AUDIT_V1 {"counts":{"native_calls":5}}'}]}}]},
            {"type": "assistant", "content": [{"type": "tool", "name": "execute", "state": {
                "status": "completed", "metadata": {"toolCalls": [{"tool": "unreal-mcp.call_tool",
                                                                   "status": "completed", "input": None}]},
                "content": [{"type": "text", "text": '{"outputSchema":{"errors":{"type":"array"}}}'}]}}]},
            {"type": "user", "content": "UE_AUDIT_V1 {}"},
            "junk",
        ]}
        report = audit(data)
        marker = report["optimization"]["runtime_marker_diagnostics"]
        self.assertEqual(marker["payloads_total"], 0)
        self.assertEqual(report["optimization"]["runtime_records"], 0)
        self.assertEqual(report["failure_diagnostics"]["internal_errors"]["entries"], 0)
        self.assertEqual(report["failure_diagnostics"]["attempts"]["nested_mcp"], 1)

    def test_failure_diagnostics_malformed_metadata_is_robust(self):
        from audit_agent_session import failure_diagnostics
        data = {"messages": [{"type": "assistant", "content": [
            {"type": "tool", "name": "execute", "state": None},
            {"type": "tool", "name": "execute", "state": {"metadata": None}},
            {"type": "tool", "name": "execute",
             "state": {"metadata": {"toolCalls": "corrupt"}}},
            {"type": "tool", "name": "execute",
             "state": {"metadata": {"toolCalls": [None, {"tool": "unreal-mcp.call_tool",
                                                           "status": "error", "input": None}]}}},
            "junk",
        ]}, {"type": "tool"}], "extra": 1}
        diag = failure_diagnostics(data)
        self.assertEqual(diag["failure_counts"]["nested_mcp"], 1)
        self.assertEqual(diag["missing_nested_metadata"], 3)
        report = audit(data)
        self.assertEqual(next(iter(report["models"].values()))["missing_nested_metadata"], 3)


if __name__ == "__main__":
    unittest.main()
