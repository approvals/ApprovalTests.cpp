#! /usr/bin/env python3

"""Adds the current release to vcpkg. The release must already be on GitHub."""

import os

from scripts.vcpkg_release import PublishToVcpkg
from scripts.project_details import ProjectDetails
from scripts.version import Version

if __name__ == '__main__':
    current_version = Version.read(os.path.dirname(os.path.abspath(__file__)))
    PublishToVcpkg(ProjectDetails(), current_version).publish()
