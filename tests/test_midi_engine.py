import mido
import pytest
from midi_engine import Note, export_midi, export_track, parse_midi


def make_mid():
    mid = mido.MidiFile(type=1, ticks_per_beat=480)
    meta = mido.MidiTrack()
    meta.append(mido.MetaMessage("track_name", name="Conductor", time=0))
    meta.append(mido.MetaMessage("set_tempo", tempo=500000, time=0))
    meta.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
    meta.append(mido.MetaMessage("end_of_track", time=960))
    music = mido.MidiTrack()
    music.append(mido.MetaMessage("track_name", name="Piano", time=0))
    music.append(mido.Message("note_on", note=60, velocity=90, time=0, channel=0))
    music.append(mido.Message("note_off", note=60, velocity=17, time=240, channel=0))
    music.append(mido.MetaMessage("end_of_track", time=720))
    mid.tracks.extend([meta, music])
    return mid


def test_export_round_trip_preserves_notes_and_meta(tmp_path):
    mid = make_mid()
    notes, _ = parse_midi(mid)
    path = tmp_path / "roundtrip.mid"
    out = export_midi(mid, notes, path)
    reparsed, _ = parse_midi(out)
    assert [(n.track, n.pitch, n.start, n.dur, n.vel) for n in reparsed] == [
        (n.track, n.pitch, n.start, n.dur, n.vel) for n in notes
    ]
    assert path.exists()
    assert any(msg.type == "set_tempo" for tr in out.tracks for msg in tr)


def test_overlapping_same_pitch_events_verify_without_false_duration_mismatch(tmp_path):
    mid = make_mid()
    # Two same-pitch notes overlap and have nested note-off times. MIDI 1.0
    # stores events, not note-instance IDs, so parsed pairing can be ambiguous.
    notes = [
        Note(track=1, pitch=64, start=0, dur=360, vel=90, channel=0, off_vel=11),
        Note(track=1, pitch=64, start=120, dur=120, vel=80, channel=0, off_vel=22),
    ]
    path = tmp_path / "overlap.mid"
    export_midi(mid, notes, path)
    assert path.exists()
    saved = mido.MidiFile(path)
    events = [(msg.type, msg.note, msg.velocity) for msg in saved.tracks[1]
              if msg.type in ("note_on", "note_off")]
    assert events == [
        ("note_on", 64, 90),
        ("note_on", 64, 80),
        ("note_off", 64, 22),
        ("note_off", 64, 11),
    ]


def test_export_track_remaps_track_and_preserves_event_data(tmp_path):
    mid = make_mid()
    notes = [
        Note(track=1, pitch=60, start=0, dur=240, vel=90, channel=0, off_vel=5)
    ]
    path = tmp_path / "track.mid"
    out = export_track(mid, notes, 1, path)
    parsed, _ = parse_midi(out)
    assert len(parsed) == 1
    assert parsed[0].pitch == 60
    assert parsed[0].dur == 240


def test_invalid_note_fails_before_file_is_created(tmp_path):
    mid = make_mid()
    path = tmp_path / "invalid.mid"
    with pytest.raises(ValueError):
        export_midi(mid, [Note(track=1, pitch=200, start=0, dur=100, vel=90)], path)
    assert not path.exists()
