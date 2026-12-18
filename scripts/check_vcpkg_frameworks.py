# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""
Checks that ApprovalTests.cpp from vcpkg works with each test framework from vcpkg.

For each framework, this builds one small test with vcpkg in manifest mode and CMake. The test must fail
when there is no approved file, then pass when there is one. It tries the newest version of the framework
first, then older versions until one works, using vcpkg's "overrides".

It writes the results to InternalDocuments/vcpkg_frameworks.include.md, which mdsnippets includes in
InternalDocuments/vcpkg_check.md. Then it runs run_markdown_templates.sh to update the docs.
Run it from anywhere:
    mise exec -- uv run scripts/check_vcpkg_frameworks.py

It clones vcpkg into a temporary directory, unless VCPKG_ROOT names one, which it uses but does not change.
It needs git, CMake, a C++ compiler and a network connection, and takes a few minutes.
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
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / 'InternalDocuments' / 'vcpkg_frameworks.include.md'
MAX_VERSIONS_TO_TRY = 5
APPROVALS_PORT = 'approval-tests-cpp'

VERIFY = '''{
    auto disposer = ApprovalTests::Approvals::useAsDefaultReporter(
        std::make_shared<ApprovalTests::QuietReporter>());
    ApprovalTests::Approvals::verify("Hello");
}'''


@dataclass
class Framework:
    name: str
    port: str
    cmake_package: str
    cmake_target: str
    source: str
    major_version: str = ''  # only use versions that start with this
    cpp_standard: int = 17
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
    Framework('Google Test', 'gtest', 'GTest', 'GTest::gtest', f'''
#define APPROVALS_GOOGLETEST
#include <ApprovalTests.hpp>
TEST(Suite, hello) {VERIFY}
'''),
    Framework('doctest', 'doctest', 'doctest', 'doctest::doctest', f'''
#define APPROVALS_DOCTEST
#include <ApprovalTests.hpp>
TEST_CASE("hello") {VERIFY}
'''),
    Framework('CppUTest', 'cpputest', 'CppUTest', 'CppUTest', f'''
#define APPROVALS_CPPUTEST
#include <ApprovalTests.hpp>
#include <CppUTest/TestHarness.h>
TEST_GROUP(Group) {{}};
TEST(Group, hello) {VERIFY}
'''),
    Framework('Boost.Test', 'boost-test', 'Boost', 'Boost::headers', f'''
#define BOOST_TEST_MODULE Module
#include <boost/test/included/unit_test.hpp>
#define APPROVALS_BOOSTTEST
#include <ApprovalTests.hpp>
BOOST_AUTO_TEST_CASE(hello) {VERIFY}
''', note='header-only'),
    Framework(r'\[Boost\].UT', 'bext-ut', 'ut', 'Boost::ut', f'''
#define APPROVALS_UT
#include <ApprovalTests.hpp>
int main()
{{
    using namespace boost::ut;
    "hello"_test = [] {VERIFY};
}}
''', cpp_standard=20),
]


@dataclass
class PortVersion:
    version: str
    port_version: int

    def __str__(self) -> str:
        return self.version + (f'#{self.port_version}' if self.port_version else '')


class Vcpkg:
    def __init__(self, temp: Path) -> None:
        self.temp = temp
        existing = os.environ.get('VCPKG_ROOT')
        self.root = Path(existing) if existing else self.clone(temp / 'vcpkg')
        if not (self.root / 'vcpkg').exists():
            sys.exit(f'{self.root} has no vcpkg executable: run its bootstrap-vcpkg.sh first')
        # Keep vcpkg's downloads, caches and build files in the temporary directory, so nothing else changes
        for directory in ['downloads', 'archives', 'registries', 'buildtrees', 'packages']:
            (temp / directory).mkdir()
        self.env = {**os.environ, 'VCPKG_ROOT': str(self.root), 'VCPKG_DOWNLOADS': str(temp / 'downloads'),
                    'VCPKG_DEFAULT_BINARY_CACHE': str(temp / 'archives'),
                    'X_VCPKG_REGISTRIES_CACHE': str(temp / 'registries'), 'VCPKG_DISABLE_METRICS': '1'}
        self.env.pop('VCPKG_BINARY_SOURCES', None)
        self.baseline = self.capture('git', 'rev-parse', 'HEAD').strip()
        self.date = self.capture('git', 'log', '-1', '--format=%cs').strip()
        self.tool_version = self.capture(str(self.root / 'vcpkg'), '--version').splitlines()[0].split()[-1][:10]  # its date

    @staticmethod
    def clone(directory: Path) -> Path:
        print('Cloning vcpkg', flush=True)
        # Without blobs, the clone is much smaller; git fetches the old ports that "overrides" needs on demand
        for command in [['git', 'clone', '--quiet', '--filter=blob:none', 'https://github.com/microsoft/vcpkg.git',
                         str(directory)],
                        [str(directory / 'bootstrap-vcpkg.sh'), '-disableMetrics']]:
            result = subprocess.run(command, capture_output=True, text=True)
            if result.returncode != 0:
                sys.exit(f'{" ".join(command)} failed:\n{result.stdout}{result.stderr}')
        return directory

    def capture(self, *args: str) -> str:
        result = subprocess.run(args, cwd=self.root, capture_output=True, text=True)
        if result.returncode != 0:
            sys.exit(f'{" ".join(args)} failed:\n{result.stdout}{result.stderr}')
        return result.stdout

    def get_versions(self, port: str, major_version: str = '') -> List[PortVersion]:
        """The versions in the vcpkg registry, newest first, each with its newest port-version"""
        database = json.loads((self.root / 'versions' / f'{port[0]}-' / f'{port}.json').read_text(encoding='utf-8'))
        versions: Dict[str, PortVersion] = {}
        for entry in database['versions']:
            version = next(entry[key] for key in entry if key.startswith('version'))
            # Skip dated versions such as 2019-9-16, which are older than the numbered releases
            if re.fullmatch(r'[\d.]+', version) and version.startswith(major_version):
                port_version = entry.get('port-version', 0)
                if version not in versions or versions[version].port_version < port_version:
                    versions[version] = PortVersion(version, port_version)
        if not versions:
            sys.exit(f'vcpkg has no versions of {port} {major_version}')
        return sorted(versions.values(), key=lambda v: [int(n) for n in v.version.split('.')], reverse=True)


def write_project(directory: Path, vcpkg: Vcpkg, framework: Framework, version: PortVersion,
                  approvals_version: PortVersion) -> None:
    overrides = [{'name': port, 'version': v.version, 'port-version': v.port_version}
                 for port, v in [(APPROVALS_PORT, approvals_version), (framework.port, version)]]
    (directory / 'vcpkg.json').write_text(json.dumps({
        'dependencies': [APPROVALS_PORT, framework.port],
        'builtin-baseline': vcpkg.baseline,
        'overrides': overrides,
    }, indent=2))
    (directory / 'CMakeLists.txt').write_text(f'''cmake_minimum_required(VERSION 3.18)
project(vcpkg_framework_check CXX)
set(CMAKE_CXX_STANDARD {framework.cpp_standard})
# The approval-tests-cpp port installs only the header, with no CMake package
find_path(APPROVAL_TESTS_INCLUDE_DIR ApprovalTests.hpp REQUIRED)
find_package({framework.cmake_package} REQUIRED CONFIG)
enable_testing()
add_executable(tests tests.cpp)
target_include_directories(tests PRIVATE ${{APPROVAL_TESTS_INCLUDE_DIR}})
target_link_libraries(tests {framework.cmake_target})
add_test(NAME tests COMMAND tests)
''')
    (directory / 'tests.cpp').write_text(framework.source)


def find_problem(vcpkg: Vcpkg, framework: Framework, version: PortVersion,
                 approvals_version: PortVersion) -> Optional[str]:
    """Returns what went wrong, or None if the framework works"""
    with tempfile.TemporaryDirectory(dir=vcpkg.temp) as temp:
        directory = Path(temp).resolve()
        write_project(directory, vcpkg, framework, version, approvals_version)

        def run(*command: str) -> bool:
            result = subprocess.run(command, cwd=directory, env=vcpkg.env, capture_output=True, text=True)
            log.append(f'$ {" ".join(command)}\n{result.stdout}{result.stderr}')
            return result.returncode == 0

        def fail(problem: str) -> str:
            errors = [line for line in log[-1].splitlines() if 'error' in line.lower()]
            print(f'  {problem}:\n' + '\n'.join(errors[:10] or log[-1].splitlines()[-30:]))
            return problem

        log: List[str] = []
        test = ('ctest', '--test-dir', 'build', '-C', 'Release', '--output-on-failure')
        if not run(str(vcpkg.root / 'vcpkg'), 'install', '--x-install-root=build/vcpkg_installed',
                   f'--x-buildtrees-root={vcpkg.temp / "buildtrees"}', f'--x-packages-root={vcpkg.temp / "packages"}'):
            return fail('does not install')
        if not run('cmake', '-S', '.', '-B', 'build', '-DCMAKE_BUILD_TYPE=Release', '-DVCPKG_MANIFEST_INSTALL=OFF',
                   f'-DCMAKE_TOOLCHAIN_FILE={vcpkg.root / "scripts" / "buildsystems" / "vcpkg.cmake"}'):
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


def check(vcpkg: Vcpkg, framework: Framework, approvals_version: PortVersion) -> str:
    """Returns the framework's status for the table"""
    failures: List[Tuple[PortVersion, str]] = []
    working = None
    for version in vcpkg.get_versions(framework.port, framework.major_version)[:MAX_VERSIONS_TO_TRY]:
        print(f'{framework.name}: {framework.port}@{version}', flush=True)
        problem = find_problem(vcpkg, framework, version, approvals_version)
        if problem is None:
            working = version
            break
        failures.append((version, problem))

    note = f' ({framework.note})' if framework.note else ''
    sentences = [f'Works with `{framework.port}@{working}`{note}'] if working else []
    sentences += [f'`{framework.port}@{version}` {problem}' for version, problem in failures]
    icon = '❌' if not working else '⚠️' if failures else '✅'
    return f'{icon} ' + '. '.join(sentences) + '.'


def main() -> None:
    with tempfile.TemporaryDirectory() as temp:
        vcpkg = Vcpkg(Path(temp).resolve())
        approvals_version = vcpkg.get_versions(APPROVALS_PORT)[0]
        rows = [f'| {framework.name} | {approvals_version} | `{vcpkg.baseline[:9]}` '
                f'| {check(vcpkg, framework, approvals_version)} |' for framework in FRAMEWORKS]

    system = {'Darwin': 'macOS'}.get(platform.system(), platform.system())
    table = '\n'.join(['| Framework Name | ApprovalTests.cpp | vcpkg | Status |', '| --- | --- | --- | --- |', *rows])
    OUTPUT.write_text(f'''{table}

Checked on {datetime.date.today()} on {system}, with the newest ApprovalTests.cpp in vcpkg.
The vcpkg column is the commit of the vcpkg registry used as the baseline (from {vcpkg.date}),
with the vcpkg tool from {vcpkg.tool_version}.
''', encoding='utf-8')
    subprocess.run([str(ROOT / 'run_markdown_templates.sh')], cwd=ROOT, check=True)
    print(f'\n{OUTPUT.read_text(encoding="utf-8")}\nWrote {OUTPUT} and updated the docs')


if __name__ == '__main__':
    main()
