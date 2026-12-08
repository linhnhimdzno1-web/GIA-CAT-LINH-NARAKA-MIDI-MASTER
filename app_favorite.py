import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import copy,os,math,subprocess,shutil,tempfile,sys
try: import mido
except ImportError: mido=None
try:
 from midi_engine import parse_midi, optimize_range, infer_track_roles, export_midi, export_track, duration_seconds, shift_track_octave, filter_enabled_notes, compare_note_edits
except Exception:
 parse_midi=optimize_range=infer_track_roles=export_midi=export_track=duration_seconds=shift_track_octave=filter_enabled_notes=compare_note_edits=None
try:
 from music_analysis import analyze_song
except Exception: analyze_song=None
try:
 from winmm_player import WinMMPlayer, scale_midi_tempo
except Exception: WinMMPlayer=scale_midi_tempo=None
LO,HI=50,86
NAMES=("C","C#","D","D#","E","F","F#","G","G#","A","A#","B")
def pn(p): return f"{NAMES[p%12]}{p//12-1}"
def transpose_notes(notes,semitones,low=0,high=127):
 """Transpose uniformly; reject impossible MIDI pitches instead of distorting intervals."""
 updates=[]
 for note in notes:
  old=int(note["pitch"]);new=old+int(semitones)
  if not low<=new<=high:
   raise ValueError(f"Không thể transpose toàn bài {int(semitones):+d}: có nốt vượt giới hạn MIDI {low}–{high}. Không có nốt nào bị thay đổi.")
  updates.append((note,new))
 changed=0
 for note,new in updates:
  if int(note["pitch"])!=new:note["pitch"]=new;changed+=1
 return changed
class App:
 def __init__(self,r):
  self.r=r
  r.title("Gia Cát Linh x Naraka MIDI Master")
  r.geometry("1440x900")
  r.minsize(1120,720)
  r.configure(bg="#0b121a")
  self.mid=None;self.notes=[];self.original_notes=[];self.optimized_notes=None;self.tracknames=[];self.source_path="";self.ppq=480;self.zoom=65;self.sel=set();self.undo=[];self.redo=[];self.hidden=set();self.disabled_tracks=set();self.drag=None;self.velocity_drag=None;self._live_preview=False;self._live_update_after=None;self._live_restarting=False
  self.bg="#0b121a";self.panel="#111e29";self.panel2="#172a38";self.fg="#e8f1f5";self.muted="#8da4b2";self.ac="#27c6b0";self.blue="#328bd4";self.gold="#e7b65f";self.red="#ed6268"
  self.soundfont=None;self.player=None;self.play_temp=None;self.winmm=None;self.speed=tk.StringVar(value="1.0x")
  style=ttk.Style(r)
  try:style.theme_use("clam")
  except tk.TclError:pass
  style.configure("TNotebook",background=self.bg,borderwidth=0)
  style.configure("TNotebook.Tab",background="#1a2b38",foreground=self.muted,padding=(18,10),font=("Segoe UI",9,"bold"),borderwidth=0)
  style.map("TNotebook.Tab",background=[("selected",self.panel2)],foreground=[("selected",self.ac)])
  style.configure("Treeview",background="#0d1821",foreground=self.fg,fieldbackground="#0d1821",rowheight=30,borderwidth=0,font=("Segoe UI",9))
  style.configure("Treeview.Heading",background="#1b2d3a",foreground="#b8cbd4",relief="flat",font=("Segoe UI",8,"bold"),padding=(6,8))
  style.map("Treeview",background=[("selected","#174e5b")],foreground=[("selected","#ffffff")])
  style.configure("Vertical.TScrollbar",background="#263d4c",troughcolor="#0d1821",bordercolor="#0d1821",arrowcolor="#a8bdc7")
  style.configure("Horizontal.TScrollbar",background="#263d4c",troughcolor="#0d1821",bordercolor="#0d1821",arrowcolor="#a8bdc7")
  style.configure("TCombobox",fieldbackground="#203543",background="#203543",foreground=self.fg,arrowcolor=self.ac,padding=5)
  try:
   from brand_assets import app_icon_path
   icon=app_icon_path()
   if icon and os.path.isfile(icon):r.iconbitmap(icon)
  except Exception:pass
  def button(parent,label,command,kind="secondary",small=False):
   colors={"primary":("#147e78","#ffffff"),"blue":("#246eae","#ffffff"),"secondary":("#203544","#dce8ef"),"danger":("#5a2930","#ffe4e4"),"quiet":(self.panel2,self.muted)}
   bg,fg=colors.get(kind,colors["secondary"])
   return tk.Button(parent,text=label,command=command,bg=bg,fg=fg,activebackground=self.ac,activeforeground="#07141b",relief="flat",bd=0,cursor="hand2",padx=10 if small else 14,pady=6 if small else 8,font=("Segoe UI",8 if small else 9,"bold"),highlightthickness=0)
  # Brand header
  header=tk.Frame(r,bg=self.bg);header.pack(fill="x",padx=18,pady=(13,8))
  mark=tk.Canvas(header,width=38,height=38,bg=self.bg,highlightthickness=0);mark.pack(side="left",padx=(0,10))
  mark.create_oval(2,2,36,36,fill="#143d45",outline="#2bd1bb",width=2)
  mark.create_line(9,24,15,14,21,25,27,11,32,20,fill="#bdf7ed",width=2,smooth=True)
  mark.create_line(9,29,30,29,fill="#2bd1bb",width=2)
  brand=tk.Frame(header,bg=self.bg);brand.pack(side="left",fill="y")
  tk.Label(brand,text="GIA CÁT LINH × NARAKA MIDI MASTER",bg=self.bg,fg="#f1f6f8",font=("Segoe UI",13,"bold")).pack(anchor="w")
  tk.Label(brand,text="MIDI WORKSTATION     /     OPTIMIZE • EDIT • ANALYZE",bg=self.bg,fg=self.muted,font=("Segoe UI",8,"bold")).pack(anchor="w",pady=(1,0))
  tk.Label(header,text="GIA CÁT LINH",bg=self.bg,fg=self.gold,font=("Segoe UI",10,"bold")).pack(side="right",padx=5)
  # Main command deck
  deck=tk.Frame(r,bg=self.panel,highlightthickness=1,highlightbackground="#1c3543");deck.pack(fill="x",padx=14,pady=(0,8))
  leftdeck=tk.Frame(deck,bg=self.panel);leftdeck.pack(side="left",padx=8,pady=6)
  button(leftdeck,"＋  Mở MIDI",self.open,"secondary").pack(side="left",padx=3)
  button(leftdeck,"✦  Tối ưu D3–D6",self.optimize,"primary").pack(side="left",padx=3)
  button(leftdeck,"Fit toàn bài",self.fit,"secondary",True).pack(side="left",padx=3)
  sep=tk.Frame(deck,bg="#2b4351",width=1);sep.pack(side="left",fill="y",pady=10,padx=8)
  transport=tk.Frame(deck,bg=self.panel);transport.pack(side="left",pady=5)
  button(transport,"▶  Bản gốc",self.play_original,"quiet",True).pack(side="left",padx=2)
  button(transport,"▶  Bản tối ưu",self.play_optimized,"secondary",True).pack(side="left",padx=2)
  button(transport,"▶  Bản chỉnh sửa",self.play_edited,"blue",True).pack(side="left",padx=2)
  button(transport,"■  Dừng",self.stop_playback,"danger",True).pack(side="left",padx=2)
  speedbox=tk.Frame(deck,bg=self.panel);speedbox.pack(side="right",padx=12,pady=8)
  tk.Label(speedbox,text="TỐC ĐỘ",bg=self.panel,fg=self.muted,font=("Segoe UI",8,"bold")).pack(side="left",padx=(0,6))
  self.speed_box=ttk.Combobox(speedbox,textvariable=self.speed,values=("0.5x","0.75x","1.0x","1.25x","1.5x","2.0x"),width=7,state="readonly")
  self.speed_box.pack(side="left")
  button(deck,"⇩  Xuất MIDI",self.export,"primary").pack(side="right",padx=8,pady=7)
  # Work area
  body=tk.Frame(r,bg=self.bg);body.pack(fill="both",expand=True,padx=14,pady=(0,8))
  left=tk.Frame(body,bg=self.panel,width=250,highlightthickness=1,highlightbackground="#1c3543");left.pack(side="left",fill="y",padx=(0,10));left.pack_propagate(False)
  tracks_head=tk.Frame(left,bg=self.panel);tracks_head.pack(fill="x",padx=12,pady=(13,7))
  tk.Label(tracks_head,text="TRACKS",bg=self.panel,fg=self.ac,font=("Segoe UI",10,"bold")).pack(side="left")
  tk.Label(tracks_head,text="BẢN NHẠC",bg=self.panel,fg=self.muted,font=("Segoe UI",7,"bold")).pack(side="right")
  treewrap=tk.Frame(left,bg=self.panel);treewrap.pack(fill="both",expand=True,padx=8)
  self.tree=ttk.Treeview(treewrap,columns=("count","range"),show="tree headings",selectmode="browse")
  self.tree.heading("#0",text="Track");self.tree.heading("count",text="Nốt");self.tree.heading("range",text="Dải")
  self.tree.column("#0",width=112,minwidth=82);self.tree.column("count",width=42,anchor="center");self.tree.column("range",width=78,anchor="center")
  treescroll=ttk.Scrollbar(treewrap,orient="vertical",command=self.tree.yview);self.tree.configure(yscrollcommand=treescroll.set)
  self.tree.pack(side="left",fill="both",expand=True);treescroll.pack(side="right",fill="y")
  self.tree.bind("<<TreeviewSelect>>",lambda e:self.draw())
  trackbuttons=tk.Frame(left,bg=self.panel);trackbuttons.pack(fill="x",padx=8,pady=7)
  button(trackbuttons,"Ẩn / hiện",self.toggle,"secondary",True).pack(side="left",fill="x",expand=True,padx=2)
  button(trackbuttons,"Bật / tắt",self.toggle_enabled,"secondary",True).pack(side="left",fill="x",expand=True,padx=2)
  button(trackbuttons,"−12",lambda:self.shift(-1),"secondary",True).pack(side="left",fill="x",expand=True,padx=2)
  button(trackbuttons,"+12",lambda:self.shift(1),"secondary",True).pack(side="left",fill="x",expand=True,padx=2)
  divider=tk.Frame(left,bg="#29404e",height=1);divider.pack(fill="x",padx=12,pady=(5,9))
  tk.Label(left,text="NOTE INSPECTOR",bg=self.panel,fg=self.ac,font=("Segoe UI",9,"bold")).pack(anchor="w",padx=12,pady=(0,7))
  self.vars=[tk.StringVar(value=x) for x in ("60","90","240")]
  for label,var in zip(("Cao độ (MIDI)","Velocity","Độ dài (tick)"),self.vars):
   row=tk.Frame(left,bg=self.panel);row.pack(fill="x",padx=12,pady=4)
   tk.Label(row,text=label,bg=self.panel,fg=self.muted,font=("Segoe UI",8),width=14,anchor="w").pack(side="left")
   ent=tk.Entry(row,textvariable=var,width=8,bg="#203543",fg=self.fg,insertbackground="white",relief="flat",justify="center",font=("Segoe UI",9))
   ent.pack(side="right",ipady=4)
  button(left,"Áp dụng cho nốt chọn",self.apply,"blue",True).pack(fill="x",padx=12,pady=(8,12))
  # Main editor tabs
  notebook=ttk.Notebook(body);notebook.pack(side="left",fill="both",expand=True)
  right=tk.Frame(notebook,bg=self.panel);report_tab=tk.Frame(notebook,bg=self.panel)
  notebook.add(right,text="  PIANO ROLL  ");notebook.add(report_tab,text="  BÁO CÁO MIDI  ")
  editorhead=tk.Frame(right,bg=self.panel);editorhead.pack(fill="x",padx=13,pady=(11,8))
  titlecol=tk.Frame(editorhead,bg=self.panel);titlecol.pack(side="left")
  tk.Label(titlecol,text="PIANO ROLL",bg=self.panel,fg=self.fg,font=("Segoe UI",11,"bold")).pack(anchor="w")
  tk.Label(titlecol,text="D3–D6 OPTIMIZATION RANGE  •  RED = OUTSIDE RANGE",bg=self.panel,fg=self.muted,font=("Segoe UI",7,"bold")).pack(anchor="w",pady=(2,0))
  edittools=tk.Frame(editorhead,bg=self.panel);edittools.pack(side="right")
  for label,fn,kind in (("＋ Nốt",self.add,"secondary"),("Xóa",self.delete,"danger"),("−1 st",lambda:self.transpose_all(-1),"secondary"),("+1 st",lambda:self.transpose_all(1),"secondary"),("Undo",self.undo1,"secondary"),("Redo",self.redo1,"secondary")):
   button(edittools,label,fn,kind,True).pack(side="left",padx=2)
  # Piano-roll canvas and overview
  area=tk.Frame(right,bg="#0c151d");area.pack(fill="both",expand=True,padx=10)
  self.c=tk.Canvas(area,bg="#0c151d",highlightthickness=0,cursor="crosshair")
  self.h=ttk.Scrollbar(area,orient="horizontal",command=self.c.xview);self.v=ttk.Scrollbar(area,orient="vertical",command=self.c.yview)
  self.c.configure(xscrollcommand=lambda *args:(self.h.set(*args),self.draw_overview(),self.velocity_canvas.xview_moveto(float(args[0])) if hasattr(self,"velocity_canvas") else None),yscrollcommand=self.v.set)
  self.c.grid(row=0,column=0,sticky="nsew");self.v.grid(row=0,column=1,sticky="ns");self.h.grid(row=1,column=0,sticky="ew")
  self.overview=tk.Canvas(right,height=40,bg="#0a141c",highlightthickness=0,cursor="hand2")
  self.overview.pack(fill="x",padx=10,pady=(5,3));self.overview.bind("<Button-1>",self.overview_seek);self.overview.bind("<Configure>",lambda e:self.draw_overview())
  tk.Label(right,text="VELOCITY LANE  •  KÉO THANH ĐỂ CHỈNH LỰC ĐÁNH",bg=self.panel,fg=self.muted,font=("Segoe UI",7,"bold"),anchor="w").pack(fill="x",padx=13,pady=(3,0))
  self.velocity_canvas=tk.Canvas(right,height=66,bg="#0b1821",highlightthickness=0,cursor="sb_v_double_arrow")
  self.velocity_canvas.pack(fill="x",padx=10,pady=(2,4))
  self.velocity_canvas.bind("<Button-1>",self.velocity_down);self.velocity_canvas.bind("<B1-Motion>",self.velocity_move);self.velocity_canvas.bind("<ButtonRelease-1>",self.velocity_up);self.velocity_canvas.bind("<Configure>",lambda e:self.draw_velocity())
  area.rowconfigure(0,weight=1);area.columnconfigure(0,weight=1)
  self.c.bind("<Button-1>",self.down);self.c.bind("<B1-Motion>",self.move);self.c.bind("<ButtonRelease-1>",self.up);self.c.bind("<Double-Button-1>",self.add_at);self.c.bind("<Control-MouseWheel>",self.wheel);self.c.bind("<Configure>",lambda e:self.draw())
  # Editing command strip
  commandbar=tk.Frame(right,bg="#142633");commandbar.pack(fill="x",padx=10,pady=(4,6))
  tk.Label(commandbar,text="CHỈNH SỬA",bg="#142633",fg=self.ac,font=("Segoe UI",8,"bold")).pack(side="left",padx=10)
  for label,fn in (("Velocity −",lambda:self.velocity_selected(-5)),("Velocity +",lambda:self.velocity_selected(5)),("Quantize 1/8",self.quantize),("Phân tích hòa âm",self.analyze)):
   button(commandbar,label,fn,"secondary",True).pack(side="left",padx=3,pady=4)
  self.piano_summary=tk.Label(right,text="Chưa có MIDI • Mở một tệp để bắt đầu",bg=self.panel,fg=self.muted,anchor="w",font=("Segoe UI",8))
  self.piano_summary.pack(fill="x",padx=13,pady=(0,7))
  # Compact note event list
  tablehead=tk.Frame(right,bg=self.panel);tablehead.pack(fill="x",padx=13,pady=(0,4))
  tk.Label(tablehead,text="NOTE EVENTS",bg=self.panel,fg=self.ac,font=("Segoe UI",8,"bold")).pack(side="left")
  tk.Label(tablehead,text="Double-click vùng trống để thêm nốt  •  Ctrl+click chọn nhiều  •  Ctrl+wheel zoom",bg=self.panel,fg=self.muted,font=("Segoe UI",7)).pack(side="right")
  table_frame=tk.Frame(right,bg=self.panel);table_frame.pack(fill="x",padx=10,pady=(0,9))
  cols=("track","pitch","start","end","vel","state")
  self.note_table=ttk.Treeview(table_frame,columns=cols,show="headings",height=4)
  for col,label,width in (("track","Track",180),("pitch","Pitch",75),("start","Start",95),("end","End",95),("vel","Velocity",75),("state","State",100)):
   self.note_table.heading(col,text=label);self.note_table.column(col,width=width,anchor="center")
  table_scroll=ttk.Scrollbar(table_frame,orient="vertical",command=self.note_table.yview);self.note_table.configure(yscrollcommand=table_scroll.set)
  self.note_table.pack(side="left",fill="x",expand=True);table_scroll.pack(side="right",fill="y")
  self.note_table.bind("<<TreeviewSelect>>",self.table_select)
  # Report tab
  reporthead=tk.Frame(report_tab,bg=self.panel);reporthead.pack(fill="x",padx=14,pady=(14,8))
  tk.Label(reporthead,text="MIDI ANALYSIS",bg=self.panel,fg=self.fg,font=("Segoe UI",12,"bold")).pack(side="left")
  tk.Label(reporthead,text="TỰ ĐỘNG CẬP NHẬT SAU MỖI THAY ĐỔI",bg=self.panel,fg=self.ac,font=("Segoe UI",7,"bold")).pack(side="right")
  report_frame=tk.Frame(report_tab,bg=self.panel);report_frame.pack(fill="both",expand=True,padx=10,pady=(0,10))
  self.report_text=tk.Text(report_frame,bg="#0c151d",fg="#dce8f5",insertbackground="white",relief="flat",font=("Consolas",9),wrap="word",padx=14,pady=12,spacing1=2,spacing3=3)
  report_scroll=ttk.Scrollbar(report_frame,orient="vertical",command=self.report_text.yview);self.report_text.configure(yscrollcommand=report_scroll.set)
  self.report_text.pack(side="left",fill="both",expand=True);report_scroll.pack(side="right",fill="y")
  self.report_text.insert("1.0","Chưa có MIDI. Báo cáo sẽ tự động cập nhật khi mở hoặc chỉnh sửa bài nhạc.")
  self.report_text.configure(state="disabled")
  # Persistent status line
  statusbar=tk.Frame(r,bg="#081018",highlightthickness=1,highlightbackground="#1b303c");statusbar.pack(fill="x",side="bottom")
  self.status=tk.Label(statusbar,text="●  SẴN SÀNG     Mở MIDI để bắt đầu",bg="#081018",fg=self.muted,anchor="w",font=("Segoe UI",8),padx=14,pady=7)
  self.status.pack(side="left",fill="x",expand=True)
  tk.Label(statusbar,text="MIDI PPQ  •  WINDOWS AUDIO  •  GIA CÁT LINH",bg="#081018",fg="#59717f",font=("Segoe UI",7,"bold"),padx=14).pack(side="right")
  # Keyboard workflow
  r.bind("<Control-o>",lambda e:self.open());r.bind("<Control-z>",lambda e:self._shortcut(e,self.undo1));r.bind("<Control-y>",lambda e:self._shortcut(e,self.redo1));r.bind("<Delete>",lambda e:self._shortcut(e,self.delete));r.bind("<Control-equal>",lambda e:self._shortcut(e,lambda:self.zoom_by(5)));r.bind("<Control-minus>",lambda e:self._shortcut(e,lambda:self.zoom_by(-5)))
  r.protocol("WM_DELETE_WINDOW",lambda:(self.stop_playback(),r.destroy()))
 def _shortcut(self,event,action):
  if isinstance(event.widget,(tk.Entry,tk.Text,ttk.Entry,ttk.Combobox)):return
  action();return "break"
 def snap(self):self.undo.append(copy.deepcopy(self.notes));self.undo=self.undo[-80:];self.redo=[]
 def open(self):
  self.stop_playback()
  if mido is None:messagebox.showerror("Thiếu thư viện","Chạy START.bat để cài mido.");return
  p=filedialog.askopenfilename(filetypes=[("MIDI","*.mid *.midi")])
  if not p:return
  try:
   loaded=mido.MidiFile(p)
   if loaded.type==2:raise ValueError("Ứng dụng chưa hỗ trợ MIDI type 2 (các track là các bản nhạc độc lập). Hãy chuyển sang MIDI type 0 hoặc 1.")
   if loaded.ticks_per_beat<=0:raise ValueError("MIDI dùng chuẩn thời gian SMPTE chưa được hỗ trợ; hãy chuyển sang PPQ.")
   parsed,names=parse_midi(loaded);new_notes=[dict(n.as_dict(),_uid=i) for i,n in enumerate(parsed)]
   self.mid=loaded;self.ppq=loaded.ticks_per_beat;self.tracknames=names;self.notes=new_notes
   self.next_note_uid=len(new_notes);self.original_notes=copy.deepcopy(new_notes);self.optimized_notes=None;self.source_path=p
   self.sel=set();self.undo=[];self.redo=[];self.hidden=set();self.disabled_tracks=set()
   self.status.config(text=os.path.basename(p));self.refresh();self.fit()
  except Exception as e:messagebox.showerror("Lỗi mở MIDI",str(e))
 def vis(self):return [n for n in self.notes if n["track"] not in self.hidden]
 def refresh(self):
  self.tree.delete(*self.tree.get_children())
  for i,name in enumerate(self.tracknames):
   a=[n for n in self.notes if n["track"]==i];rg=pn(min(x["pitch"] for x in a))+"–"+pn(max(x["pitch"] for x in a)) if a else "—"
   self.tree.insert("","end",iid=str(i),text=(name+"  [TẮT]" if i in self.disabled_tracks else name),values=(len(a),rg))
  if hasattr(self,"note_table"):
   self.note_table.delete(*self.note_table.get_children())
   for idx,n in enumerate(self.vis()):
    tr=n["track"];name=self.tracknames[tr] if 0<=tr<len(self.tracknames) else f"Track {tr+1}"
    state="Track tắt" if tr in self.disabled_tracks else "Bình thường"
    self.note_table.insert("","end",iid=str(idx),values=(name,pn(n["pitch"]),n["start"],n["start"]+n["dur"],n["vel"],state))
  self.draw()
  if hasattr(self,"piano_summary"):
   outside=sum(not LO<=n["pitch"]<=HI for n in self.notes)
   self.piano_summary.config(text=f"{os.path.basename(self.source_path) if self.source_path else 'Chưa có MIDI'}  •  {len(self.notes)} nốt  •  Ngoài D3–D6: {outside} nốt (đỏ)  •  Track: {len(self.tracknames)}")
  if self.mid and hasattr(self,"report_text"):self.report()
  self._queue_live_preview_update()
 def table_select(self,event=None):
  if not hasattr(self,"note_table"):return
  selected=self.note_table.selection()
  if not selected:return
  try:
   idx=int(selected[0]);visible=self.vis()
   if 0<=idx<len(visible):
    self.sel={idx};self.vars[0].set(str(visible[idx]["pitch"]));self.vars[1].set(str(visible[idx]["vel"]));self.vars[2].set(str(visible[idx]["dur"]));self.draw()
  except (ValueError,IndexError):pass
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
   outside=not LO<=int(n["pitch"])<=HI
   if outside:y=28 if n["pitch"]>HI else 28+36*18
   fill="#e34b4b" if outside else ("#f0b34d" if i in self.sel else ("#52636d" if n["track"] in self.disabled_tracks else "#247f91"))
   outline="#f6d36b" if i in self.sel else ("#ff7777" if outside else "#55cbbb")
   c.create_rectangle(x,y,x+w,y+14,fill=fill,outline=outline,width=2 if i in self.sel else 1)
   if outside and w>=24:c.create_text(x+3,y+7,text=pn(n["pitch"]),fill="white",anchor="w",font=("Segoe UI",7,"bold"))
  self.draw_overview(end)
  self.draw_velocity(end)
 def draw_overview(self,end=None):
  if not hasattr(self,"overview"):return
  c=self.overview;c.delete("all");ns=self.vis()
  end=max([n["start"]+n["dur"] for n in self.notes] or [self.ppq*4]) if end is None else end
  width=max(1,c.winfo_width());height=max(1,c.winfo_height());usable=max(1,width-12)
  c.create_line(6,height-8,width-6,height-8,fill="#415968")
  for n in ns:
   x=6+(n["start"]/max(1,end))*usable;w=max(1,n["dur"]/max(1,end)*usable)
   y=5+(HI-max(LO,min(HI,n["pitch"])))/36*(height-18)
   c.create_line(x,y,min(width-6,x+w),y,fill="#39b8a8",width=2)
  try:
   left,right=self.c.xview()
   c.create_rectangle(6+left*usable,3,6+right*usable,height-5,outline="#f0b34d",width=2)
  except Exception:pass
 def draw_velocity(self,end=None):
  if not hasattr(self,"velocity_canvas"):return
  c=self.velocity_canvas;c.delete("all");ns=self.vis()
  end=max([n["start"]+n["dur"] for n in self.notes] or [self.ppq*4]) if end is None else end
  width=max(1,58+math.ceil(end/self.ppq+2)*self.zoom);height=max(1,c.winfo_height())
  c.configure(scrollregion=(0,0,width,height))
  c.create_line(58,height-8,width,height-8,fill="#304956")
  for i,n in enumerate(ns):
   x=58+n["start"]/self.ppq*self.zoom+max(2,n["dur"]/self.ppq*self.zoom/2)
   bar=max(2,(height-17)*max(1,min(127,int(n["vel"])))/127)
   fill="#e7b65f" if i in self.sel else "#28aa9e"
   c.create_rectangle(x-3,height-8-bar,x+3,height-8,fill=fill,outline="")
   c.create_oval(x-3,height-11-bar,x+3,height-5-bar,fill=fill,outline="")
  try:c.xview_moveto(self.c.xview()[0])
  except Exception:pass
 def velocity_down(self,event):
  x=self.velocity_canvas.canvasx(event.x);ns=self.vis()
  if not ns:return
  candidates=[]
  for i,n in enumerate(ns):
   center=58+n["start"]/self.ppq*self.zoom+max(2,n["dur"]/self.ppq*self.zoom/2)
   candidates.append((abs(center-x),i))
  distance,idx=min(candidates)
  if distance>14:return
  self.velocity_drag=(idx,copy.deepcopy(self.notes))
  self.sel={idx};self.velocity_move(event)
 def velocity_move(self,event):
  if not self.velocity_drag:return
  idx,_=self.velocity_drag;ns=self.vis()
  if not 0<=idx<len(ns):return
  h=max(1,self.velocity_canvas.winfo_height())
  value=round((h-8-self.velocity_canvas.canvasy(event.y))/(h-17)*127)
  ns[idx]["vel"]=max(1,min(127,value))
  self.draw_velocity();self._queue_live_preview_update()
 def velocity_up(self,event=None):
  if not self.velocity_drag:return
  before=self.velocity_drag[1]
  if before!=self.notes:self.undo.append(before);self.undo=self.undo[-80:];self.redo=[]
  self.velocity_drag=None
  self.refresh()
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
   if n["pitch"]>HI:ny=28
   elif n["pitch"]<LO:ny=28+36*18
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
   else:n["start"]=max(0,old["start"]+dt);n["pitch"]=max(0,min(127,old["pitch"]+dp))
  self.draw();self._queue_live_preview_update()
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
  self.hidden.discard(t);self.snap();st=max([n["start"]+n["dur"] for n in self.notes if n["track"]==t] or [0]);self.notes.append(dict(track=t,pitch=60,start=st,dur=self.ppq//2,vel=90,channel=0,_uid=self.next_note_uid));self.next_note_uid+=1;self.sel={len(self.vis())-1};self.refresh()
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
  self.hidden.discard(track);self.snap();note={"track":track,"pitch":pitch,"start":tick,"dur":max(1,self.ppq//2),"vel":90,"channel":0,"_uid":self.next_note_uid};self.next_note_uid+=1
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
  self.snap();roles=infer_track_roles(self.notes);count=optimize_range(self.notes,LO,HI,roles);self.optimized_notes=copy.deepcopy(self.notes);self.refresh()
  remaining=sum(not LO<=n["pitch"]<=HI for n in self.notes)
  role_names={"bass":"Bè trầm","melody":"Giai điệu","accompaniment":"Đệm / hòa âm"}
  role_summary=" • ".join(f"{self.tracknames[t] if t<len(self.tracknames) else 'Track '+str(t+1)}: {role_names.get(role,role)}" for t,role in sorted(roles.items()))
  messagebox.showinfo("Hoàn tất",f"Đã dịch octave {count} nốt bằng tối ưu theo vai trò track và tính liên tục câu nhạc.\\n\\nVai trò ước lượng: {role_summary}\\n\\nCòn {remaining} nốt ngoài MIDI 50–86. Hợp âm không thể dịch nguyên khối được giữ nguyên để tránh phá quãng. Nhận diện vai trò là heuristic, hãy nghe đối chiếu và kiểm tra báo cáo. Không xóa nốt.")
 def transpose_all(self,semitones):
  if not self.notes:return
  try:transpose_notes(copy.deepcopy(self.notes),semitones,0,127)
  except ValueError as exc:messagebox.showwarning("Transpose",str(exc));return
  self.snap();changed=transpose_notes(self.notes,semitones,0,127);self.refresh()
  self.status.config(text=f"Transpose toàn bài {semitones:+d} bán âm • {changed}/{len(self.notes)} nốt • nốt ngoài D3–D6 hiển thị đỏ")
 def _queue_live_preview_update(self):
  if not self._live_preview or not self.winmm or self._live_restarting:return
  if self._live_update_after:
   try:self.r.after_cancel(self._live_update_after)
   except Exception:pass
  self._live_update_after=self.r.after(220,self._restart_live_preview)
 def _restart_live_preview(self):
  self._live_update_after=None
  if not self._live_preview or not self.winmm or self._live_restarting:return
  elapsed=self.winmm.elapsed
  self._live_restarting=True
  try:
   self.winmm.close();self.winmm=None
   if self.play_temp and os.path.exists(self.play_temp):
    try:os.remove(self.play_temp)
    except OSError:pass
   self.play_temp=None
   self._temporary_preview_path(self.mid,True)
   preview=mido.MidiFile(self.play_temp);self.winmm=WinMMPlayer()
   self.winmm.play(preview,speed=float(self.speed.get().rstrip("x")),start_at=elapsed)
   self.status.config(text=f"Đã cập nhật âm thanh tại {elapsed:.1f}s • đang nghe bản chỉnh sửa")
  except Exception as exc:
   self._live_preview=False
   self.stop_playback()
   messagebox.showerror("Cập nhật nghe trực tiếp",str(exc))
  finally:self._live_restarting=False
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
  self.hidden.symmetric_difference_update({t});self.sel=set();self.refresh()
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
  meter=(4,4);meter_events=[]
  for ti,tr in enumerate(self.mid.tracks):
   tick=0
   for mi,msg in enumerate(tr):
    tick+=msg.time
    if msg.type=="time_signature":meter_events.append((tick,ti,mi,msg.numerator,msg.denominator))
  meter_at_zero=[event for event in meter_events if event[0]==0]
  if meter_at_zero:
   first=min(meter_at_zero);meter=(first[3],first[4])
  result=analyze_song(self.notes,self.ppq,*meter)
  lines=["PHÂN TÍCH GIAI ĐIỆU VÀ HÒA ÂM","="*48,f"Tông ước lượng: {result['key']} (độ phân biệt: {result['confidence']}%)",f"Nhịp dùng để chia ô: {result['meter']}","","VAI TRÒ CÁC TRACK"]
  for r in result["roles"]:
   name=self.tracknames[r["track"]] if r["track"]<len(self.tracknames) else f"Track {r['track']+1}";lines.append(f"{r['track']+1}. {name}: {r['role']} | {r['count']} nốt | {r['range']}")
  lines+=["","HỢP ÂM ƯỚC LƯỢNG THEO Ô NHỊP"]
  if result["chords"]:lines.extend([f"Ô {c['bar']}: {c['name']} — độ khớp {c['fit']}%" for c in result["chords"][:64]])
  else:lines.append("Chưa đủ dữ liệu để ước lượng hợp âm.")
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
  if self.optimized_notes is None:messagebox.showinfo("Phát bản tối ưu","Hãy chạy Tối ưu D3–D6 trước.");return
  self._play_midi(self.mid,edited=True,notes_override=self.optimized_notes)
 def play_edited(self):
  if not self.mid:messagebox.showinfo("Phát MIDI đã chỉnh sửa","Hãy mở file MIDI trước.");return
  self._play_midi(self.mid,edited=True)
 def _play_midi(self,source_mid,edited=False,notes_override=None):
  self.stop_playback();use_sf=bool(self.soundfont and os.path.isfile(self.soundfont) and (shutil.which("fluidsynth") or shutil.which("fluidsynth.exe")))
  if sys.platform.startswith("win") and WinMMPlayer and not use_sf:
   try:
    self._temporary_preview_path(source_mid,edited,notes_override);preview=mido.MidiFile(self.play_temp);self.winmm=WinMMPlayer();self.winmm.play(preview,speed=float(self.speed.get().rstrip("x")))
    self._live_preview=bool(edited and notes_override is None)
    suffix=" • nghe trực tiếp khi chỉnh sửa" if self._live_preview else ""
    self.status.config(text="Đang phát bản "+("đã chỉnh sửa" if edited else "gốc")+" qua MIDI Windows"+suffix);self.r.after(250,self._poll_winmm);return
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
   if edited:
    source_notes=notes_override if notes_override is not None else self.notes
    enabled=filter_enabled_notes(source_notes,self.disabled_tracks) if filter_enabled_notes else [n for n in source_notes if n["track"] not in self.disabled_tracks]
    export_midi(source_mid,enabled,path)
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
  self._live_preview=False
  if self._live_update_after:
   try:self.r.after_cancel(self._live_update_after)
   except Exception:pass
   self._live_update_after=None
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
  total=max([n["start"]+n["dur"] for n in self.notes] or [0]);tempo_events=[]
  for ti,tr in enumerate(self.mid.tracks):
   tick=0
   for mi,msg in enumerate(tr):
    tick+=msg.time
    if msg.type=="set_tempo":tempo_events.append((tick,ti,mi,msg.tempo))
  tempo_at_zero=[event for event in tempo_events if event[0]==0]
  tempo=min(tempo_at_zero)[3] if tempo_at_zero else 500000
  seconds=duration_seconds(self.mid) if duration_seconds else (mido.tick2second(total,self.ppq,tempo) if mido else 0)
  changes=compare_note_edits(self.original_notes,self.notes) if compare_note_edits else {"octave_up":0,"octave_down":0,"other_pitch_edits":0,"removed":max(0,len(self.original_notes)-len(self.notes)),"added":max(0,len(self.notes)-len(self.original_notes))}
  octave_up=changes["octave_up"];octave_down=changes["octave_down"];other_pitch_edits=changes["other_pitch_edits"]
  removed=changes["removed"];added=changes["added"]
  original_pitches=[n["pitch"] for n in self.original_notes];final_pitches=[n["pitch"] for n in self.notes]
  original_range=f"{pn(min(original_pitches))}–{pn(max(original_pitches))}" if original_pitches else "—"
  final_range=f"{pn(min(final_pitches))}–{pn(max(final_pitches))}" if final_pitches else "—"
  lines=["BÁO CÁO MIDI","="*48,f"Số track: {len(self.tracknames)}",f"Số nốt gốc: {len(self.original_notes)}",f"Số nốt hiện tại: {len(self.notes)}",f"Tempo tham chiếu: {round(60000000/tempo,2)} BPM",f"Thời lượng ước tính: {int(seconds//60):02d}:{seconds%60:05.2f}",f"Vùng mục tiêu: D3–D6 (MIDI {LO}–{HI})",f"Dải cao độ gốc: {original_range}",f"Dải cao độ hiện tại: {final_range}","","SO SÁNH CHỈNH SỬA",f"Dịch octave lên: {octave_up} nốt",f"Dịch octave xuống: {octave_down} nốt",f"Thay đổi cao độ không theo octave: {other_pitch_edits} nốt",f"Số nốt bị xóa: {removed}",f"Số nốt được thêm: {added}","Bộ tối ưu chỉ dịch octave; chỉnh sửa bán cung được thống kê riêng.","","CHI TIẾT TRACK"]
  for i,name in enumerate(self.tracknames):
   ns=[n for n in self.notes if n["track"]==i];orig=[n for n in self.original_notes if n["track"]==i]
   rg=f"{pn(min(n['pitch'] for n in ns))}–{pn(max(n['pitch'] for n in ns))}" if ns else "—"
   org=f"{pn(min(n['pitch'] for n in orig))}–{pn(max(n['pitch'] for n in orig))}" if orig else "—"
   outside=sum(not (LO<=n["pitch"]<=HI) for n in ns)
   lines.append(f"{i+1}. {name}: {len(ns)} nốt | gốc {org} → hiện tại {rg} | ngoài dải: {outside} | {'TẮT' if i in self.disabled_tracks else 'BẬT'}")
  lines+=["","Thời lượng được tính theo toàn bộ các mốc thay đổi tempo. Các chỉnh sửa nốt được đối chiếu bằng ID ổn định; nốt thêm/xóa không làm lệch cặp so sánh."]
  if hasattr(self,"report_text"):
   self.report_text.configure(state="normal");self.report_text.delete("1.0","end");self.report_text.insert("1.0","\n".join(lines));self.report_text.configure(state="disabled")
  else:
   win=tk.Toplevel(self.r);win.title("Báo cáo MIDI");win.geometry("650x540");win.configure(bg=self.panel)
   box=tk.Text(win,bg="#0c151d",fg=self.fg,insertbackground="white",relief="flat",wrap="word",font=("Consolas",10));box.pack(fill="both",expand=True,padx=10,pady=10);box.insert("1.0","\n".join(lines));box.configure(state="disabled")
 def _source_stem(self):
  source=getattr(self,"source_path","")
  stem=os.path.splitext(os.path.basename(source))[0] if source else "MIDI"
  return stem or "MIDI"
 def export(self):
  if not self.mid:return
  initial=f"{self._source_stem()}_edited.mid"
  p=filedialog.asksaveasfilename(defaultextension=".mid",filetypes=[("MIDI","*.mid")],initialfile=initial)
  if not p:return
  try:
   export_notes=self.active_notes()
   check=export_midi(self.mid,export_notes,p)
   if len(check.tracks)!=len(self.mid.tracks):raise ValueError("Số track sau khi xuất không khớp file gốc.")
   messagebox.showinfo("Xuất MIDI thành công",f"Đã xuất bản chỉnh sửa: {os.path.basename(p)}\\nGiữ {len(check.tracks)} track và {len(export_notes)} nốt đang bật.\\nĐã xác minh đầy đủ sự kiện note-on/note-off.")
  except Exception as e:
   # Export is atomic: a failed validation leaves any existing destination untouched.
   messagebox.showerror("Không thể xuất MIDI",str(e))
if __name__=="__main__":
 root=tk.Tk();app=App(root);root.protocol("WM_DELETE_WINDOW",lambda:(app.stop_playback(),root.destroy()));root.mainloop()
