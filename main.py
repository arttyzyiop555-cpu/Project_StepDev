from ui_app import run_app

if __name__ == "__main__":
    print("=" * 55)
    print("  Step Counter - BWT901")
    print("  เซ็นเซอร์นับก้าว วัดกับ Smartphone")
    print("=" * 55)
    print("\n📌 วิธีใช้:")
    print("1. เปิด BWT901 (กดปุ่มจน LED กระพริบ)")
    print("2. กด 🤖 Auto Connect ในโปรแกรม")
    print("3. กด ▶ Start Recording -> เริ่มเดิน")
    print("4. กรอก step phone -> Update %")
    print("")
    print("📌 หรือใช้ COM port แบบ Manual:")
    print("   ไปที่ การตั้งค่า > บลูทูธฯ > เชื่อมต่อ")
    print("   > Scan Ports > เลือก COM port > Connect\n")
    run_app()
