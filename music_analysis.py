"""Conservative, explainable MIDI harmony analysis (no destructive edits)."""
from collections import Counter, defaultdict
import math
PC_NAMES=("C","C#","D","D#","E","F","F#","G","G#","A","A#","B")
MAJOR=(6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88)
MINOR=(6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17)
CHORDS={"maj":(0,4,7),"min":(0,3,7),"dim":(0,3,6),"aug":(0,4,8),"sus2":(0,2,7),"sus4":(0,5,7),"7":(0,4,7,10),"maj7":(0,4,7,11),"min7":(0,3,7,10)}
def _d(n): return n if isinstance(n,dict) else n.as_dict()
def analyze_song(notes,ppq=480,numerator=4,denominator=4):
    """Estimate key, track roles, and bar-level chords. Results are advisory only."""
    ns=[_d(n) for n in notes]
    if not ns: return {"key":"Không xác định","confidence":0.0,"roles":[],"chords":[],"notes":[]}
    hist=[0.0]*12
    stats=defaultdict(lambda:{"count":0,"low":127,"high":0,"duration":0,"pc":Counter(),"register":Counter()})
    for n in ns:
        p,dur,vel=int(n["pitch"]),max(1,int(n["dur"])),int(n.get("vel",80)); weight=math.sqrt(dur)*(0.65+vel/254)
        hist[p%12]+=weight; s=stats[int(n["track"])]
        s["count"]+=1;s["low"]=min(s["low"],p);s["high"]=max(s["high"],p);s["duration"]+=dur;s["pc"][p%12]+=weight;s["register"][p]+=1
    norm=math.sqrt(sum(x*x for x in hist)) or 1; scored=[]
    for root in range(12):
        for mode,profile in (("Trưởng",MAJOR),("Thứ",MINOR)):
            scored.append((sum(hist[(i+root)%12]*profile[i] for i in range(12))/norm,root,mode))
    scored.sort(reverse=True); best=scored[0]; margin=max(0.0,(best[0]-scored[1][0])/max(best[0],1e-9)); roles=[]
    for ti,s in sorted(stats.items()):
        avg=sum(p*c for p,c in s["register"].items())/max(s["count"],1)
        role="Bè trầm" if avg<57 else "Giai điệu / bè cao" if avg>72 else "Đệm / hòa âm"
        roles.append({"track":ti,"count":s["count"],"range":f"{PC_NAMES[s['low']%12]}{s['low']//12-1}–{PC_NAMES[s['high']%12]}{s['high']//12-1}","role":role,"average_pitch":round(avg,1)})
    numerator=max(1,int(numerator));denominator=max(1,int(denominator));bar_ticks=max(1,round(int(ppq)*numerator*4/denominator));bars=defaultdict(Counter)
    for n in ns:
        p=int(n["pitch"]);st=max(0,int(n["start"]));dur=max(1,int(n["dur"]))
        for bar in range(st//bar_ticks,(st+dur-1)//bar_ticks+1):
            overlap=max(1,min(st+dur,(bar+1)*bar_ticks)-max(st,bar*bar_ticks));bars[bar][p%12]+=overlap
    chord_rows=[]
    for bar,counts in sorted(bars.items()):
        if not counts: continue
        ranked=[];total=sum(counts.values()) or 1
        for root in range(12):
            for quality,intervals in CHORDS.items():
                pcs={(root+x)%12 for x in intervals};inside=sum(v for pc,v in counts.items() if pc in pcs);penalty=sum(v for pc,v in counts.items() if pc not in pcs)
                ranked.append((inside-penalty*.42,root,quality,inside/total))
        ranked.sort(reverse=True);_,root,quality,fit=ranked[0]
        chord_rows.append({"bar":bar+1,"name":f"{PC_NAMES[root]} {quality}","fit":round(fit*100)})
    advice=["Phân tích chỉ mang tính gợi ý; chưa tự đổi hợp âm hoặc xóa nốt.","Giữ nguyên cao độ tương đối giữa các bè; chỉ dịch octave khi nốt nằm ngoài D3–D6."]
    if margin<.035: advice.append("Tông chưa rõ: có thể là đoạn chuyển tông, thang âm đặc biệt hoặc dữ liệu chưa đủ.")
    if any(r["role"]=="Bè trầm" for r in roles) and any(r["role"]=="Giai điệu / bè cao" for r in roles): advice.append("Đã nhận diện được ít nhất một vùng bè trầm và một vùng giai điệu/bè cao; nên nghe đối chiếu trước khi chỉnh hòa âm.")
    return {"key":f"{PC_NAMES[best[1]]} {best[2]}","confidence":round(margin*100),"meter":f"{numerator}/{denominator}","roles":roles,"chords":chord_rows,"notes":advice}
