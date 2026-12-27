"""Build workflow/k012-order-form.json (importable n8n export with placeholders) from code/*.js.
No instance ids, credential ids, URLs or webhook ids are written.
Usage: python workflow/build_export.py"""
import json, os, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ATTRS = ["item_type", "size", "color", "material", "finish", "packaging"]
SHEET, TEMPLATE, FOLDER = "YOUR_SHEET_ID", "YOUR_TEMPLATE_DOC_ID", "YOUR_FOLDER_ID"


def code(name):
    return open(os.path.join(ROOT, "code", name), encoding="utf-8").read()


COLS_ORDERS = ["order_id", "submitted_at", "customer", "email", "phone", "delivery_date", "item_count",
               "total_qty", "status", "flags", "pdf_link", "note", "items_hash"]
# the code writes the tabs by column position, so the headers must be in this order
CD = "$('Check duplicate').first().json."


def order_body(**override):
    """JSON body of a values:append call: one row in the column order of the orders tab."""
    cells = [override.get(c, CD + c) for c in COLS_ORDERS]
    return "={{ JSON.stringify({ values: [[" + ", ".join(cells) + "]] }) }}"


review_body = order_body(pdf_link="''")
ok_body = order_body(pdf_link="$('Upload PDF').first().json.webViewLink")
error_body = order_body(pdf_link="''", status="'error'",
                        flags="(" + CD + "flags ? " + CD + "flags + ';' : '') + 'pdf_failed'")
cred_sheets = {"googleSheetsOAuth2Api": {"id": "YOUR_CREDENTIAL_ID", "name": "Google Sheets account"}}
cred_drive = {"googleDriveOAuth2Api": {"id": "YOUR_CREDENTIAL_ID", "name": "Google Drive account"}}
cred_docs = {"googleDocsOAuth2Api": {"id": "YOUR_CREDENTIAL_ID", "name": "Google Docs account"}}


# Writes: up to 5 tries, 5 s apart (the Sheets quota is counted per minute), then the error output.
# The Google Sheets node skips its retries when it has an error output, the HTTP Request node does not.
RETRY = {"retryOnFail": True, "maxTries": 5, "waitBetweenTries": 5000}


def rl(mode, value, name=None):
    return {"__rl": True, "mode": mode, "value": value}


def sheets_append(name, tab, body, pos):
    """Sheets API values:append with INSERT_ROWS. The append of the Google Sheets node lost rows when
    orders arrived at the same moment, see tests/test-results.md."""
    return {"name": name, "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.3, "position": pos,
            **RETRY, "onError": "continueErrorOutput", "credentials": cred_sheets,
            "parameters": {"method": "POST",
                           "url": "https://sheets.googleapis.com/v4/spreadsheets/" + SHEET + "/values/" + tab
                                  + "!A1:append?valueInputOption=RAW&insertDataOption=INSERT_ROWS",
                           "authentication": "predefinedCredentialType", "nodeCredentialType": "googleSheetsOAuth2Api",
                           "sendBody": True, "contentType": "json", "specifyBody": "json", "jsonBody": body,
                           "options": {"timeout": 20000}}}


def ending(name, title, message, pos):
    return {"name": name, "type": "n8n-nodes-base.form", "typeVersion": 2.5, "position": pos,
            "parameters": {"operation": "completion", "respondWith": "text", "completionTitle": title,
                           "completionMessage": message}}


ORDER_ID = "$('Check duplicate').first().json.order_id"
IS_OK = "$('Save order').isExecuted"


def code_node(name, js, pos):
    return {"name": name, "type": "n8n-nodes-base.code", "typeVersion": 2, "position": pos, "parameters": {"jsCode": code(js)}}


nodes = [
    {"name": "Order form", "type": "n8n-nodes-base.formTrigger", "typeVersion": 2.6, "position": [0, 368],
     "parameters": {"formTitle": "Wholesale order",
                    "formDescription": "Step 1 of 2: customer and delivery. SAMPLE form, synthetic data only.",
                    "formFields": {"values": [
                        {"fieldLabel": "Company", "fieldType": "text", "requiredField": True},
                        {"fieldLabel": "Email", "fieldType": "email", "requiredField": True},
                        {"fieldLabel": "Phone", "fieldType": "text"},
                        {"fieldLabel": "Delivery date", "fieldType": "date", "requiredField": True},
                        {"fieldLabel": "Note", "fieldType": "textarea"}]},
                    "responseMode": "onReceived",
                    "options": {"path": "k012-order-form", "appendAttribution": False, "buttonLabel": "Next: items"}}},
    {"name": "Read lookups", "type": "n8n-nodes-base.googleSheets", "typeVersion": 4.7, "position": [224, 368],
     "executeOnce": True, "alwaysOutputData": True, "onError": "continueRegularOutput",
     "credentials": cred_sheets,
     "parameters": {"resource": "sheet", "operation": "read", "authentication": "oAuth2",
                    "documentId": rl("id", SHEET), "sheetName": rl("name", "lookups")}},
    dict(code_node("Build item fields", "build_item_fields.js", [336, 368]), onError="continueErrorOutput"),
    ending("Form unavailable", "The order form is not available right now",
           "No order was saved. Please try again later or contact the company.", [448, 592]),
    {"name": "Order items", "type": "n8n-nodes-base.form", "typeVersion": 2.5, "position": [448, 368],
     "parameters": {"operation": "page", "defineForm": "json", "jsonOutput": "={{ $json.fields }}",
                    "options": {"formTitle": "Order items",
                                "formDescription": "Step 2 of 2: up to 5 items. Item 1 is required; leave unused items empty.",
                                "buttonLabel": "Submit order", "appendAttribution": False}}},
    code_node("Validate order", "validate_order.js", [560, 368]),
    {"name": "Read recent orders", "type": "n8n-nodes-base.googleSheets", "typeVersion": 4.7, "position": [672, 368],
     "executeOnce": True, "alwaysOutputData": True, "onError": "continueRegularOutput",
     "credentials": cred_sheets,
     "parameters": {"resource": "sheet", "operation": "read", "authentication": "oAuth2",
                    "documentId": rl("id", SHEET), "sheetName": rl("name", "orders")}},
    code_node("Check duplicate", "check_duplicate.js", [896, 368]),
    {"name": "Is valid?", "type": "n8n-nodes-base.if", "typeVersion": 2.2, "position": [1120, 368],
     "parameters": {"conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict"},
                                   "conditions": [{"leftValue": "={{ $json.status }}", "operator": {"type": "string", "operation": "equals"}, "rightValue": "ok"}],
                                   "combinator": "and"}}},
    code_node("Build template data", "build_template_data.js", [1344, 272]),
    {"name": "Copy template", "type": "n8n-nodes-base.googleDrive", "typeVersion": 3, "position": [1568, 272],
     "onError": "continueErrorOutput", "credentials": cred_drive,
     "parameters": {"resource": "file", "operation": "copy", "authentication": "oAuth2", "fileId": rl("id", TEMPLATE),
                    "name": "={{ $json.file_name }}", "sameFolder": False, "driveId": rl("list", "My Drive"), "folderId": rl("id", FOLDER)}},
    {"name": "Fill template", "type": "n8n-nodes-base.httpRequest", "typeVersion": 4.3, "position": [1792, 192],
     "onError": "continueErrorOutput", "credentials": cred_docs,
     "parameters": {"method": "POST", "url": "=https://docs.googleapis.com/v1/documents/{{ $json.id }}:batchUpdate",
                    "authentication": "predefinedCredentialType", "nodeCredentialType": "googleDocsOAuth2Api",
                    "sendBody": True, "contentType": "json", "specifyBody": "json",
                    "jsonBody": "={{ JSON.stringify({ requests: $('Build template data').first().json.requests }) }}"}},
    {"name": "Export PDF", "type": "n8n-nodes-base.googleDrive", "typeVersion": 3, "position": [2016, 128],
     "onError": "continueErrorOutput", "credentials": cred_drive,
     "parameters": {"resource": "file", "operation": "download", "authentication": "oAuth2",
                    "fileId": rl("id", "={{ $('Copy template').first().json.id }}"),
                    "options": {"binaryPropertyName": "data", "googleFileConversion": {"conversion": {"docsToFormat": "application/pdf"}},
                                "fileName": "={{ $('Build template data').first().json.file_name }}.pdf"}}},
    {"name": "Upload PDF", "type": "n8n-nodes-base.googleDrive", "typeVersion": 3, "position": [2240, 48],
     "onError": "continueErrorOutput", "credentials": cred_drive,
     "parameters": {"resource": "file", "operation": "upload", "authentication": "oAuth2", "inputDataFieldName": "data",
                    "name": "={{ $('Build template data').first().json.file_name }}.pdf", "driveId": rl("list", "My Drive"),
                    "folderId": rl("id", FOLDER), "options": {"simplifyOutput": False}}},
    sheets_append("Save order", "orders", ok_body, [2464, 0]),
    sheets_append("Save error row", "orders", error_body, [2464, 368]),
    sheets_append("Save review row", "orders", review_body, [1344, 464]),
    {"name": "Has items?", "type": "n8n-nodes-base.if", "typeVersion": 2.2, "position": [2688, 176],
     "parameters": {"conditions": {"options": {"caseSensitive": True, "leftValue": "", "typeValidation": "strict"},
                                   "conditions": [{"leftValue": "={{ $('Check duplicate').first().json.lines.length }}", "operator": {"type": "number", "operation": "gt"}, "rightValue": 0}],
                                   "combinator": "and"}}},
    code_node("Expand lines", "expand_lines.js", [2912, 80]),
    sheets_append("Save lines", "order_lines", "={{ JSON.stringify({ values: $json.values }) }}", [3136, 80]),
    ending("Done", "={{ " + IS_OK + " ? 'Order received' : 'Order sent for review' }}",
           "={{ " + IS_OK + " ? 'Order ' + " + ORDER_ID + " + ' received.' : 'We have your order ' + " + ORDER_ID
           + " + ', but it is not accepted yet. A person will check it first. You do not need to send it again.' }}", [3360, 176]),
    ending("Items not saved", "Your order is incomplete on our side",
           "={{ 'Order ' + " + ORDER_ID + " + ' is not accepted yet: we could not save its items. Please contact the company and give this order ID.' }}", [3360, -48]),
    ending("Order not saved", "Your order was not saved",
           "={{ 'Something went wrong on our side and order ' + " + ORDER_ID + " + ' is not accepted. Please contact the company and give this order ID.' }}", [2688, 592]),
    {"name": "Sticky Note", "type": "n8n-nodes-base.stickyNote", "typeVersion": 1, "position": [-32, -96],
     "parameters": {"content": "## K012 Order form\nTwo-page form (page 2 is filled from the lookups tab), rule-based validation (no LLM), order and item rows for every status, PDF production order from a Docs template for valid orders. Synthetic data only.", "color": 4, "width": 3616, "height": 880}},
]
for n in nodes:
    n["id"] = str(uuid.uuid5(uuid.NAMESPACE_URL, "k012/" + n["name"]))


# source -> list of outputs, each a list of targets (output 1 of a node with an error output is the error)
LINKS = {
    "Order form": [["Read lookups"]],
    "Read lookups": [["Build item fields"]],
    "Build item fields": [["Order items"], ["Form unavailable"]],
    "Order items": [["Validate order"]],
    "Validate order": [["Read recent orders"]],
    "Read recent orders": [["Check duplicate"]],
    "Check duplicate": [["Is valid?"]],
    "Is valid?": [["Build template data"], ["Save review row"]],
    "Build template data": [["Copy template"]],
    "Copy template": [["Fill template"], ["Save error row"]],
    "Fill template": [["Export PDF"], ["Save error row"]],
    "Export PDF": [["Upload PDF"], ["Save error row"]],
    "Upload PDF": [["Save order"], ["Save error row"]],
    "Save order": [["Has items?"], ["Order not saved"]],
    "Save review row": [["Has items?"], ["Order not saved"]],
    "Save error row": [["Has items?"], ["Order not saved"]],
    "Has items?": [["Expand lines"], ["Done"]],
    "Expand lines": [["Save lines"]],
    "Save lines": [["Done"], ["Items not saved"]],
}
conn = {src: {"main": [[{"node": t, "type": "main", "index": 0} for t in out] for out in outs]}
        for src, outs in LINKS.items()}
out = {"name": "K012 Order form", "nodes": nodes, "connections": conn,
       "settings": {"executionOrder": "v1", "timezone": "Europe/Zagreb"}}
path = os.path.join(HERE, "k012-order-form.json")
json.dump(out, open(path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print("written", path, len(nodes), "nodes")
