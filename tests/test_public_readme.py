#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Check the public entry point without network, GUI, root or device access."""
from pathlib import Path
from html.parser import HTMLParser
import hashlib
import re
import unittest
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "https://github.com/RetroGamerGER/gamesir-native-linux"
TAG = "v0.1.0-pre-alpha.16"
APP = "GameSir-Control-Center-ALPHA-0.1.0.alpha33"
COMPAT_APP = "GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha33"
APP_SHA256 = "0fa6f6cf23d02415e40eec254d9ef86fd8af155c745d9410c3b1c5803949869e"
ARTIFACTS = {
    APP + "-x86_64.AppImage": APP_SHA256,
    COMPAT_APP + "-x86_64.AppImage": APP_SHA256,
    "gamesir-native-dkms-0.1.0.alpha3-37-x86_64.pkg.tar.gz": "85dcfa812356b0da5e5c5612a70e26a045c367c2115c403249c49035a271c4f6",
    COMPAT_APP + "-Corresponding-Sources.tar.zst": "276e87f4d36f9ddcc6b4b4f87cc873e57c15c38871b7e2ff75da46b96f7fbdaa",
}
TAG_15 = "v0.1.0-pre-alpha.15"
APP_15 = "GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha32"
ARTIFACTS_15 = {
    APP_15 + "-x86_64.AppImage": "8ca293f3393a121dd4d8569680c0451114ca9c068bc08cdaa05b8c57d96bd95b",
    "gamesir-native-dkms-0.1.0.alpha3-36-x86_64.pkg.tar.gz": "d8ec67a45569977d237eb14dddb599c48ebc0fb59ed4d8a695ba6cd84492f95e",
    APP_15 + "-Corresponding-Sources.tar.zst": "f7a0ef1d761884e9d874d2a23b0e53f596d8141a2be6ea8ec3ed4ba05c16e479",
}
TAG_14 = "v0.1.0-pre-alpha.14"
APP_14 = "GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha31"
ARTIFACTS_14 = {
    APP_14 + "-x86_64.AppImage": "b1a9fedadf164b54153628516c142db3d62b99fe1ea1d5dfa0787059c4844ffe",
    "gamesir-native-dkms-0.1.0.alpha3-35-x86_64.pkg.tar.gz": "acd1cd405cdc03d4d4800faf73823b48e9d1095275f2640054043459b2368f99",
    APP_14 + "-Corresponding-Sources.tar.zst": "2cdd274dce0b3e5d48b311e4e140d108330414e7c2b4d322678b398f2dbd89ed",
}
TAG_13 = "v0.1.0-pre-alpha.13"
APP_13 = "GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha28"
ARTIFACTS_13 = {
    APP_13 + "-x86_64.AppImage": "33e97f4c7d40b0a87ea80be0277ba7b322efa74a5603e132bb6d2d5e7d95b7f8",
    "gamesir-native-dkms-0.1.0.alpha3-32-x86_64.pkg.tar.gz": "8e2515827d57670eeaa2c9d9d3d70e8e5351a9d445f7af8df02366d25796e94b",
    APP_13 + "-Corresponding-Sources.tar.zst": "59e2fa9a9dadb66e2310aaa485ba3f00523701b900731251f81168cf26ece28f",
}
TAG_12 = "v0.1.0-pre-alpha.12"
APP_12 = "GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha27"
ARTIFACTS_12 = {
    APP_12 + "-x86_64.AppImage": "0f9d91bc7249f69c8d59fb1981b70e2792f55ef7df9b82733ebd795e93399081",
    "gamesir-native-dkms-0.1.0.alpha3-32-x86_64.pkg.tar.gz": "8e2515827d57670eeaa2c9d9d3d70e8e5351a9d445f7af8df02366d25796e94b",
    APP_12 + "-Corresponding-Sources.tar.zst": "04dd6da35ca34037426d7b13b9f982866dad8ab2efb7728c71696f1bbcd3883f",
}
TAG_11 = "v0.1.0-pre-alpha.11"
APP_11 = "GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha26"
ARTIFACTS_11 = {
    APP_11 + "-x86_64.AppImage": "463045ffffd8b59a4cd9e4d5a5c34cfef0b4a56e7ed49359d7c50f49889a5c96",
    "gamesir-native-dkms-0.1.0.alpha3-32-x86_64.pkg.tar.gz": "8e2515827d57670eeaa2c9d9d3d70e8e5351a9d445f7af8df02366d25796e94b",
    APP_11 + "-Corresponding-Sources.tar.zst": "c457c1500f76db153a45f82c1ebce2ef0450d1eeb970093501386686028cb0c3",
}
TAG_10 = "v0.1.0-pre-alpha.10"
APP_10 = "GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha25"
ARTIFACTS_10 = {
    APP_10 + "-x86_64.AppImage": "79061c1a2bf3562db38237576ef70dc487b6d546b6c29c4450126c014f99e788",
    "gamesir-native-dkms-0.1.0.alpha3-31-x86_64.pkg.tar.gz": "a73c16486a7de582364e87645a25e65310b037b3d200a48cdc673285f6f60fd7",
    APP_10 + "-Corresponding-Sources.tar.zst": "e2e0381e55f93f6eb5f06aa1ac97788a7dcf8fa87588a7a4a6dece357dc29136",
}
APP_9 = "GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha23"
ARTIFACTS_9 = {
    APP_9 + "-x86_64.AppImage": "bcc8b4f12673e3cce48a98362e6f4e19986a1f9ad2636cb19c81335bea5b7a21",
    "gamesir-native-dkms-0.1.0.alpha3-30-x86_64.pkg.tar.gz": "adaad8ae510a9ba01273fae42f0bd60690ba1d25c8a0d1dc6d7e81377a1b2aff",
    APP_9 + "-Corresponding-Sources.tar.zst": "688c4c21b2d97924ec2feed9d79c58b1e5aa6d42301b7d840145f862759e233d",
}
WARNING = """⚠️ **WARNING: EXPERIMENTAL SOFTWARE**

This project is in the **ALPHA** development stage.

Intended exclusively for experienced Linux users and developers with a solid understanding of kernel modules, system recovery and debugging.

The driver is incomplete, has not undergone comprehensive hardware validation and may cause:

- Kernel crashes, freezes or boot failures
- USB/HID driver conflicts and device malfunctions
- Data loss or system instability
- Unexpected behavior after kernel updates

**DO NOT use on production-critical systems.**

Installation and use are entirely at your own risk.

No stability, compatibility or safety guarantees are provided."""
GOALS = (
    "Our goal is to provide native, community-driven Linux support for GameSir controllers, including advanced features that are often unavailable through generic Xbox-compatible drivers.",
    "The long-term ambition is to develop maintainable, upstream-quality support suitable for consideration in the Linux kernel.",
)
ACKNOWLEDGEMENT_URLS = {
    "https://github.com/broroeror/gamesir-linux-tools",
    "https://github.com/questionablesyntax/g7ctl",
}
PRIVATE_DETAILS = re.compile(
    r"/home/|/Users/|\bmainrig\b|\bwohnzimmer\w*\b|\bdennis\b|deck@",
    re.IGNORECASE,
)


def read_document(relative):
    return (ROOT / relative).read_bytes().decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def section(text, heading):
    match = re.search(r"^##[ \t]+" + re.escape(heading) + r"[ \t]*$", text, re.MULTILINE)
    if not match:
        raise AssertionError(f"Missing public README section: {heading}")
    remaining = text[match.end():]
    end = re.search(r"^##[ \t]+", remaining, re.MULTILINE)
    return remaining[:end.start()] if end else remaining


def link_targets(text):
    """Read Markdown links and repository-hosted HTML image/link targets."""
    targets = [match.group(1).strip().strip("<>")
               for match in re.finditer(r"!?\[[^\]\n]*\]\(([^()\n]+)\)", text)]
    class Links(HTMLParser):
        def handle_starttag(self, tag, attributes):
            attribute = 'src' if tag == 'img' else 'href' if tag == 'a' else None
            target = dict(attributes).get(attribute)
            if target:
                targets.append(target)
    Links().feed(text)
    return targets


class PublicReadmeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.readme = read_document("README.md")

    def test_visible_short_warning_and_complete_expandable_warning(self):
        prefix = "# GameSir Native Linux\n\n> ⚠️ **ALPHA — experimental software.**"
        self.assertTrue(self.readme.startswith(prefix),
                        "The approved short warning must remain visible at the top")
        details = re.search(r'<details>.*?</details>', self.readme, re.DOTALL)
        self.assertIsNotNone(details, "Retain the complete expandable warning")
        self.assertIn(WARNING, details.group())

    def test_warning_preserves_risks_and_emphasis(self):
        warning = self.readme.split("## Project Goals", 1)[0]
        for required in (
            "⚠️ **WARNING: EXPERIMENTAL SOFTWARE**",
            "**ALPHA**",
            "- Kernel crashes, freezes or boot failures",
            "- USB/HID driver conflicts and device malfunctions",
            "- Data loss or system instability",
            "- Unexpected behavior after kernel updates",
            "**DO NOT use on production-critical systems.**",
        ):
            with self.subTest(required=required):
                self.assertIn(required, warning)

    def test_german_warning_and_user_responsibility(self):
        german = read_document("README.de.md")
        self.assertTrue(german.startswith("# GameSir Native Linux\n\n> ⚠️ **ALPHA – experimentelle Software"))
        self.assertIn("Abstürze, Startprobleme und Datenverlust", german)
        self.assertIn("vollständig mit KI entwickelt", german)
        self.assertIn("entirely with AI", self.readme)

    def test_project_goals_retain_both_user_sentences(self):
        goals = " ".join(section(self.readme, "Project Goals").split())
        for sentence in GOALS:
            with self.subTest(sentence=sentence):
                self.assertIn(sentence, goals)

    def test_acknowledgements_link_original_projects_as_references(self):
        acknowledgement = section(self.readme, "Acknowledgements / Special Thanks")
        urls = {target.rstrip("/") for target in link_targets(acknowledgement)}
        self.assertTrue(ACKNOWLEDGEMENT_URLS <= urls,
                        "Acknowledgements must link the original Deadband and g7ctl repositories")
        normalized = " ".join(acknowledgement.lower().split())
        self.assertRegex(normalized, r"\breferenc(?:e|es)\b")
        self.assertIn("independent projects", normalized)

    def test_license_and_uapi_exception_are_linked(self):
        self.assertIn("GPL-2.0-only", self.readme)
        targets = {unquote(urlsplit(target).path) for target in link_targets(self.readme)}
        for required in ("COPYING", "docs/LICENSING.md", "LICENSES/exceptions/Linux-syscall-note"):
            with self.subTest(required=required):
                self.assertIn(required, targets)

    def test_local_links_and_anchors_in_both_languages(self):
        for relative in ('README.md', 'README.de.md', 'docs/COMPACT_UPDATES.md',
                         'docs/RELEASE_PRE_ALPHA_6.md', 'docs/RELEASE_PRE_ALPHA_7.md',
                         'docs/RELEASE_PRE_ALPHA_8.md', 'docs/RELEASE_PRE_ALPHA_9.md',
                         'docs/RELEASE_PRE_ALPHA_10.md', 'docs/RELEASE_PRE_ALPHA_11.md',
                         'docs/RELEASE_PRE_ALPHA_12.md', 'docs/RELEASE_PRE_ALPHA_13.md',
                         'docs/RELEASE_PRE_ALPHA_14.md', 'docs/RELEASE_PRE_ALPHA_15.md',
                         'docs/RELEASE_ALPHA_1.md', 'docs/DESKTOP_SETUP.md', 'MAINTENANCE.md'):
            source = ROOT / relative
            for target in link_targets(read_document(relative)):
                parsed = urlsplit(target)
                if parsed.scheme or parsed.netloc:
                    continue
                with self.subTest(document=relative, target=target):
                    path = (source.parent / unquote(parsed.path)).resolve() if parsed.path else source
                    self.assertTrue(path.is_relative_to(ROOT))
                    self.assertTrue(path.is_file())
                    if parsed.fragment:
                        contents = path.read_text(encoding="utf-8")
                        ids = set(re.findall(r'<a id="([^"]+)"', contents))
                        for heading in re.findall(r"^#+ (.+)$", contents, re.MULTILINE):
                            ids.add(re.sub(r"[^\w -]", "", heading.lower()).replace(" ", "-"))
                        self.assertIn(unquote(parsed.fragment), ids)

    def test_downloads_point_to_alpha33_and_preserve_earlier_releases(self):
        releases = REPOSITORY + '/releases/'
        for lang, page in (('en', 'README.md'), ('de', 'README.de.md')):
            text = read_document(page)
            links = link_targets(text)
            table = section(text, 'Downloads')
            with self.subTest(page=page):
                self.assertIn(f'docs/images/gamesir-alpha33-{lang}.png', links)
                self.assertIn('README.md' if lang == 'de' else 'README.de.md', links)
                rows = [line for line in table.splitlines() if line.startswith('|')]
                for version, tag in (('alpha32', '15'), ('alpha31', '14'), ('alpha28', '13'), ('alpha27', '12'), ('alpha26', '11'),
                                     ('alpha25', '10'), ('alpha23', '9'), ('alpha21', '8'),
                                     ('alpha19', '7'), ('alpha18', '6'), ('-20.1', '5'), ('alpha2', '4')):
                    # Match the entire version so alpha2 cannot match alpha21.
                    row = next(line for line in rows if re.search(re.escape(version) + r'\b', line.split('|')[1]))
                    self.assertIn(releases + 'tag/v0.1.0-pre-alpha.' + tag, row)
                current = rows[2]  # First download below the header and separator
                self.assertIn('docs/DESKTOP_SETUP.md', current)
                self.assertIn('ALPHA.1', current)
                self.assertIn('alpha33', current)
                self.assertIn('docs/G7_PRO_VARIANTS.md', links)
                self.assertIn('20 Empfängerprofile' if lang == 'de' else '20 G7 Pro receiver profiles', table)
                self.assertIn('16 neuen Editionen' if lang == 'de' else '16 new editions', table)
                self.assertIn('simulierte Tests' if lang == 'de' else 'tested in simulation', table)
                self.assertIn('`PRE-ALPHA`', table)
                self.assertIn('`' + TAG + '`', table)
                for marker in ('`1004`', 'ChatGPT', 'Codex', 'ALPHA', 'T4 Kaleid',
                               'USB-Diagnose kopieren' if lang == 'de' else 'Copy USB diagnostics',
                               'GitHub öffnen' if lang == 'de' else 'Open GitHub'):
                    self.assertIn(marker, text)
                self.assertIn('`-37`', current)
                self.assertIn(releases + 'tag/' + TAG, link_targets(current))
                self.assertIn('`~/Applications/GameSir-Control-Center.AppImage`', table)
                anchor = ('was-passiert-mit-meinem-menüeintrag' if lang == 'de'
                          else 'what-happens-to-my-menu-shortcut')
                self.assertIn('docs/COMPACT_UPDATES.md#' + anchor, links)
                download = releases + 'download/' + TAG + '/'
                self.assertEqual([url for url in links if url.endswith('.AppImage')],
                                 [download + APP + '-x86_64.AppImage'])
                primary = link_targets(table.split('|', 1)[0])
                self.assertIn(download + APP + '-x86_64.AppImage', primary)
                self.assertIn(download + 'SHA256SUMS', primary)
                self.assertIn(releases + 'tag/' + TAG, primary)
                guide = REPOSITORY + '/blob/main/docs/RELEASE_ALPHA_1.md'
                self.assertIn(guide + ('#deutsch' if lang == 'de' else '#english'), primary)
                self.assertIn(REPOSITORY + '/issues/2', links)
                self.assertIn('tit4nnub', text)
                for product in ('109c', '105e', '106b', '0924'):
                    self.assertIn(f'`{product}`', text)

    def test_experimental_receiver_tables_match_each_other_and_the_profile_guide(self):
        guide = read_document('docs/G7_PRO_VARIANTS.md')
        rows = []
        for page in ('README.md', 'README.de.md'):
            receivers = re.findall(r'\| ([^|\n]+) \| `3537:([0-9a-f]{4})`', read_document(page))
            self.assertEqual(len(receivers), 16)
            self.assertEqual(len({pid for name, pid in receivers}), 16)
            rows.append(receivers)
        self.assertEqual(*rows)
        for name, pid in rows[0]:
            with self.subTest(name=name, pid=pid):
                self.assertTrue(any(name in line and f'`{pid}`' in line for line in guide.splitlines()))

    def test_public_feature_and_test_scope_in_both_languages(self):
        for page, feature, scope, cube, center, simulated, issue, separator in (
                ('README.md', 'What you can test', 'Compatibility', 'cube', 'Recenter',
                 'simulated', 'is closed', '.'),
                ('README.de.md', 'Controller testen', 'Was wurde geprüft?', 'Würfel', 'Zentrieren',
                 'simuliert', 'ist geschlossen', ',')):
            with self.subTest(page=page):
                text = read_document(page)
                controls = section(text, feature)
                self.assertIn(cube, controls)
                self.assertIn(center, controls)
                results = section(text, scope)
                sunset = next(line for line in results.splitlines() if '`0924`' in line)
                self.assertIn('Sunset BLVD', sunset)
                upgrade = next(line for line in results.splitlines() if 'Sunset' in line and 'xpad' in line)
                for marker in ('`-31`', '`-32`', 'gs_native'):
                    self.assertIn(marker, upgrade)
                self.assertIn('50', results)
                dragon = next(line for line in results.splitlines() if '`106b`' in line)
                self.assertIn(REPOSITORY + '/issues/2', link_targets(dragon))
                self.assertIn(simulated, dragon)
                self.assertIn(issue, dragon)
                for marker in ('tit4nnub', '`-30`', '`-31`', '`-32`', '`-36`', '`106b/xpad`'):
                    self.assertIn(marker, dragon)
                for comment in ('8008822967', '8013802431', '8032370321', '8064232639'):
                    self.assertIn(REPOSITORY + '/issues/2#issuecomment-' + comment, link_targets(dragon))
                self.assertIn('`0575/usbhid`', results)
                for seconds in ('1.25', '1.13', '1.24', '1.01', '75.195', '1.046'):
                    self.assertIn(seconds.replace('.', separator) + ' s', results)

    def test_update_controls_and_receiver_status_in_both_languages(self):
        for page, setup, toggle, states in (
                ('README.md', 'Setup', 'Update automatically at startup',
                 ('Waiting for controller', 'Paused', 'Resume', 'Returning receiver',
                  'Receiver return failed', 'Receiver status unknown', 'Check status',
                  'Xbox driver active', 'Xbox mode confirmed', 'Reconnect GameSir')),
                ('README.de.md', 'Einrichtung', 'Beim Start automatisch aktualisieren',
                 ('Warte auf Controller', 'Pausiert', 'Fortsetzen', 'Rückgabe läuft',
                  'Rückgabe fehlgeschlagen', 'Empfängerstatus unklar', 'Status prüfen',
                  'Xbox-Treiber aktiv', 'Xbox-Modus bestätigt', 'GameSir wieder verbinden'))):
            with self.subTest(page=page):
                text = read_document(page)
                self.assertIn(toggle, ' '.join(section(text, 'Downloads').split()))
                instructions = section(text, setup)
                for state in states:
                    self.assertIn('**' + state + '**', instructions)
                for model in ('109c/xpad', '106b/xpad', '100a/xpad'):
                    self.assertIn(f'`{model}`', instructions)
                for version in ('`-30`', '`-31`', '`-32`', '`-33`', '`-34`', '`-35`', '`-36`', '`-37`'):
                    self.assertIn(version, instructions)

    def test_maintenance_and_contributor_credits(self):
        for page, heading in (('README.md', 'Acknowledgements / Special Thanks'),
                              ('README.de.md', 'Dank und Lizenz')):
            with self.subTest(page=page):
                text = read_document(page)
                self.assertIn(REPOSITORY + '/blob/main/MAINTENANCE.md', link_targets(text))
                credits = section(text, heading)
                for target in ACKNOWLEDGEMENT_URLS | {REPOSITORY + '/pull/1', REPOSITORY + '/issues/2'}:
                    self.assertIn(target, link_targets(credits))
                for name in ('Deadband', 'g7ctl', 'Micael Dias', 'tit4nnub'):
                    self.assertIn(name, credits)
        health = section(read_document('MAINTENANCE.md'), 'Project health')
        self.assertIn(REPOSITORY + '/releases/tag/' + TAG, link_targets(health))
        for value in ('ALPHA.1', 'alpha33', '0.1.0.alpha3-37', 'Catalog revision 15', '24 January 2027 at 15:12:47 UTC'):
            self.assertIn(value, health)

    def assert_release_table(self, guide, artifacts):
        files = set(artifacts) | {'BUILD_INPUTS.json', 'DISTRIBUTION_LOCK.json',
                                  'RELEASE_NOTES.md', 'SHA256SUMS'}
        rows = re.findall(r'^\| `([^`]+)` \| `([0-9a-f]{64})` \|$', guide, re.MULTILINE)
        self.assertEqual(len(rows), len(files))
        self.assertEqual({name for name, digest in rows}, files)
        manifest = ''.join(f'{digest}  {name}\n' for name, digest in rows if name != 'SHA256SUMS')
        self.assertEqual(hashlib.sha256(manifest.encode('ascii')).hexdigest(), dict(rows)['SHA256SUMS'])
        return dict(rows)

    def test_release_8_guide_lists_all_seven_files(self):
        guide = read_document('docs/RELEASE_PRE_ALPHA_8.md')
        prefix = 'GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha21'
        self.assert_release_table(guide, {prefix + '-x86_64.AppImage', prefix + '-Corresponding-Sources.tar.zst',
                                          'gamesir-native-dkms-0.1.0.alpha3-28-x86_64.pkg.tar.gz'})
        self.assertIn('b2a806691bbbdbcbedac9c021eb4630d842b3c36', guide)

    def assert_release_guide(self, number, tag, artifacts, source, revision):
        release = f'PRE_ALPHA_{number}' if isinstance(number, int) else number
        guide = read_document(f'docs/RELEASE_{release}.md')
        checksums = self.assert_release_table(guide, artifacts)
        for name, digest in artifacts.items():
            with self.subTest(asset=name):
                self.assertEqual(checksums[name], digest)
        self.assertIn(source, guide)
        self.assertRegex(guide, rf'\bRevision {revision}\b')
        self.assertIn('## Deutsch', guide)
        links = link_targets(guide)
        self.assertIn(REPOSITORY + '/releases/tag/' + tag, links)
        self.assertIn(REPOSITORY + '/releases/download/' + tag + '/SHA256SUMS', links)

    def test_release_9_guide_matches_tested_artifacts_and_revision(self):
        self.assert_release_guide(9, 'v0.1.0-pre-alpha.9', ARTIFACTS_9,
                                  '3eba7d2c035cf8a09f163e5f7fa28e88ebb37944', 8)

    def test_release_10_guide_matches_tested_artifacts_and_revision(self):
        self.assert_release_guide(10, TAG_10, ARTIFACTS_10, 'c289ee9c22f0b65916e716f64304162d5d99f73d', 9)
        self.assertIn('## English', read_document('docs/RELEASE_PRE_ALPHA_10.md'))

    def test_release_11_guide_matches_tested_artifacts_and_revision(self):
        self.assert_release_guide(11, TAG_11, ARTIFACTS_11, '912d73c80e911a9a4672057935c128107925748e', 10)
        self.assertIn('## English', read_document('docs/RELEASE_PRE_ALPHA_11.md'))

    def test_release_12_guide_matches_tested_artifacts_and_revision(self):
        self.assert_release_guide(12, TAG_12, ARTIFACTS_12, '11f297ff524b35677cdc5f00be882fe6449147a3', 11)
        self.assertIn('## English', read_document('docs/RELEASE_PRE_ALPHA_12.md'))
        driver = 'gamesir-native-dkms-0.1.0.alpha3-32-x86_64.pkg.tar.gz'
        self.assertEqual(ARTIFACTS_12[driver], ARTIFACTS_11[driver])

    def test_release_13_guide_matches_tested_artifacts_and_revision(self):
        self.assert_release_guide(13, TAG_13, ARTIFACTS_13, '0e141179b40a73d3648783e5debaab9627097959', 12)
        self.assertIn('## English', read_document('docs/RELEASE_PRE_ALPHA_13.md'))
        driver = 'gamesir-native-dkms-0.1.0.alpha3-32-x86_64.pkg.tar.gz'
        self.assertEqual(ARTIFACTS_13[driver], ARTIFACTS_12[driver])

    def test_release_14_guide_matches_tested_artifacts_and_revision(self):
        self.assert_release_guide(14, TAG_14, ARTIFACTS_14, 'd49aa86f67a2e21f8dac0aa12d1d2d95d0eceb3d', 13)
        self.assertIn('## English', read_document('docs/RELEASE_PRE_ALPHA_14.md'))

    def test_release_15_guide_matches_tested_artifacts_and_revision(self):
        self.assert_release_guide(15, TAG_15, ARTIFACTS_15, '7faeb341492e0dd613ecfd81b4ef50e387ea6c27', 14)
        guide = read_document('docs/RELEASE_PRE_ALPHA_15.md')
        self.assertIn('## English', guide)
        self.assertIn('f497ea0887fbaf7bb3ba9444798f39ec4f09f891', guide)
        self.assertIn('23 January 2027 at 17:37:30 UTC', guide)

    def test_alpha_1_guide_matches_both_download_names_and_revision(self):
        self.assert_release_guide('ALPHA_1', TAG, ARTIFACTS, '42e25b8d8d236ab2e249e522a544c816093798e1', 15)
        guide = read_document('docs/RELEASE_ALPHA_1.md')
        self.assertIn('## English', guide)
        self.assertIn('1c5b2d9ae08cdeeed1d0a1c6c353274d661c04b2', guide)
        self.assertIn('24 January 2027 at 15:12:47 UTC', guide)

    def test_public_entry_guides_do_not_include_private_machine_details(self):
        for relative in ("README.md", "README.de.md", "docs/COMPACT_UPDATES.md",
                         "docs/INSTALLATION.md", "docs/RELEASE_AUDIT.md",
                         "docs/RELEASE_PRE_ALPHA_8.md", "docs/RELEASE_PRE_ALPHA_9.md",
                         "docs/RELEASE_PRE_ALPHA_10.md", "docs/RELEASE_PRE_ALPHA_11.md",
                         "docs/RELEASE_PRE_ALPHA_12.md", "docs/RELEASE_PRE_ALPHA_13.md",
                         "docs/RELEASE_PRE_ALPHA_14.md", "docs/RELEASE_PRE_ALPHA_15.md",
                         "docs/RELEASE_ALPHA_1.md", "docs/DESKTOP_SETUP.md", "MAINTENANCE.md"):
            with self.subTest(document=relative):
                text = read_document(relative)
                self.assertIsNone(PRIVATE_DETAILS.search(text),
                                  "Public entry guides must use portable paths and omit private machine details")


if __name__ == "__main__":
    unittest.main()
