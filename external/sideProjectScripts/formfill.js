/**
 * formfill.js — Direct Submit Strategy
 *
 * แทนที่จะ click radio ทีละอัน สคริปต์นี้จะ inject hidden inputs ทั้งหมด
 * เพื่อจำลองสถานะ p.5 (หน้าสุดท้ายก่อน submit) แล้วยิง form.submit() ตรงๆ
 *
 * USAGE:
 *  1. เปิด Google Form ใน browser (หน้าแรก หรือหน้าไหนก็ได้)
 *  2. F12 → Console → paste แล้วกด Enter
 *  3. Form จะ submit ทันที ข้ามทุกหน้า
 *
 * NOTE: Google Forms ไม่ validate server-side ว่าคลิกผ่านทุกหน้าหรือไม่
 *       ขอแค่ POST body ถูกต้องก็พอ
 */

(function submitDirect() {

  // ─────────────────────────────────────────────────────────
  // SECTION 1: คำตอบทั้งหมด (entry ID → value)
  // ดึงมาจาก partialResponse ใน p.5 form HTML
  // ─────────────────────────────────────────────────────────
  const ANSWERS = {
    'entry.921656240':  'ชาย',
    'entry.29409891':   '26 - 35 ปี',
    'entry.1633986701': 'ระดับปฏิบัติการ',
    'entry.241072200':  'ส่วนกลาง',
    'entry.86581167':   'ปริญญาโท',
    'entry.1762950036': '4',
    'entry.867659207':  '4',
    'entry.89518932':   'เห็นด้วย',
    'entry.413888361':  'เห็นด้วย',
    'entry.1542394053': 'เห็นด้วย',
    'entry.43926407':   'เห็นด้วย',
    'entry.1217056439': 'เห็นด้วย',
    'entry.1251246453': 'เห็นด้วย',
    'entry.694207695':  'เห็นด้วย',
    'entry.423394125':  'เห็นด้วย',
    'entry.1913517576': 'เห็นด้วย',
    'entry.771289544':  'เห็นด้วย',
    'entry.1358248925': 'เห็นด้วย',
    'entry.791556882':  '',  // ข้อเสนอแนะเพิ่มเติม (text, optional — เว้นว่างได้)
  };

  // pageHistory จาก p.5 form (0,1,2,...,N)
  // แก้ตรงนี้ถ้าฟอร์มอื่นมีจำนวนหน้าต่างกัน
  const PAGE_HISTORY = '0,1,2,3,4,5';

  // ─────────────────────────────────────────────────────────
  // SECTION 2: หา form element ในหน้าปัจจุบัน
  // ─────────────────────────────────────────────────────────
  const form = document.querySelector('form#mG61Hd');
  if (!form) {
    console.error('[formfill] ❌ ไม่พบ form#mG61Hd — ตรวจสอบว่าเปิด Google Form อยู่');
    return;
  }

  // ─────────────────────────────────────────────────────────
  // SECTION 3: ดึง session values จากหน้าปัจจุบัน
  // fbzx  = session seed ที่ Google generate มาต่อ submission
  // dlut  = timestamp draft
  // ─────────────────────────────────────────────────────────
  const fbzxInput = form.querySelector('input[name="fbzx"]');
  const dlutInput = form.querySelector('input[name="dlut"]');

  if (!fbzxInput) {
    console.error('[formfill] ❌ ไม่พบ fbzx — Google Forms session อาจยังไม่โหลดเสร็จ');
    return;
  }

  const fbzx = fbzxInput.value;
  console.log(`[formfill] Session fbzx: ${fbzx}`);

  // ─────────────────────────────────────────────────────────
  // SECTION 4: ลบ entry inputs เก่าทั้งหมดออก
  // (หน้า p.1 มีแค่บาง entries, เราจะเพิ่มทุก entry ใหม่เอง)
  // ─────────────────────────────────────────────────────────
  form.querySelectorAll('input[name^="entry."]').forEach((el) => el.remove());

  // ─────────────────────────────────────────────────────────
  // SECTION 5: Inject hidden inputs สำหรับทุกคำตอบ
  // ─────────────────────────────────────────────────────────
  for (const [name, value] of Object.entries(ANSWERS)) {
    const input = document.createElement('input');
    input.type  = 'hidden';
    input.name  = name;
    input.value = value;
    form.appendChild(input);
  }
  console.log(`[formfill] Injected ${Object.keys(ANSWERS).length} entry inputs`);

  // ─────────────────────────────────────────────────────────
  // SECTION 6: Build partialResponse
  // Format ที่ Google Forms ต้องการ:
  //   [[[null, <entryId>, ["<value>"], 0], ...], null, "<fbzx>"]
  // ─────────────────────────────────────────────────────────
  const partialEntries = Object.entries(ANSWERS)
    .filter(([, v]) => v !== '')   // ข้ามช่องว่าง
    .map(([name, value]) => {
      const entryId = name.replace('entry.', '');
      return `[null,${entryId},["${value}"],0]`;
    });

  const partialResponse = `[[[${partialEntries.join(',')}],null,"${fbzx}"]`;

  // ─────────────────────────────────────────────────────────
  // SECTION 7: อัปเดต hidden inputs ที่ควบคุม form state
  // ─────────────────────────────────────────────────────────
  function setOrCreate(name, value) {
    let el = form.querySelector(`input[name="${name}"]`);
    if (!el) {
      el = document.createElement('input');
      el.type = 'hidden';
      el.name = name;
      form.appendChild(el);
    }
    el.value = value;
  }

  setOrCreate('pageHistory',       PAGE_HISTORY);
  setOrCreate('partialResponse',   partialResponse);
  setOrCreate('fvv',               '1');
  setOrCreate('submissionTimestamp', '-1');

  // ─────────────────────────────────────────────────────────
  // SECTION 8: Submit form ตรงๆ
  // ─────────────────────────────────────────────────────────
  console.log('[formfill] ✅ Submitting form directly (bypassing all pages)...');
  console.log(`[formfill] pageHistory = ${PAGE_HISTORY}`);
  console.log(`[formfill] partialResponse entries: ${partialEntries.length}`);

  form.submit();

})();
