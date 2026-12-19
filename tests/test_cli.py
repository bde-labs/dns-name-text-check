import os
import stat
import sys
import unittest
from unittest import mock

from dns_name_text_check import cli


class Output:
    def __init__(self):
        self.value = ""

    def write(self, text):
        self.value += text

    def flush(self):
        pass


class Tests(unittest.TestCase):
    def run_cli(self, args, data=b"box.", mode=stat.S_IFREG, failure=None):
        out, err = Output(), Output()
        source = mock.mock_open(read_data=data)
        with mock.patch.object(sys, "argv", ["dns-name-text-check"] + args), \
             mock.patch.object(sys, "stdout", out), mock.patch.object(sys, "stderr", err), \
             mock.patch.object(cli.os, "lstat", side_effect=failure, return_value=mock.Mock(st_mode=mode)) as lstat, \
             mock.patch("builtins.open", source):
            result = cli.main()
        return result, out.value, err.value, lstat, source

    def test_usage_zero_args(self):
        self.assertEqual(self.run_cli([])[:3], (2, "", cli.USAGE))

    def test_usage_two_args(self):
        self.assertEqual(self.run_cli(["a", "b"])[:3], (2, "", cli.USAGE))

    def test_usage_unknown_flag(self):
        self.assertEqual(self.run_cli(["--nope"])[:3], (2, "", cli.USAGE))

    def test_usage_newline_argument(self):
        result = self.run_cli(["a\nb"])
        self.assertEqual(result[:3], (2, "", cli.USAGE))
        result[3].assert_not_called()

    def test_help_short(self):
        self.assertEqual(self.run_cli(["-h"])[:3], (0, "dns-name-text-check: check one absolute DNS name in master-file text\n" + cli.USAGE, ""))

    def test_help_long(self):
        self.assertEqual(self.run_cli(["--help"])[:3], (0, "dns-name-text-check: check one absolute DNS name in master-file text\n" + cli.USAGE, ""))

    def test_help_with_extra_is_usage(self):
        result = self.run_cli(["--help", "a"])
        self.assertEqual(result[:3], (2, "", cli.USAGE))
        result[3].assert_not_called()

    def test_missing_path_unreadable(self):
        self.assertEqual(self.run_cli(["missing"], failure=FileNotFoundError())[:3], (1, "error unreadable\n", ""))

    def test_directory_unreadable(self):
        result = self.run_cli(["dir"], mode=stat.S_IFDIR)
        self.assertEqual(result[:3], (1, "error unreadable\n", ""))
        result[4].assert_not_called()

    def test_symlink_not_followed(self):
        result = self.run_cli(["link"], mode=stat.S_IFLNK)
        self.assertEqual(result[:3], (1, "error symlink\n", ""))
        result[4].assert_not_called()

    def test_too_large_4097(self):
        with mock.patch.object(cli, "parse") as parser:
            self.assertEqual(self.run_cli(["file"], b"a" * 4097)[:3], (1, "error too-large\n", ""))
            parser.assert_not_called()

    def test_exact_4096_comment_passes(self):
        self.assertEqual(self.run_cli(["file"], b"box.;" + b" " * 4091)[:3], (0, "name box.\n", ""))

    def test_backslash_and_092_same(self):
        self.check_parse(b"\\\\.", "name \\092.\n")
        self.check_parse(b"\\092.", "name \\092.\n")

    def test_dot_escape_and_046_same(self):
        self.check_parse(b"\\..", "name \\046.\n")
        self.check_parse(b"\\046.", "name \\046.\n")

    def test_rfc4343_first_example_octets(self):
        source = [68,111,110,97,108,100,92,48,51,50,69,92,46,92,48,51,50,69,97,115,116,108,97,107,101,92,48,51,50,51,114,100,46,101,120,97,109,112,108,101,46]
        labels = [[68,111,110,97,108,100,32,69,46,32,69,97,115,116,108,97,107,101,32,51,114,100], [101,120,97,109,112,108,101]]
        expected = ".".join("".join(chr(c) if 33 <= c <= 126 and c not in (34,40,41,46,59,92) else "\\%03d" % c for c in label) for label in labels) + "."
        self.assertEqual(cli.parse(bytes(source)), (None, expected))

    def module(self, module, path):
        read_fd, write_fd = os.pipe()
        pid = os.fork()
        if pid == 0:
            os.close(read_fd)
            os.dup2(write_fd, 1)
            os.close(write_fd)
            os.execlp("python3", "python3", "-B", "-m", module, path)
        os.close(write_fd)
        output = b""
        while True:
            part = os.read(read_fd, 4096)
            if not part:
                break
            output += part
        os.close(read_fd)
        _, status = os.waitpid(pid, 0)
        return os.waitstatus_to_exitcode(status), output

    def test_clean_sample_stdout(self):
        self.assertEqual(self.module("dns_name_text_check", "samples/clean.txt"), (0, b"name box\\032a.sample.test.\n"))

    def test_failing_sample_stdout(self):
        self.assertEqual(self.module("dns_name_text_check", "samples/failing.txt"), (1, b"error relative-name\n"))

    def test_module_dns_name_text_check(self):
        self.assertEqual(self.module("dns_name_text_check", "samples/clean.txt"), (0, b"name box\\032a.sample.test.\n"))

    def test_module_cli(self):
        self.assertEqual(self.module("dns_name_text_check.cli", "samples/clean.txt"), (0, b"name box\\032a.sample.test.\n"))

    def check_parse(self, data, expected):
        error, name = cli.parse(data)
        actual = ("error " + error if error else "name " + name) + "\n"
        self.assertEqual(actual, expected)


CASES = {
    "no_lf_parses": (b"box.", "name box.\n"),
    "one_lf_parses": (b"box.\n", "name box.\n"),
    "two_lf_bad_line": (b"box.\n\n", "error bad-line\n"),
    "crlf_bad_line": (b"box.\r\n", "error bad-line\n"),
    "high_byte_bad_line": (b"\xff.", "error bad-line\n"),
    "nul_bad_line": (b"\0.", "error bad-line\n"),
    "empty_bad_line": (b"", "error bad-line\n"),
    "only_lf_bad_line": (b"\n", "error bad-line\n"),
    "only_comment_bad_line": (b"; only\n", "error bad-line\n"),
    "space_bad_line": (b" box.", "error bad-line\n"),
    "tab_bad_line": (b"\tbox.", "error bad-line\n"),
    "paren_bad_line": (b"(box.", "error bad-line\n"),
    "comment_removed": (b"box.sample.test.; note\n", "name box.sample.test.\n"),
    "space_before_comment_bad_line": (b"box.sample.test. ;note\n", "error bad-line\n"),
    "escaped_semicolon_not_comment": (b"box.\\;a.\n", "name box.\\059a.\n"),
    "comment_may_hold_parens_and_quotes": (b'box.;(note) "hi"\n', "name box.\n"),
    "root": (b".", "name .\n"),
    "at_no_origin": (b"@", "error no-origin\n"),
    "at_with_comment_no_origin": (b"@;note\n", "error no-origin\n"),
    "at_dot_is_label": (b"@.", "name @.\n"),
    "at_foo_relative": (b"@foo", "error relative-name\n"),
    "relative_no_dot": (b"box.sample.test", "error relative-name\n"),
    "escaped_final_dot_relative": (b"box\\.", "error relative-name\n"),
    "dangling_backslash_relative": (b"box\\", "error relative-name\n"),
    "raw_quote_absolute_bad_quote": (b'"box.', "error bad-quote\n"),
    "backslash_quote_absolute_bad_quote": (b'foo\\".', "error bad-quote\n"),
    "raw_quote_relative_is_relative": (b'"box', "error relative-name\n"),
    "octet_34_ok": (b"\\034.", "name \\034.\n"),
    "one_digit_bad_escape": (b"\\5.", "error bad-escape\n"),
    "two_digit_bad_escape": (b"\\12.", "error bad-escape\n"),
    "one_digit_then_letter_bad_escape": (b"\\1a.", "error bad-escape\n"),
    "256_bad_escape": (b"\\256.", "error bad-escape\n"),
    "999_bad_escape": (b"\\999.", "error bad-escape\n"),
    "four_digit_256_bad_escape": (b"\\2560.", "error bad-escape\n"),
    "four_digit_literal_character": (b"\\0654.", "name A4.\n"),
    "octet_0": (b"\\000.", "name \\000.\n"),
    "octet_255": (b"\\255.", "name \\255.\n"),
    "escaped_space": (b"\\ .", "name \\032.\n"),
    "escaped_tab_octet": (b"\\009.", "name \\009.\n"),
    "escaped_paren": (b"\\(.", "name \\040.\n"),
    "escape_beats_empty_label": (b"\\256..", "error bad-escape\n"),
    "empty_middle": (b"box..test.", "error empty-label\n"),
    "empty_leading": (b".box.", "error empty-label\n"),
    "empty_beats_long_leading": (b"." + b"a" * 64 + b".", "error empty-label\n"),
    "empty_beats_long_trailing": (b"a" * 64 + b"..", "error empty-label\n"),
    "label_63_ok": (b"a" * 63 + b".", "name " + "a" * 63 + ".\n"),
    "label_64_long": (b"a" * 64 + b".", "error long-label\n"),
    "star_ok": (b"*.", "name *.\n"),
    "case_preserved": (b"Box.Sample.", "name Box.Sample.\n"),
    "wire_255_ok": (b"a." * 127, "name " + "a." * 127 + "\n"),
    "wire_256_long_name": (b"a." * 126 + b"bb.", "error long-name\n"),
    "long_label_beats_long_name": (b"a" * 64 + b"." + b"b." * 100, "error long-label\n"),
    "rfc4343_second_example": (b"a\\000\\\\\\255z.example.", "name a\\000\\092\\255z.example.\n"),
}


def make_test(data, expected):
    def test(self):
        self.check_parse(data, expected)
    return test


for name, (data, expected) in CASES.items():
    setattr(Tests, "test_" + name, make_test(data, expected))
