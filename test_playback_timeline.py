import unittest
import mido
from winmm_player import build_event_timeline, scale_midi_tempo
class PlaybackTimelineTests(unittest.TestCase):
    def test_timeline_converts_ticks_to_seconds(self):
        mid=mido.MidiFile(type=0,ticks_per_beat=480);tr=mido.MidiTrack();mid.tracks.append(tr)
        tr.append(mido.Message('note_on',note=60,velocity=90,time=0));tr.append(mido.Message('note_off',note=60,velocity=0,time=480))
        events=build_event_timeline(mid);self.assertEqual(len(events),2);self.assertAlmostEqual(events[0].seconds,0.0);self.assertAlmostEqual(events[1].seconds,.5)
    def test_timeline_honors_tempo_change(self):
        mid=mido.MidiFile(type=1,ticks_per_beat=480);meta=mido.MidiTrack();notes=mido.MidiTrack();mid.tracks.extend([meta,notes])
        meta.append(mido.MetaMessage('set_tempo',tempo=500000,time=0));meta.append(mido.MetaMessage('set_tempo',tempo=1000000,time=480))
        notes.append(mido.Message('note_on',note=60,velocity=90,time=0));notes.append(mido.Message('note_on',note=62,velocity=90,time=960))
        events=build_event_timeline(mid);self.assertEqual(len(events),2);self.assertAlmostEqual(events[0].seconds,0.0);self.assertAlmostEqual(events[1].seconds,1.5)
    def test_playback_speed_scales_timeline(self):
        mid=mido.MidiFile(type=0,ticks_per_beat=480);tr=mido.MidiTrack();mid.tracks.append(tr)
        tr.append(mido.Message('note_on',note=60,velocity=90,time=0));tr.append(mido.Message('note_off',note=60,velocity=0,time=480))
        self.assertAlmostEqual(build_event_timeline(mid,speed=2.0)[1].seconds,0.25)
        self.assertAlmostEqual(build_event_timeline(mid,speed=0.5)[1].seconds,1.0)
        with self.assertRaises(ValueError): build_event_timeline(mid,speed=3.0)
    def test_soundfont_preview_speed_scales_tempo_events(self):
        mid=mido.MidiFile(type=0,ticks_per_beat=480);tr=mido.MidiTrack();mid.tracks.append(tr)
        tr.append(mido.MetaMessage('set_tempo',tempo=500000,time=0))
        tr.append(mido.Message('note_on',note=60,velocity=90,time=0))
        tr.append(mido.Message('note_off',note=60,velocity=0,time=480))
        fast=scale_midi_tempo(mid,2.0);slow=scale_midi_tempo(mid,0.5)
        self.assertEqual(next(m.tempo for m in fast.tracks[0] if m.type=='set_tempo'),250000)
        self.assertEqual(next(m.tempo for m in slow.tracks[0] if m.type=='set_tempo'),1000000)
        self.assertEqual(next(m.tempo for m in mid.tracks[0] if m.type=='set_tempo'),500000)
    def test_timeline_keeps_program_and_controller_messages(self):
        mid=mido.MidiFile(type=0,ticks_per_beat=480);tr=mido.MidiTrack();mid.tracks.append(tr)
        tr.append(mido.Message('program_change',program=10,time=0));tr.append(mido.Message('control_change',control=7,value=100,time=120));tr.append(mido.Message('note_on',note=64,velocity=80,time=120))
        events=build_event_timeline(mid);self.assertEqual([e.message[0]&0xF0 for e in events],[0xC0,0xB0,0x90]);self.assertAlmostEqual(events[-1].seconds,.25)
if __name__=='__main__':unittest.main()
