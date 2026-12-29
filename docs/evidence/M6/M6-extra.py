"""Run in a second elevated terminal on the lab PC, alongside M6-extra.csv watch."""
import csv, json, os, time
from datetime import datetime, timezone
from pathlib import Path

def read_state(path):
    for _ in range(10):
        try:
            s=json.loads(path.read_text(encoding="utf-8-sig"))
            if abs(time.time()-path.stat().st_mtime)<5:
                return int(s["measured_active_seconds"]),s["connectivity"],s["service_pid"],s["helper_pid"]
        except (OSError,KeyError,ValueError,TypeError):
            pass
        time.sleep(.25)
    raise SystemExit("Khong doc duoc trang thai moi. Kiem tra Agent va quyen Admin.")

def main():
    path=Path(os.environ["ProgramData"])/"OpenGuardKidsB05"/"status.json"
    root=Path("docs/evidence/M6")
    root.mkdir(exist_ok=True,parents=True)
    out=root/("M6-extra-summary-"+datetime.now().strftime("%Y%m%d-%H%M%S")+".csv")
    print("Mo Observer watch M6-extra.csv o cua so khac truoc khi bat dau.")
    print("Ket qua", out.resolve())
    with out.open("x",encoding="utf-8-sig",newline="") as h:
        w=csv.writer(h)
        w.writerow(["case","start_utc","end_utc","duration_s","U0","U1","delta_s","before","after","service_before","service_after","helper_before","helper_after","note"])
        for name,action in [("Lock","Nhan Win+L ngay sau Enter, cho 120 s roi mo khoa."),("Idle","Khong cham chuot/phim 420 s sau Enter, sau do nhan Enter."),("Sleep S3","Chi thu neu powercfg /a bao co S3. Chon Sleep 120-180 s roi danh thuc.")]:
            print(name, action)
            if input("Enter de bat dau, s de bo qua: ").strip().lower()=="s":
                w.writerow([name]+[""]*12+["skipped"]);h.flush();continue
            a=read_state(path)
            if a[1]!="online" or not a[3]:
                raise SystemExit("Can Child online va Helper truoc khi do. Du lieu cu van duoc giu.")
            start=datetime.now(timezone.utc)
            input("Dang do. Nhan Enter ngay sau khi ket thuc ca thu.")
            end=datetime.now(timezone.utc)
            b=read_state(path)
            sec=(end-start).total_seconds()
            note="check_observer" if a[2:]!=b[2:] or b[1]!="online" or b[0]<a[0] else "manual_boundaries"
            w.writerow([name,start.isoformat(),end.isoformat(),round(sec,3),a[0],b[0],b[0]-a[0],a[1],b[1],a[2],b[2],a[3],b[3],note])
            h.flush()
            print(name,"T =",round(sec,2),"U0 =",a[0],"U1 =",b[0],"delta =",b[0]-a[0],note)
    print("Da luu ket qua. Doi chieu cac moc thu cong voi Observer.")
if __name__=="__main__":
    main()
