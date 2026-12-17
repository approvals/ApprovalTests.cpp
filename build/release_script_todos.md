# Approvals Release Scripts

* [x] Conan - commit changes

* [x] Conan - push changes

* [x] Conan - fix whitespace in text for pasting in to PR

* [x] Don't open Conan PR page if previous PR not accepted

* [x] Check that the starter project is published

* [x] Why was Features page changed in the 8.9.2 release?

  -----

* [ ] Upgrade DeployRelease to use GitPython instead of the git command line

* [ ] Add CI step to check this prepare process works on every push

* [ ] Automate the creation of release on GitHub (uploading the header, pasting in text)

  * See https://pygithub.readthedocs.io/en/latest/github_objects/GitRelease.html
  * https://developer.github.com/v3/repos/releases/

* [ ] Automate the check_steps

* [ ] Improve the chdir to start at the top-level directory - and check that we are the top-level

* [ ] Auto-detect if there is a milestone

* [ ] Add a reminder to close any release milestone

* [ ] When we create a file, add it to git straight away - so that reverting interrupted releases is easier
