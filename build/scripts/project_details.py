from dataclasses import dataclass

from scripts.version import Version


@dataclass
class ProjectDetails:
    github_project_name: str = 'ApprovalTests.cpp'
    library_folder_name: str = 'ApprovalTests'
    simulated_single_header_file: str = 'ApprovalTests.hpp'
    version_header: str = 'ApprovalTestsVersion.h'
    macro_prefix: str = 'APPROVAL_TESTS'
    conan_directory_name: str = 'approvaltests.cpp'
    vcpkg_directory_name: str = 'approval-tests-cpp'
    update_documentation: bool = True
    update_conan: bool = True
    update_vcpkg: bool = True

    # The __init__() is generated automatically

    @property
    def github_project_raw_content_url(self) -> str:
        return f"https://raw.githubusercontent.com/approvals/{self.github_project_name}"

    @property
    def github_repo(self) -> str:
        return f"approvals/{self.github_project_name}"

    @property
    def github_project_url(self) -> str:
        return f"https://github.com/{self.github_repo}"

    def get_single_header_name(self, version: Version) -> str:
        return f"{self.library_folder_name}.{version.get_version_text()}.hpp"
