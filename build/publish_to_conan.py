#! /usr/bin/env python3

"""Adds the current release to Conan Center. The release must already be on GitHub."""

import os

from scripts.conan_release import PublishToConan
from scripts.project_details import ProjectDetails
from scripts.version import Version

if __name__ == '__main__':
    current_version = Version.read(os.path.dirname(os.path.abspath(__file__)))
    PublishToConan(ProjectDetails(), current_version).publish()
