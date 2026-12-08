"""Windows built-in General MIDI playback through WinMM MIDI Mapper."""
from __future__ import annotations
import ctypes,os,threading,time,copy
from dataclasses import dataclass
@dataclass(frozen=True)
class TimedMidiEvent:
    seconds:float
    message:tuple[int,...]
def scale_midi_tempo(mid,speed=1.0):
    """Return a copy with tempo events scaled for playback engines that read MIDI files."""
    speed=float(speed)
    if not 0.25 <= speed <= 2.0: raise ValueError("Tốc độ phát phải từ 0.25x đến 2.0x.")
    result=copy.deepcopy(mid)
    for track in result.tracks:
        for i,msg in enumerate(track):
            if msg.type=="set_tempo":
                track[i]=msg.copy(tempo=max(1,min(0xFFFFFF,round(msg.tempo/speed))))
    return result

def build_event_timeline(mid, speed=1.0, start_at=0.0):
    speed=float(speed);start_at=max(0.0,float(start_at))
    if not 0.25 <= speed <= 2.0: raise ValueError('Tốc độ phát phải từ 0.25x đến 2.0x.')
    import mido
    events=[]
    for track_index,track in enumerate(mid.tracks):
        tick=0
        for order,msg in enumerate(track):
            tick+=msg.time
            if msg.type=="set_tempo": events.append((tick,0,track_index,order,msg))
            elif not msg.is_meta and msg.type!="sysex": events.append((tick,1,track_index,order,msg))
    events.sort(key=lambda x:(x[0],x[1],x[2],x[3]))
    tempo=500000;last_tick=0;seconds=0.0;timeline=[];channel_state={};active_notes={}
    for tick,kind,_,_,msg in events:
        seconds+=mido.tick2second(tick-last_tick,mid.ticks_per_beat,tempo);last_tick=tick
        if kind==0: tempo=msg.tempo;continue
        raw=tuple(msg.bytes())
        if not raw:continue
        playback_seconds=seconds/speed
        status=raw[0];command=status&0xF0;channel=status&0x0F
        if playback_seconds < start_at:
            if command==0x90 and len(raw)>2 and raw[2]>0:
                active_notes.setdefault((channel,raw[1]),[]).append(raw)
            elif command in (0x80,0x90) and len(raw)>1:
                key=(channel,raw[1]); queue=active_notes.get(key,[])
                if queue: queue.pop(0)
                if not queue: active_notes.pop(key,None)
            elif command==0xB0 and len(raw)>2:
                channel_state[(channel,command,raw[1])]=raw
            elif command in (0xC0,0xD0,0xE0):
                channel_state[(channel,command,None)]=raw
            elif command==0xA0 and len(raw)>1:
                channel_state[(channel,command,raw[1])]=raw
            continue
        timeline.append(TimedMidiEvent(max(0.0,playback_seconds-start_at),raw))
    if start_at>0:
        restored=list(channel_state.values())+[raw for queue in active_notes.values() for raw in queue]
        timeline=[TimedMidiEvent(0.0,raw) for raw in restored]+timeline
    return timeline

class WinMMPlayer:
    """Threaded MIDI player using Windows winmm.dll and the default MIDI mapper."""
    def __init__(self,on_finished=None):
        if os.name!="nt": raise OSError("Phát MIDI qua WinMM chỉ có trên Windows.")
        self.on_finished=on_finished;self.error=None;self._stop=threading.Event();self._thread=None;self._started_at=None;self._start_offset=0.0;self._handle=ctypes.c_void_p();self._dll=ctypes.WinDLL("winmm");self._configure_api()
        result=self._dll.midiOutOpen(ctypes.byref(self._handle),0xFFFFFFFF,0,0,0)
        if result!=0: raise OSError(f"Không mở được thiết bị MIDI mặc định (mã {result}).")
    def _configure_api(self):
        self._dll.midiOutOpen.argtypes=[ctypes.POINTER(ctypes.c_void_p),ctypes.c_uint,ctypes.c_size_t,ctypes.c_size_t,ctypes.c_uint];self._dll.midiOutOpen.restype=ctypes.c_uint
        self._dll.midiOutShortMsg.argtypes=[ctypes.c_void_p,ctypes.c_uint];self._dll.midiOutShortMsg.restype=ctypes.c_uint
        self._dll.midiOutReset.argtypes=[ctypes.c_void_p];self._dll.midiOutReset.restype=ctypes.c_uint
        self._dll.midiOutClose.argtypes=[ctypes.c_void_p];self._dll.midiOutClose.restype=ctypes.c_uint
    def _send(self,raw):
        if not raw:return
        status=raw[0]
        if status<0x80 or status>=0xF0:return
        data1=raw[1] if len(raw)>1 else 0;data2=raw[2] if len(raw)>2 else 0;packed=status|(data1<<8)|(data2<<16)
        result=self._dll.midiOutShortMsg(self._handle,packed)
        if result!=0:raise OSError(f"Lỗi gửi sự kiện MIDI (mã {result}).")
    @property
    def elapsed(self):
        # Return position on the original playback timeline, including seek offset.
        return self._start_offset + max(0.0,time.perf_counter()-self._started_at) if self._started_at is not None else self._start_offset
    def play(self,mid,speed=1.0,start_at=0.0):
        if self._thread and self._thread.is_alive():self.stop()
        timeline=build_event_timeline(mid,speed=speed,start_at=start_at);self._stop.clear();self._start_offset=max(0.0,float(start_at));self._started_at=time.perf_counter();self._thread=threading.Thread(target=self._run,args=(timeline,),daemon=True);self._thread.start()
    def _run(self,timeline):
        started=self._started_at or time.perf_counter()
        try:
            for event in timeline:
                delay=event.seconds-(time.perf_counter()-started)
                if delay>0 and self._stop.wait(delay):return
                if self._stop.is_set():return
                self._send(event.message)
        except Exception as exc:self.error=exc
        finally:
            self._silence()
            if self.on_finished and not self._stop.is_set():self.on_finished()
    def _silence(self):
        if not self._handle:return
        for channel in range(16):
            self._dll.midiOutShortMsg(self._handle,(0xB0|channel)|(120<<8));self._dll.midiOutShortMsg(self._handle,(0xB0|channel)|(123<<8))
    def stop(self):
        self._stop.set()
        if self._thread and self._thread.is_alive():self._thread.join(timeout=2.0)
        self._silence()
    def close(self):
        self.stop()
        if self._handle:
            self._dll.midiOutReset(self._handle);self._dll.midiOutClose(self._handle);self._handle=ctypes.c_void_p()
