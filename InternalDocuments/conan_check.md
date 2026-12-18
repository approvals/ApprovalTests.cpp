# Conan Package manager checking

The goal here is to validate that Conan works as installing approval tests for all of the different testing frameworks that approval tests work with.


https://github.com/claremacrae/ApprovalTests.cpp.CMakeSamples

## Table of Frameworks
 
<!-- include: conan_frameworks. path: /InternalDocuments/conan_frameworks.include.md -->
| Framework Name | ApprovalTests.cpp | Conan | Status |
| --- | --- | --- | --- |
| Catch2 v2 | 10.14.0 | 2.35.0 | ✅ Works with `catch2/2.13.10`. |
| Catch2 v3 | 10.14.0 | 2.35.0 | ✅ Works with `catch2/3.16.1` (link `Catch2::Catch2WithMain`). |
| Google Test | 10.14.0 | 2.35.0 | ✅ Works with `gtest/1.18.0`. |
| doctest | 10.14.0 | 2.35.0 | ✅ Works with `doctest/2.5.3`. |
| CppUTest | 10.14.0 | 2.35.0 | ✅ Works with `cpputest/4.0`. |
| Boost.Test | 10.14.0 | 2.35.0 | ✅ Works with `boost/1.91.0` (header-only). |
| \[Boost\].UT | 10.14.0 | 2.35.0 | ✅ Works with `boost-ext-ut/2.3.1`. |

Checked on 2026-12-18 on macOS.
ApprovalTests.cpp 10.14.0 is the version in build/version.ini, built locally from the Conan Center recipe, as Conan Center does not have it yet.<!-- endInclude -->

[scripts/check_conan_frameworks.py](/scripts/check_conan_frameworks.py) creates this table.
To update it, and this page, run:

```bash
mise exec -- uv run scripts/check_conan_frameworks.py
```

For each framework, the script builds one small test, checks that it fails without an approved file, then checks that it passes with one.
It has only been run on macOS, not Linux or Windows.

With 10.13.0, the version on Conan Center until 10.14.0 is merged there, \[Boost\].UT only works with `boost-ext-ut/2.0.1`.
See [#248](https://github.com/approvals/ApprovalTests.cpp/issues/248).

## What the CMakeSamples repo needs

The three Conan samples (`conan_cmake`, `conan_cmake_find_package`, `cmake_invoking_conan`) only cover Catch2 v2, and only work with Conan 1.
With Conan 1.60.2, the first two still build and pass.
With Conan 2, installing from `conan_cmake/conanfile.txt` fails because `catch2/2.13.4` is not found.

### Move to Conan 2

- [ ] In every `conanfile.txt`, replace `catch2/2.13.4` and `approvaltests.cpp/10.7.0` with versions Conan 2 can find (see the table).
- [ ] Replace the `cmake`, `cmake_find_package` and `cmake_paths` generators, which Conan 2 removed, with `CMakeDeps` and `CMakeToolchain`.
- [ ] Replace `conanbuildinfo.cmake`, `conan_paths.cmake` and the `CONAN_PKG::` targets with `find_package()` and the normal targets.
      `conan_cmake` and `conan_cmake_find_package` then become the same sample, so keep one.
- [ ] Update each `build.sh` to pass `conan_toolchain.cmake` to CMake, and a matching build type to `conan install`.
- [ ] Rewrite `cmake_invoking_conan` for the Conan 2 version of [cmake-conan](https://github.com/conan-io/cmake-conan).
      It uses v0.15, and adds a Bintray remote that no longer exists (it returns 410 Gone).

### Cover every framework

Add one Conan 2 sample for each framework:

- [ ] Catch2 v2 (update the existing sample)
- [ ] Catch2 v3
- [ ] Google Test
- [ ] doctest
- [ ] CppUTest
- [ ] Boost.Test
- [ ] \[Boost\].UT (needs 10.14.0 or later, or pin `boost-ext-ut/2.0.1`)

### Get CI running again

- [ ] Re-enable the `build` workflow, which GitHub disabled for inactivity. The last commit was 2024-02-27.
- [ ] Install Conan 2 in `.github/actions/setup-conan/action.yml`, which pins 1.60.2, and replace the Conan 1 `conan profile` commands there and in the workflow.
- [ ] Replace the retired runners: `ubuntu-20.04`, `macos-10.15`, `windows-2016` and `windows-2019`.
- [ ] Replace the Conan 1 `conan install boost/1.72.0@ ... -g deploy` step in the Windows job.
- [ ] Build the new samples in each job.

### Then update this repo

- [ ] Update [ConanIntegration.md](/doc/ConanIntegration.md#top), which includes its snippets from the samples repo and describes the Conan 1 generators.
