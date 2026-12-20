"""Builds workflow/k033-shipping-docs.json (n8n import format) from code/*.js and code/extract_fields_prompt.txt.
Credentials, spreadsheet id and webhook ids are placeholders. Run: python workflow/build_export.py"""
import json, os, uuid
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def rd(p): return open(os.path.join(R, "code", p), encoding="utf-8").read()
SHEET = {"__rl": True, "mode": "id", "value": "YOUR_SHEET_ID"}
TAB = {"__rl": True, "mode": "name", "value": "documents"}
GS = {"googleSheetsOAuth2Api": {"id": "YOUR_GOOGLE_SHEETS_CREDENTIAL_ID", "name": "Google Sheets account"}}
nodes, n = [], {}
def add(name, typ, ver, pos, params, **kw):
    d = {"parameters": params, "id": str(uuid.uuid5(uuid.NAMESPACE_DNS, "k033." + name)), "name": name, "type": typ, "typeVersion": ver, "position": pos}
    d.update(kw); nodes.append(d); n[name] = d
def code(name, pos, f): add(name, "n8n-nodes-base.code", 2, pos, {"mode": "runOnceForAllItems", "language": "javaScript", "jsCode": rd(f)})
def sheets_append(name, pos):
    add(name, "n8n-nodes-base.googleSheets", 4.7, pos, {"resource": "sheet", "operation": "append", "documentId": SHEET, "sheetName": TAB,
        "columns": {"mappingMode": "autoMapInputData", "value": {}, "matchingColumns": [], "schema": []}, "options": {"cellFormat": "RAW", "handlingExtraData": "ignoreIt"}}, credentials=GS)
def row(name, pos, status, flag, fname):
    add(name, "n8n-nodes-base.set", 3.4, pos, {"assignments": {"assignments": [
        {"id": "1", "name": "processed_at", "value": '={{ $now.toFormat("yyyy-MM-dd HH:mm:ss") }}', "type": "string"},
        {"id": "2", "name": "file_name", "value": fname, "type": "string"},
        {"id": "3", "name": "status", "value": status, "type": "string"},
        {"id": "4", "name": "flags", "value": flag, "type": "string"}]}, "includeOtherFields": False, "options": {}})

add("Upload documents", "n8n-nodes-base.formTrigger", 2.6, [0, 352], {"formTitle": "K033 Shipping documents (synthetic demo)",
    "formDescription": "Upload PDF shipping documents (bill of lading, air waybill, proof of delivery). Synthetic test data only.",
    "formFields": {"values": [{"fieldLabel": "Documents", "fieldType": "file", "multipleFiles": True, "acceptFileTypes": ".pdf", "requiredField": True}]},
    "responseMode": "onReceived", "options": {"appendAttribution": False, "useWorkflowTimezone": True}})
code("Split files", [224, 352], "split_files.js")
add("Extract text", "n8n-nodes-base.extractFromFile", 1.2, [448, 352], {"operation": "pdf", "options": {"keepSource": "json"}}, onError="continueErrorOutput")
code("Check text", [672, 256], "check_text.js")
add("Has text?", "n8n-nodes-base.if", 2.2, [896, 256], {"conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict", "version": 2},
    "conditions": [{"id": "1", "leftValue": "={{ $json.has_text }}", "operator": {"type": "boolean", "operation": "true", "singleValue": True}}], "combinator": "and"}})
add("Extract fields", "@n8n/n8n-nodes-langchain.chainLlm", 1.9, [1120, 0], {"promptType": "define", "text": '={{ "<document>\\n" + $json.text + "\\n</document>" }}',
    "messages": {"messageValues": [{"message": rd("extract_fields_prompt.txt").strip()}]}, "batching": {}},
    retryOnFail=True, maxTries=5, waitBetweenTries=5000, onError="continueErrorOutput")
add("OpenRouter model", "@n8n/n8n-nodes-langchain.lmChatOpenRouter", 1, [1200, 224], {"model": "deepseek/deepseek-v4-flash",
    "options": {"reasoningEffort": "minimal", "maxTokens": 1500, "temperature": 0}}, credentials={"openRouterApi": {"id": "YOUR_OPENROUTER_CREDENTIAL_ID", "name": "OpenRouter account"}})
code("Parse output", [1472, 16], "parse_output.js")
add("Read sheet", "n8n-nodes-base.googleSheets", 4.7, [1696, 16], {"resource": "sheet", "operation": "read", "documentId": SHEET, "sheetName": TAB, "options": {}},
    executeOnce=True, alwaysOutputData=True, credentials=GS)
code("Apply rules", [1920, 16], "apply_rules.js")
sheets_append("Save rows", [2144, 16])
sheets_append("Save LLM error", [1696, 208]); sheets_append("Save no text", [1184, 400]); sheets_append("Save extract error", [672, 448])
row("Row extract error", [672, 560], "error", "extract_failed", "={{ $json.file_name }}")
row("Row no text", [1184, 500], "needs_review", "no_text_layer", "={{ $json.file_name }}")
row("Row LLM error", [1472, 300], "error", "llm_error", "={{ $json.file_name }}")
add("Note", "n8n-nodes-base.stickyNote", 1, [0, -200], {"content": "## K033 Shipping documents (synthetic)\nThe model reads, the rules decide. Status ok only when no rule raised a flag.\nSet the Sheet id and credentials, keep the tab name `documents` and its 16 header columns (see README).", "height": 160, "width": 520})
def c(a, b, i=0): return {"node": b, "type": "main", "index": 0}
conn = {}
def link(a, outs):
    conn[a] = {"main": [[{"node": x, "type": "main", "index": 0} for x in o] for o in outs]}
link("Upload documents", [["Split files"]]); link("Split files", [["Extract text"]])
link("Extract text", [["Check text"], ["Row extract error"]]); link("Check text", [["Has text?"]])
link("Has text?", [["Extract fields"], ["Row no text"]]); link("Extract fields", [["Parse output"], ["Row LLM error"]])
link("Parse output", [["Read sheet"]]); link("Read sheet", [["Apply rules"]]); link("Apply rules", [["Save rows"]])
link("Row extract error", [["Save extract error"]]); link("Row no text", [["Save no text"]]); link("Row LLM error", [["Save LLM error"]])
conn["OpenRouter model"] = {"ai_languageModel": [[{"node": "Extract fields", "type": "ai_languageModel", "index": 0}]]}
wf = {"name": "K033 Shipping documents", "nodes": nodes, "connections": conn, "settings": {"executionOrder": "v1", "timezone": "Europe/Zagreb"}}
json.dump(wf, open(os.path.join(R, "workflow", "k033-shipping-docs.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print(len(nodes), "nodes")
