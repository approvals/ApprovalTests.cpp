import hashlib
import json
import os
import re
import tempfile
from typing import Callable, List

from scripts.github_checks import GitHubChecks
from scripts.package_repository import PackageRepository
from scripts.project_details import ProjectDetails
from scripts.utilities import assert_step, calculate_url_sha, optional_action, read_file, read_url, run, \
    run_and_capture, use_directory, write_file
from scripts.version import Version

# The clone's own vcpkg, as an installed one can be too old. It ignores your settings, so only uses the clone.
VCPKG_COMMAND = ['env', '-u', 'VCPKG_ROOT', '-u', 'VCPKG_DOWNLOADS', './vcpkg']

VCPKG_REPO = 'microsoft/vcpkg'

# Whoever publishes needs write permission to this fork.
VCPKG = PackageRepository(VCPKG_REPO, fork_owner='isidore')


class VcpkgPort:
    """Edits our port in vcpkg, keeping any changes that vcpkg's maintainers have made to it"""

    @staticmethod
    def update_vcpkg_json(vcpkg_json: str, version: Version) -> str:
        # A new version starts again without a port-version, which counts changes to the port alone
        text = re.sub(r'\n *"port-version": *\d+,?', '', vcpkg_json)
        text, count = re.subn(r'("version": *)"[^"]*"',
                              lambda match: f'{match[1]}"{version.get_version_text_without_v()}"', text)
        assert_step(count == 1, f'expected one "version" in vcpkg.json, but found {count}')
        json.loads(text)  # fails if that left invalid JSON
        return text

    @staticmethod
    def update_portfile_cmake(portfile_cmake: str, version: Version, calculate_sha512: Callable[[str], str]) -> str:
        """
        :param calculate_sha512: gets the SHA512 of the file at a URL
        """
        def update_sha(match: re.Match) -> str:
            url = match['url'].replace('${VERSION}', version.get_version_text_without_v())
            return f"{match['start']}{calculate_sha512(url)}"

        text, count = re.subn(r'(?P<start>vcpkg_download_distfile\([^)]*?URLS\s+"(?P<url>[^"]+)"[^)]*?SHA512\s+)\w+',
                              update_sha, portfile_cmake)
        expected = portfile_cmake.count('SHA512')
        assert_step(count == expected and count > 0,
                    f'expected to update every SHA512 in portfile.cmake, but updated {count} of {expected}')
        return text


class VcpkgPullRequest:
    @staticmethod
    def get_branch_name(project_details: ProjectDetails, version: Version) -> str:
        return f'{project_details.vcpkg_directory_name}.{version.get_version_text_without_v()}'

    @staticmethod
    def get_title(project_details: ProjectDetails, version: Version) -> str:
        return f'[{project_details.vcpkg_directory_name}] Update to {version.get_version_text_without_v()}'

    @staticmethod
    def get_description(project_details: ProjectDetails, version: Version) -> str:
        """Follows https://github.com/microsoft/vcpkg/blob/master/.github/pull_request_template.md"""
        release_url = f'{project_details.github_project_url}/releases/tag/{version.get_version_text()}'
        guide_url = 'https://github.com/microsoft/vcpkg-docs/blob/main/vcpkg/contributing/maintainer-guide.md'
        scripts_url = f'https://github.com/{VCPKG_REPO}/blob/master/scripts'
        return f'''Updates to the [{version.get_version_text_without_v()} release]({release_url}).

- [x] Changes comply with the [maintainer guide]({guide_url}).
- [x] SHA512s are updated for each updated download.
- [x] The "supports" clause reflects platforms that may be fixed by this new version, or no changes were necessary.
- [x] Any fixed [CI baseline]({scripts_url}/ci.baseline.txt) and [CI feature baseline]({scripts_url}/ci.feature.baseline.txt) entries are removed from that file, or no entries needed to be changed.
- [x] All patch files in the port are applied and succeed.
- [x] The version database is fixed by rerunning `./vcpkg x-add-version --all` and committing the result.
- [x] Exactly one version is added in each modified versions file.
'''

    @staticmethod
    def get_create_command(project_details: ProjectDetails, version: Version) -> List[str]:
        return VCPKG.get_create_pull_request_command(
            VcpkgPullRequest.get_branch_name(project_details, version),
            VcpkgPullRequest.get_title(project_details, version),
            VcpkgPullRequest.get_description(project_details, version))


class PublishToVcpkg:
    def __init__(self, project_details: ProjectDetails, version: Version) -> None:
        self.project_details = project_details
        self.version = version
        self.branch = VcpkgPullRequest.get_branch_name(project_details, version)
        self.port_dir = f'ports/{project_details.vcpkg_directory_name}'

    def publish(self) -> None:
        """Tests the new version with vcpkg, then offers to open the pull request that adds it to vcpkg"""
        version_text = self.version.get_version_text_without_v()
        if version_text in PublishToVcpkg.get_published_versions(self.project_details):
            print(f'{version_text} is already in vcpkg')
            return
        open_pull_requests = VCPKG.get_open_pull_requests(self.project_details.vcpkg_directory_name, version_text)
        if open_pull_requests:
            print(f'{version_text} is already waiting to be merged: {open_pull_requests}')
            return
        GitHubChecks.check_release_published(self.project_details.github_repo, self.version.get_version_text(),
                                             self.project_details.get_single_header_name(self.version))

        with tempfile.TemporaryDirectory() as directory:
            vcpkg_repo_dir = os.path.join(directory, 'vcpkg')
            # 'x-add-version --all' needs every port, not just ours
            VCPKG.clone(vcpkg_repo_dir, ['ports', 'scripts', 'triplets', 'versions'])
            with use_directory(vcpkg_repo_dir):
                self.update_port()
                self.test_port()
                self.commit_port()
                self.show_pull_request()
                optional_action(f'Submit this pull request to {VCPKG_REPO}? '
                                'Its checklist will say you did those things.', self.submit_pull_request)

    @staticmethod
    def get_published_versions(project_details: ProjectDetails) -> List[str]:
        name = project_details.vcpkg_directory_name
        text = read_url(f'https://raw.githubusercontent.com/{VCPKG_REPO}/master/versions/{name[0]}-/{name}.json')
        return [version['version'] for version in json.loads(text)['versions']]

    def update_port(self) -> None:
        vcpkg_json = f'{self.port_dir}/vcpkg.json'
        write_file(vcpkg_json, VcpkgPort.update_vcpkg_json(read_file(vcpkg_json), self.version))

        # Hash the published files, as those are what vcpkg will download
        portfile_cmake = f'{self.port_dir}/portfile.cmake'
        write_file(portfile_cmake, VcpkgPort.update_portfile_cmake(
            read_file(portfile_cmake), self.version, lambda url: calculate_url_sha(url, hashlib.sha512)))

    def test_port(self) -> None:
        run(['./bootstrap-vcpkg.sh', '-disableMetrics'])
        run(VCPKG_COMMAND + ['install', self.project_details.vcpkg_directory_name, '--binarysource=clear'])

    def commit_port(self) -> None:
        run_and_capture(['git', 'switch', '--create', self.branch])
        run_and_capture(['git', 'commit', '--all', '-m',
                         VcpkgPullRequest.get_title(self.project_details, self.version)])
        # The version database refers to the committed port, so it can only be updated after that commit
        run(VCPKG_COMMAND + ['x-add-version', '--all'])
        run_and_capture(['git', 'commit', '--all', '--amend', '--no-edit'])

    def show_pull_request(self) -> None:
        print(run_and_capture(['git', 'show']))
        print(VcpkgPullRequest.get_title(self.project_details, self.version))
        print()
        print(VcpkgPullRequest.get_description(self.project_details, self.version))

    def submit_pull_request(self) -> None:
        VCPKG.push_to_fork(self.branch)
        print(run_and_capture(VcpkgPullRequest.get_create_command(self.project_details, self.version)))
