ได้ครับ และผมแนะนำให้ **แยก Phase 1 นี้ออกจาก Google Sheets และ automation จริงทั้งหมดก่อน** เป้าหมายของ Phase 1 คืออย่างเดียว:

> **ทำความเข้าใจ transaction ของเว็บ 1 workflow ให้ครบ: Login → Request → Response → Request → Response → Preview → Approve**

**ไม่ควรเอา request/response ที่ capture ได้ไปจดใน Notepad แบบก้อนเดียว** เพราะพอมี 30–100 requests จะเละเร็วมาก เราควรสร้าง **raw capture + structured notes** ตั้งแต่วันแรก

Puppeteer รุ่นปัจจุบันคือ 25.10.0 และ `npm i puppeteer` จะติดตั้ง Chrome for Testing ที่ compatible มาให้ด้วย จึงไม่จำเป็นต้องไปจัดการ Chrome executable เองในขั้นแรก ([Puppeteer][1])

---

# Phase 1: API Observation Lab

ผมอยากให้คุณคิดว่าเรากำลังสร้าง **เครื่องมือ forensic สำหรับเว็บ application** ไม่ใช่ automation ตัวจริง

```text
                    TARGET WEBSITE
                          │
                          ▼
                    ┌───────────┐
                    │ Puppeteer │
                    └─────┬─────┘
                          │
              ┌───────────┼───────────┐
              ▼           ▼           ▼
           Request     Response     Browser
              │           │           │
              └───────────┼───────────┘
                          ▼
                    RAW CAPTURE
                          │
                          ▼
                    ANALYSIS
                          │
                          ▼
                 API WORKFLOW MAP
```

---

# Task 0 — กำหนดกติกาก่อน

เราจะทำกับ **ระบบที่คุณมีสิทธิ์ใช้งานเท่านั้น** และในช่วง discovery:

### ทำ

- login ด้วย account ของคุณ
- observe network requests
- บันทึก request/response
- วิเคราะห์ payload
- วิเคราะห์ cookies/session/CSRF
- วิเคราะห์ sequence
- วิเคราะห์ response ที่เป็น JSON/text/image/PDF
- ทำความเข้าใจ approval workflow

### ยังไม่ทำ

- bulk submit
- auto approve
- bypass authentication
- bypass permission
- เอา token ของคนอื่น
- เปลี่ยนข้อมูลจริงจำนวนมาก

**เป้าหมายคือเข้าใจระบบก่อน**

---

# Task 1 — เตรียม Environment

จากเครื่องคุณที่เป็น Windows ผมแนะนำ:

```text
Windows
├── Node.js LTS
├── npm
├── VS Code
├── Git
└── Puppeteer
```

ตรวจ:

```powershell
node --version
npm --version
git --version
```

ผมแนะนำ Node.js LTS มากกว่าใช้ Node รุ่นทดลอง

---

# Task 2 — สร้าง project แยก

เช่น:

```powershell
mkdir lab-api-observer
cd lab-api-observer

npm init -y
npm install puppeteer
```

Puppeteer official installation ใช้ `npm i puppeteer` และตัว package จะดาวน์โหลด Chrome for Testing ที่เข้ากันได้มาให้โดยอัตโนมัติ ([Puppeteer][1])

ตรวจ:

```powershell
npm list puppeteer
```

---

# Task 3 — ตั้ง directory structure ตั้งแต่แรก

ผมอยากให้คุณสร้างแบบนี้:

```text
lab-api-observer/
│
├── src/
│   └── observer.js
│
├── captures/
│   ├── raw/
│   ├── requests/
│   ├── responses/
│   └── screenshots/
│
├── notes/
│   ├── workflow.md
│   ├── endpoints.md
│   └── findings.md
│
├── .gitignore
├── package.json
└── README.md
```

**นี่สำคัญมาก**

อย่าเอาทุกอย่างไว้ใน `observer.js`

---

# Task 4 — `.gitignore`

สร้าง:

```gitignore
node_modules/
captures/
.env
*.log
```

เพราะ `captures/` อาจมี:

- session cookie
- Bearer token
- ข้อมูลตัวอย่าง
- ชื่อผู้ใช้
- PDF
- รูป
- ผลตรวจ

**อย่า commit สิ่งเหล่านี้เข้า Git**

---

# Task 5 — อย่าเพิ่ง login อัตโนมัติ

นี่เป็นจุดที่ผมอยากให้คุณทำต่างจาก tutorial ทั่วไป

**Phase แรกให้ browser เปิดขึ้นมา แล้วคุณ login เอง**

เหตุผล:

```text
เราไม่ต้องการ automate login
เราอยาก observe login
```

เราต้องเห็นว่า:

```text
POST /login
       ↓
response
       ↓
Set-Cookie
       ↓
redirect
       ↓
GET /user
       ↓
GET /dashboard
```

ข้อมูลนี้มีค่ามาก

---

# Task 6 — สร้าง Puppeteer observer ตัวแรก

`src/observer.js`

```javascript

```

รัน:

```powershell
node src/observer.js
```

---

# Task 7 — สิ่งแรกที่คุณจะเห็น

จะมี noise เยอะมาก เช่น:

```text
GET https://example.com/
GET https://example.com/css/app.css
GET https://example.com/js/app.js
GET https://google-analytics.com/...
GET https://fonts.googleapis.com/...
GET https://example.com/api/...
```

**อย่าตกใจ**

นี่เป็นเรื่องปกติ

เรายังไม่ได้ filter

---

# Task 8 — Filter เฉพาะ API-like requests

ปรับเป็น:

```javascript
function isInterestingRequest(request) {
  const type = request.resourceType();

  return type === "xhr" || type === "fetch";
}
```

แล้ว:

```javascript
page.on("request", (request) => {
  if (!isInterestingRequest(request)) {
    return;
  }

  console.log("\n=== REQUEST ===");

  console.log("METHOD:", request.method());
  console.log("URL:", request.url());
  console.log("RESOURCE:", request.resourceType());
});
```

ตอนนี้ noise จะลดลงมหาศาล

---

# Task 9 — Capture Request Headers

เพิ่ม:

```javascript
console.log("HEADERS:", request.headers());
```

คุณจะเริ่มเห็น:

```text
authorization
content-type
cookie
origin
referer
x-csrf-token
...
```

**แต่ตอนนี้ยังห้ามเอา output นี้ไป paste ที่ไหน**

เพราะมันอาจมี credential จริง

---

# Task 10 — Capture POST body

เพิ่ม:

```javascript
console.log("POST DATA:", request.postData());
```

ถ้าเป็น:

```http
POST /api/result
```

คุณอาจเห็น:

```json
{
  "sampleId": "S001",
  "result": 7.2
}
```

นี่คือข้อมูลสำคัญมาก

---

# Task 11 — Capture Response metadata

เพิ่ม:

```javascript
page.on("response", async (response) => {
  if (
    response.request().resourceType() !== "xhr" &&
    response.request().resourceType() !== "fetch"
  ) {
    return;
  }

  console.log("\n=== RESPONSE ===");

  console.log("STATUS:", response.status());
  console.log("URL:", response.url());

  console.log("HEADERS:", response.headers());
});
```

ตอนนี้เรามี:

```text
REQUEST
├── method
├── URL
├── headers
└── body

RESPONSE
├── status
├── URL
└── headers
```

---

# Task 12 — ยังไม่ต้องอ่าน response body ทุกตัว

นี่สำคัญ

อย่าเพิ่ง:

```javascript
await response.text();
```

ทุก response

เพราะเว็บอาจมี:

```text
JSON
image
font
binary
PDF
stream
```

และคุณอาจสร้างปัญหากับ memory หรือทำให้ observation tool หนักโดยไม่จำเป็น

เราจะเลือก response ที่น่าสนใจภายหลัง

---

# Task 13 — ทดลอง workflow จริงครั้งแรก

ตอนนี้เปิดเว็บ:

```text
Login
 ↓
เข้าหน้าระบบ
 ↓
เลือก sample 1 รายการ
 ↓
กรอกข้อมูล 1 รายการ
 ↓
กดส่ง
 ↓
รอหน้า result
 ↓
ดู text
 ↓
ดู image
 ↓
ดู PDF
 ↓
หยุด
```

**ยังไม่ต้องกด Approve**

เพราะเราต้องทำความเข้าใจ pre-approval workflow ก่อน

---

# Task 14 — สิ่งที่คุณควรเห็น

สมมติ output:

```text
POST /api/login
POST /api/result
GET /api/result/123
GET /api/result/123/image
GET /api/result/123/report
```

คุณอย่าเพิ่งคิดว่า:

> "โอเค มี 5 API"

เราต้องสร้าง **transaction graph**

เช่น:

```text
LOGIN
  │
  ▼
POST /api/result
  │
  ▼
resultId = 123
  │
  ├──── GET /api/result/123
  │
  ├──── GET /api/result/123/image
  │
  └──── GET /api/result/123/report
```

นี่สำคัญมาก

เพราะอาจพบว่า:

```text
POST result
      ↓
response
{
   "id": 123
}
```

แล้ว `123` ถูกใช้ใน request ต่อ ๆ ไป

นี่เรียกว่า **dependency ระหว่าง requests**

---

# Task 15 — เริ่มบันทึกอย่างจริงจัง

คำถามของคุณ:

> "ควร copy ไปเก็บไว้ใน notepad ไหม?"

### คำตอบคือ: **ไม่แนะนำให้ใช้ Notepad เป็นหลัก**

ใช้ **ไฟล์ `.json` สำหรับ raw capture**

และ Markdown สำหรับ human notes

เช่น:

```text
captures/
├── run-001/
│   ├── requests.jsonl
│   ├── responses.jsonl
│   ├── cookies.json
│   └── screenshots/
│
├── run-002/
│   └── ...
```

และ:

```text
notes/
├── workflow.md
├── endpoints.md
└── findings.md
```

---

# Task 16 — Raw capture กับ Analysis ต้องแยกกัน

นี่เป็น principle ที่สำคัญมาก

## Raw

```text
captures/
```

คือ:

> **สิ่งที่ browser เห็นจริง**

ห้ามแก้

## Analysis

```text
notes/
```

คือ:

> **สิ่งที่เราคิดว่า request นั้นหมายถึงอะไร**

เช่น:

```markdown
# Endpoint: POST /api/result

Purpose:
Submit laboratory test result.

Input:

- sampleId
- testCode
- result
- unit

Output:
resultId

Dependency:
resultId is used by subsequent GET requests.
```

นี่แก้ไขได้ตลอด

---

# Task 17 — ใช้ `.jsonl` ดีกว่า JSON ก้อนเดียว

สำหรับ network capture ผมแนะนำ:

```text
requests.jsonl
```

ตัวอย่าง:

```json
{"timestamp":"...","method":"POST","url":"https://example.com/api/result","headers":{},"postData":"..."}
{"timestamp":"...","method":"GET","url":"https://example.com/api/result/123","headers":{}}
{"timestamp":"...","method":"GET","url":"https://example.com/api/result/123/image","headers":{}}
```

เหตุผลคือ request แต่ละตัวเป็น **independent record**

ถ้ามี 1,000 requests:

```text
1 request = 1 line
```

อ่านง่ายกว่า JSON array ใหญ่ ๆ

---

# Task 18 — แต่ credential ต้อง redact ก่อนเก็บ

นี่สำคัญมาก

อย่าเขียน:

```json
{
  "authorization": "Bearer eyJhbGci..."
}
```

ลง raw file แบบไม่ป้องกัน

ทำ:

```text
Authorization: [REDACTED]
Cookie: [REDACTED]
X-CSRF-Token: [REDACTED]
```

แต่ในช่วง **local forensic debugging** คุณอาจจำเป็นต้องรู้ว่า credential mechanism มีอยู่จริง

ดังนั้นผมแนะนำให้มีสองระดับ:

```text
captures/
├── sanitized/
└── sensitive/
```

และ:

```gitignore
sensitive/
```

โดย `sensitive/` **ห้ามเข้า Git**

---

# Task 19 — สิ่งที่เราต้องบันทึกสำหรับแต่ละ request

ผมจะใช้ schema นี้:

```json
{
  "id": 17,
  "timestamp": "2026-09-09T07:10:00+07:00",

  "request": {
    "method": "POST",
    "url": "https://example.com/api/result",
    "resourceType": "fetch",
    "headers": {},
    "body": {}
  },

  "response": {
    "status": 200,
    "headers": {},
    "contentType": "application/json"
  },

  "analysis": {
    "purpose": "",
    "dependsOn": [],
    "produces": []
  }
}
```

ส่วน:

```text
analysis
```

เราเติมทีหลัง

---

# Task 20 — สร้าง `workflow.md`

ตัวอย่าง:

```markdown
# Workflow: Submit Laboratory Result

## Step 1 — Login

User logs in.

Observed:
POST /api/login

Produces:
session cookie

---

## Step 2 — Submit result

POST /api/result

Input:
sampleId
testCode
result
unit

Produces:
resultId

---

## Step 3 — Fetch result

GET /api/result/{resultId}

Purpose:
Retrieve submitted result.

---

## Step 4 — Fetch image

GET /api/result/{resultId}/image

Purpose:
Display result image.

---

## Step 5 — Fetch PDF

GET /api/result/{resultId}/report

Purpose:
Display report.

---

## Step 6 — Human review

User reviews result.

---

## Step 7 — Approval

NOT AUTOMATED YET.
```

**คำว่า `NOT AUTOMATED YET` มีประโยชน์มาก**

จะช่วยป้องกันไม่ให้เราค่อย ๆ เผลอทำ automation ข้าม human gate

---

# Task 21 — ทำ endpoint inventory

`notes/endpoints.md`

```markdown
# Endpoint Inventory

| ID  | Method | Endpoint                | Purpose      | Input       | Output   |
| --- | ------ | ----------------------- | ------------ | ----------- | -------- |
| E01 | POST   | /api/login              | Login        | credentials | session  |
| E02 | POST   | /api/result             | Submit       | JSON        | resultId |
| E03 | GET    | /api/result/:id         | Fetch result | resultId    | JSON     |
| E04 | GET    | /api/result/:id/image   | Image        | resultId    | PNG      |
| E05 | GET    | /api/result/:id/report  | PDF          | resultId    | PDF      |
| E06 | POST   | /api/result/:id/approve | Approve      | resultId    | JSON     |
```

ตรงนี้จะกลายเป็น **API contract ที่เราสร้างจาก observation**

---

# Task 22 — สร้าง screenshot checkpoints

อย่าพึ่งพา network อย่างเดียว

เมื่อเกิด event สำคัญ:

```text
Login complete
Submit complete
Preview ready
```

save screenshot:

```javascript
await page.screenshot({
  path: "captures/screenshots/preview-S001.png",
  fullPage: true,
});
```

เพราะภายหลังคุณจะสามารถจับคู่:

```text
Network
+
UI state
```

ได้

เช่น:

```text
preview-S001.png
        │
        └── corresponds to
             POST /api/result
             GET /api/result/123
             GET image
             GET PDF
```

---

# Task 23 — สิ่งที่เราต้องค้นหาเป็นพิเศษ

ระหว่าง observation ให้จดเครื่องหมาย ⭐ ไว้กับสิ่งเหล่านี้:

### Authentication

```text
POST login
Set-Cookie
Authorization
Bearer
refresh
session
```

### CSRF

```text
X-CSRF-Token
X-XSRF-TOKEN
csrf
xsrf
```

### IDs

```text
sampleId
resultId
transactionId
documentId
submissionId
```

### State

```text
draft
submitted
pending
review
approved
rejected
```

### Files

```text
image/*
application/pdf
blob:
download
```

### Dependencies

เช่น:

```text
POST /submit
       ↓
returns id=123
       ↓
GET /result/123
```

นี่คือทองคำของ project นี้

---

# Task 24 — อย่าเพิ่งแตะ Google Sheets

ผมย้ำตรงนี้เลย

ตอนนี้ **ไม่ต้องติดตั้ง `googleapis`**

ไม่ต้อง:

```text
Google Sheet
 ↓
JSON
```

ยังไม่ใช่เวลานั้น

Phase 1:

```text
Browser
 ↓
Observe
 ↓
Understand
```

Phase 2:

```text
Google Sheet
 ↓
Transform
 ↓
Validate
```

Phase 3:

```text
Sheet
 ↓
API workflow
```

---

# Task 25 — Definition of Done ของ Phase 1

ผมจะถือว่า Phase 1 **เสร็จ** ก็ต่อเมื่อเราตอบคำถามเหล่านี้ได้:

### Authentication

- [ ] Login request คืออะไร?
- [ ] Authentication ใช้ cookie หรือ bearer token?
- [ ] มี CSRF หรือไม่?
- [ ] session หมดอายุอย่างไร?

### Submit

- [ ] request หลักคืออะไร?
- [ ] method?
- [ ] endpoint?
- [ ] payload?
- [ ] required fields?
- [ ] response?

### Dependencies

- [ ] response จาก request ไหนถูกใช้สร้าง request ต่อไป?
- [ ] มี `resultId` / `submissionId` หรือไม่?

### Preview

- [ ] text มาจาก endpoint ไหน?
- [ ] image มาจาก endpoint ไหน?
- [ ] PDF มาจาก endpoint ไหน?
- [ ] เป็น direct response หรือ Blob?

### Approval

- [ ] approval request คืออะไร?
- [ ] **แต่ยังไม่ automate**

### Reliability

- [ ] ถ้า request fail เกิดอะไร?
- [ ] ถ้า session หมดเกิดอะไร?
- [ ] refresh หน้าแล้ว state หายไหม?

ถ้าตอบได้ครบ เราจะมี **reverse-engineered workflow map** ที่พร้อมเอาไปออกแบบ automation

---

# ลำดับที่ผมอยากให้คุณทำจริง ๆ ตอนนี้

ไม่ต้องทำทุกอย่างพร้อมกันครับ

### วันนี้ทำแค่ 6 ขั้น

```text
01. ติดตั้ง Node.js
        ↓
02. mkdir lab-api-observer
        ↓
03. npm init -y
        ↓
04. npm install puppeteer
        ↓
05. สร้าง observer.js
        ↓
06. เปิดเว็บ + login + ทำ 1 transaction
```

แล้ว output แรกที่ผมอยากเห็นจากคุณ **ไม่ใช่ token และไม่ใช่ข้อมูลจริง**

แต่เป็นประมาณนี้:

```text
REQUEST POST /login
RESPONSE 302 /login

REQUEST GET /dashboard
RESPONSE 200

REQUEST POST /api/xxxx
RESPONSE 200

REQUEST GET /api/xxxx/yyyy
RESPONSE 200

REQUEST GET /api/xxxx/yyyy/pdf
RESPONSE 200
```

**จากตรงนั้นค่อยเพิ่ม recorder แบบละเอียดทีละขั้น**

นี่จะปลอดภัยและเรียนรู้ระบบได้ดีกว่าผมโยนโค้ด observer 300 บรรทัดให้คุณตั้งแต่แรก

และใช่ครับ — **เก็บ capture เป็นไฟล์ตั้งแต่แรก** แต่ไม่ใช่ Notepad: ใช้ **JSONL สำหรับ raw network events + Markdown สำหรับ analysis/workflow map + screenshots สำหรับ UI checkpoints** จะเป็นโครงสร้างที่เหมาะกับงาน reverse-engineering แบบนี้มากกว่า

ส่วน Google Sheet ภายหลังเราสามารถใช้ `spreadsheets.values.get`, `update`, `batchGet`, `batchUpdate` ผ่าน Node.js ได้โดยตรง และ Google แนะนำการ batch read/write เมื่อมีหลายช่วงข้อมูลเพื่อประสิทธิภาพด้วย ([developers.google.com][2])

**ถ้าคุณพร้อมเริ่มจริง ผมแนะนำว่าอย่าเพิ่งสร้าง observer ตัวใหญ่** — ให้เริ่มจาก `Task 1–6` ด้านบนก่อน แล้วเอา output ที่ได้มาให้ผมดู (ปิดบัง token/cookie/ข้อมูลผู้ป่วยหรือข้อมูลตัวอย่างจริง) จากนั้นผมจะพาคุณทำ **Task 7: structured request/response recorder** ต่อ โดยเราจะค่อย ๆ เพิ่มความสามารถทีละชั้นจนได้ forensic recorder เต็มตัวครับ

[1]: https://pptr.dev/guides/installation?utm_source=chatgpt.com "Installation | Puppeteer"
[2]: https://developers.google.com/workspace/sheets/api/guides/values?utm_source=chatgpt.com "Read and write cell values  |  Google Sheets  |  Google for Developers"
