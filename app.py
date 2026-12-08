import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import copy,os,math,subprocess,shutil,tempfile,sys
try: import mido
except ImportError: mido=None
try:
 from midi_engine import parse_midi, optimize_range, export_midi, export_track, duration_seconds, shift_track_octave
except Exception:
 parse_midi=optimize_range=export_midi=export_track=duration_seconds=shift_track_octave=None
try:
 from music_analysis import analyze_song
except Exception: analyze_song=None
try:
 from winmm_player import WinMMPlayer, scale_midi_tempo
except Exception: WinMMPlayer=scale_midi_tempo=None
LO,HI=50,86
NAMES=("C","C#","D","D#","E","F","F#","G","G#","A","A#","B")
def pn(p): return f"{NAMES[p%12]}{p//12-1}"
class App:
 def __init__(self,r):
  self.r=r;r.title("Gia Cát Linh × Naraka MIDI Master");r.geometry("1280x780");r.configure(bg="#101923")
  self.mid=None;self.notes=[];self.original_notes=[];self.optimized_notes=None;self.tracknames=[];self.ppq=480;self.zoom=65;self.sel=set();self.undo=[];self.redo=[];self.hidden=set();self.disabled_tracks=set();self.drag=None
  self.panel="#172633";self.fg="#e7f0f5";self.ac="#22b8a5";self.soundfont=None;self.player=None;self.play_temp=None;self.winmm=None;self.speed=tk.StringVar(value="1.0x")
  header=tk.Frame(r,bg="#101923");header.pack(fill="x",padx=16,pady=(10,5))
  tk.Label(header,text="GIA CÁT LINH × NARAKA MIDI MASTER",bg="#101923",fg="#f2f6f8",font=("Segoe UI",17,"bold")).pack(side="left")
  tk.Label(header,text="  •  MIDI Studio | D3–D6 optimizer",bg="#101923",fg="#91a8b5",font=("Segoe UI",9)).pack(side="left",padx=10)
  top=tk.Frame(r,bg=self.panel);top.pack(fill="x",padx=12,pady=(4,6))
  toolbar=tk.Frame(top,bg=self.panel);toolbar.pack(side="left",fill="x",expand=True)
  main_actions=[("Mở MIDI",self.open),("Tối ưu tự động",self.optimize),("Undo  Ctrl+Z",self.undo1),("Redo  Ctrl+Y",self.redo1),("Phát",self.play_edited),("Dừng",self.stop_playback),("Xuất MIDI",self.export)]
  for i,(t,fn) in enumerate(main_actions):
   primary=t in ("Tối ưu tự động","Xuất MIDI")
   tk.Button(toolbar,text=t,command=fn,bg="#1679c8" if primary else "#203544",fg="white",relief="flat",padx=12,pady=7,font=("Segoe UI",9,"bold" if primary else "normal")).pack(side="left",padx=3,pady=5)
  controls=tk.Frame(top,bg=self.panel);controls.pack(side="right",fill="y",padx=8)
  tk.Label(controls,text="Tốc độ",bg=self.panel,fg=self.fg).pack(side="left",padx=(2,4))
  self.speed_box=ttk.Combobox(controls,textvariable=self.speed,values=("0.5x","0.75x","1.0x","1.25x","1.5x","2.0x"),width=6,state="readonly")
  self.speed_box.pack(side="left",pady=6)
  self.status=tk.Label(r,text="Sẵn sàng • Mở file MIDI để bắt đầu",bg="#101923",fg="#91a8b5",anchor="w")
  self.status.pack(fill="x",padx=16,pady=(0,4))
  body=tk.Frame(r,bg="#101923");body.pack(fill="both",expand=True,padx=8,pady=8)
  left=tk.Frame(body,bg=self.panel,width=245);left.pack(side="left",fill="y",padx=(0,8));left.pack_propagate(False)
  tk.Label(left,text="TRACKS",bg=self.panel,fg=self.ac).pack(anchor="w",padx=10,pady=10)
  self.tree=ttk.Treeview(left,columns=("count","range"),show="tree headings")
  self.tree.heading("#0",text="Track");self.tree.heading("count",text="Nốt");self.tree.heading("range",text="Dải")
  self.tree.column("#0",width=115);self.tree.column("count",width=40);self.tree.column("range",width=75);self.tree.pack(fill="both",expand=True,padx=6);self.tree.bind("<<TreeviewSelect>>",lambda e:self.draw())
  for t,f in [("Ẩn/hiện track",self.toggle),("Bật/tắt track",self.toggle_enabled),("Track +1 octave",lambda:self.shift(1)),("Track -1 octave",lambda:self.shift(-1))]:
   tk.Button(left,text=t,command=f,bg="#203544",fg=self.fg,relief="flat").pack(fill="x",padx=7,pady=4)
  self.vars=[tk.StringVar(value=x) for x in ("60","90","240")]
  for label,var in zip(("Pitch MIDI (50–86)","Velocity","Độ dài tick"),self.vars):
   row=tk.Frame(left,bg=self.panel);row.pack(fill="x",padx=8,pady=3)
   tk.Label(row,text=label,bg=self.panel,fg=self.fg,width=13,anchor="w").pack(side="left")
   tk.Entry(row,textvariable=var,width=7,bg="#203544",fg=self.fg,insertbackground="white",relief="flat").pack(side="right")
  tk.Button(left,text="Áp dụng thông số",command=self.apply,bg=self.ac,relief="flat").pack(fill="x",padx=7,pady=8)
  notebook=ttk.Notebook(body);notebook.pack(side="left",fill="both",expand=True)
  right=tk.Frame(notebook,bg=self.panel);edit_tab=tk.Frame(notebook,bg=self.panel)
  notebook.add(right,text="Piano Roll");notebook.add(edit_tab,text="Chỉnh sửa / báo cáo")
  tk.Label(right,text="D3–D6  •  Ctrl+click: chọn nhiều  •  Kéo nốt để đổi cao độ/thời điểm",bg=self.panel,fg=self.ac,pady=8).pack(fill="x")
  area=tk.Frame(right);area.pack(fill="both",expand=True)
  self.c=tk.Canvas(area,bg="#0c151d",highlightthickness=0);self.h=ttk.Scrollbar(area,orient="horizontal",command=self.c.xview);self.v=ttk.Scrollbar(area,orient="vertical",command=self.c.yview)
  self.c.configure(xscrollcommand=lambda *args:(self.h.set(*args),self.draw_overview()),yscrollcommand=self.v.set);self.c.grid(row=0,column=0,sticky="nsew");self.v.grid(row=0,column=1,sticky="ns");self.h.grid(row=1,column=0,sticky="ew")
  self.overview=tk.Canvas(right,height=54,bg="#0a131a",highlightthickness=0,cursor="hand2")
  self.overview.pack(fill="x",padx=6,pady=(4,2));self.overview.bind("<Button-1>",self.overview_seek);self.overview.bind("<Configure>",lambda e:self.draw_overview())
  area.rowconfigure(0,weight=1);area.columnconfigure(0,weight=1)
  self.c.bind("<Button-1>",self.down);self.c.bind("<B1-Motion>",self.move);self.c.bind("<ButtonRelease-1>",self.up);self.c.bind("<Double-Button-1>",self.add_at);self.c.bind("<Control-MouseWheel>",self.wheel);self.c.bind("<Configure>",lambda e:self.draw())
  r.bind("<Control-o>",lambda e:self.open());r.bind("<Control-z>",lambda e:self.undo1());r.bind("<Control-y>",lambda e:self.redo1());r.bind("<Delete>",lambda e:self.delete());r.bind("<Control-equal>",lambda e:self.zoom_by(5));r.bind("<Control-minus>",lambda e:self.zoom_by(-5))
  tk.Label(right,text="Kéo nốt: đổi cao độ/thời điểm • Kéo mép phải: đổi độ dài • Nhấp đúp vùng trống: thêm nốt",bg=self.panel,fg="#91a8b5",pady=7).pack(fill="x")
  editbar=tk.Frame(edit_tab,bg=self.panel);editbar.pack(fill="x",padx=12,pady=12)
  edit_actions=[("Thêm nốt",self.add),("Xóa nốt",self.delete),("Transpose −1",lambda:self.transpose_selected(-1)),("Transpose +1",lambda:self.transpose_selected(1)),("Velocity −",lambda:self.velocity_selected(-5)),("Velocity +",lambda:self.velocity_selected(5)),("Quantize 1/8",self.quantize),("Fit toàn bài",self.fit),("Phân tích hòa âm",self.analyze),("Báo cáo",self.report),("Phát bản gốc",self.play_original),("Phát bản tối ưu",self.play_optimized),("Phát bản chỉnh sửa",self.play_edited),("Chọn tiếng SF2",self.choose_soundfont),("Xuất gốc",self.export_original),("Xuất tối ưu",self.export_optimized),("Xuất track",self.export_track)]
  for i,(label,fn) in enumerate(edit_actions):
   tk.Button(editbar,text=label,command=fn,bg="#203544",fg=self.fg,relief="flat",padx=10,pady=8).grid(row=i//4,column=i%4,sticky="ew",padx=4,pady=4)
  for col in range(4):editbar.columnconfigure(col,weight=1)
  tk.Label(edit_tab,text="Chỉnh sửa nốt đang chọn",bg=self.panel,fg=self.ac,font=("Segoe UI",11,"bold")).pack(anchor="w",padx=16,pady=(12,4))
  tk.Label(edit_tab,text="Chọn một hoặc nhiều nốt trong Piano Roll. Có thể chỉnh pitch, velocity và độ dài ở bảng TRACKS bên trái; các lệnh transpose, velocity và quantize áp dụng cho vùng chọn.",bg=self.panel,fg="#91a8b5",wraplength=760,justify="left").pack(anchor="w",padx=16)
 def snap(self):self.undo.append(copy.deepcopy(self.notes));self.undo=self.undo[-80:];self.redo=[]
 def open(self):
  self.stop_playback()
  if mido is None:messagebox.showerror("Thiếu thư viện","Chạy START.bat để cài mido.");return
  p=filedialog.askopenfilename(filetypes=[("MIDI","*.mid *.midi")])
  if not p:return
  try:
   self.mid=mido.MidiFile(p);self.ppq=self.mid.ticks_per_beat;parsed,self.tracknames=parse_midi(self.mid);self.notes=[n.as_dict() for n in parsed];self.original_notes=copy.deepcopy(self.notes);self.optimized_notes=None
   self.sel=set();self.undo=[];self.redo=[];self.hidden=set();self.disabled_tracks=set();self.status.config(text=os.path.basename(p));self.refresh();self.fit()
  except Exception as e:messagebox.showerror("Lỗi mở MIDI",str(e))
 def vis(self):return [n for n in self.notes if n["track"] not in self.hidden]
 def refresh(self):
  self.tree.delete(*self.tree.get_children())
  for i,name in enumerate(self.tracknames):
   a=[n for n in self.notes if n["track"]==i];rg=pn(min(x["pitch"] for x in a))+"–"+pn(max(x["pitch"] for x in a)) if a else "—"
   self.tree.insert("","end",iid=str(i),text=(name+"  [TẮT]" if i in self.disabled_tracks else name),values=(len(a),rg))
  self.draw()
 def draw(self):
  if not hasattr(self,"c"):return
  c=self.c;c.delete("all");ns=self.vis();end=max([n["start"]+n["dur"] for n in ns] or [self.ppq*8]);beats=max(8,math.ceil(end/self.ppq)+2);W=58+beats*self.zoom;H=26+37*18;c.configure(scrollregion=(0,0,W,H))
  for i in range(37):
   p=HI-i;y=26+i*18;c.create_rectangle(0,y,W,y+18,fill="#14222d" if p%12 in (1,3,6,8,10) else "#101c26",outline="#263744");c.create_text(50,y+9,text=pn(p),fill="#91a8b5",anchor="e",font=("Segoe UI",8))
  for b in range(beats+1):
   x=58+b*self.zoom;c.create_line(x,26,x,H,fill="#496170" if b%4==0 else "#2b3e4b")
   if b%4==0:c.create_text(x+3,8,text=str(b),fill="#91a8b5",anchor="nw")
  for i,n in enumerate(ns):
   x=58+n["start"]/self.ppq*self.zoom;w=max(5,n["dur"]/self.ppq*self.zoom);y=28+(HI-n["pitch"])*18
   c.create_rectangle(x,y,x+w,y+14,fill="#f0b34d" if i in self.sel else ("#52636d" if n["track"] in self.disabled_tracks else "#247f91"),outline="#55cbbb")
  self.draw_overview(end)
 def draw_overview(self,end=None):
  if not hasattr(self,"overview"):return
  c=self.overview;c.delete("all");ns=self.vis()
  end=max([n["start"]+n["dur"] for n in self.notes] or [self.ppq*4]) if end is None else end
  width=max(1,c.winfo_width());height=max(1,c.winfo_height());usable=max(1,width-12)
  c.create_line(6,height-8,width-6,height-8,fill="#415968")
  for n in ns:
   x=6+(n["start"]/max(1,end))*usable;w=max(1,n["dur"]/max(1,end)*usable)
   y=5+(HI-n["pitch"])/36*(height-18)
   c.create_line(x,y,min(width-6,x+w),y,fill="#39b8a8",width=2)
  try:
   left,right=self.c.xview()
   c.create_rectangle(6+left*usable,3,6+right*usable,height-5,outline="#f0b34d",width=2)
  except Exception:pass
 def overview_seek(self,event):
  width=max(1,self.overview.winfo_width()-12);fraction=max(0,min(1,(event.x-6)/width))
  self.c.xview_moveto(fraction);self.draw_overview()
 def fit(self):
  if not self.mid:return
  end=max([n["start"]+n["dur"] for n in self.notes] or [self.ppq*4]);self.zoom=max(18,min(130,(self.c.winfo_width()-90)/(end/self.ppq+1)));self.draw();self.c.xview_moveto(0);self.c.yview_moveto(0);self.draw_overview()
 def wheel(self,e):self.zoom_by(5 if e.delta>0 else -5)
 def zoom_by(self,delta):self.zoom=max(18,min(150,self.zoom+delta));self.draw()
 def hit(self,e):
  x=self.c.canvasx(e.x);y=self.c.canvasy(e.y);ns=self.vis()
  for i in range(len(ns)-1,-1,-1):
   n=ns[i];nx=58+n["start"]/self.ppq*self.zoom;nw=max(5,n["dur"]/self.ppq*self.zoom);ny=28+(HI-n["pitch"])*18
   if nx<=x<=nx+nw and ny<=y<=ny+14:return i,n,x>nx+nw-7
  return None,None,False
 def down(self,e):
  i,n,edge=self.hit(e)
  if n is None:self.sel=set();self.draw();return
  if e.state&4:self.sel.symmetric_difference_update({i})
  elif i not in self.sel:self.sel={i}
  self.drag=(self.c.canvasx(e.x),self.c.canvasy(e.y),edge,i,copy.deepcopy(self.notes));self.vars[0].set(str(n["pitch"]));self.vars[1].set(str(n["vel"]));self.vars[2].set(str(n["dur"]));self.draw()
 def move(self,e):
  if not self.drag:return
  x,y,edge,idx,before=self.drag;dt=round((self.c.canvasx(e.x)-x)/self.zoom*self.ppq);dp=round(-(self.c.canvasy(e.y)-y)/18)
  for i in self.sel:
   if i>=len(self.vis()):continue
   n=self.vis()[i];old=before[next(j for j,xn in enumerate(self.notes) if xn is n)]
   if edge and i==idx:n["dur"]=max(1,old["dur"]+dt)
   else:n["start"]=max(0,old["start"]+dt);n["pitch"]=max(LO,min(HI,old["pitch"]+dp))
  self.draw()
 def up(self,e):
  if self.drag:
   before=self.drag[4]
   if before!=self.notes:self.undo.append(before);self.redo=[]
   self.drag=None;self.refresh()
 def selected_track(self):
  s=self.tree.selection();return int(s[0]) if s else (0 if self.tracknames else None)
 def add(self):
  t=self.selected_track()
  if t is None:return
  self.snap();st=max([n["start"]+n["dur"] for n in self.notes if n["track"]==t] or [0]);self.notes.append(dict(track=t,pitch=60,start=st,dur=self.ppq//2,vel=90,channel=0));self.refresh()
 def add_at(self,event):
  if not self.mid:return
  _,hit_note,_=self.hit(event)
  if hit_note is not None:return
  track=self.selected_track()
  if track is None:return
  x=self.c.canvasx(event.x);y=self.c.canvasy(event.y)
  pitch=HI-int((y-28)//18)
  if not LO<=pitch<=HI:return
  tick=max(0,round(max(0,x-58)/self.zoom*self.ppq))
  grid=max(1,self.ppq//4);tick=round(tick/grid)*grid
  self.snap();note={"track":track,"pitch":pitch,"start":tick,"dur":max(1,self.ppq//2),"vel":90,"channel":0}
  self.notes.append(note);self.sel={len(self.vis())-1};self.refresh()
  self.status.config(text=f"Đã thêm nốt {pn(pitch)} tại phách {tick/self.ppq:.2f}")
 def delete(self):
  if not self.sel:return
  self.snap();ns=self.vis();ids={id(ns[i]) for i in self.sel if i<len(ns)};self.notes=[n for n in self.notes if id(n) not in ids];self.sel=set();self.refresh()
 def apply(self):
  try:p=max(LO,min(HI,int(self.vars[0].get())));v=max(1,min(127,int(self.vars[1].get())));d=max(1,int(self.vars[2].get()))
  except ValueError:messagebox.showerror("Lỗi","Các giá trị phải là số nguyên.");return
  if not self.sel:return
  self.snap();visible=self.vis()
  for i in self.sel:
   if 0<=i<len(visible):visible[i].update(pitch=p,vel=v,dur=d)
  self.refresh()
 def optimize(self):
  if not self.notes:return
  self.snap();count=optimize_range(self.notes,LO,HI);self.optimized_notes=copy.deepcopy(self.notes);self.refresh()
  messagebox.showinfo("Hoàn tất",f"Đã dịch octave {count} nốt vào MIDI 50–86. Ưu tiên giữ quãng chung cho các nốt đồng thời và hạn chế đổi octave giữa các nốt liên tiếp. Không xóa nốt.")
 def transpose_selected(self,semitones):
  if not self.sel:return
  visible=self.vis();self.snap()
  for i in self.sel:
   if 0<=i<len(visible):visible[i]["pitch"]=max(LO,min(HI,visible[i]["pitch"]+semitones))
  self.refresh()
 def velocity_selected(self,delta):
  if not self.sel:return
  visible=self.vis();self.snap()
  for i in self.sel:
   if 0<=i<len(visible):visible[i]["vel"]=max(1,min(127,visible[i]["vel"]+delta))
  self.refresh()
 def quantize(self):
  if not self.sel:return
  visible=self.vis();grid=max(1,self.ppq//2);self.snap()
  for i in self.sel:
   if 0<=i<len(visible):
    n=visible[i];n["start"]=max(0,round(n["start"]/grid)*grid)
  self.refresh()
 def toggle(self):
  t=self.selected_track()
  if t is None:return
  self.hidden.symmetric_difference_update({t});self.sel=set();self.draw()
 def toggle_enabled(self):
  t=self.selected_track()
  if t is None:return
  if t in self.disabled_tracks:self.disabled_tracks.remove(t)
  else:self.disabled_tracks.add(t)
  self.refresh()
  self.status.config(text=f"Track {t+1}: "+("tắt khỏi phát/xuất" if t in self.disabled_tracks else "đã bật"))
 def active_notes(self):
  return [n for n in self.notes if n["track"] not in self.disabled_tracks]
 def shift(self,direction=1):
  t=self.selected_track()
  if t is None:return
  self.snap();count=shift_track_octave(self.notes,t,direction) if shift_track_octave else 0;self.refresh();self.status.config(text=f"Track {t+1}: dịch octave {count} nốt")
 def undo1(self):
  if self.undo:self.redo.append(copy.deepcopy(self.notes));self.notes=self.undo.pop();self.sel=set();self.refresh()
 def redo1(self):
  if self.redo:self.undo.append(copy.deepcopy(self.notes));self.notes=self.redo.pop();self.sel=set();self.refresh()
 def analyze(self):
  if not self.notes:messagebox.showinfo("Phân tích hòa âm","Hãy mở một file MIDI trước.");return
  if not analyze_song:messagebox.showerror("Thiếu mô-đun","Không tìm thấy music_analysis.py");return
  meter=(4,4)
  for tr in self.mid.tracks:
   sig=next((m for m in tr if m.type=="time_signature"),None)
   if sig:meter=(sig.numerator,sig.denominator);break
  result=analyze_song(self.notes,self.ppq,*meter)
  lines=["PHÂN TÍCH GIAI ĐIỆU VÀ HÒA ÂM","="*48,f"Tông ước lượng: {result['key']} (độ phân biệt: {result['confidence']}%)",f"Nhịp dùng để chia ô: {result['meter']}","","VAI TRÒ CÁC TRACK"]
  for r in result["roles"]:
   name=self.tracknames[r["track"]] if r["track"]<len(self.tracknames) else f"Track {r['track']+1}";lines.append(f"{r['track']+1}. {name}: {r['role']} | {r['count']} nốt | {r['range']}")
  lines+=["","HỢP ÂM ƯỚC LƯỢNG THEO Ô NHỊP"]+[f"Ô {c['bar']}: {c['name']} — độ khớp {c['fit']}%" for c in result["chords"][:64]] or ["Chưa đủ dữ liệu để ước lượng hợp âm."]
  lines+=["","GỢI Ý"]+result["notes"]+["","Lưu ý: đây là phân tích thống kê hỗ trợ, không phải bản phối/hòa âm được xác nhận bởi nhạc công."]
  win=tk.Toplevel(self.r);win.title("Phân tích hòa âm");win.geometry("720x620");win.configure(bg=self.panel)
  box=tk.Text(win,bg="#0c151d",fg=self.fg,insertbackground="white",relief="flat",wrap="word",font=("Consolas",10));box.pack(fill="both",expand=True,padx=10,pady=10);box.insert("1.0","\n".join(lines));box.configure(state="disabled")
 def choose_soundfont(self):
  p=filedialog.askopenfilename(title="Chọn SoundFont",filetypes=[("SoundFont","*.sf2 *.sf3"),("Tất cả tệp","*.*")])
  if p:self.soundfont=p;self.status.config(text="SoundFont: "+os.path.basename(p))
 def play_original(self):
  if not self.mid:messagebox.showinfo("Phát MIDI gốc","Hãy mở file MIDI trước.");return
  self._play_midi(self.mid,edited=False)
 def play_optimized(self):
  if not self.mid:messagebox.showinfo("Phát bản tối ưu","Hãy mở file MIDI trước.");return
  if self.optimized_notes is None:messagebox.showinfo("Chưa có bản tối ưu","Hãy chạy Tối ưu D3–D6 trước.");return
  self._play_midi(self.mid,edited=True,notes_override=self.optimized_notes)
 def play_edited(self):
  if not self.mid:messagebox.showinfo("Phát MIDI đã chỉnh sửa","Hãy mở file MIDI trước.");return
  self._play_midi(self.mid,edited=True)
 def _play_midi(self,source_mid,edited=False,notes_override=None):
  self.stop_playback();use_sf=bool(self.soundfont and os.path.isfile(self.soundfont) and (shutil.which("fluidsynth") or shutil.which("fluidsynth.exe")))
  if sys.platform.startswith("win") and WinMMPlayer and not use_sf:
   try:
    self._temporary_preview_path(source_mid,edited,notes_override);preview=mido.MidiFile(self.play_temp);self.winmm=WinMMPlayer();self.winmm.play(preview,speed=float(self.speed.get().rstrip("x")))
    self.status.config(text="Đang phát bản "+("đã chỉnh sửa" if edited else "gốc")+" qua MIDI Windows");self.r.after(250,self._poll_winmm);return
   except Exception as e:
    self.stop_playback();messagebox.showerror("Không mở được MIDI Windows",str(e)+"\n\nKiểm tra thiết bị phát MIDI của Windows hoặc chọn FluidSynth + SoundFont.");return
  exe=shutil.which("fluidsynth") or shutil.which("fluidsynth.exe")
  if not use_sf or not exe:
   messagebox.showwarning("Chưa có thiết bị phát MIDI","Trên Windows, ứng dụng dùng MIDI mặc định của hệ thống. Trên hệ điều hành khác, hãy chọn file .sf2/.sf3 và cài FluidSynth.");return
  try:
   self._temporary_preview_path(source_mid,edited,notes_override)
   speed=float(self.speed.get().rstrip("x"))
   if scale_midi_tempo and speed!=1.0:
    scaled=scale_midi_tempo(mido.MidiFile(self.play_temp),speed);scaled.save(self.play_temp)
   args=[exe,"-ni","-g","0.8",self.soundfont,self.play_temp]
   if sys.platform.startswith("win"):args[1:1]=["-a","dsound"]
   self.player=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);self.status.config(text="Đang phát bản "+("đã chỉnh sửa" if edited else "gốc")+" qua FluidSynth");self.r.after(500,self._poll_player)
  except Exception as e:self.stop_playback();messagebox.showerror("Không phát được MIDI",str(e))
 def _temporary_preview_path(self,source_mid,edited,notes_override=None):
  fd,path=tempfile.mkstemp(suffix=".mid",prefix="naraka_preview_");os.close(fd)
  try:
   if edited:export_midi(source_mid,notes_override if notes_override is not None else self.active_notes(),path)
   else:source_mid.save(path)
  except Exception:
   try:os.remove(path)
   except OSError:pass
   raise
  self.play_temp=path;return path
 def _poll_winmm(self):
  if self.winmm and self.winmm._thread and not self.winmm._thread.is_alive():
   error=self.winmm.error;self.winmm.close();self.winmm=None
   if error:messagebox.showerror("Lỗi phát MIDI",str(error));self.status.config(text="Phát MIDI bị lỗi")
   else:self.status.config(text="Đã phát xong")
   if self.play_temp and os.path.exists(self.play_temp):
    try:os.remove(self.play_temp)
    except OSError:pass
   self.play_temp=None
  elif self.winmm:self.r.after(250,self._poll_winmm)
 def _poll_player(self):
  if self.player and self.player.poll() is not None:
   self.player=None
   if self.play_temp and os.path.exists(self.play_temp):
    try:os.remove(self.play_temp)
    except OSError:pass
   self.play_temp=None;self.status.config(text="Đã phát xong")
  elif self.player:self.r.after(500,self._poll_player)
 def stop_playback(self):
  if self.winmm:
   try:self.winmm.close()
   except Exception:pass
   self.winmm=None
  if self.player:
   try:self.player.terminate();self.player.wait(timeout=2)
   except Exception:
    try:self.player.kill()
    except Exception:pass
   self.player=None
  if self.play_temp and os.path.exists(self.play_temp):
   try:os.remove(self.play_temp)
   except OSError:pass
  self.play_temp=None
  if hasattr(self,"status") and self.status.winfo_exists():self.status.config(text="Đã dừng phát")
 def report(self):
  if not self.mid:messagebox.showinfo("Báo cáo","Hãy mở một file MIDI trước.");return
  total=max([n["start"]+n["dur"] for n in self.notes] or [0]);tempo=500000
  for tr in self.mid.tracks:
   for msg in tr:
    if msg.type=="set_tempo":tempo=msg.tempo;break
  seconds=duration_seconds(self.mid) if duration_seconds else (mido.tick2second(total,self.ppq,tempo) if mido else 0)
  paired=list(zip(self.original_notes,self.notes))
  deltas=[int(n["pitch"])-int(o["pitch"]) for o,n in paired]
  octave_up=sum(d>0 and d%12==0 for d in deltas);octave_down=sum(d<0 and d%12==0 for d in deltas)
  other_pitch_edits=sum(d%12!=0 for d in deltas)
  removed=max(0,len(self.original_notes)-len(self.notes));added=max(0,len(self.notes)-len(self.original_notes))
  original_pitches=[n["pitch"] for n in self.original_notes];final_pitches=[n["pitch"] for n in self.notes]
  original_range=f"{pn(min(original_pitches))}–{pn(max(original_pitches))}" if original_pitches else "—"
  final_range=f"{pn(min(final_pitches))}–{pn(max(final_pitches))}" if final_pitches else "—"
  lines=["BÁO CÁO MIDI","="*48,f"Số track: {len(self.tracknames)}",f"Số nốt gốc: {len(self.original_notes)}",f"Số nốt hiện tại: {len(self.notes)}",f"Tempo tham chiếu: {round(60000000/tempo,2)} BPM",f"Thời lượng ước tính: {int(seconds//60):02d}:{seconds%60:05.2f}",f"Vùng mục tiêu: D3–D6 (MIDI {LO}–{HI})",f"Dải cao độ gốc: {original_range}",f"Dải cao độ hiện tại: {final_range}","","SO SÁNH CHỈNH SỬA",f"Dịch octave lên: {octave_up} nốt",f"Dịch octave xuống: {octave_down} nốt",f"Thay đổi cao độ không theo octave: {other_pitch_edits} nốt",f"Số nốt bị xóa: {removed}",f"Số nốt được thêm: {added}","Transpose toàn cục: 0 semitone (bộ tối ưu không tự transpose)","","CHI TIẾT TRACK"]
  for i,name in enumerate(self.tracknames):
   ns=[n for n in self.notes if n["track"]==i];orig=[n for n in self.original_notes if n["track"]==i]
   rg=f"{pn(min(n['pitch'] for n in ns))}–{pn(max(n['pitch'] for n in ns))}" if ns else "—"
   org=f"{pn(min(n['pitch'] for n in orig))}–{pn(max(n['pitch'] for n in orig))}" if orig else "—"
   outside=sum(not (LO<=n["pitch"]<=HI) for n in ns)
   lines.append(f"{i+1}. {name}: {len(ns)} nốt | gốc {org} → hiện tại {rg} | ngoài dải: {outside} | {'TẮT' if i in self.disabled_tracks else 'BẬT'}")
  lines+=["","Thời lượng được tính theo toàn bộ các mốc thay đổi tempo. Báo cáo so sánh theo thứ tự nốt của MIDI; nếu đã thêm/xóa nốt thì các thống kê dịch cao độ là ước lượng."]
  win=tk.Toplevel(self.r);win.title("Báo cáo MIDI");win.geometry("650x540");win.configure(bg=self.panel)
  box=tk.Text(win,bg="#0c151d",fg=self.fg,insertbackground="white",relief="flat",wrap="word",font=("Consolas",10));box.pack(fill="both",expand=True,padx=10,pady=10);box.insert("1.0","\n".join(lines));box.configure(state="disabled")
 def export_track(self):
  if not self.mid:return
  ti=self.selected_track()
  if ti is None:return
  p=filedialog.asksaveasfilename(defaultextension=".mid",filetypes=[("MIDI","*.mid")],initialfile=f"Track_{ti+1}.mid")
  if not p:return
  try:export_track(self.mid,self.notes,ti,p);messagebox.showinfo("Xuất track",f"Đã xuất và xác minh track {ti+1}:\n{p}")
  except Exception as e:
   if os.path.isfile(p):messagebox.showwarning("File đã được lưu – cần kiểm tra",f"File đã được tạo tại:\n{p}\n\nNhưng bước xác minh gặp vấn đề:\n{e}")
   else:messagebox.showerror("Không thể xuất track",str(e))
 def _export_snapshot(self,notes,filename,title):
  if not self.mid:return
  p=filedialog.asksaveasfilename(defaultextension=".mid",filetypes=[("MIDI","*.mid")],initialfile=filename)
  if not p:return
  try:export_midi(self.mid,notes,p);messagebox.showinfo(title,"Đã xuất và xác minh dữ liệu MIDI thành công:\n"+p)
  except Exception as e:
   if os.path.isfile(p):messagebox.showwarning("File đã được lưu – cần kiểm tra",f"File đã được tạo tại:\n{p}\n\nNhưng bước xác minh gặp vấn đề:\n{e}")
   else:messagebox.showerror("Không thể xuất MIDI",str(e))
 def export_original(self):
  self._export_snapshot(self.original_notes,"NARAKA_original.mid","Xuất bản gốc")
 def export_optimized(self):
  if self.optimized_notes is None:
   messagebox.showinfo("Chưa có bản tối ưu","Hãy chạy Tối ưu D3–D6 trước.");return
  self._export_snapshot(self.optimized_notes,"NARAKA_optimized.mid","Xuất bản tối ưu")
 def export(self):
  if not self.mid:return
  self._export_snapshot(self.active_notes(),"NARAKA_manual_edit.mid","Xuất bản hiện tại")
if __name__=="__main__":
 root=tk.Tk();app=App(root);root.protocol("WM_DELETE_WINDOW",lambda:(app.stop_playback(),root.destroy()));root.mainloop()
