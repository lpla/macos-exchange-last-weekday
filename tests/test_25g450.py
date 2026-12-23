"""Portable Tahoe 26.7.5 lab checks. Never load a dylib or start a child."""
import os
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

TOOLS = Path(__file__).resolve().parents[1] / 'tools'
FLAG = 'EXS_V6_EXPERIMENTAL_25G450'


class Tahoe450Tests(unittest.TestCase):
    def test_build_keeps_lab_output_separate(self):
        script = (TOOLS / 'build.sh').read_text()
        self.assertIn('out_dir="build"', script)
        self.assertIn('"$1" == "--experimental-25G450" && "$running_build" == 25G450', script)
        self.assertIn('26.7.5', script)
        self.assertIn('out_dir="build/experimental-25G450"', script)

    def test_lab_checks_stock_conversion_before_build_and_digest_last(self):
        lab = (TOOLS / 'run-25g450-lab.sh').read_text()
        stages = ['26.7.5', '25G450', 'unittest discover',
                  'isolated_eventkit_probe.py ||', 'build.sh --experimental-25G450',
                  FLAG + '=1', 'probe_coldboot.py', 'shasum -a 256', 'ISOLATED_LAB_PASSED']
        positions = [lab.index(stage) for stage in stages]
        self.assertEqual(positions, sorted(positions))
        for command in ('sudo ', 'launchctl ', 'csrutil '):
            self.assertNotIn(command, lab)

    def probe(self, *, flags=(FLAG,), build='25G450', version='26.7.5',
              arch='x86_64', translated='0', uid=502):
        with patch.dict(os.environ, dict.fromkeys(flags, '1'), clear=True):
            probe = runpy.run_path(str(TOOLS / 'probe_coldboot.py'))
            with patch('sys.platform', 'darwin'), patch('platform.machine', return_value=arch), \
                    patch('os.geteuid', return_value=uid), \
                    patch('subprocess.check_output', side_effect=[build, version, translated]), \
                    patch.object(Path, 'is_file', return_value=True), patch('subprocess.run') as run, \
                    patch('builtins.print'):
                run.return_value.returncode = 0
                probe['main']()
                return [call.kwargs['env'] for call in run.call_args_list]

    def test_all_children_use_only_the_candidate_directory(self):
        for translated in ('', '0'):
            children = self.probe(translated=translated)
            self.assertEqual([env['EXS_V6_TEST_CHILD'] for env in children],
                             ['normal', 'transient', 'mismatch'])
            for env in children:
                self.assertEqual(env[FLAG], '1')
                self.assertEqual(Path(env['DYLD_INSERT_LIBRARIES']).parent,
                                 TOOLS.parent / 'build' / 'experimental-25G450')

    def test_standard_probe_uses_standard_directory(self):
        children = self.probe(flags=())
        self.assertEqual(len(children), 3)
        for env in children:
            self.assertNotIn(FLAG, env)
            self.assertEqual(Path(env['DYLD_INSERT_LIBRARIES']).parent, TOOLS.parent / 'build')

    def test_reject_unsupported_hosts_and_cross_build_probes(self):
        for params, reason in [
                ({'flags': (), 'build': '25G451'}, 'Unvalidated build'),
                ({'flags': (), 'version': '26.7.4'}, 'requires macOS 26.7.5'),
                ({'flags': (), 'translated': '1'}, 'native Intel'),
                ({'flags': (), 'uid': 0}, 'non-root'),
                ({'build': '25G429'}, 'requires exact build'),
                ({'build': '25G451'}, 'requires exact build'),
                ({'flags': (FLAG, 'EXS_V6_EXPERIMENTAL_25G429')}, 'Select only one'),
                ({'version': '26.7.4'}, 'requires macOS 26.7.5'),
                ({'translated': '1'}, 'native Intel'),
                ({'arch': 'arm64'}, 'Intel x86_64'),
                ({'uid': 0}, 'non-root')]:
            with self.subTest(params=params), self.assertRaisesRegex(SystemExit, reason):
                self.probe(**params)
