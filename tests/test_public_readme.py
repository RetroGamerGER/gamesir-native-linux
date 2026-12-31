#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Check the public entry point without network, GUI, root or device access."""
from pathlib import Path
from html.parser import HTMLParser
import hashlib
import re
import runpy
import unittest
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[1]
REPOSITORY = "https://github.com/RetroGamerGER/gamesir-native-linux"
TAG = "v0.1.0-pre-alpha.19"
APP = "GameSir-Control-Center-ALPHA-0.1.0.alpha47"
COMPAT_APP = "GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha47"
APP_SHA256 = "57b89dca9b89e64b18a2776c38562e6dff59f4f6dbc6513302cc16349a170c9f"
ARTIFACTS = {
    APP + "-x86_64.AppImage": APP_SHA256,
    COMPAT_APP + "-x86_64.AppImage": APP_SHA256,
    "gamesir-native-dkms-0.1.0.alpha3-44-x86_64.pkg.tar.gz": "ad5d25aa791903d3ab8af84b3605a82a7b0ee73ac53bffa80648482b91efd76f",
    COMPAT_APP + "-Corresponding-Sources.tar.zst": "0b653505bdd1a469434aa6698196f8d01744d046bc1e3ebd176875528bc0f6fc",
    "BUILD_INPUTS.json": "5be4db2854b6903c9f851a37d105a6515f27fee570558bee46de799d2e8c4211",
    "DISTRIBUTION_LOCK.json": "a876dc8d6807cfd08824ef5625548a1cc6542e7a8f2ab6809bf058b0cabc1a6d",
    "RELEASE_NOTES.md": "ff384ac785b6bb31d3e081063286a09e46ca10f92c5d4e0ab8da3874a01c1a0f",
}
TAG_18 = "v0.1.0-pre-alpha.18"
APP_18 = "GameSir-Control-Center-ALPHA-0.1.0.alpha46"
COMPAT_APP_18 = "GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha46"
APP_SHA256_18 = "6b33c51b40d16ce564851689b10844ab6b80e28ed1d8856f55db668a2f24130d"
ARTIFACTS_18 = {
    APP_18 + "-x86_64.AppImage": APP_SHA256_18,
    COMPAT_APP_18 + "-x86_64.AppImage": APP_SHA256_18,
    "gamesir-native-dkms-0.1.0.alpha3-44-x86_64.pkg.tar.gz": "ad5d25aa791903d3ab8af84b3605a82a7b0ee73ac53bffa80648482b91efd76f",
    COMPAT_APP_18 + "-Corresponding-Sources.tar.zst": "bf357f9a3c0f04523301ce495b3d29694efb2854ef61dd89c07837c4ee5900f1",
    "BUILD_INPUTS.json": "95ba0a98dae683a4d393dc50968917dcac2cdb14267e88e171055a0298872e9a",
    "DISTRIBUTION_LOCK.json": "8b512bde858fb5acafdcf4530d75f5daf3c8ca45550988e262fbe7f703ded31e",
    "RELEASE_NOTES.md": "a78c84cf182c9baead7fa93f7527c07653637f106299193389638d939a235990",
}
TAG_17 = "v0.1.0-pre-alpha.17"
APP_17 = "GameSir-Control-Center-ALPHA-0.1.0.alpha37"
COMPAT_APP_17 = "GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha37"
APP_SHA256_17 = "088ebd562db17ce431d533901ef37281c422ac450c4daebc7a563cb89dd535f0"
ARTIFACTS_17 = {
    APP_17 + "-x86_64.AppImage": APP_SHA256_17,
    COMPAT_APP_17 + "-x86_64.AppImage": APP_SHA256_17,
    "gamesir-native-dkms-0.1.0.alpha3-38-x86_64.pkg.tar.gz": "cd9435c173dc110d30c51187a508c6f30ec900a033c17d94ec8084e43646fece",
    COMPAT_APP_17 + "-Corresponding-Sources.tar.zst": "f1f5e0f2db9de7e4f1b46925821864f2cc3cb06ef0a3f177399c44354615842e",
}
TAG_16 = "v0.1.0-pre-alpha.16"
APP_16 = "GameSir-Control-Center-ALPHA-0.1.0.alpha33"
COMPAT_APP_16 = "GameSir-Control-Center-PRE-ALPHA-0.1.0.alpha33"
APP_SHA256_16 = "0fa6f6cf23d02415e40eec254d9ef86fd8af155c745d9410c3b1c5803949869e"
ARTIFACTS_16 = {
    APP_16 + "-x86_64.AppImage": APP_SHA256_16,
    COMPAT_APP_16 + "-x86_64.AppImage": APP_SHA256_16,
    "gamesir-native-dkms-0.1.0.alpha3-37-x86_64.pkg.tar.gz": "85dcfa812356b0da5e5c5612a70e26a045c367c2115c403249c49035a271c4f6",
    COMPAT_APP_16 + "-Corresponding-Sources.tar.zst": "276e87f4d36f9ddcc6b4b4f87cc873e57c15c38871b7e2ff75da46b96f7fbdaa",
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
PAGES = ("README.md", "README.de.md")
GALLERY = "docs/SHOWCASE.md"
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

    def test_visible_warning_before_downloads(self):
        for page, risks in (
                ('README.md', ('experimental', 'recoverable', 'crashes', 'boot failures',
                               'data loss', 'not for production-critical systems')),
                ('README.de.md', ('experimentell', 'wiederherstellbar', 'abstürze', 'startprobleme',
                                  'datenverlust', 'nicht für produktionskritische systeme'))):
            with self.subTest(page=page):
                intro = read_document(page).split('\n## ', 1)[0]
                self.assertIn('**ALPHA.4** · Control Center alpha47', intro)
                warning = ' '.join(line for line in intro.splitlines() if line.startswith('> '))
                self.assertIn('**', warning)
                for risk in risks:
                    self.assertIn(risk, warning.lower())
                self.assertNotIn('<details', intro.lower())
                self.assertNotIn('.AppImage)', intro)

    def test_8k_warning_is_visible_before_the_first_screenshot(self):
        for page, markers in (
                ('README.md', ('wireless', 'simulations', 'other six')),
                ('README.de.md', ('Funk', 'simuliert', 'anderen sechs'))):
            with self.subTest(page=page):
                intro = read_document(page).split('![', 1)[0]
                self.assertIn('> [!WARNING]\n> **G7 Pro 8K', intro)
                warning = intro.split('> [!WARNING]', 1)[1].split('\n\n', 1)[0]
                for marker in ('XInput', '3537:10b8', 'Phantom Blade Zero', '0928', *markers):
                    self.assertIn(marker, warning)
                self.assertRegex(warning, r'Phantom Blade Zero[^.]*alpha45[^.]*-43')
                self.assertRegex(warning, r'alpha46[^.]*-44[^.]*simul')
                self.assertIn('docs/G7_PRO_8K.md', link_targets(read_document(page)))

    def test_maintainer_responsibility_and_long_term_goal(self):
        for page, markers in (
                ('README.md', ('entirely with AI', 'real hardware', 'responsibility', 'Linux kernel')),
                ('README.de.md', ('vollständig mit KI', 'echten Controllern', 'Verantwortung', 'Linux-Kernel'))):
            with self.subTest(page=page):
                text = ' '.join(read_document(page).split())
                self.assertIn('https://github.com/RetroGamerGER', link_targets(text))
                for marker in ('ChatGPT', 'Codex', 'Steam Input', 'Eden', *markers):
                    self.assertIn(marker, text)

    def test_dashboard_and_gallery_use_current_captures_and_keep_the_archive(self):
        images = {f'images/gamesir-alpha3-{name}.png'
                  for name in ('dashboard', 'gyro', 'sticks', 'inputs')}
        archive = {f'images/gamesir-alpha1-{name}.png'
                   for name in ('dashboard', 'gyro', 'calibration', 'inputs')}
        archive.update(f'images/gamesir-alpha2-{name}.png' for name in ('dashboard', 'gyro', 'sticks', 'inputs'))
        for page in PAGES:
            links = link_targets(read_document(page))
            self.assertIn(GALLERY, links)
            self.assertIn('docs/images/gamesir-alpha3-dashboard.png', links)
            self.assertIn('ALPHA.3 (alpha46)', read_document(page))
        self.assertIn('ALPHA.3 screenshots', read_document(GALLERY))
        self.assertIn('RELEASE_ALPHA_4.md#english', link_targets(read_document(GALLERY)))
        self.assertIn('simulated', section(read_document(GALLERY), 'Control Center'))
        self.assertIn('3537:109c', section(read_document(GALLERY), 'Stick settings'))
        gallery = link_targets(read_document(GALLERY))
        self.assertEqual({link for link in gallery if link.endswith('.png')}, images | archive)
        self.assertEqual(set(re.findall(r'!\[[^\]]*\]\(([^)]+)\)', read_document(GALLERY))), images)
        for page in PAGES:
            self.assertIn('../' + page, gallery)
        for path in images | archive:
            with (ROOT / 'docs' / path).open('rb') as image:
                self.assertEqual(image.read(8), b'\x89PNG\r\n\x1a\n', path)
        for page in (*PAGES, GALLERY):
            self.assertNotIn('.mp4', read_document(page).lower())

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
        for relative in (*PAGES, GALLERY, 'docs/COMPACT_UPDATES.md',
                         'docs/G7_PRO_8K.md', 'docs/G7_PRO_SETTINGS.md', 'docs/COMPACT_ALPHA37.md',
                         'docs/RELEASE_PRE_ALPHA_6.md', 'docs/RELEASE_PRE_ALPHA_7.md',
                         'docs/RELEASE_PRE_ALPHA_8.md', 'docs/RELEASE_PRE_ALPHA_9.md',
                         'docs/RELEASE_PRE_ALPHA_10.md', 'docs/RELEASE_PRE_ALPHA_11.md',
                         'docs/RELEASE_PRE_ALPHA_12.md', 'docs/RELEASE_PRE_ALPHA_13.md',
                         'docs/RELEASE_PRE_ALPHA_14.md', 'docs/RELEASE_PRE_ALPHA_15.md',
                         'docs/RELEASE_ALPHA_1.md', 'docs/RELEASE_ALPHA_2.md', 'docs/RELEASE_ALPHA_3.md',
                         'docs/RELEASE_ALPHA_4.md',
                         'docs/DESKTOP_SETUP.md', 'MAINTENANCE.md'):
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

    def test_downloads_match_current_release_and_link_to_history(self):
        releases = REPOSITORY + '/releases'
        download = releases + '/download/' + TAG + '/'
        for page, other, language in (('README.md', 'README.de.md', 'english'),
                                      ('README.de.md', 'README.md', 'deutsch')):
            with self.subTest(page=page):
                text = read_document(page)
                links = link_targets(text)
                self.assertIn(other, links)
                table = section(text, 'Downloads')
                targets = link_targets(table)
                self.assertIn(releases, targets)
                self.assertIn(download + 'SHA256SUMS', targets)
                self.assertIn('docs/RELEASE_ALPHA_4.md#' + language, targets)
                self.assertIn(APP_SHA256, table)
                self.assertIn('PRE-ALPHA', table)
                app = download + APP + '-x86_64.AppImage'
                self.assertIn(app, targets)
                self.assertEqual([url for url in links if url.endswith('.AppImage')], [app])
                rows = [line for line in table.splitlines() if line.startswith('|') and 'ALPHA.4]' in line]
                self.assertEqual(len(rows), 1)
                self.assertIn(releases + '/tag/' + TAG, link_targets(rows[0]))
                self.assertRegex(rows[0], r'\balpha47\b')
                self.assertIn('`0.1.0.alpha3-44`', rows[0])

    def test_profile_guide_covers_every_receiver_and_classifies_preview_ids(self):
        # The guide is the full reference. Both READMEs show the four previous profiles.
        family = runpy.run_path(str(ROOT / 'tools/control_center/g7_family.py'))
        models = family['EDITIONS']
        preview = family['EXPERIMENTAL_PIDS']
        self.assertEqual((len(models), len(preview)), (20, 16))
        guide = read_document('docs/G7_PRO_VARIANTS.md')
        profiles = {}
        for line in guide.splitlines():
            if not line.startswith('| '):
                continue
            fields = [cell.strip() for cell in line.strip('|').split('|')]
            if len(fields) != 3 or not re.match(r'`[0-9a-f]{4}`', fields[1]):
                continue
            names, ids, status = fields
            pids = re.findall(r'`([0-9a-f]{4})`', ids)
            # Single-device rows can include commentary after the model name.
            labels = names.split(', ', maxsplit=len(pids) - 1)
            self.assertEqual(len(labels), len(pids), line)
            for name, pid in zip(labels, pids):
                self.assertNotIn(pid, profiles)
                profiles[pid] = name.partition(', ')[0]
                self.assertEqual(status.startswith('experimentell'), pid in preview, pid)
        self.assertEqual(profiles, models)
        expected = {pid: name for pid, name in models.items() if pid not in preview}
        for page, title, label, simulated in (
                ('README.md', 'Compatibility', 'Preview', 'simulation'),
                ('README.de.md', 'Was wurde geprüft?', 'Testphase', 'Simulationen')):
            with self.subTest(page=page):
                scope = section(read_document(page), title)
                rows = re.findall(r'^\| ([^|]+) \| `3537:([0-9a-f]{4})` \|', scope, re.M)
                self.assertCountEqual(rows, [(name, pid) for pid, name in expected.items()])
                self.assertIn('docs/G7_PRO_VARIANTS.md', link_targets(scope))
                for marker in ('20', '16', label, simulated, 'White', '3537:1004', 'T4 Kaleid'):
                    self.assertIn(marker, scope)

    def test_public_features_and_feedback(self):
        for page, title, cube, center, feedback, diagnostic in (
                ('README.md', 'What you can test', 'cube', 'Recenter', 'Open GitHub', 'Copy diagnostics'),
                ('README.de.md', 'Controller testen', 'Würfel', 'Zentrieren', 'GitHub öffnen', 'Diagnose kopieren')):
            with self.subTest(page=page):
                text = read_document(page)
                features = section(text, title)
                for marker in ('L4', 'R4', 'L5', 'R5', 'Steam Input', 'UPower', cube, center):
                    self.assertIn(marker, features)
                self.assertIn('docs/G7_PRO_SETTINGS.md', link_targets(features))
                self.assertIn(REPOSITORY + '/issues/new?template=controller.yml', link_targets(text))
                self.assertIn(feedback, text)
                self.assertIn(diagnostic, text)
                self.assertIn('docs/RELEASE_AUDIT.md', link_targets(text))

    def test_hardware_evidence_in_linked_guides(self):
        setup = ' '.join(read_document('docs/DESKTOP_SETUP.md').split())
        for marker in ('`0575/usbhid`', 'Sunset BLVD', '3537:0924', 'gs_native', '50 samples',
                       '`106b/xpad`', 'tit4nnub', '100 samples', '16 new profiles'):
            self.assertIn(marker, setup)
        for seconds in ('1.25', '1.13', '1.24', '1.01', '75.195', '1.046'):
            self.assertIn(seconds + ' seconds', setup)
        for comment in ('8032370321', '8064232639'):
            self.assertIn(REPOSITORY + '/issues/2#issuecomment-' + comment, link_targets(setup))
        for page in PAGES:
            self.assertIn(REPOSITORY + '/issues/2#issuecomment-8064232639', link_targets(read_document(page)))

    def test_update_controls_and_receiver_status_in_both_languages(self):
        updates = read_document('docs/COMPACT_UPDATES.md')
        status = read_document('docs/DESKTOP_SETUP.md')
        self.assertIn('`~/Applications/GameSir-Control-Center.AppImage`', updates)
        for page, heading, toggle, menu, recovery, controls in (
                ('README.md', 'Setup', 'Update automatically at startup',
                 'what-happens-to-my-menu-shortcut', 'receiver-status',
                 ('Resume', 'Check status', 'Receiver return failed', 'Receiver status unknown',
                  'Xbox driver active', 'Xbox mode confirmed', 'Reconnect GameSir')),
                ('README.de.md', 'Einrichtung', 'Beim Start automatisch aktualisieren',
                 'was-passiert-mit-meinem-menüeintrag', 'empfängerstatus',
                 ('Fortsetzen', 'Status prüfen', 'Rückgabe fehlgeschlagen', 'Empfängerstatus unklar',
                  'Xbox-Treiber aktiv', 'Xbox-Modus bestätigt', 'GameSir wieder verbinden'))):
            with self.subTest(page=page):
                instructions = section(read_document(page), heading)
                links = [unquote(url) for url in link_targets(instructions)]
                self.assertIn('docs/COMPACT_UPDATES.md#' + menu, links)
                self.assertIn('docs/DESKTOP_SETUP.md#' + recovery, links)
                for marker in ('alpha25', toggle, *controls[:2], '109c/xpad', '106b/xpad', '100a/xpad'):
                    self.assertIn(marker, instructions)
                self.assertIn('revision 18', instructions.lower())
                self.assertIn('docs/STEAM_INTEGRATION.md', links)
                self.assertIn('`0.1.0.alpha3-4`', instructions)
                self.assertIn('Manage driver' if page == 'README.md' else 'Treiber verwalten', instructions)
                self.assertIn(toggle, ' '.join(updates.split()))
                for control in controls:
                    self.assertIn('**' + control + '**', ' '.join(status.split()))

    def test_maintenance_and_contributor_credits(self):
        for page, heading in (('README.md', 'Acknowledgements / Special Thanks'),
                              ('README.de.md', 'Dank und Lizenz')):
            with self.subTest(page=page):
                text = read_document(page)
                self.assertIn('MAINTENANCE.md', link_targets(text))
                credits = section(text, heading)
                for target in ACKNOWLEDGEMENT_URLS | {REPOSITORY + '/pull/1', REPOSITORY + '/issues/2'}:
                    self.assertIn(target, link_targets(credits))
                for name in ('Deadband', 'g7ctl', 'Micael Dias', 'tit4nnub'):
                    self.assertIn(name, credits)
        health = section(read_document('MAINTENANCE.md'), 'Project health')
        self.assertIn(REPOSITORY + '/releases/tag/' + TAG, link_targets(health))
        for value in ('ALPHA.4', 'alpha47', '0.1.0.alpha3-44', 'Catalog revision 18',
                      '30 January 2027 at 13:41:32 UTC'):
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
        self.assert_release_guide('ALPHA_1', TAG_16, ARTIFACTS_16, '42e25b8d8d236ab2e249e522a544c816093798e1', 15)
        guide = read_document('docs/RELEASE_ALPHA_1.md')
        self.assertIn('## English', guide)
        self.assertIn('1c5b2d9ae08cdeeed1d0a1c6c353274d661c04b2', guide)
        self.assertIn('24 January 2027 at 15:12:47 UTC', guide)
        self.assertIn(REPOSITORY + '/blob/0e6f798310643444776948ce2c251f258244b687/updates/compact.json',
                      link_targets(guide))

    def test_alpha_2_guide_matches_both_download_names_and_revision(self):
        self.assert_release_guide('ALPHA_2', TAG_17, ARTIFACTS_17, 'bd4ce40cc1e08b8f8ed93bab28bc591cabdf7285', 16)
        guide = read_document('docs/RELEASE_ALPHA_2.md')
        self.assertIn('## English', guide)
        self.assertIn('6d3ea3b757ba3d6fc77ef50c81a7b8c53e8746c7', guide)
        self.assertIn('27 January 2027 at 21:09:16 UTC', guide)
        intro = guide.split('.AppImage)', 1)[0].split('\n## ', 1)[0]
        self.assertIn('> [!WARNING]', intro)
        warning = ' '.join(line for line in intro.splitlines() if line.startswith('> '))
        for marker in ('G7 Pro 8K', 'NO REAL HARDWARE TESTS YET', 'NOCH AN KEINER ECHTEN 8K-HARDWARE GETESTET'):
            self.assertIn(marker, warning)

    def test_alpha_3_guide_matches_both_download_names_and_revision(self):
        self.assert_release_guide('ALPHA_3', TAG_18, ARTIFACTS_18, '9a10cef7a621b0aae6bea8716f99c979d9fab1f0', 17)
        guide = read_document('docs/RELEASE_ALPHA_3.md')
        self.assertIn('de5bdf7abb1b41aef082005770698f463d8d4fe9', guide)
        self.assertIn('29 January 2027 at 20:34:17 UTC', guide)
        intro = guide.split('.AppImage)', 1)[0].split('\n## ', 1)[0]
        self.assertIn('> [!IMPORTANT]', intro)
        warning = ' '.join(line for line in intro.splitlines() if line.startswith('> '))
        for marker in ('G7 Pro 8K', 'XInput', '10b8', 'View and Menu', 'Ansicht und Menü'):
            self.assertIn(marker, warning)
        for language in ('English', 'Deutsch'):
            evidence = section(guide, language)
            for marker in ('Phantom Blade Zero', 'Steam', 'Eden', '-39', '-43', '109c', '-44', '105e'):
                self.assertIn(marker, evidence)

    def test_alpha_4_guide_matches_steam_update_and_hardware_scope(self):
        self.assert_release_guide('ALPHA_4', TAG, ARTIFACTS, 'e944c0b181618f7848e4730f9ebc08bb5439a5d1', 18)
        guide = read_document('docs/RELEASE_ALPHA_4.md')
        self.assertIn('de5bdf7abb1b41aef082005770698f463d8d4fe9', guide)
        self.assertIn('30 January 2027 at 13:41:32 UTC', guide)
        self.assertIn('RELEASE_ALPHA_3.md', link_targets(guide))
        for language in ('English', 'Deutsch'):
            evidence = section(guide, language)
            self.assertIn('simul', evidence.lower())
            for marker in ('`0.1.0.alpha3-4`', '0.1.0.alpha3-44', '109c/0157', 'Steam Input', 'Plasma',
                           'Gamescope', '20', 'SDL', 'L4', 'R4', 'L5', 'R5', 'G7 Pro 8K', 'XInput'):
                self.assertIn(marker, evidence)

    def test_public_entry_guides_do_not_include_private_machine_details(self):
        for relative in (*PAGES, GALLERY, "docs/COMPACT_UPDATES.md",
                         "docs/G7_PRO_8K.md", "docs/G7_PRO_SETTINGS.md", "docs/COMPACT_ALPHA37.md",
                         "docs/INSTALLATION.md", "docs/RELEASE_AUDIT.md",
                         "docs/RELEASE_PRE_ALPHA_8.md", "docs/RELEASE_PRE_ALPHA_9.md",
                         "docs/RELEASE_PRE_ALPHA_10.md", "docs/RELEASE_PRE_ALPHA_11.md",
                         "docs/RELEASE_PRE_ALPHA_12.md", "docs/RELEASE_PRE_ALPHA_13.md",
                         "docs/RELEASE_PRE_ALPHA_14.md", "docs/RELEASE_PRE_ALPHA_15.md",
                         "docs/RELEASE_ALPHA_1.md", "docs/RELEASE_ALPHA_2.md", "docs/RELEASE_ALPHA_3.md",
                         "docs/RELEASE_ALPHA_4.md",
                         "docs/DESKTOP_SETUP.md", "MAINTENANCE.md"):
            with self.subTest(document=relative):
                text = read_document(relative)
                self.assertIsNone(PRIVATE_DETAILS.search(text),
                                  "Public entry guides must use portable paths and omit private machine details")


if __name__ == "__main__":
    unittest.main()
