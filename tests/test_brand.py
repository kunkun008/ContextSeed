import unittest
from unittest.mock import patch
from tools import tm


class TemplateProtection(unittest.TestCase):
    @patch.object(tm, 'in_git_repo', return_value=True)
    @patch.object(tm, 'run_git')
    def test_names(self, git, repo):
        git.return_value.stdout = 'https://github.com/example/private-notes.git'
        tm.protect_origin()
        for remote in ['https://github.com/example/agent-work.git',
                       'git@github.com:example/ContextSeed.git',
                       'https://github.com/example/contextseed/']:
            git.return_value.stdout = 'local.git\n' + remote
            with self.subTest(remote=remote):
                with self.assertRaises(SystemExit) as err:
                    tm.protect_origin()
                self.assertEqual(err.exception.code, 2)
