"""MIDI parsing, non-destructive octave fitting and verified export."""
from __future__ import annotations
from collections import Counter, defaultdict, deque
from copy import deepcopy
from dataclasses import dataclass
from typing import Iterable
import os
import tempfile
import mido

LOW, HIGH = 50, 86
GLOBAL_META_TYPES = {"set_tempo", "time_signature", "key_signature"}


@dataclass
class Note:
    track: int
    pitch: int
    start: int
    dur: int
    vel: int
    channel: int = 0
    off_vel: int = 0

    def as_dict(self):
        return vars(self).copy()


def _as_dict(note):
    return note.as_dict() if isinstance(note, Note) else note


def parse_midi(mid: mido.MidiFile):
    """Read notes per track/channel/pitch; close dangling notes at track end."""
    notes: list[Note] = []
    names: list[str] = []
    for ti, track in enumerate(mid.tracks):
        names.append(next((m.name for m in track if m.type == "track_name"), f"Track {ti+1}"))
        tick = 0
        active = defaultdict(deque)
        for msg in track:
            tick += msg.time
            if msg.type == "note_on" and msg.velocity > 0:
                active[(msg.channel, msg.note)].append((tick, msg.velocity))
            elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
                key = (msg.channel, msg.note)
                if active[key]:
                    start, velocity = active[key].popleft()
                    notes.append(Note(ti, msg.note, start, max(1, tick-start), velocity, msg.channel, int(getattr(msg, 'velocity', 0))))
        for (channel, pitch), queue in active.items():
            while queue:
                start, velocity = queue.popleft()
                notes.append(Note(ti, pitch, start, max(1, tick-start), velocity, channel))
    notes.sort(key=lambda n: (n.track, n.start, n.pitch, n.channel))
    return notes, names


def infer_track_roles(notes: Iterable[Note | dict]):
    """Conservative role estimate from register and onset polyphony."""
    stats = defaultdict(lambda: {"pitches": [], "onsets": defaultdict(int)})
    for note in notes:
        d = _as_dict(note)
        track = int(d["track"])
        stats[track]["pitches"].append(int(d["pitch"]))
        stats[track]["onsets"][max(0, int(d["start"]))] += 1
    roles = {}
    for track, data in stats.items():
        pitches = data["pitches"]
        if not pitches:
            roles[track] = "accompaniment"
            continue
        average = sum(pitches) / len(pitches)
        polyphonic = sum(count > 1 for count in data["onsets"].values()) / max(1, len(data["onsets"]))
        if average <= 57:
            role = "bass"
        elif average >= 73 and polyphonic < 0.35:
            role = "melody"
        else:
            role = "accompaniment"
        roles[track] = role
    return roles


def _role_target(role):
    role = str(role or "accompaniment").lower()
    if role in ("bass", "bè trầm", "low"):
        return 55
    if role in ("melody", "giai điệu", "giai điệu / bè cao", "lead"):
        return 76
    return 66


def _offset_cost(pitches, offset, target_pitch):
    # Prefer small edits first, then a role-appropriate register.
    return sum(10.0 * abs(offset) + 12.0 * abs(p + offset - target_pitch) for p in pitches)


def optimize_range(notes: Iterable[Note | dict], low=LOW, high=HIGH, track_roles=None):
    """Role-aware phrase fitting: octave-only, chord-safe, and non-destructive."""
    if low > high:
        raise ValueError("Giới hạn cao độ không hợp lệ.")
    notes = list(notes)
    inferred_roles = infer_track_roles(notes)
    if track_roles:
        inferred_roles.update({int(k): v for k, v in track_roles.items()})
    grouped = defaultdict(lambda: defaultdict(list))
    for note in notes:
        d = _as_dict(note)
        grouped[int(d["track"])][max(0, int(d["start"]))].append(note)
    changed = 0
    for track_index, onset_map in grouped.items():
        target_pitch = _role_target(inferred_roles.get(track_index))
        groups = []
        for start, group_notes in sorted(onset_map.items()):
            pitches = [int(_as_dict(n)["pitch"]) for n in group_notes]
            offsets = [o for o in range(-120, 121, 12) if all(low <= p + o <= high for p in pitches)]
            groups.append((start, group_notes, pitches, offsets))
        i = 0
        while i < len(groups):
            if not groups[i][3]:
                # Preserve a chord that cannot fit under one shared octave shift.
                i += 1
                continue
            j = i
            while j < len(groups) and groups[j][3]:
                j += 1
            run = groups[i:j]
            # In-range phrases are intentionally left exactly as supplied.
            if not any(any(p < low or p > high for p in group[2]) for group in run):
                i = j
                continue
            common = set(run[0][3])
            for group in run[1:]:
                common.intersection_update(group[3])
            if common:
                all_pitches = [p for group in run for p in group[2]]
                chosen = min(common, key=lambda o: (_offset_cost(all_pitches, o, target_pitch), abs(o), o))
                path = [chosen] * len(run)
            else:
                costs = []
                back = []
                for gi, (_, _, pitches, offsets) in enumerate(run):
                    local = {o: _offset_cost(pitches, o, target_pitch) for o in offsets}
                    if gi == 0:
                        costs.append(local)
                        back.append({o: None for o in offsets})
                        continue
                    prev_costs = costs[-1]
                    cur_costs = {}
                    cur_back = {}
                    for offset in offsets:
                        best_prev = min(prev_costs, key=lambda prev: (
                            prev_costs[prev] + local[offset] + 12.0 * len(pitches) * abs(offset - prev),
                            abs(prev), prev))
                        cur_costs[offset] = prev_costs[best_prev] + local[offset] + 12.0 * len(pitches) * abs(offset - best_prev)
                        cur_back[offset] = best_prev
                    costs.append(cur_costs)
                    back.append(cur_back)
                chosen = min(costs[-1], key=lambda o: (costs[-1][o], abs(o), o))
                path = [chosen]
                for gi in range(len(run) - 1, 0, -1):
                    chosen = back[gi][chosen]
                    path.append(chosen)
                path.reverse()
            for (_, group_notes, pitches, _), offset in zip(run, path):
                for note, pitch in zip(group_notes, pitches):
                    target = pitch + offset
                    if target != pitch:
                        if isinstance(note, dict):
                            note["pitch"] = target
                        else:
                            note.pitch = target
                        changed += 1
            i = j
    return changed


def shift_track_octave(notes: Iterable[Note | dict], track_index: int, direction: int):
    if direction not in (-1, 1): raise ValueError("direction phải là -1 hoặc 1.")
    changed=0
    for note in notes:
        d=_as_dict(note)
        if int(d["track"])!=track_index: continue
        pitch=int(d["pitch"]); target=pitch+12*direction
        if 0<=target<=127 and target!=pitch:
            if isinstance(note,dict): note["pitch"]=target
            else: note.pitch=target
            changed+=1
    return changed


def _events_for_track(source_track, notes, track_index, extra_meta=()):
    events=[]; tick=0; source_end_tick=0
    for msg in source_track:
        tick+=msg.time
        source_end_tick=max(source_end_tick,tick)
        if msg.type not in ("note_on","note_off","end_of_track"): events.append((tick,1,deepcopy(msg)))
    for at,msg in extra_meta: events.append((int(at),1,deepcopy(msg)))
    for n in notes:
        d=_as_dict(n)
        if int(d["track"])!=track_index: continue
        ch=int(d.get("channel",0)); pitch=int(d["pitch"]); velocity=int(d["vel"])
        start=max(0,int(d["start"])); dur=max(1,int(d["dur"]))
        if not 0<=pitch<=127 or not 1<=velocity<=127 or not 0<=ch<=15: raise ValueError("Nốt phải có pitch 0–127, velocity 1–127 và MIDI channel 0–15.")
        events.append((start,2,mido.Message("note_on",note=pitch,velocity=velocity,channel=ch)))
        off_velocity=max(0,min(127,int(d.get("off_vel",0))))
        events.append((start+dur,0,mido.Message("note_off",note=pitch,velocity=off_velocity,channel=ch)))
    events.sort(key=lambda x:(x[0],x[1])); out=mido.MidiTrack(); previous=0
    for at,_,msg in events:
        msg.time=max(0,at-previous); previous=at; out.append(msg)
    # Preserve trailing silence from the source track, even if its last notes were edited/deleted.
    end_tick=max(source_end_tick,previous)
    out.append(mido.MetaMessage("end_of_track",time=max(0,end_tick-previous))); return out


def _note_signature(notes):
    return sorted((int(_as_dict(n)["track"]),int(_as_dict(n)["pitch"]),max(0,int(_as_dict(n)["start"])),max(1,int(_as_dict(n)["dur"])),int(_as_dict(n)["vel"]),int(_as_dict(n).get("channel",0)),int(_as_dict(n).get("off_vel",0))) for n in notes)


def _note_event_signature(mid):
    """Return raw note events by track/tick; do not infer note identities."""
    signature = Counter()
    for track_index, track in enumerate(mid.tracks):
        tick = 0
        for msg in track:
            tick += int(msg.time)
            if msg.type == "note_on" and int(msg.velocity) > 0:
                signature[(track_index, tick, "on", int(msg.channel), int(msg.note), int(msg.velocity))] += 1
            elif msg.type == "note_off" or (msg.type == "note_on" and int(msg.velocity) == 0):
                signature[(track_index, tick, "off", int(msg.channel), int(msg.note), int(getattr(msg, "velocity", 0)))] += 1
    return signature


def _expected_note_event_signature(notes, track_indices=None):
    signature = Counter()
    allowed = None if track_indices is None else {int(i) for i in track_indices}
    for note in notes:
        d = _as_dict(note)
        track = int(d["track"])
        if allowed is not None and track not in allowed:
            continue
        channel = int(d.get("channel", 0))
        pitch = int(d["pitch"])
        velocity = int(d["vel"])
        start = max(0, int(d["start"]))
        end = start + max(1, int(d["dur"]))
        off_velocity = max(0, min(127, int(d.get("off_vel", 0))))
        signature[(track, start, "on", channel, pitch, velocity)] += 1
        signature[(track, end, "off", channel, pitch, off_velocity)] += 1
    return signature


def _verify_exported_note_events(check, notes, track_indices=None):
    actual = _note_event_signature(check)
    expected = _expected_note_event_signature(notes, track_indices)
    if actual != expected:
        missing = sum((expected - actual).values())
        unexpected = sum((actual - expected).values())
        raise ValueError(
            "File MIDI đã được ghi nhưng xác minh sự kiện nốt không khớp "
            f"(thiếu {missing}, thừa {unexpected}). File cần được kiểm tra trước khi sử dụng."
        )


def _save_verified_midi(result: mido.MidiFile, path, notes, track_indices=None):
    """Write to a sibling temporary file; replace the destination only after verification."""
    destination = os.path.abspath(os.fspath(path))
    directory = os.path.dirname(destination) or os.curdir
    prefix = f".{os.path.basename(destination)}."
    fd, temporary = tempfile.mkstemp(prefix=prefix, suffix=".tmp.mid", dir=directory)
    os.close(fd)
    try:
        result.save(temporary)
        check = mido.MidiFile(temporary)
        _verify_exported_note_events(check, notes, track_indices)
        # Same-directory replacement is atomic on supported local filesystems.
        os.replace(temporary, destination)
        return check
    except Exception:
        try:
            os.remove(temporary)
        except OSError:
            pass
        raise


def export_midi(original: mido.MidiFile, notes, path):
    result=deepcopy(original)
    for ti in range(len(result.tracks)): result.tracks[ti]=_events_for_track(original.tracks[ti],notes,ti)
    return _save_verified_midi(result, path, notes)


def export_track(original: mido.MidiFile, notes, track_index, path):
    if not 0<=track_index<len(original.tracks): raise IndexError("Track được chọn không tồn tại.")
    global_meta=[]; seen=set(); selected_tick=0
    for msg in original.tracks[track_index]:
        selected_tick+=msg.time
        if msg.type in GLOBAL_META_TYPES: seen.add((selected_tick,msg.type,bytes(msg.bytes())))
    for track in original.tracks:
        tick=0
        for msg in track:
            tick+=msg.time
            if msg.type in GLOBAL_META_TYPES:
                key=(tick,msg.type,bytes(msg.bytes()))
                if key not in seen: seen.add(key); global_meta.append((tick,msg))
    result=mido.MidiFile(type=0,ticks_per_beat=original.ticks_per_beat)
    result.tracks.append(_events_for_track(original.tracks[track_index],notes,track_index,global_meta))
    expected=[n for n in notes if int(_as_dict(n)["track"])==track_index]
    remapped=[dict(_as_dict(n), track=0) for n in expected]
    return _save_verified_midi(result, path, remapped, track_indices=(0,))


def filter_enabled_notes(notes, disabled_tracks=()):
    """Return notes belonging to tracks that are currently enabled."""
    disabled={int(track) for track in disabled_tracks}
    return [note for note in notes if int(_as_dict(note)["track"]) not in disabled]


def compare_note_edits(original, current):
    """Compare note edits by stable _uid, so insertions/deletions do not shift pairings."""
    old=[_as_dict(note) for note in original]
    new=[_as_dict(note) for note in current]
    old_ids={n.get("_uid"):n for n in old if n.get("_uid") is not None}
    new_ids={n.get("_uid"):n for n in new if n.get("_uid") is not None}
    if len(old_ids)==len(old) and len(new_ids)==len(new):
        pairs=[(old_ids[key],new_ids[key]) for key in old_ids.keys() & new_ids.keys()]
        removed=len(old_ids.keys()-new_ids.keys())
        added=len(new_ids.keys()-old_ids.keys())
    else:
        pairs=list(zip(old,new))
        removed=max(0,len(old)-len(new))
        added=max(0,len(new)-len(old))
    deltas=[int(after["pitch"])-int(before["pitch"]) for before,after in pairs]
    return {
        "octave_up":sum(delta>0 and delta%12==0 for delta in deltas),
        "octave_down":sum(delta<0 and delta%12==0 for delta in deltas),
        "other_pitch_edits":sum(delta%12!=0 for delta in deltas),
        "removed":removed,
        "added":added,
    }


def duration_seconds(mid: mido.MidiFile, end_tick=None):
    """Convert the tempo map to seconds, optionally stopping at an edited note end."""
    tempo=500000; last_tick=0; seconds=0.0; events=[]
    for ti,tr in enumerate(mid.tracks):
        tick=0
        for mi,msg in enumerate(tr):
            tick+=msg.time
            if msg.type=="set_tempo": events.append((tick,ti,mi,msg.tempo))
    if end_tick is None:
        end_tick=max((sum(m.time for m in tr) for tr in mid.tracks),default=0)
    end_tick=max(0,int(end_tick))
    for tick,_,_,new_tempo in sorted(events):
        if tick>end_tick: break
        seconds+=mido.tick2second(tick-last_tick,mid.ticks_per_beat,tempo)
        last_tick=tick;tempo=new_tempo
    seconds+=mido.tick2second(max(0,end_tick-last_tick),mid.ticks_per_beat,tempo)
    return seconds
