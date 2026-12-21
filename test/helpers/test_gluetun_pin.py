#
# Copyright 2025-2026 Scott Gigawatt
#
# SPDX-License-Identifier: Apache-2.0
#
# test_gluetun_pin.py: Exercise the one-way Privateerr image check without network access.
#

"""Verify exact Gluetun defaults and the pull request boundary for external lookups."""

import io
import unittest
from unittest.mock import patch

import check_gluetun_pin as policy

DIGEST = "@sha256:" + "a" * 64
PIN = "latest" + DIGEST
PLUNDARR = (
    f'GLUETUN_TAG="${{GLUETUN_TAG:-latest}}"\nGLUETUN_IMAGE_PIN="${{GLUETUN_IMAGE_PIN-{DIGEST}}}"\n'
)
PRIVATEERR = f'GLUETUN_TAG="${{GLUETUN_TAG:-{PIN}}}"\n'
BASE = "1" * 40


class GluetunPinTests(unittest.TestCase):
    """Require Privateerr to accept each new tag and digest before Plundarr adopts it."""

    def test_combined_selector_must_match(self) -> None:
        """Changing either half of a valid selector requires a matching Privateerr example."""

        self.assertEqual(policy.plundarr_pin(PLUNDARR), PIN)
        policy.compare(PIN, PRIVATEERR)

        for other in (
            PRIVATEERR.replace("latest", "v3.0.0"),
            PRIVATEERR.replace("a" * 64, "b" * 64),
        ):
            with self.subTest(other=other), self.assertRaisesRegex(ValueError, "Verify the update"):
                policy.compare(PIN, other)

    def test_ambiguous_and_unpinned_defaults_fail(self) -> None:
        """Overrides and incomplete digests cannot masquerade as the reviewed default."""

        for invalid in (
            "",
            PLUNDARR * 2,
            PLUNDARR.replace(DIGEST, ""),
            PLUNDARR.replace(DIGEST, DIGEST[:-1]),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                policy.plundarr_pin(invalid)

        for invalid in ("", PRIVATEERR * 2, PRIVATEERR.replace(DIGEST, "")):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                policy.compare(PIN, invalid)

    def test_unchanged_pin_stays_offline(self) -> None:
        """Unrelated changes to the service must not depend on another repository."""

        with (
            patch("subprocess.check_output", return_value=PLUNDARR + "OTHER=changed\n"),
            patch("urllib.request.urlopen") as fetch,
        ):
            policy.check_pull_request(PIN, BASE)
            fetch.assert_not_called()

    def test_changed_pin_requires_public_confirmation(self) -> None:
        """Reject drift, lookup failures and oversized responses before refreshing examples."""

        old = PLUNDARR.replace("a" * 64, "b" * 64)

        with (
            patch("subprocess.check_output", return_value=old) as git,
            patch("urllib.request.urlopen", return_value=io.BytesIO(PRIVATEERR.encode())) as fetch,
        ):
            policy.check_pull_request(PIN, BASE)
            git.assert_called_once_with(["git", "show", f"{BASE}:{policy.GLUETUN_ENV}"], text=True)
            fetch.assert_called_once_with(policy.PRIVATEERR_URL, timeout=20)

            for response in (PRIVATEERR.replace("latest", "v3.0.0"), "x" * (policy.MAX_BYTES + 1)):
                fetch.return_value = io.BytesIO(response.encode())

                with self.assertRaises(ValueError):
                    policy.check_pull_request(PIN, BASE)

            fetch.side_effect = TimeoutError

            with self.assertRaises(TimeoutError):
                policy.check_pull_request(PIN, BASE)
