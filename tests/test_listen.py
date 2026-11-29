import base64
from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import Mock, patch
import wave

from scripts import listen


class CompareWavsTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.before = Path(directory.name) / "before.wav"
        self.after = Path(directory.name) / "after.wav"
        self.write_wav(self.before, sample=1000)
        self.write_wav(self.after, sample=2000)

    @staticmethod
    def write_wav(path, *, sample, rate=48000):
        with wave.open(str(path), "wb") as clip:
            clip.setparams((1, 2, rate, 0, "NONE", "not compressed"))
            clip.writeframes(struct.pack("<h", sample) * (rate // 8))

    def run_comparison(self):
        with patch("sys.argv", [
            "listen.py", "--compare", str(self.before), str(self.after),
            "--goal", "Hear more kick definition", "--no-dsp",
        ]):
            listen.main()

    def test_cli_sends_both_wavs_in_one_request_and_prints_a_json_verdict(self):
        response = {"verdict": "keep", "reason": "The kick attack stands out in B."}
        client = Mock()
        client.interactions.create.return_value.status = "completed"
        client.interactions.create.return_value.output_text = json.dumps(response)

        with patch.object(listen, "gemini_client", return_value=client), redirect_stdout(io.StringIO()) as output:
            self.run_comparison()

        self.assertEqual(json.loads(output.getvalue()), response)
        client.interactions.create.assert_called_once()
        request = client.interactions.create.call_args.kwargs
        self.assertEqual(request["response_format"]["mime_type"], "application/json")
        self.assertIn("Hear more kick definition", request["input"][0]["text"])
        self.assertIn("baseline", request["input"][1]["text"])
        self.assertIn("candidate", request["input"][3]["text"])
        self.assertEqual(base64.b64decode(request["input"][2]["data"]), self.before.read_bytes())
        self.assertEqual(base64.b64decode(request["input"][4]["data"]), self.after.read_bytes())

    def test_cli_rejects_invalid_gemini_verdicts(self):
        client = Mock()
        client.interactions.create.return_value.status = "completed"
        for response in ("invalid JSON", '{"verdict":"keep","reason":" "}', '{"verdict":"maybe","reason":"Unclear"}'):
            with self.subTest(response=response):
                client.interactions.create.return_value.output_text = response
                with (
                    patch.object(listen, "gemini_client", return_value=client),
                    redirect_stdout(io.StringIO()) as output,
                    redirect_stderr(io.StringIO()),
                    self.assertRaises(SystemExit) as error,
                ):
                    self.run_comparison()
                self.assertEqual(error.exception.code, 1)
                self.assertEqual(output.getvalue(), "")

    def test_incomplete_response_cannot_keep_an_edit(self):
        client = Mock()
        client.interactions.create.return_value.status = "incomplete"
        client.interactions.create.return_value.output_text = '{"verdict":"keep","reason":"The attack improved."}'
        with (
            patch.object(listen, "gemini_client", return_value=client),
            redirect_stdout(io.StringIO()) as output,
            redirect_stderr(io.StringIO()),
            self.assertRaises(SystemExit) as error,
        ):
            self.run_comparison()
        self.assertEqual(error.exception.code, 1)
        self.assertEqual(output.getvalue(), "")

    def test_identical_audio_cannot_be_kept(self):
        self.after.write_bytes(self.before.read_bytes())
        with patch.object(listen, "gemini_client") as client, redirect_stdout(io.StringIO()) as output:
            self.run_comparison()
        self.assertEqual(json.loads(output.getvalue())["verdict"], "revert")
        client.assert_not_called()

    def test_silent_and_incompatible_audio_are_rejected_before_comparison(self):
        for sample, rate in ((0, 48000), (2000, 44100)):
            with self.subTest(sample=sample, rate=rate):
                self.write_wav(self.after, sample=sample, rate=rate)
                with (
                    patch.object(listen, "gemini_client") as client,
                    redirect_stderr(io.StringIO()),
                    self.assertRaises(SystemExit) as error,
                ):
                    self.run_comparison()
                self.assertEqual(error.exception.code, 1)
                client.assert_not_called()
