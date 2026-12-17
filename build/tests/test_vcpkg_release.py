import unittest

from approvaltests.approvals import verify

from scripts.project_details import ProjectDetails
from scripts.vcpkg_release import PublishToVcpkg, VcpkgPort, VcpkgPullRequest
from scripts.version import Version


class TestVcpkgRelease(unittest.TestCase):
    def test_vcpkg_json(self) -> None:
        text = '''{
  "name": "approval-tests-cpp",
  "version": "1.2.2",
  "port-version": 1,
  "license": "Apache-2.0"
}
'''
        verify(VcpkgPort.update_vcpkg_json(text, Version(1, 2, 3)))

    def test_portfile_cmake(self) -> None:
        text = '''vcpkg_download_distfile(single_header
    URLS "https://example.com/v.${VERSION}/ApprovalTests.v.${VERSION}.hpp"
    FILENAME "ApprovalTests.v.${VERSION}.hpp"
    SHA512 0123abc
)

vcpkg_download_distfile(license_file
    URLS "https://example.com/v.${VERSION}/LICENSE"
    FILENAME "ApprovalTestsLicense.v.${VERSION}"
    SHA512 4567def
)

vcpkg_install_copyright(FILE_LIST "${license_file}")
'''
        verify(VcpkgPort.update_portfile_cmake(text, Version(1, 2, 3), lambda url: f'<sha512 of {url}>'))

    def test_unexpected_vcpkg_json_is_not_edited(self) -> None:
        with self.assertRaises(AssertionError):
            VcpkgPort.update_vcpkg_json('{"version-date": "2026-12-17"}', Version(1, 2, 3))

    def test_unexpected_portfile_is_not_edited(self) -> None:
        with self.assertRaises(AssertionError):
            VcpkgPort.update_portfile_cmake('vcpkg_from_github(REPO a/b SHA512 0123abc)', Version(1, 2, 3),
                                            lambda url: 'sha512')

    def test_create_pull_request_command(self) -> None:
        verify("\n".join(VcpkgPullRequest.get_create_command(ProjectDetails(), Version(1, 2, 3))))

    def test_get_published_versions(self) -> None:
        self.assertIn('10.9.1', PublishToVcpkg.get_published_versions(ProjectDetails()))
