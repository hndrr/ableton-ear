import base64
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
import io
import json
import os
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch
import wave

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "ableton-ear" / "scripts"
spec = spec_from_file_location("listen", SCRIPTS / "listen.py")
listen = module_from_spec(spec)
with patch.object(sys, "dont_write_bytecode", True):
    spec.loader.exec_module(listen)


class ListenTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.before = Path(directory.name) / "before.wav"
        self.after = Path(directory.name) / "after.wav"
        self.write_wav(self.before, sample=1000)
        self.write_wav(self.after, sample=2000)
        self.compare_args = [
            "--compare", str(self.before), str(self.after),
            "--goal", "Hear more kick definition", "--no-dsp",
        ]

    @staticmethod
    def write_wav(path, *, sample, rate=48000, frames=None, width=2):
        with wave.open(str(path), "wb") as clip:
            clip.setparams((1, width, rate, 0, "NONE", "not compressed"))
            clip.writeframes(sample.to_bytes(width, "little", signed=True) * (rate // 8 if frames is None else frames))

    def run_comparison(self):
        with patch("sys.argv", ["listen.py", *self.compare_args]):
            listen.main()

    def cli_error(self, args, *, code=1):
        with (
            patch("sys.argv", ["listen.py", *args]),
            redirect_stdout(io.StringIO()) as stdout,
            redirect_stderr(io.StringIO()) as stderr,
            self.assertRaises(SystemExit) as error,
        ):
            listen.main()
        self.assertEqual(error.exception.code, code)
        self.assertEqual(stdout.getvalue(), "")
        self.assertNotIn("Traceback", stderr.getvalue())
        return stderr.getvalue()

    @staticmethod
    def upload(name, state="ACTIVE"):
        return SimpleNamespace(
            name=f"files/{name}", uri=f"https://example.invalid/{name}", mime_type="audio/wav", state=state
        )

    def assert_deletions(self, client, *names):
        self.assertEqual(
            client.files.delete.call_args_list,
            [call(name=name, config={"http_options": {"timeout": 15_000}}) for name in names],
        )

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
        self.assertIs(request["store"], False)
        self.assertEqual(request["timeout"], 180)
        self.assertEqual(request["response_format"]["mime_type"], "application/json")
        self.assertIn("Hear more kick definition", request["input"][0]["text"])
        self.assertIn("baseline", request["input"][1]["text"])
        self.assertIn("candidate", request["input"][3]["text"])
        self.assertEqual(base64.b64decode(request["input"][2]["data"]), self.before.read_bytes())
        self.assertEqual(base64.b64decode(request["input"][4]["data"]), self.after.read_bytes())
        client.files.upload.assert_not_called()
        client.files.delete.assert_not_called()

    def test_single_clip_budget_includes_base64_padding_prompt_and_dsp(self):
        client = Mock()
        client.interactions.create.return_value.status = "completed"
        client.interactions.create.return_value.output_text = "Clear kick."
        client.files.upload.return_value = self.upload("a")
        encoded = base64.b64encode(self.before.read_bytes()).decode()
        prompt = "聴いて"
        budget = len(encoded) + len(json.dumps(prompt, ensure_ascii=False).encode())
        with patch.object(listen, "gemini_client", return_value=client), patch.object(listen, "INLINE_BUDGET", budget):
            self.assertEqual(listen.ask_gemini(self.before, prompt, "test", ""), "Clear kick.")
            request = client.interactions.create.call_args.kwargs
            self.assertIs(request["store"], False)
            self.assertEqual(request["timeout"], 180)
            self.assertEqual(request["input"][1]["data"], encoded)
            self.assertNotIn("response_format", request)
            client.files.upload.assert_not_called()
            listen.ask_gemini(self.before, prompt, "test", "Peak: -3 dB")
            content = client.interactions.create.call_args.kwargs["input"]
            self.assertIn("Peak: -3 dB", content[0]["text"])
            self.assertEqual(content[1]["uri"], self.upload("a").uri)
            self.assert_deletions(client, "files/a")

    def test_single_clip_rejects_partial_or_empty_responses(self):
        for status, text in [("incomplete", "Partial critique"), ("completed", " ")]:
            client = Mock()
            client.interactions.create.return_value = SimpleNamespace(status=status, output_text=text)
            with self.subTest(status=status), patch.object(listen, "gemini_client", return_value=client):
                error = self.cli_error(["--file", str(self.before), "--no-dsp"])
                self.assertIn("ERROR: Gemini", error)
                self.assertNotIn("Partial critique", error)

    def test_single_clip_reports_api_error_and_deletes_its_upload(self):
        client = Mock()
        client.files.upload.return_value = self.upload("a")
        failure = RuntimeError("private response body")
        failure.status_code = 429
        client.interactions.create.side_effect = failure
        with patch.object(listen, "gemini_client", return_value=client), patch.object(listen, "INLINE_BUDGET", 1):
            error = self.cli_error(["--file", str(self.before), "--no-dsp"])
        self.assertIn("HTTP 429", error)
        self.assertNotIn("private response body", error)
        self.assert_deletions(client, "files/a")

    def test_dsp_is_available_before_a_single_clip_request_times_out(self):
        client = Mock()
        with (
            patch("sys.argv", ["listen.py", "--file", str(self.before)]),
            patch.object(listen, "run_dsp_analysis", return_value="Peak: -3 dB"),
            patch.object(listen, "gemini_client", return_value=client),
            redirect_stdout(io.StringIO()) as output,
            redirect_stderr(io.StringIO()) as errors,
        ):
            def timeout(**kwargs):
                self.assertIn("Peak: -3 dB", output.getvalue())
                raise TimeoutError("private details")

            client.interactions.create.side_effect = timeout
            with self.assertRaises(SystemExit) as exit_code:
                listen.main()
        self.assertEqual(exit_code.exception.code, 1)
        self.assertIn("TimeoutError", errors.getvalue())
        self.assertNotIn("private details", errors.getvalue())
        self.assertNotIn("Listening with", output.getvalue())

    def test_default_capture_options_still_apply_outside_comparison_mode(self):
        with (
            patch("sys.argv", ["listen.py", "--no-dsp"]),
            patch.object(listen, "capture_live_audio") as capture,
            patch.object(listen, "gemini_client") as setup,
            patch.object(listen, "ask_gemini", return_value="Clear kick.") as ask,
            redirect_stdout(io.StringIO()) as output,
        ):
            listen.main()
        path, duration, process, capture_all = capture.call_args.args
        self.assertEqual((duration, process, capture_all), (6.0, "ableton", False))
        setup.assert_called_once_with()
        self.assertIs(ask.call_args.kwargs["client"], setup.return_value)
        self.assertFalse(path.exists())
        self.assertIn("Clear kick.", output.getvalue())

    def test_live_checks_sdk_and_key_before_recording(self):
        with patch.object(listen, "capture_live_audio") as capture, patch.dict(os.environ, clear=True):
            for google, message in [(None, "google-genai"), (SimpleNamespace(genai=Mock()), "GEMINI_API_KEY")]:
                with self.subTest(message=message), patch.dict(sys.modules, {"google": google}):
                    error = self.cli_error(["--duration", "6", "--output", str(self.before)])
                    self.assertIn(message, error)
                    capture.assert_not_called()

    def test_recorder_path_source_selection_and_exit_code(self):
        recorder = SCRIPTS / "record.sh"
        self.assertTrue(recorder.is_file())
        output = self.before.with_name("Live take.wav")
        expected = ["bash", str(recorder), "--duration", "7.5", "--output", str(output)]
        for capture_all, flags in [(False, ["--process", "other.app"]), (True, ["--all"])]:
            with self.subTest(flags=flags), patch.object(listen.subprocess, "run") as run:
                run.return_value.returncode = 0
                listen.capture_live_audio(output, 7.5, "other.app", capture_all)
                run.assert_called_once_with(expected + flags, check=False)
        with patch.object(listen.subprocess, "run", return_value=SimpleNamespace(returncode=42)):
            with self.assertRaises(SystemExit) as error:
                listen.capture_live_audio(output, 7.5, "other.app", False)
            self.assertEqual(error.exception.code, 42)

    def test_cli_passes_question_to_gemini(self):
        question = "キックがベースに埋もれるのはどこ？"
        client = Mock()
        client.interactions.create.return_value = SimpleNamespace(status="completed", output_text="Clear.")
        with (
            patch("sys.argv", ["listen.py", "--file", str(self.before), "--prompt", question, "--no-dsp"]),
            patch.object(listen, "gemini_client", return_value=client),
            redirect_stdout(io.StringIO()),
        ):
            listen.main()
        self.assertEqual(client.interactions.create.call_args.kwargs["input"][0]["text"], question)

    def test_24_bit_comparison_preserves_low_bits_order_and_originals(self):
        self.write_wav(self.before, sample=-4194304, width=3)
        self.write_wav(self.after, sample=-4194303, width=3)
        originals = [path.read_bytes() for path in (self.before, self.after)]
        client = Mock()
        client.interactions.create.return_value = SimpleNamespace(
            status="completed", output_text=json.dumps({"verdict": "revert", "reason": "No audible change."}),
        )
        with patch.object(listen, "gemini_client", return_value=client), redirect_stdout(io.StringIO()):
            self.run_comparison()
        parts = client.interactions.create.call_args.kwargs["input"]
        self.assertEqual([base64.b64decode(parts[i]["data"]) for i in (2, 4)], originals)
        self.assertEqual([path.read_bytes() for path in (self.before, self.after)], originals)
        self.assertIn("Peak: -6.0 dBFS", listen.run_dsp_analysis(self.before))

    def test_mixed_depth_equivalent_samples_do_not_trigger_an_upload(self):
        self.write_wav(self.before, sample=-1000)
        self.write_wav(self.after, sample=-1000 * 256, width=3)
        with patch.object(listen, "gemini_client") as client, redirect_stdout(io.StringIO()) as output:
            self.run_comparison()
        self.assertEqual(json.loads(output.getvalue())["verdict"], "revert")
        client.assert_not_called()

    def test_invalid_24_bit_and_unsupported_width_stop_before_upload(self):
        with patch.object(listen, "gemini_client") as client:
            self.write_wav(self.after, sample=0, width=3)
            self.assertIn("silent", self.cli_error(self.compare_args))
            self.after.write_bytes(self.after.read_bytes()[:-1])
            self.assertIn("truncated", self.cli_error(self.compare_args))
            self.write_wav(self.after, sample=1, width=4)
            self.assertIn("16-bit or 24-bit PCM", self.cli_error(self.compare_args))
            client.assert_not_called()

    def test_uploads_both_clips_and_pairs_dsp_with_the_correct_recording(self):
        client = Mock()
        client.files.upload.side_effect = [self.upload("a"), self.upload("b")]
        response = {"verdict": "revert", "reason": "A sounds clearer."}
        client.interactions.create.return_value = SimpleNamespace(status="completed", output_text=json.dumps(response))
        with (
            patch.object(listen, "gemini_client", return_value=client),
            patch.object(listen, "INLINE_BUDGET", 1),
            patch.object(listen, "run_dsp_analysis", side_effect=["File: x\nPeak: -2", "File: y\nPeak: -5"]),
        ):
            result = listen.compare_wavs(self.before, self.after, "Clear kick", "test", use_dsp=True)
        self.assertEqual(result, response)
        self.assertIs(client.interactions.create.call_args.kwargs["store"], False)
        client.files.get.assert_not_called()
        content = client.interactions.create.call_args.kwargs["input"]
        for index, name, peak in [(1, "a", "-2"), (3, "b", "-5")]:
            self.assertIn(f"Peak: {peak}", content[index]["text"])
            self.assertNotIn("File:", content[index]["text"])
            self.assertEqual(content[index + 1]["uri"], self.upload(name).uri)
        self.assert_deletions(client, "files/b", "files/a")

    def test_waits_for_active_file_and_uses_its_uri(self):
        client = Mock()
        pending = self.upload("a", "PROCESSING")
        pending.uri = None
        client.files.upload.return_value = pending
        client.files.get.side_effect = [pending, self.upload("a")]
        client.interactions.create.return_value = SimpleNamespace(status="completed", output_text="Clear.")
        with (
            patch.object(listen, "gemini_client", return_value=client),
            patch.object(listen, "INLINE_BUDGET", 1),
            patch.object(listen.time, "sleep"),
        ):
            self.assertEqual(listen.ask_gemini(self.before, "Listen", "test", ""), "Clear.")
        self.assertEqual([c.kwargs["name"] for c in client.files.get.call_args_list], ["files/a", "files/a"])
        content = client.interactions.create.call_args.kwargs["input"]
        self.assertEqual(content[1]["uri"], self.upload("a").uri)
        self.assert_deletions(client, "files/a")

    def test_failed_processing_of_second_upload_stops_comparison_and_deletes_both(self):
        client = Mock()
        client.files.upload.side_effect = [self.upload("a"), self.upload("b", "PROCESSING")]
        client.files.get.return_value = self.upload("b", "FAILED")
        with (
            patch.object(listen, "gemini_client", return_value=client),
            patch.object(listen, "INLINE_BUDGET", 1),
            patch.object(listen.time, "sleep"),
        ):
            error = self.cli_error(self.compare_args)
        self.assertIn("FAILED", error)
        self.assertIn("files/b", error)
        client.interactions.create.assert_not_called()
        self.assert_deletions(client, "files/b", "files/a")

    def test_file_processing_timeout_stops_inference_and_deletes_upload(self):
        client = Mock()
        client.files.upload.return_value = self.upload("a", "PROCESSING")
        client.files.get.return_value = self.upload("a", "PROCESSING")
        with (
            patch.object(listen, "gemini_client", return_value=client),
            patch.object(listen, "INLINE_BUDGET", 1),
            patch.object(listen, "time") as clock,
        ):
            def advance(seconds):
                clock.monotonic.return_value += seconds

            clock.monotonic.return_value = 0
            clock.sleep.side_effect = advance
            error = self.cli_error(["--file", str(self.before), "--no-dsp"])
        self.assertIn("timed out", error)
        self.assertEqual(clock.monotonic.return_value, listen.FILE_READY_TIMEOUT_SECONDS)
        self.assertEqual(client.files.get.call_args.kwargs["config"]["http_options"]["timeout"], 1000)
        client.interactions.create.assert_not_called()
        self.assert_deletions(client, "files/a")

    def test_accepts_active_response_from_last_poll_started_before_deadline(self):
        client = Mock()
        client.files.upload.return_value = self.upload("a", "PROCESSING")
        client.interactions.create.return_value = SimpleNamespace(status="completed", output_text="Clear.")
        with (
            patch.object(listen, "gemini_client", return_value=client),
            patch.object(listen, "INLINE_BUDGET", 1),
            patch.object(listen, "time") as clock,
        ):
            def late_response(**kwargs):
                clock.monotonic.return_value = listen.FILE_READY_TIMEOUT_SECONDS + 1
                return self.upload("a")

            clock.monotonic.return_value = 0
            client.files.get.side_effect = late_response
            self.assertEqual(listen.ask_gemini(self.before, "Listen", "test", ""), "Clear.")
        client.files.get.assert_called_once()
        self.assert_deletions(client, "files/a")

    def test_retries_transient_status_errors_without_reuploading(self):
        client = Mock()
        client.files.upload.return_value = self.upload("a", "PROCESSING")
        limited, unavailable = RuntimeError(), RuntimeError()
        limited.code = 429
        unavailable.status_code = 503
        client.files.get.side_effect = [limited, unavailable, self.upload("a")]
        client.interactions.create.return_value = SimpleNamespace(status="completed", output_text="Clear.")
        with (
            patch.object(listen, "gemini_client", return_value=client),
            patch.object(listen, "INLINE_BUDGET", 1),
            patch.object(listen.time, "sleep"),
        ):
            self.assertEqual(listen.ask_gemini(self.before, "Listen", "test", ""), "Clear.")
        self.assertEqual(client.files.get.call_count, 3)
        client.files.upload.assert_called_once()
        self.assert_deletions(client, "files/a")

    def test_repeated_transient_errors_do_not_extend_file_deadline(self):
        client = Mock()
        client.files.upload.return_value = self.upload("a", "PROCESSING")
        unavailable = RuntimeError()
        unavailable.code = 503
        client.files.get.side_effect = unavailable
        with (
            patch.object(listen, "gemini_client", return_value=client),
            patch.object(listen, "INLINE_BUDGET", 1),
            patch.object(listen, "FILE_READY_TIMEOUT_SECONDS", 5),
            patch.object(listen, "time") as clock,
        ):
            def advance(seconds):
                clock.monotonic.return_value += seconds
                self.assertLessEqual(clock.monotonic.return_value, 5)

            clock.monotonic.return_value = 0
            clock.sleep.side_effect = advance
            error = self.cli_error(["--file", str(self.before), "--no-dsp"])
        self.assertIn("timed out", error)
        budgets = [c.kwargs["config"]["http_options"]["timeout"] for c in client.files.get.call_args_list]
        self.assertEqual(budgets, [4000, 2000])
        client.interactions.create.assert_not_called()
        self.assert_deletions(client, "files/a")

    def test_permanent_status_error_is_not_retried(self):
        client = Mock()
        client.files.upload.return_value = self.upload("a", "PROCESSING")
        denied = RuntimeError("private details")
        denied.code = 403
        client.files.get.side_effect = denied
        with (
            patch.object(listen, "gemini_client", return_value=client),
            patch.object(listen, "INLINE_BUDGET", 1),
            patch.object(listen.time, "sleep"),
        ):
            error = self.cli_error(["--file", str(self.before), "--no-dsp"])
        self.assertIn("HTTP 403", error)
        self.assertNotIn("private details", error)
        client.files.get.assert_called_once()
        client.interactions.create.assert_not_called()
        self.assert_deletions(client, "files/a")

    def test_file_timeouts_are_separate_from_assessment_and_cleanup_preserves_result(self):
        client = Mock()
        client.files.upload.side_effect = [self.upload("a"), self.upload("b")]
        client.files.delete.side_effect = [TimeoutError("private details"), None]
        verdict = {"verdict": "keep", "reason": "Clearer kick."}
        client.interactions.create.return_value = SimpleNamespace(status="completed", output_text=json.dumps(verdict))
        with (
            patch.object(listen, "gemini_client", return_value=client),
            patch.object(listen, "INLINE_BUDGET", 1),
            redirect_stdout(io.StringIO()) as output,
            redirect_stderr(io.StringIO()) as warnings,
        ):
            self.run_comparison()
        self.assertEqual(
            client.files.upload.call_args_list,
            [call(file=str(path), config={"http_options": {"timeout": 120_000}}) for path in (self.before, self.after)],
        )
        self.assertEqual(client.interactions.create.call_args.kwargs["timeout"], 180)
        self.assert_deletions(client, "files/b", "files/a")
        self.assertEqual(json.loads(output.getvalue()), verdict)
        self.assertIn("WARNING:", warnings.getvalue())
        self.assertIn("files/b", warnings.getvalue())
        self.assertNotIn("private details", warnings.getvalue())

    def test_second_upload_failure_cleans_up_the_first_file(self):
        client = Mock()
        client.files.upload.side_effect = [self.upload("a"), TimeoutError("private URL")]
        with patch.object(listen, "gemini_client", return_value=client), patch.object(listen, "INLINE_BUDGET", 1):
            error = self.cli_error(self.compare_args)
        self.assertIn("ERROR: Gemini upload failed", error)
        self.assertNotIn("private URL", error)
        client.interactions.create.assert_not_called()
        self.assert_deletions(client, "files/a")

    def test_cleanup_continues_and_preserves_request_failure(self):
        client = Mock()
        client.files.upload.side_effect = [self.upload("a"), self.upload("b")]
        client.interactions.create.side_effect = RuntimeError("private request details")
        client.files.delete.side_effect = [ConnectionError(), None]
        with patch.object(listen, "gemini_client", return_value=client), patch.object(listen, "INLINE_BUDGET", 1):
            error = self.cli_error(self.compare_args)
        self.assertIn("WARNING:", error)
        self.assertIn("files/b", error)
        self.assertIn("ERROR: Gemini request failed", error)
        self.assertNotIn("private request details", error)
        self.assert_deletions(client, "files/b", "files/a")

    def test_invalid_file_and_comparison_options_are_rejected_before_capture_or_upload(self):
        invalid = [["--duration", "6"], ["--output", "out.wav"], ["--process", "ableton"], ["--all"]]
        with patch.object(listen, "gemini_client") as client, patch.object(listen, "capture_live_audio") as capture:
            for mode in [self.compare_args, ["--file", str(self.before), "--no-dsp"]]:
                for option in invalid:
                    with self.subTest(mode=mode[0], option=option):
                        error = self.cli_error([*mode, *option], code=2)
                        self.assertIn(mode[0], error)
                        self.assertIn(option[0], error)
            self.assertIn("--goal requires --compare", self.cli_error(["--goal", "Clear kick"], code=2))
            client.assert_not_called()
            capture.assert_not_called()

    def test_duration_mismatch_zero_rate_and_truncation_stop_before_upload(self):
        with patch.object(listen, "gemini_client") as client:
            self.write_wav(self.after, sample=2000, frames=18001)  # One frame past the 0.25 s tolerance.
            self.assertIn("0.25 seconds", self.cli_error(self.compare_args))
            wav = bytearray(self.after.read_bytes())
            self.after.write_bytes(wav[:-2])
            self.assertIn("truncated", self.cli_error(self.compare_args))
            struct.pack_into("<I", wav, 24, 0)
            self.after.write_bytes(wav)
            self.assertIn("sample rate", self.cli_error(self.compare_args))
            client.assert_not_called()

    def test_cli_rejects_invalid_gemini_verdicts(self):
        client = Mock()
        client.interactions.create.return_value.status = "completed"
        for response in ("invalid JSON", '{"verdict":"keep","reason":" "}', '{"verdict":"maybe","reason":"Unclear"}'):
            with self.subTest(response=response):
                client.interactions.create.return_value.output_text = response
                with patch.object(listen, "gemini_client", return_value=client):
                    self.assertIn("valid comparison verdict", self.cli_error(self.compare_args))

    def test_incomplete_response_cannot_keep_an_edit(self):
        client = Mock()
        client.interactions.create.return_value.status = "incomplete"
        client.interactions.create.return_value.output_text = '{"verdict":"keep","reason":"The attack improved."}'
        with patch.object(listen, "gemini_client", return_value=client):
            self.assertIn("did not complete", self.cli_error(self.compare_args))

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
                with patch.object(listen, "gemini_client") as client:
                    self.assertIn("silent" if sample == 0 else "sample rate", self.cli_error(self.compare_args))
                client.assert_not_called()
