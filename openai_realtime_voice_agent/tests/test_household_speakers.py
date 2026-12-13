"""household_speakers: any number of people, by voice print only."""
import os
import unittest
from types import SimpleNamespace
from unittest import mock

import numpy as np

from app import enrollment, speaker_context, voiceprint
from app.speaker_context import SpeakerProbe, configured_speakers, household_speakers, verdict_text

PEOPLE = ["Alex", "Sam", "Robin"]


class TestNames(unittest.TestCase):
    def test_the_list_is_cleaned_and_joined_with_the_voice_type_names(self):
        env = {"HOUSEHOLD_SPEAKERS": " Alex, Sam ,,Alex", "SPEAKER_MALE_NAME": "Alex", "SPEAKER_FEMALE_NAME": ""}
        with mock.patch.dict(os.environ, env):
            self.assertEqual(household_speakers(), ["Alex", "Sam"])
            self.assertEqual(configured_speakers(), ["Alex", "Sam"])


class TestProbe(unittest.IsolatedAsyncioTestCase):
    async def verdict(self, print_verdict, pitch=("female", 230.0, 90)):
        probe = SpeakerProbe("", "", PEOPLE)
        with mock.patch.object(speaker_context.voiceprint, "identify", return_value=print_verdict), \
                mock.patch.object(speaker_context.voiceprint, "available", return_value=False), \
                mock.patch.object(speaker_context, "classify_gender", return_value=pitch):
            await probe._classify(b"")
        return probe

    async def test_each_listed_person_is_named_by_print(self):
        for person in PEOPLE:
            probe = await self.verdict(("match", person.lower(), 0.6))
            self.assertEqual((probe.verdict_name(), probe.progress_name(), probe.memory_author()), (person,) * 3)

    async def test_pitch_names_nobody_and_cannot_change_memory(self):
        for level in ("unavailable", "uncertain", "unknown"):
            probe = await self.verdict((level, "sam" if level == "uncertain" else None, 0.3))
            self.assertIsNone(probe.verdict_name())
            self.assertIsNone(probe.memory_author())

    async def test_an_unsure_voice_may_be_anyone_listed(self):
        self.assertIn("Alex or Sam or Robin", verdict_text(SpeakerProbe("", "", PEOPLE), "female", None, 230.0))


class TestMargin(unittest.TestCase):
    def level(self, second, margin):
        # The voice scores 0.50 for alex and ``second`` for sam.
        prints = {"alex": np.array([0.50, 0.0]), "sam": np.array([second, 0.0])}
        with mock.patch.object(voiceprint, "_prints", prints), \
                mock.patch.object(voiceprint, "_voiced_only", side_effect=lambda pcm: pcm), \
                mock.patch.object(voiceprint, "embed", return_value=np.array([1.0, 0.0])):
            return voiceprint.identify(b"\0" * 160000, margin)[:2]

    def test_two_close_voices_are_only_uncertain(self):
        self.assertEqual(self.level(0.48, voiceprint.RUNNER_UP_MARGIN), ("uncertain", "alex"))
        self.assertEqual(self.level(0.30, voiceprint.RUNNER_UP_MARGIN), ("match", "alex"))
        self.assertEqual(self.level(0.48, 0.0), ("match", "alex"))

    def test_the_match_score_is_a_setting(self):
        for setting, level in (("0.6", "uncertain"), ("0.45", "match"), ("", "match"), ("junk", "match")):
            with mock.patch.dict(os.environ, {"VOICEPRINT_MATCH_SCORE": setting}):
                self.assertEqual(self.level(0.1, 0.0)[0], level, setting)
        with mock.patch.dict(os.environ, {"VOICEPRINT_MATCH_SCORE": "0.1"}):
            self.assertEqual(voiceprint.match_threshold(), voiceprint.UNCERTAIN_THRESHOLD)


class TestEnrollment(unittest.IsolatedAsyncioTestCase):
    async def start(self, household, guess=None, **arguments):
        started, results = [], []
        conductor = SimpleNamespace(running=False, start=lambda person, device: started.append(person) or True)

        async def result_callback(result):
            results.append(result)
        handler = enrollment.create_enrollment_tool_handler(conductor, "hallway", lambda: guess, household)
        await handler(SimpleNamespace(arguments={"action": "start", **arguments}, result_callback=result_callback))
        return started, results[-1]

    async def test_a_listed_name_starts_in_its_own_spelling(self):
        self.assertEqual((await self.start(PEOPLE, person="robin"))[0], ["Robin"])

    async def test_no_name_or_an_unlisted_one_starts_nothing(self):
        for arguments in ({}, {"person": "Kim"}):
            started, result = await self.start(PEOPLE, guess="Sam", **arguments)
            self.assertEqual(started, [])
            self.assertIn("Alex, Sam, Robin", result["error"])

    async def test_without_a_list_the_voice_still_decides(self):
        self.assertEqual((await self.start((), guess="Sam"))[0], ["Sam"])

    def test_the_tool_offers_only_listed_names(self):
        person = enrollment.get_enrollment_tool_definition(PEOPLE)["parameters"]["properties"]["person"]
        self.assertEqual(person["enum"], PEOPLE)
        self.assertNotIn("enum", enrollment.get_enrollment_tool_definition()["parameters"]["properties"]["person"])


if __name__ == "__main__":
    unittest.main()
