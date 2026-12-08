import unittest
from midi_engine import infer_track_roles, optimize_range


class RoleAwareOptimizerTests(unittest.TestCase):
    def test_infers_bass_and_melody_tracks_conservatively(self):
        notes = [
            dict(track=0, pitch=p, start=i*120, dur=90, vel=90)
            for i, p in enumerate((42, 45, 48, 50))
        ] + [
            dict(track=1, pitch=p, start=i*120, dur=90, vel=90)
            for i, p in enumerate((74, 76, 79, 81))
        ]
        roles = infer_track_roles(notes)
        self.assertEqual(roles[0], "bass")
        self.assertEqual(roles[1], "melody")

    def test_explicit_melody_role_can_choose_higher_valid_octave(self):
        bass = [dict(track=0, pitch=40, start=0, dur=120, vel=90)]
        melody = [dict(track=0, pitch=40, start=0, dur=120, vel=90)]
        optimize_range(bass, track_roles={0: "bass"})
        optimize_range(melody, track_roles={0: "melody"})
        self.assertEqual(bass[0]["pitch"], 52)
        self.assertEqual(melody[0]["pitch"], 76)

    def test_in_range_notes_remain_untouched_even_with_role_target(self):
        notes = [dict(track=0, pitch=p, start=i*120, dur=90, vel=90)
                 for i, p in enumerate((60, 64, 67, 72))]
        before = [n["pitch"] for n in notes]
        self.assertEqual(optimize_range(notes, track_roles={0: "bass"}), 0)
        self.assertEqual([n["pitch"] for n in notes], before)

    def test_role_aware_fit_preserves_pitch_class_and_note_count(self):
        notes = [dict(track=0, pitch=p, start=i*120, dur=90, vel=90)
                 for i, p in enumerate((40, 43, 47, 50))]
        before_pc = [n["pitch"] % 12 for n in notes]
        before_count = len(notes)
        optimize_range(notes, track_roles={0: "melody"})
        self.assertEqual(len(notes), before_count)
        self.assertEqual([n["pitch"] % 12 for n in notes], before_pc)
        self.assertTrue(all(50 <= n["pitch"] <= 86 for n in notes))


if __name__ == "__main__":
    unittest.main()
