(function initAutoNext() {
    // Self-Cleaning: ป้องกันการรัน Script ซ้อนทับกัน
    if (window.autoNextIntervalID) clearInterval(window.autoNextIntervalID);
    if (window.keepAliveIntervalID) clearInterval(window.keepAliveIntervalID);

    console.log("%c[Auto-Next] Observer started. Monitoring for lesson completion...", "color: #4caf50; font-weight: bold; font-size: 14px;");

    // 1. Session Keep-Alive (Heartbeat)
    // ส่ง Request ไปที่ Server ทุกๆ 5 นาที (300,000 ms) เพื่อต่ออายุ Session (หาก Server รองรับ Sliding Timeout)
    window.keepAliveIntervalID = setInterval(() => {
        fetch(window.location.href, { method: 'HEAD' })
            .then(res => {
                if (res.redirected && res.url.includes('/login')) {
                    console.warn("[Auto-Next] ⚠️ Heartbeat detected redirect to login.");
                }
            })
            .catch(() => console.debug("[Auto-Next] Heartbeat failed."));
    }, 5 * 60 * 1000);

    // 2. Main Observer
    window.autoNextIntervalID = setInterval(() => {
        // Guard Clause: ตรวจสอบว่าโดนเด้งมาหน้า Login หรือยัง (รองรับทั้งกรณี SPA Route เปลี่ยน และ URL เปลี่ยน)
        if (window.location.pathname.includes('/login') || document.querySelector('form[action*="login"]')) {
            console.error("%c[Auto-Next] Session expired. Redirected to Login. Stopping script.", "color: #f44336; font-weight: bold; font-size: 14px;");
            clearInterval(window.autoNextIntervalID);
            clearInterval(window.keepAliveIntervalID);
            return; // Terminate execution
        }
        //some() return true when found only 1 in arr
        const isCompleted = Array.from(document.querySelectorAll('h6.MuiTypography-root')).some(
            el => el.textContent.trim() === 'คุณสะสมเวลาเรียนในหัวข้อนี้ครบตามที่กำหนดแล้ว'
        );

        if (!isCompleted) return;
        
        //class=".MuiBadge-invisible" for incomplete lesson

        // THE KEY AUTOMATE CHECK REMAINING LESSONS
        const upcomingLessons = document.querySelectorAll('a[role="menuitem"]:has(.MuiBadge-invisible)');

        if (upcomingLessons.length > 0) {
            const nextLessonTarget = upcomingLessons[0];
            
            if (nextLessonTarget.textContent.includes('แบบทดสอบ')) {
                console.log("%c[Auto-Next] 🏁 Reached 'แบบทดสอบ'. Automation finished. Stopping script.", "color: #9c27b0; font-weight: bold; font-size: 14px;");
                clearInterval(window.autoNextIntervalID);
                clearInterval(window.keepAliveIntervalID);
                return; 
            }
            console.log("%c[Auto-Next] Completion detected. Navigating to the next lesson...", "color: #2196f3; font-weight: bold;");
            clearInterval(window.autoNextIntervalID);
            
            // THE KEY AUTOMATE CLICK  
            nextLessonTarget.click();
            setTimeout(initAutoNext, 3000);
        } else {
            console.log("%c[Auto-Next] All lessons completed or next lesson element not found.", "color: #ff9800; font-weight: bold;");
            clearInterval(window.autoNextIntervalID);
            clearInterval(window.keepAliveIntervalID);
        }
    }, 5000);

    // ฟังก์ชันสำหรับ Manual Override
    window.stopAutoNext = () => {
        clearInterval(window.autoNextIntervalID);
        clearInterval(window.keepAliveIntervalID);
        window.autoNextIntervalID = null;
        window.keepAliveIntervalID = null;
        console.log("%c[Auto-Next] ⏹️ Script forcibly stopped by user.", "color: #f44336; font-weight: bold;");
    };
})(); // () to immmediately call function