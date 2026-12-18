# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml"]
# ///
"""
Checks that the current ApprovalTests.cpp release works through Conan with each test framework from Conan Center.

It tests the version in build/version.ini. If Conan Center does not have that version yet, it adds
it to a local copy of the Conan Center recipe and builds the package, the same way the release
script does before it opens the pull request.

For each framework, this builds one small test with Conan 2 and CMake. The test must fail when there
is no approved file, then pass when there is one. It tries the newest version of the framework first,
then older versions until one works.

It writes the results to InternalDocuments/conan_frameworks.include.md, which mdsnippets includes in
InternalDocuments/conan_check.md. Then it runs run_markdown_templates.sh to update the docs.
Run it from anywhere:
    mise exec -- uv run scripts/check_conan_frameworks.py

It needs CMake, a C++ compiler and a network connection, and takes a few minutes.
"""
import datetime
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'build'))
from scripts.conan_release import CONAN_CENTER, PublishToConan  # noqa: E402
from scripts.project_details import ProjectDetails  # noqa: E402
from scripts.utilities import use_directory  # noqa: E402
from scripts.version import Version  # noqa: E402

OUTPUT = ROOT / 'InternalDocuments' / 'conan_frameworks.include.md'
MAX_VERSIONS_TO_TRY = 5

VERIFY = '''{
    auto disposer = ApprovalTests::Approvals::useAsDefaultReporter(
        std::make_shared<ApprovalTests::QuietReporter>());
    ApprovalTests::Approvals::verify("Hello");
}'''


@dataclass
class Framework:
    name: str
    package: str
    cmake_package: str
    cmake_target: str
    source: str
    major_version: str = ''  # only use versions that start with this
    cpp_standard: int = 17
    options: str = ''
    note: str = ''


FRAMEWORKS = [
    Framework('Catch2 v2', 'catch2', 'Catch2', 'Catch2::Catch2', f'''
#define APPROVALS_CATCH
#include <ApprovalTests.hpp>
TEST_CASE("hello") {VERIFY}
''', major_version='2.'),
    Framework('Catch2 v3', 'catch2', 'Catch2', 'Catch2::Catch2WithMain', f'''
#define APPROVALS_CATCH2_V3
#include <ApprovalTests.hpp>
TEST_CASE("hello") {VERIFY}
''', major_version='3.', note='link `Catch2::Catch2WithMain`'),
    Framework('Google Test', 'gtest', 'GTest', 'gtest::gtest', f'''
#define APPROVALS_GOOGLETEST
#include <ApprovalTests.hpp>
TEST(Suite, hello) {VERIFY}
'''),
    Framework('doctest', 'doctest', 'doctest', 'doctest::doctest', f'''
#define APPROVALS_DOCTEST
#include <ApprovalTests.hpp>
TEST_CASE("hello") {VERIFY}
'''),
    Framework('CppUTest', 'cpputest', 'CppUTest', 'cpputest::cpputest', f'''
#define APPROVALS_CPPUTEST
#include <ApprovalTests.hpp>
#include <CppUTest/TestHarness.h>
TEST_GROUP(Group) {{}};
TEST(Group, hello) {VERIFY}
'''),
    Framework('Boost.Test', 'boost', 'Boost', 'Boost::headers', f'''
#define BOOST_TEST_MODULE Module
#include <boost/test/included/unit_test.hpp>
#define APPROVALS_BOOSTTEST
#include <ApprovalTests.hpp>
BOOST_AUTO_TEST_CASE(hello) {VERIFY}
''', options='boost/*:header_only=True', note='header-only'),
    Framework(r'\[Boost\].UT', 'boost-ext-ut', 'ut', 'Boost::ut', f'''
#define APPROVALS_UT
#include <ApprovalTests.hpp>
int main()
{{
    using namespace boost::ut;
    "hello"_test = [] {VERIFY};
}}
''', cpp_standard=20),
]


class Conan:
    def __init__(self, home: Path) -> None:
        # A separate Conan home means this can't use, or change, your own Conan settings and packages
        self.env = {**os.environ, 'CONAN_HOME': str(home)}
        self.capture('profile', 'detect')
        self.version = self.capture('--version').split()[-1]

    def capture(self, *args: str) -> str:
        result = subprocess.run(['uvx', 'conan@latest', *args], env=self.env, capture_output=True, text=True)
        if result.returncode != 0:
            sys.exit(f'conan {" ".join(args)} failed:\n{result.stdout}{result.stderr}')
        return result.stdout

    def get_versions(self, package: str, major_version: str = '') -> List[str]:
        """The versions in Conan Center, newest first"""
        listing = json.loads(self.capture('list', f'{package}/*', '-r', 'conancenter', '--format=json'))
        versions = [reference.split('/')[1] for reference in listing['conancenter'] if '/' in reference]
        # Skip snapshots such as cci.20210126, which are older than the numbered releases
        versions = [version for version in versions
                    if re.fullmatch(r'[\d.]+', version) and version.startswith(major_version)]
        if not versions:
            sys.exit(f'Conan Center has no versions of {package} {major_version}')
        return sorted(versions, key=lambda version: [int(n) for n in version.split('.')], reverse=True)

    def create_from_recipe(self, version: Version, directory: Path) -> None:
        """Adds the version to a local copy of the Conan Center recipe, and builds it into the Conan cache"""
        publisher = PublishToConan(ProjectDetails(), version)
        conan_repo_dir = directory / 'conan-center-index'
        CONAN_CENTER.clone(str(conan_repo_dir), [publisher.recipe_dir])
        with use_directory(str(conan_repo_dir)):
            publisher.update_recipe()
        self.capture('create', str(conan_repo_dir / publisher.recipe_dir / 'all'), '--build=missing',
                     f'--version={version.get_version_text_without_v()}')


def write_project(directory: Path, framework: Framework, version: str, approvals_version: str) -> None:
    options = f'\n[options]\n{framework.options}\n' if framework.options else ''
    (directory / 'conanfile.txt').write_text(f'''[requires]
approvaltests.cpp/{approvals_version}
{framework.package}/{version}

[generators]
CMakeDeps
CMakeToolchain
{options}''')
    (directory / 'CMakeLists.txt').write_text(f'''cmake_minimum_required(VERSION 3.15)
project(conan_framework_check CXX)
find_package(ApprovalTests REQUIRED CONFIG)
find_package({framework.cmake_package} REQUIRED CONFIG)
enable_testing()
add_executable(tests tests.cpp)
target_link_libraries(tests ApprovalTests::ApprovalTests {framework.cmake_target})
add_test(NAME tests COMMAND tests)
''')
    (directory / 'tests.cpp').write_text(framework.source)


def find_problem(conan: Conan, framework: Framework, version: str, approvals_version: str) -> Optional[str]:
    """Returns what went wrong, or None if the framework works"""
    with tempfile.TemporaryDirectory() as temp:
        directory = Path(temp).resolve()
        write_project(directory, framework, version, approvals_version)

        def run(*command: str) -> bool:
            result = subprocess.run(command, cwd=directory, env=conan.env, capture_output=True, text=True)
            log.append(f'$ {" ".join(command)}\n{result.stdout}{result.stderr}')
            return result.returncode == 0

        def fail(problem: str) -> str:
            errors = [line for line in log[-1].splitlines() if 'error' in line.lower()]
            print(f'  {problem}:\n' + '\n'.join(errors[:10] or log[-1].splitlines()[-30:]))
            return problem

        log: List[str] = []
        test = ('ctest', '--test-dir', 'build', '-C', 'Release', '--output-on-failure')
        if not run('uvx', 'conan@latest', 'install', '.', '--build=missing', '--output-folder=build',
                   '-s', f'compiler.cppstd={framework.cpp_standard}'):
            return fail('does not install')
        if not run('cmake', '-S', '.', '-B', 'build', '-DCMAKE_TOOLCHAIN_FILE=build/conan_toolchain.cmake',
                   '-DCMAKE_BUILD_TYPE=Release'):
            return fail('does not configure')
        if not run('cmake', '--build', 'build', '--config', 'Release'):
            return fail('does not compile')
        if run(*test):
            return fail('passes without an approved file')
        received_files = list(directory.glob('*.received.txt'))
        if not received_files:
            return fail('does not write a received file')
        for received in received_files:
            received.rename(str(received).replace('.received.', '.approved.'))
        if not run(*test):
            return fail('fails with an approved file')
        return None


def check(conan: Conan, framework: Framework, approvals_version: str) -> str:
    """Returns the framework's status for the table"""
    failures: List[Tuple[str, str]] = []
    working = None
    for version in conan.get_versions(framework.package, framework.major_version)[:MAX_VERSIONS_TO_TRY]:
        print(f'{framework.name}: {framework.package}/{version}', flush=True)
        problem = find_problem(conan, framework, version, approvals_version)
        if problem is None:
            working = version
            break
        failures.append((version, problem))

    note = f' ({framework.note})' if framework.note else ''
    sentences = [f'Works with `{framework.package}/{working}`{note}'] if working else []
    sentences += [f'`{framework.package}/{version}` {problem}' for version, problem in failures]
    icon = '❌' if not working else '⚠️' if failures else '✅'
    return f'{icon} ' + '. '.join(sentences) + '.'


def main() -> None:
    with tempfile.TemporaryDirectory() as temp:
        conan = Conan(Path(temp).resolve())
        version = Version.read(str(ROOT / 'build'))
        approvals_version = version.get_version_text_without_v()
        source = 'from Conan Center'
        if approvals_version not in conan.get_versions('approvaltests.cpp'):
            print(f'Conan Center does not have {approvals_version} yet, so building it from its recipe', flush=True)
            conan.create_from_recipe(version, Path(temp).resolve())
            source = 'built locally from the Conan Center recipe, as Conan Center does not have it yet'
        rows = [f'| {framework.name} | {approvals_version} | {conan.version} '
                f'| {check(conan, framework, approvals_version)} |' for framework in FRAMEWORKS]

    system = {'Darwin': 'macOS'}.get(platform.system(), platform.system())
    table = '\n'.join(['| Framework Name | ApprovalTests.cpp | Conan | Status |', '| --- | --- | --- | --- |', *rows])
    OUTPUT.write_text(f'''{table}

Checked on {datetime.date.today()} on {system}.
ApprovalTests.cpp {approvals_version} is the version in build/version.ini, {source}.
''', encoding='utf-8')
    subprocess.run([str(ROOT / 'run_markdown_templates.sh')], cwd=ROOT, check=True)
    print(f'\n{OUTPUT.read_text(encoding="utf-8")}\nWrote {OUTPUT} and updated the docs')


if __name__ == '__main__':
    main()
