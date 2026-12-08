import unittest
import time
import mido
from winmm_player import build_event_timeline, WinMMPlayer
from app_favorite import transpose_notes, LO, HI

class TransposeTests(unittest.TestCase):
    def test_transpose_moves_every_note_uniformly_and_preserves_intervals(self):
        notes=[{"pitch":50},{"pitch":60},{"pitch":86}]
        changed=transpose_notes(notes,1,0,127)
        self.assertEqual(changed,3)
        self.assertEqual([n["pitch"] for n in notes],[51,61,87])
        self.assertEqual(notes[1]["pitch"]-notes[0]["pitch"],10)

    def test_transpose_is_atomic_if_a_note_would_exceed_midi_limits(self):
        notes=[{"pitch":60},{"pitch":127}]
        with self.assertRaises(ValueError):
            transpose_notes(notes,1,0,127)
        self.assertEqual([n["pitch"] for n in notes],[60,127])

    def test_transpose_keeps_notes_outside_optimization_range_visible(self):
        notes=[{"pitch":50},{"pitch":60}]
        transpose_notes(notes,-1,0,127)
        self.assertEqual([n["pitch"] for n in notes],[49,59])

class LiveTimelineTests(unittest.TestCase):
    def test_elapsed_includes_original_seek_offset(self):
        player=object.__new__(WinMMPlayer)
        player._start_offset=3.5
        player._started_at=time.perf_counter()-0.1
        self.assertGreaterEqual(player.elapsed,3.5)

    def test_seek_restores_held_note_and_channel_program(self):
        mid=mido.MidiFile(ticks_per_beat=480)
        track=mido.MidiTrack();mid.tracks.append(track)
        track.append(mido.Message("program_change",program=10,time=0))
        track.append(mido.Message("note_on",note=60,velocity=90,time=0))
        track.append(mido.Message("note_off",note=60,velocity=0,time=960))
        timeline=build_event_timeline(mid,start_at=0.5)
        self.assertEqual(timeline[0].message[0]&0xF0,0xC0)
        self.assertEqual(timeline[1].message[0]&0xF0,0x90)
        self.assertEqual(timeline[-1].message[0]&0xF0,0x80)
        self.assertAlmostEqual(timeline[-1].seconds,0.5,places=3)

    def test_seek_restores_all_overlapping_same_pitch_notes(self):
        mid=mido.MidiFile(ticks_per_beat=480)
        track=mido.MidiTrack();mid.tracks.append(track)
        track.append(mido.Message("note_on",note=60,velocity=90,time=0))
        track.append(mido.Message("note_on",note=60,velocity=80,time=240))
        track.append(mido.Message("note_off",note=60,velocity=0,time=720))
        timeline=build_event_timeline(mid,start_at=0.4)
        restored=[e for e in timeline if e.seconds==0.0 and e.message[0]&0xF0==0x90]
        self.assertEqual(len(restored),2)

    def test_seek_keeps_future_events_at_relative_time(self):
        mid=mido.MidiFile(ticks_per_beat=480)
        track=mido.MidiTrack();mid.tracks.append(track)
        track.append(mido.Message("note_on",note=64,velocity=80,time=480))
        timeline=build_event_timeline(mid,start_at=0.25)
        self.assertEqual(len(timeline),1)
        self.assertAlmostEqual(timeline[0].seconds,0.25,places=3)

if __name__=="__main__":
    unittest.main()
