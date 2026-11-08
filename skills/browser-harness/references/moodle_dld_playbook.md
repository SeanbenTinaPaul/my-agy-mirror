# DLD Moodle LMS (`e-learning.dld.go.th`) Automation Playbook

## 1. Test/Quiz Submission Sequence

To reliably submit any quiz or test (Pre-Test, Post-Test) in DLD Moodle (`https://e-learning.dld.go.th/moodle/`):

### Step 1: Finish Attempt
On the active attempt page (`/mod/quiz/attempt.php`):
```html
<input type="submit" name="next" value="Finish attempt ..." class="mod_quiz-next-nav btn btn-primary">
```
Selector:
```javascript
const nextBtn = document.querySelector('input[type="submit"][name="next"], .submitbtns input[type="submit"], input[value*="Finish attempt"]');
if (nextBtn) nextBtn.click();
```

### Step 2: Submit All and Finish (Summary Page)
On the summary page (`/mod/quiz/summary.php`):
```html
<input type="submit" value="ส่งคำตอบแล้วสิ้นสุดการทำแบบทดสอบ" id="single_button6adb73cd722eb13">
```
Selector:
```javascript
const submitBtn = Array.from(document.querySelectorAll('input[type="submit"], button')).find(b => 
    /ส่งคำตอบแล้วสิ้นสุดการทำแบบทดสอบ/i.test(b.value || b.innerText)
);
if (submitBtn) submitBtn.click();
```

### Step 3: Confirm Modal Dialogue
When Moodle raises the YUI confirmation modal popup:
```html
<input type="button" class="btn btn-primary m-r-1" id="id_yuiconfirmyes-yui_3_17_2_3_1792767162583_6" value="ส่งคำตอบแล้วสิ้นสุดการทำแบบทดสอบ">
```
Selector:
```javascript
const confirmBtn = document.querySelector('input[id^="id_yuiconfirmyes"], .moodle-dialogue-bd input[value*="ส่งคำตอบแล้วสิ้นสุด"]');
if (confirmBtn) confirmBtn.click();
```

### Step 4: Finish Review
On the quiz review page (`/mod/quiz/review.php`):
```html
<a class="mod_quiz-next-nav" href="https://e-learning.dld.go.th/moodle/mod/quiz/view.php?id=...">Finish review</a>
```
Selector:
```javascript
const finishReview = Array.from(document.querySelectorAll('a.mod_quiz-next-nav, a')).find(a => 
    /Finish review|สิ้นสุดการตรวจทาน/i.test(a.innerText)
);
if (finishReview) finishReview.click();
```

---

## 2. Sequential Lesson / Video Clips (EP-by-EP)

In DLD Moodle courses (e.g., Course 17, Course 18, Course 23):
- Video clips / URL activities (`mod/url/view.php?id=...`) are strictly gated sequentially.
- **Rule:** EP2 is locked until EP1 is marked complete; EP3 is locked until EP2 is marked complete, and so on.
- **Completion Mechanism:**
  1. Navigate to the activity URL.
  2. Wait 3 seconds for Moodle's completion event tracker to log the view.
  3. If present, trigger `.urlworkaround a` click.
  4. Return to Section 1 and poll `.autocompletion img` for `completion-auto-y`.
  5. Only advance to the next EP once the previous EP displays `[✔]`.

---

## 3. Chrome Remote Debugging Prompt Auto-Approver (Windows)

On Windows, connecting to Chrome via CDP triggers the security prompt `"Allow remote debugging?"`.
- Handled natively in `browser_harness/windows.py` and `browser_harness/admin.py`:
  - Switches thread desktop to `default` (`user32.SetThreadDesktop`).
  - Finds top-level dialog window titled `"Allow remote debugging?"`.
  - Traverses MSAA / Accessibility tree to target `ROLE_SYSTEM_PUSHBUTTON (43)` named `"Allow"` / `"อนุญาต"`.
  - Invokes `accDoDefaultAction()` and dispatches native hardware mouse click at element coordinates `(cx, cy)`.
  - Runs in < 2.8s silently in the background with zero user interaction required.

---

## 4. Course Gating: Feedback Poll & Certificate Verification (100% Complete)

In DLD Moodle courses (e.g. Course 21):
- **Gating Chain:**
  `Section 1 (Pre-Test & Videos)` ➔ `Section 2 (Post-Test Passed)` ➔ `Section 3 (Evaluation Poll)` ➔ `Section 4 (Certificate)`
- **Post-Test Requirement:** Must achieve a passing grade (typically ≥ 60–80%) to unlock the evaluation poll in Section 3.
- **Evaluation Poll (Section 3):**
  - Select highest rating: `input[type="radio"][value="..."]` (e.g. rating 5 / "เหมาะสมมากที่สุด")
  - Submit: `input[value="บันทึกผลการเลือก"], button`
- **Certificate (Section 4):**
  - Unlocked once Section 3 poll is submitted.
  - Activity type: `mod/simplecertificate/view.php?id=...`
  - Look for definitive indicator terms: `"Get Certificate"`, `"รับประกาศนียบัตร"`, `"พิมพ์ประกาศนียบัตร"`, `"cert_..."`.
  - Click the `"Get Certificate"` button to generate/download the certificate before concluding automation.
