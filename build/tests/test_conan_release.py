import unittest

from approvaltests.approvals import verify

from scripts.conan_release import ConanPullRequest, ConanRecipe, PublishToConan
from scripts.project_details import ProjectDetails
from scripts.version import Version


class TestConanRelease(unittest.TestCase):
    def test_config_yml(self) -> None:
        text = 'versions:\n  "1.1.0":\n    folder: all\n'
        verify(ConanRecipe.add_to_config_yml(text, Version(1, 1, 1)))

    def test_conandata_yml(self) -> None:
        text = 'sources:\n'
        for i in range(2):
            text = ConanRecipe.add_to_conandata_yml(text, ProjectDetails(), Version(1, 1, i),
                                                    "single_header_sha", "licence_sha")
        verify(text)

    def test_unexpected_yml_is_not_edited(self) -> None:
        with self.assertRaises(AssertionError):
            ConanRecipe.add_to_config_yml('# comment\nversions:\n', Version(1, 1, 1))

    def test_create_pull_request_command(self) -> None:
        verify("\n".join(ConanPullRequest.get_create_command(ProjectDetails(), Version(1, 2, 3))))

    def test_get_published_versions(self) -> None:
        # Conan Center removes old versions, so don't expect a particular one
        self.assertNotEqual([], PublishToConan.get_published_versions(ProjectDetails()))
