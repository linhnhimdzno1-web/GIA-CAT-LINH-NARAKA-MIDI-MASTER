import tempfile, unittest, os
import mido
from midi_engine import (parse_midi, optimize_range, export_midi, export_track, duration_seconds, shift_track_octave)
class MidiEngineTests(unittest.TestCase):
    def make_mid(self):
        mid=mido.MidiFile(type=1,ticks_per_beat=480);a=mido.MidiTrack();b=mido.MidiTrack();mid.tracks=[a,b]
        a.append(mido.MetaMessage('track_name',name='Melody',time=0));a.append(mido.MetaMessage('set_tempo',tempo=500000,time=0))
        a.append(mido.Message('note_on',note=48,velocity=90,channel=0,time=0));a.append(mido.Message('note_on',note=48,velocity=70,channel=0,time=30))
        a.append(mido.Message('note_on',note=48,velocity=80,channel=1,time=0));a.append(mido.Message('note_off',note=48,channel=0,time=30))
        a.append(mido.Message('note_off',note=48,channel=0,time=30));a.append(mido.Message('note_off',note=48,channel=1,time=30));a.append(mido.MetaMessage('set_tempo',tempo=600000,time=450))
        b.append(mido.MetaMessage('track_name',name='Bass',time=0));b.append(mido.MetaMessage('time_signature',numerator=3,denominator=4,time=0))
        b.append(mido.Message('program_change',program=24,channel=2,time=0));b.append(mido.Message('note_on',note=90,velocity=100,channel=2,time=0));b.append(mido.Message('note_off',note=90,channel=2,time=480))
        return mid
    def test_pairing_same_pitch_and_channels(self):
        notes,names=parse_midi(self.make_mid());self.assertEqual(names,['Melody','Bass']);self.assertEqual(len(notes),4)
        mel=[n for n in notes if n.track==0];self.assertEqual(sorted((n.start,n.dur,n.channel) for n in mel),[(0,60,0),(30,60,0),(30,90,1)])
    def test_optimizer_uses_smallest_octave_shift_that_fits(self):
        notes=[dict(track=0,pitch=48,start=0,dur=120,vel=90,channel=0)]
        self.assertEqual(optimize_range(notes),1)
        self.assertEqual(notes[0]["pitch"],60)

    def test_optimizer_does_not_move_phrase_already_inside_target_range(self):
        notes=[dict(track=0,pitch=p,start=i*120,dur=90,vel=90,channel=0) for i,p in enumerate((60,64,67,72))]
        before=[n["pitch"] for n in notes]
        self.assertEqual(optimize_range(notes),0)
        self.assertEqual([n["pitch"] for n in notes],before)

    def test_optimizer_octaves_only(self):
        notes,_=parse_midi(self.make_mid());old=[n.pitch%12 for n in notes];self.assertEqual(optimize_range(notes),4)
        self.assertTrue(all(50<=n.pitch<=86 for n in notes));self.assertEqual(old,[n.pitch%12 for n in notes])
    def test_optimizer_keeps_phrase_in_one_octave_register(self):
        notes=[dict(track=0,pitch=p,start=i*120,dur=90,vel=90,channel=0) for i,p in enumerate((88,89,85,84))]
        optimize_range(notes);self.assertTrue(all(50<=n["pitch"]<=86 for n in notes))
        offsets=[n["pitch"]-p for n,p in zip(notes,(88,89,85,84))];self.assertEqual(len(set(offsets)),1)
    def test_optimizer_preserves_simultaneous_chord_intervals(self):
        notes=[dict(track=0,pitch=p,start=0,dur=240,vel=90,channel=0) for p in (90,94,97)]
        before=[b-a for a,b in zip((90,94),(94,97))];optimize_range(notes)
        after=[notes[1]["pitch"]-notes[0]["pitch"],notes[2]["pitch"]-notes[1]["pitch"]]
        self.assertEqual(after,before);self.assertTrue(all(50<=n["pitch"]<=86 for n in notes))
    def test_optimizer_does_not_break_chord_when_no_common_octave_fits(self):
        notes=[dict(track=0,pitch=p,start=0,dur=240,vel=90,channel=0) for p in (40,60,90)]
        before=[notes[i+1]["pitch"]-notes[i]["pitch"] for i in range(2)]
        optimize_range(notes)
        after=[notes[i+1]["pitch"]-notes[i]["pitch"] for i in range(2)]
        self.assertEqual(after,before)
        self.assertEqual([n["pitch"] for n in notes],[40,60,90])

    def test_export_rejects_zero_velocity_note(self):
        mid=self.make_mid()
        notes,_=parse_midi(mid)
        notes[0].vel=0
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,"velocity"):
                export_midi(mid,notes,os.path.join(d,"invalid.mid"))
    def test_export_overlapping_same_pitch_nested_durations(self):
        mid=mido.MidiFile(type=1,ticks_per_beat=480)
        tr=mido.MidiTrack();mid.tracks.append(tr)
        tr.append(mido.Message("note_on",note=64,velocity=90,channel=0,time=0))
        tr.append(mido.Message("note_on",note=64,velocity=80,channel=0,time=120))
        tr.append(mido.Message("note_off",note=64,velocity=22,channel=0,time=120))
        tr.append(mido.Message("note_off",note=64,velocity=11,channel=0,time=120))
        notes=[dict(track=0,pitch=64,start=0,dur=360,vel=90,channel=0,off_vel=11),
               dict(track=0,pitch=64,start=120,dur=120,vel=80,channel=0,off_vel=22)]
        with tempfile.TemporaryDirectory() as d:
            path=os.path.join(d,"overlap.mid")
            out=export_midi(mid,notes,path)
            events=[(m.type,m.note,m.velocity) for m in out.tracks[0] if m.type in ("note_on","note_off")]
            self.assertEqual(events,[("note_on",64,90),("note_on",64,80),("note_off",64,22),("note_off",64,11)])
    def test_roundtrip_preserves_notes_and_metadata(self):
        mid=self.make_mid();notes,_=parse_midi(mid);optimize_range(notes)
        with tempfile.TemporaryDirectory() as d:
            out=export_midi(mid,notes,os.path.join(d,'out.mid'));parsed,_=parse_midi(out)
            self.assertEqual(len(parsed),len(notes));self.assertTrue(any(m.type=='program_change' for t in out.tracks for m in t))
            self.assertEqual(sum(m.type=='set_tempo' for t in out.tracks for m in t),2)
    def test_export_preserves_note_off_release_velocity(self):
        mid=mido.MidiFile(type=0,ticks_per_beat=480)
        tr=mido.MidiTrack();mid.tracks.append(tr)
        tr.append(mido.Message("note_on",note=64,velocity=92,time=0))
        tr.append(mido.Message("note_off",note=64,velocity=47,time=240))
        notes,_=parse_midi(mid)
        with tempfile.TemporaryDirectory() as d:
            out=export_midi(mid,notes,os.path.join(d,"release.mid"))
            offs=[m for m in out.tracks[0] if m.type=="note_off"]
            self.assertEqual(len(offs),1)
            self.assertEqual(offs[0].velocity,47)
    def test_export_preserves_trailing_silence_after_last_note(self):
        mid=mido.MidiFile(type=0,ticks_per_beat=480)
        tr=mido.MidiTrack();mid.tracks.append(tr)
        tr.append(mido.Message("note_on",note=60,velocity=90,time=0))
        tr.append(mido.Message("note_off",note=60,velocity=0,time=240))
        tr.append(mido.MetaMessage("end_of_track",time=960))
        notes,_=parse_midi(mid)
        with tempfile.TemporaryDirectory() as d:
            path=os.path.join(d,"tail.mid")
            out=export_midi(mid,notes,path)
            self.assertEqual(sum(msg.time for msg in out.tracks[0]),1200)
    def test_track_export_carries_global_tempo_and_meter(self):
        mid=self.make_mid();notes,_=parse_midi(mid)
        with tempfile.TemporaryDirectory() as d:
            out=export_track(mid,notes,1,os.path.join(d,'bass.mid'));self.assertEqual(len(out.tracks),1)
            self.assertEqual(sum(m.type=='set_tempo' for m in out.tracks[0]),2);self.assertEqual(sum(m.type=='time_signature' for m in out.tracks[0]),1)
            parsed,_=parse_midi(out);self.assertEqual(len(parsed),1);self.assertEqual(parsed[0].pitch,90)
    def test_dangling_note_on_is_closed_at_track_end(self):
        mid=mido.MidiFile();tr=mido.MidiTrack();mid.tracks.append(tr);tr.append(mido.Message('note_on',note=64,velocity=80,time=12));tr.append(mido.MetaMessage('end_of_track',time=48))
        notes,_=parse_midi(mid);self.assertEqual(len(notes),1);self.assertEqual((notes[0].start,notes[0].dur),(12,48))
    def test_track_octave_shift_never_clips_pitch_class(self):
        notes=[dict(track=0,pitch=120,start=0,dur=10,vel=90),dict(track=0,pitch=60,start=0,dur=10,vel=90)]
        self.assertEqual(shift_track_octave(notes,0,1),1);self.assertEqual([n['pitch'] for n in notes],[120,72]);self.assertEqual([n['pitch']%12 for n in notes],[0,0])

    def test_duration_can_stop_at_edited_note_end_before_later_tempo_change(self):
        mid=mido.MidiFile(type=1,ticks_per_beat=480)
        tempo=mido.MidiTrack();notes=mido.MidiTrack();mid.tracks.extend([tempo,notes])
        tempo.append(mido.MetaMessage("set_tempo",tempo=500000,time=0))
        tempo.append(mido.MetaMessage("set_tempo",tempo=1000000,time=960))
        notes.append(mido.Message("note_on",note=60,velocity=90,time=0))
        notes.append(mido.Message("note_off",note=60,velocity=0,time=1440))
        self.assertAlmostEqual(duration_seconds(mid,480),0.5,places=6)
        self.assertAlmostEqual(duration_seconds(mid),2.0,places=6)

    def test_filter_enabled_notes_respects_disabled_tracks(self):
        from midi_engine import filter_enabled_notes
        notes=[dict(track=0,pitch=60),dict(track=1,pitch=64),dict(track=2,pitch=67)]
        self.assertEqual([n["pitch"] for n in filter_enabled_notes(notes,{1})],[60,67])

    def test_compare_note_edits_uses_stable_ids_after_deletion(self):
        from midi_engine import compare_note_edits
        original=[dict(_uid=10,pitch=60),dict(_uid=11,pitch=64),dict(_uid=12,pitch=67)]
        current=[dict(_uid=11,pitch=76),dict(_uid=12,pitch=67)]
        result=compare_note_edits(original,current)
        self.assertEqual(result,{"octave_up":1,"octave_down":0,"other_pitch_edits":0,"removed":1,"added":0})

    def test_tempo_map_duration(self):
        self.assertAlmostEqual(duration_seconds(self.make_mid()),0.59375,places=3)
class TestMusicAnalysis(unittest.TestCase):
    def test_analysis_returns_advisory_key_roles_and_chords(self):
        from music_analysis import analyze_song
        notes=[dict(track=t,pitch=p,start=s,dur=d,vel=90,channel=0) for p,s,d,t in [(48,0,1920,0),(60,0,480,1),(64,480,480,1),(67,960,480,1),(72,1440,480,1)]]
        result=analyze_song(notes,480);self.assertTrue(result["key"]);self.assertEqual(len(result["roles"]),2);self.assertTrue(result["chords"]);self.assertTrue(result["notes"])
    def test_analysis_respects_non_four_four_meter(self):
        from music_analysis import analyze_song
        notes=[dict(track=0,pitch=p,start=i*480,dur=480,vel=90,channel=0) for i,p in enumerate((60,64,67,65,62,60))]
        self.assertEqual(analyze_song(notes,480,3,4)["meter"],"3/4")
    def test_empty_analysis_is_safe(self):
        from music_analysis import analyze_song
        self.assertEqual(analyze_song([])["key"],"Không xác định")


class AtomicExportTests(unittest.TestCase):
    def make_source(self):
        mid = mido.MidiFile(type=1, ticks_per_beat=480)
        track = mido.MidiTrack()
        mid.tracks.append(track)
        track.append(mido.MetaMessage("track_name", name="Test", time=0))
        track.append(mido.Message("note_on", note=60, velocity=90, time=0))
        track.append(mido.Message("note_off", note=60, velocity=0, time=240))
        return mid

    def test_failed_verification_does_not_overwrite_existing_full_song(self):
        from unittest.mock import patch
        mid = self.make_source()
        notes, _ = parse_midi(mid)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "protected.mid")
            with open(path, "wb") as stream:
                stream.write(b"existing-good-file")
            with patch("midi_engine._verify_exported_note_events",
                       side_effect=ValueError("forced verification mismatch")):
                with self.assertRaisesRegex(ValueError, "forced verification mismatch"):
                    export_midi(mid, notes, path)
            with open(path, "rb") as stream:
                self.assertEqual(stream.read(), b"existing-good-file")
            self.assertEqual(os.listdir(folder), ["protected.mid"])

    def test_failed_verification_does_not_overwrite_existing_track_export(self):
        from unittest.mock import patch
        mid = self.make_source()
        notes, _ = parse_midi(mid)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "protected-track.mid")
            with open(path, "wb") as stream:
                stream.write(b"existing-track-file")
            with patch("midi_engine._verify_exported_note_events",
                       side_effect=ValueError("forced verification mismatch")):
                with self.assertRaisesRegex(ValueError, "forced verification mismatch"):
                    export_track(mid, notes, 0, path)
            with open(path, "rb") as stream:
                self.assertEqual(stream.read(), b"existing-track-file")
            self.assertEqual(os.listdir(folder), ["protected-track.mid"])

    def test_successful_export_leaves_no_temporary_file(self):
        mid = self.make_source()
        notes, _ = parse_midi(mid)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "verified.mid")
            result = export_midi(mid, notes, path)
            self.assertTrue(os.path.isfile(path))
            self.assertEqual(len(parse_midi(result)[0]), len(notes))
            self.assertEqual(os.listdir(folder), ["verified.mid"])

if __name__ == '__main__':
    unittest.main()
