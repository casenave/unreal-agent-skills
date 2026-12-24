import unittest
from audit_agent_session import audit, markdown, union_seconds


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


if __name__ == "__main__":
    unittest.main()
