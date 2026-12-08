import os
import tempfile
import unittest
import mido
from midi_engine import parse_midi, export_midi


class ProductionTempoPreservationTests(unittest.TestCase):
    def test_export_keeps_all_tempo_and_meter_changes_at_original_ticks(self):
        mid = mido.MidiFile(type=1, ticks_per_beat=480)
        conductor = mido.MidiTrack()
        notes_track = mido.MidiTrack()
        mid.tracks.extend([conductor, notes_track])
        conductor.append(mido.MetaMessage("set_tempo", tempo=500000, time=0))
        conductor.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
        conductor.append(mido.MetaMessage("time_signature", numerator=3, denominator=4, time=480))
        conductor.append(mido.MetaMessage("set_tempo", tempo=400000, time=480))
        notes_track.append(mido.Message("note_on", note=60, velocity=90, time=0))
        notes_track.append(mido.Message("note_off", note=60, velocity=0, time=1440))
        parsed, _ = parse_midi(mid)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "roundtrip.mid")
            result = export_midi(mid, parsed, path)
        found_tempo = []
        found_meter = []
        for track in result.tracks:
            tick = 0
            for msg in track:
                tick += msg.time
                if msg.type == "set_tempo":
                    found_tempo.append((tick, msg.tempo))
                elif msg.type == "time_signature":
                    found_meter.append((tick, msg.numerator, msg.denominator))
        self.assertEqual(found_tempo, [(0, 500000), (960, 400000)])
        self.assertEqual(found_meter, [(0, 4, 4), (480, 3, 4)])

    def test_default_tempo_remains_implicit_when_source_has_no_tempo_event(self):
        mid = mido.MidiFile()
        mid.tracks.append(mido.MidiTrack())
        parsed, _ = parse_midi(mid)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "roundtrip.mid")
            result = export_midi(mid, parsed, path)
        self.assertFalse(any(m.type == "set_tempo" for tr in result.tracks for m in tr))
        self.assertEqual(result.ticks_per_beat, 480)


if __name__ == "__main__":
    unittest.main()
