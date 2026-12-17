import json
from typing import List

from scripts.utilities import run_and_capture, use_directory


class PackageRepository:
    """A package manager's GitHub repository, which takes new versions as pull requests from a fork"""

    def __init__(self, repo: str, fork_owner: str) -> None:
        self.repo = repo
        self.fork_owner = fork_owner
        self.fork_repo = f'{fork_owner}/{repo.split("/")[1]}'

    def get_open_pull_requests(self, package_name: str, version_text: str) -> List[str]:
        # Anyone can add a new version, so look for pull requests from everybody
        output = run_and_capture(['gh', 'pr', 'list', '--repo', self.repo, '--state', 'open',
                                  '--search', f'{package_name} in:title',
                                  '--json', 'title,url'])
        return [pull_request['url'] for pull_request in json.loads(output) if version_text in pull_request['title']]

    def clone(self, directory: str, folders: List[str]) -> None:
        # These repositories have thousands of packages, so only download the folders we need
        run_and_capture(['git', 'clone', '--depth', '1', '--filter=blob:none', '--sparse',
                         f'https://github.com/{self.repo}.git', directory])
        with use_directory(directory):
            # Before Git 2.37, cone mode isn't the default, and the files in the top folder would be removed
            run_and_capture(['git', 'sparse-checkout', 'init', '--cone'])
            run_and_capture(['git', 'sparse-checkout', 'set'] + folders)

    def push_to_fork(self, branch: str) -> None:
        # The fork must have the commit we branched from, as our clone doesn't have the history to push
        run_and_capture(['gh', 'repo', 'sync', self.fork_repo, '--branch', 'master'])
        run_and_capture(['git', '-c', 'credential.helper=', '-c', 'credential.helper=!gh auth git-credential',
                         'push', f'https://github.com/{self.fork_repo}.git', branch])

    def get_create_pull_request_command(self, branch: str, title: str, description: str) -> List[str]:
        return ['gh', 'pr', 'create',
                '--repo', self.repo,
                '--base', 'master',
                '--head', f'{self.fork_owner}:{branch}',
                '--title', title,
                '--body', description]
