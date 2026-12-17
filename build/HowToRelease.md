<a id="top"></a>
# How To Release

## Update ApprovalTests.cpp

Preparation:

- Determine the type of semantic release - major, minor or patch 

Doing the release:

```bash
cd build

# Run one of:

deploy_major_release.py
deploy_minor_release.py
deploy_patch_release.py

prepare_major_release.py
prepare_minor_release.py
prepare_patch_release.py
```

## Overview of steps

![Flow of files during release](../doc/images/release_files_mindmap.png?raw=true)

## How to add a new release to Conan

The `deploy_*_release.py` scripts do this for you, after the GitHub release is published.

To do it separately, for example if that step was skipped or failed, run:

```bash
cd build
./publish_to_conan.py
```

It adds the version in [version.ini](/build/version.ini) to [our recipe in Conan Center](https://github.com/conan-io/conan-center-index/tree/master/recipes/approvaltests.cpp), tests it with the latest Conan, and shows you the pull request.
Nothing is submitted unless you answer `y`.
Conan Center's maintainers then review and merge the pull request.

You will need:

* [mise](https://mise.jdx.dev), which provides Python and `uv` (used to run Conan)
* CMake and a C++ compiler
* The [GitHub CLI](https://cli.github.com), logged in with `gh auth login`
* Write permission to [claremacrae/conan-center-index](https://github.com/claremacrae/conan-center-index), the fork that the pull request comes from
* To have signed the [Conan contributor license agreement](https://cla-assistant.io/conan-io/conan-center-index)

## How to add a new release to vcpkg

The `deploy_*_release.py` scripts do this for you, after the Conan step.

To do it separately, for example if that step was skipped or failed, run:

```bash
cd build
./publish_to_vcpkg.py
```

It adds the version in [version.ini](/build/version.ini) to [our port in vcpkg](https://github.com/microsoft/vcpkg/tree/master/ports/approval-tests-cpp), tests it with the latest vcpkg, and shows you the pull request.
Nothing is submitted unless you answer `y`.
vcpkg's maintainers then review and merge the pull request.

You will need:

* [mise](https://mise.jdx.dev), which provides Python
* A C++ compiler (the script downloads vcpkg itself)
* The [GitHub CLI](https://cli.github.com), logged in with `gh auth login`
* Write permission to [isidore/vcpkg](https://github.com/isidore/vcpkg), the fork that the pull request comes from
* To have signed the [Microsoft contributor license agreement](https://cla.microsoft.com)
