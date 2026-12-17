import os
import tempfile
import unittest

from git import Repo

from scripts.git_utilities import GitUtilities


class TestGitUtilities(unittest.TestCase):
    def test_commit_everything_keeps_message_exactly(self) -> None:
        message = "Update to ApprovalTests.cpp v.1.2.3 - it's \"quoted\""
        with tempfile.TemporaryDirectory() as directory:
            repo = Repo.init(directory)
            repo.config_writer().set_value("user", "name", "Test").release()
            repo.config_writer().set_value("user", "email", "test@example.com").release()
            with open(os.path.join(directory, "file.txt"), "w") as f:
                f.write("text")
            GitUtilities.add_and_commit_everything(directory, message)
            self.assertEqual(message, str(repo.head.commit.message).strip())
