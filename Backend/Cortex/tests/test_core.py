import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import CodePayloadError, decode_code, generate_agent_token, verdict_response


class GenerateAgentTokenTests(unittest.TestCase):
    def test_length_is_sixteen(self):
        self.assertEqual(len(generate_agent_token()), 16)

    def test_hexadecimal_only(self):
        pattern = re.compile(r"\A[0-9a-f]{16}\Z")
        for _ in range(1000):
            self.assertRegex(generate_agent_token(), pattern)

    def test_tokens_vary(self):
        tokens = {generate_agent_token() for _ in range(100)}
        self.assertGreater(len(tokens), 1)


class DecodeCodeTests(unittest.TestCase):
    def test_decodes_simple_code(self):
        self.assertEqual(decode_code("ZGVmIGYoKTogcmV0dXJuIDE="), "def f(): return 1")

    def test_decodes_multiline_code(self):
        self.assertEqual(decode_code("bGluZTEKbGluZTI="), "line1\nline2")

    def test_decodes_utf8(self):
        self.assertEqual(decode_code("Y2Fmw6k="), "café")

    def test_ignores_surrounding_whitespace(self):
        self.assertEqual(decode_code("  ZGVm\nIGY=  "), "def f")

    def test_invalid_base64_raises(self):
        with self.assertRaises(CodePayloadError):
            decode_code("not valid base64 @@@")

    def test_empty_payload_raises(self):
        with self.assertRaises(CodePayloadError):
            decode_code("   ")

    def test_non_utf8_raises(self):
        with self.assertRaises(CodePayloadError):
            decode_code("/w==")


class VerdictResponseTests(unittest.TestCase):
    def test_zero_is_safe(self):
        self.assertEqual(verdict_response("0"), {"s": True})

    def test_zero_with_whitespace_is_safe(self):
        self.assertEqual(verdict_response("  0\n"), {"s": True})

    def test_one_is_unsafe(self):
        self.assertEqual(verdict_response("1"), {"v": False})

    def test_other_text_is_unsafe(self):
        self.assertEqual(verdict_response("unsafe"), {"v": False})

    def test_empty_is_unsafe(self):
        self.assertEqual(verdict_response(""), {"v": False})


if __name__ == "__main__":
    unittest.main()
