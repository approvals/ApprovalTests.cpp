import hashlib
import os
import tempfile
from typing import List

import yaml

from scripts.github_checks import GitHubChecks
from scripts.package_repository import PackageRepository
from scripts.project_details import ProjectDetails
from scripts.utilities import assert_step, calculate_url_sha, optional_action, read_file, read_url, run, \
    run_and_capture, use_directory, write_file
from scripts.version import Version

CONAN_CENTER_REPO = 'conan-io/conan-center-index'

# Conan Center only takes pull requests from forks. Whoever publishes needs write permission to this one.
CONAN_CENTER = PackageRepository(CONAN_CENTER_REPO, fork_owner='claremacrae')


class ConanRecipe:
    """The text that a new version adds to our recipe in Conan Center"""

    @staticmethod
    def insert_at_top_of_section(yml_text: str, section: str, entry: str) -> str:
        heading = f'{section}:\n'
        assert_step(yml_text.startswith(heading), f"expected the file to start with '{section}:'")
        return heading + entry + yml_text[len(heading):]

    @staticmethod
    def add_to_config_yml(config_yml: str, version: Version) -> str:
        entry = f'''  "{version.get_version_text_without_v()}":
    folder: all
'''
        return ConanRecipe.insert_at_top_of_section(config_yml, 'versions', entry)

    @staticmethod
    def add_to_conandata_yml(conandata_yml: str, project_details: ProjectDetails, version: Version,
                             single_header_sha: str, licence_sha: str) -> str:
        entry = f'''  "{version.get_version_text_without_v()}":
    - url: {ConanRecipe.get_single_header_url(project_details, version)}
      sha256: {single_header_sha}
    - url: "{ConanRecipe.get_licence_url(project_details, version)}"
      sha256: {licence_sha}
'''
        return ConanRecipe.insert_at_top_of_section(conandata_yml, 'sources', entry)

    @staticmethod
    def get_single_header_url(project_details: ProjectDetails, version: Version) -> str:
        header = project_details.get_single_header_name(version)
        return f'{project_details.github_project_url}/releases/download/{version.get_version_text()}/{header}'

    @staticmethod
    def get_licence_url(project_details: ProjectDetails, version: Version) -> str:
        return f'{project_details.github_project_raw_content_url}/{version.get_version_text()}/LICENSE'


class ConanPullRequest:
    @staticmethod
    def get_branch_name(project_details: ProjectDetails, version: Version) -> str:
        return f'{project_details.conan_directory_name}.{version.get_version_text_without_v()}'

    @staticmethod
    def get_title(project_details: ProjectDetails, version: Version) -> str:
        return f'{project_details.conan_directory_name}: add version {version.get_version_text_without_v()}'

    @staticmethod
    def get_description(project_details: ProjectDetails, version: Version) -> str:
        """Follows https://github.com/conan-io/conan-center-index/blob/master/.github/PULL_REQUEST_TEMPLATE.md"""
        version_text = version.get_version_text_without_v()
        release_url = f'{project_details.github_project_url}/releases/tag/{version.get_version_text()}'
        guidelines_url = f'https://github.com/{CONAN_CENTER_REPO}/blob/master/CONTRIBUTING.md'
        duplicates_url = f'https://github.com/{CONAN_CENTER_REPO}/discussions/24240'
        return f'''### Summary
Changes to recipe:  **{project_details.conan_directory_name}/{version_text}**

#### Motivation
Make the [{version_text} release]({release_url}) available in Conan Center.

#### Details
Only adds the new version to `config.yml` and `conandata.yml`.

---
- [x] Read the [contributing guidelines]({guidelines_url})
- [x] Checked that this PR is not a duplicate: [list of PRs by recipe]({duplicates_url})
- [x] Tested locally with at least one configuration using a recent version of Conan
'''

    @staticmethod
    def get_create_command(project_details: ProjectDetails, version: Version) -> List[str]:
        return CONAN_CENTER.get_create_pull_request_command(
            ConanPullRequest.get_branch_name(project_details, version),
            ConanPullRequest.get_title(project_details, version),
            ConanPullRequest.get_description(project_details, version))


class PublishToConan:
    def __init__(self, project_details: ProjectDetails, version: Version) -> None:
        self.project_details = project_details
        self.version = version
        self.branch = ConanPullRequest.get_branch_name(project_details, version)
        self.recipe_dir = f'recipes/{project_details.conan_directory_name}'

    def publish(self) -> None:
        """Tests the new version with Conan, then offers to open the pull request that adds it to Conan Center"""
        version_text = self.version.get_version_text_without_v()
        if version_text in PublishToConan.get_published_versions(self.project_details):
            print(f'{version_text} is already in Conan Center')
            return
        open_pull_requests = CONAN_CENTER.get_open_pull_requests(
            self.project_details.conan_directory_name, version_text)
        if open_pull_requests:
            print(f'{version_text} is already waiting to be merged: {open_pull_requests}')
            return
        GitHubChecks.check_release_published(self.project_details.github_repo, self.version.get_version_text(),
                                             self.project_details.get_single_header_name(self.version))

        with tempfile.TemporaryDirectory() as directory:
            conan_repo_dir = os.path.join(directory, 'conan-center-index')
            CONAN_CENTER.clone(conan_repo_dir, [self.recipe_dir])
            with use_directory(conan_repo_dir):
                self.update_recipe()
                self.commit_recipe()
                self.test_recipe(os.path.join(directory, 'conan-home'))
                self.show_pull_request()
                optional_action(f'Submit this pull request to {CONAN_CENTER_REPO}? '
                                'Its checklist will say you did those things.', self.submit_pull_request)

    @staticmethod
    def get_published_versions(project_details: ProjectDetails) -> List[str]:
        text = read_url(f'https://raw.githubusercontent.com/{CONAN_CENTER_REPO}/master/recipes/'
                        f'{project_details.conan_directory_name}/config.yml')
        return list(yaml.safe_load(text)['versions'].keys())

    def update_recipe(self) -> None:
        config_yml = f'{self.recipe_dir}/config.yml'
        write_file(config_yml, ConanRecipe.add_to_config_yml(read_file(config_yml), self.version))

        # Hash the published files, as those are what Conan will download
        single_header_sha = calculate_url_sha(
            ConanRecipe.get_single_header_url(self.project_details, self.version), hashlib.sha256)
        licence_sha = calculate_url_sha(
            ConanRecipe.get_licence_url(self.project_details, self.version), hashlib.sha256)
        conandata_yml = f'{self.recipe_dir}/all/conandata.yml'
        write_file(conandata_yml, ConanRecipe.add_to_conandata_yml(
            read_file(conandata_yml), self.project_details, self.version, single_header_sha, licence_sha))

    def commit_recipe(self) -> None:
        run_and_capture(['git', 'switch', '--create', self.branch])
        run_and_capture(['git', 'commit', '--all', '-m',
                         ConanPullRequest.get_title(self.project_details, self.version)])

    def test_recipe(self, conan_home: str) -> None:
        # A separate Conan home means this can't use, or change, your own Conan settings and packages
        conan = ['env', f'CONAN_HOME={conan_home}', 'uvx', 'conan@latest']
        run(conan + ['profile', 'detect'])
        run(conan + ['create', f'{self.recipe_dir}/all', '--build=missing',
                     f'--version={self.version.get_version_text_without_v()}'])

    def show_pull_request(self) -> None:
        print(run_and_capture(['git', 'show']))
        print(ConanPullRequest.get_title(self.project_details, self.version))
        print()
        print(ConanPullRequest.get_description(self.project_details, self.version))

    def submit_pull_request(self) -> None:
        CONAN_CENTER.push_to_fork(self.branch)
        print(run_and_capture(ConanPullRequest.get_create_command(self.project_details, self.version)))
