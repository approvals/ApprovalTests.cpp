# vcpkg Package manager checking

The goal here is to validate that vcpkg works as installing approval tests for all of the different testing frameworks that approval tests work with.

## Table of Frameworks

<!-- include: vcpkg_frameworks. path: /InternalDocuments/vcpkg_frameworks.include.md -->
| Framework Name | ApprovalTests.cpp | vcpkg | Status |
| --- | --- | --- | --- |
| Catch2 v2 | 10.14.0 | `97085b00e` | ✅ Works with `catch2@2.13.9#1`. |
| Catch2 v3 | 10.14.0 | `97085b00e` | ✅ Works with `catch2@3.16.1` (link `Catch2::Catch2WithMain`). |
| Google Test | 10.14.0 | `97085b00e` | ✅ Works with `gtest@1.18.0`. |
| doctest | 10.14.0 | `97085b00e` | ✅ Works with `doctest@2.5.3`. |
| CppUTest | 10.14.0 | `97085b00e` | ✅ Works with `cpputest@4.0`. |
| Boost.Test | 10.14.0 | `97085b00e` | ✅ Works with `boost-test@1.92.0` (header-only). |
| \[Boost\].UT | 10.14.0 | `97085b00e` | ✅ Works with `bext-ut@2.3.1`. |

Checked on 2026-12-18 on macOS, with the newest ApprovalTests.cpp in vcpkg.
The vcpkg column is the commit of the vcpkg registry used as the baseline (from 2026-12-18),
with the vcpkg tool from 2026-11-30.<!-- endInclude -->

[scripts/check_vcpkg_frameworks.py](/scripts/check_vcpkg_frameworks.py) creates this table.
To update it, and this page, run:

```bash
mise exec -- uv run scripts/check_vcpkg_frameworks.py
```

For each framework, the script builds one small test with vcpkg in manifest mode, checks that it fails without an approved file, then checks that it passes with one.
It clones vcpkg into a temporary directory, or uses the one in `VCPKG_ROOT` without changing it.
It has only been run on macOS, not Linux or Windows.

## What is missing

Every framework works with the newest versions in vcpkg, including \[Boost\].UT, because vcpkg already has ApprovalTests.cpp v.10.14.0.

- The `approval-tests-cpp` port installs only `ApprovalTests.hpp`. It has no CMake package, so there is no `find_package(ApprovalTests)` or `ApprovalTests::ApprovalTests` target, as Conan has.
  The script uses `find_path(APPROVAL_TESTS_INCLUDE_DIR ApprovalTests.hpp REQUIRED)` instead.
  Without that, the test still compiles, but only because each framework's target happens to add vcpkg's include directory.
- vcpkg's baseline only has Catch2 v3. Catch2 v2 needs an `overrides` entry in `vcpkg.json`, and the newest v2 in vcpkg is 2.13.9, not 2.13.10.
- The CMake targets differ from Conan's: Google Test is `GTest::gtest` and CppUTest is `CppUTest`.
- [VcpkgIntegration.md](/doc/VcpkgIntegration.md#top) only shows `vcpkg install approval-tests-cpp`. It does not show manifest mode (`vcpkg.json`) or how to use the header from CMake.
